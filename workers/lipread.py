"""Local, visual-only Auto-AVSR CTC. Use only for non-commercial research."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile

import cv2
import mediapipe as mp
import numpy as np
import onnxruntime as ort

models = Path(__file__).resolve().parents[1]/"models"/"visual"
vision = mp.tasks.vision


def frames(path):
    cap = cv2.VideoCapture(str(path))
    try:
        while True:
            ok,frame=cap.read()
            if not ok: break
            yield frame
    finally:
        cap.release()


def centred_face(frame, detector):
    # Retry a landscape shot without the side margins. Check both sides for
    # competing speakers before accepting the central face.
    h,w = frame.shape[:2]
    if w < 1.35*h:
        return None
    middle = (w-h)//2
    found = []
    for left in (middle, 0, w-h):
        rgb = mp.Image(image_format=mp.ImageFormat.SRGB,
                       data=cv2.cvtColor(frame[:, left:left+h],cv2.COLOR_BGR2RGB))
        for face in detector.detect(rgb).detections:
            box = face.bounding_box
            x = left+box.origin_x+box.width/2
            y = box.origin_y+box.height/2
            if left==middle and abs(x-w/2)<.15*w and box.width>=.14*h:
                found.insert(0,(x,y,box.width,face))
            else:
                found.append((x,y,box.width,None))
        if left==middle and (not found or found[0][3] is None):
            return None
    x,y,size,face = found[0]
    if any(width>.6*size and np.hypot(u-x,v-y)>.7*size for u,v,width,_ in found[1:]):
        return None
    return [[middle+int(p.x*h),int(p.y*h)] for p in face.keypoints[:4]]


def crop(path,detector,reference,interpolation=cv2.INTER_LINEAR, retry=False):
    points=[]
    ambiguous=0
    for frame in frames(path):
        h,w=frame.shape[:2]
        rgb=mp.Image(image_format=mp.ImageFormat.SRGB,data=cv2.cvtColor(frame,cv2.COLOR_BGR2RGB))
        detections=sorted(detector.detect(rgb).detections,key=lambda d:d.bounding_box.width,reverse=True)
        if len(detections)>1 and detections[1].bounding_box.width>.65*detections[0].bounding_box.width:
            ambiguous+=1
        points.append([[int(p.x*w),int(p.y*h)] for p in detections[0].keypoints[:4]] if detections else None)
    if not points:
        raise ValueError("No video frames decoded")
    if ambiguous>.1*len(points):
        raise ValueError("Multiple prominent faces. Start a new trial and crop to one speaker.")
    valid=[i for i,p in enumerate(points) if p is not None]
    def sufficient(indices):
        return len(indices)>=max(10,.8*len(points)) and max(np.diff([-1,*indices,len(points)]))<=9
    if not sufficient(valid):
        if not retry or ambiguous:
            return None
        # Stop once even perfect coverage of remaining frames cannot pass.
        budget = len(points) - max(10,.8*len(points))
        points = []
        for frame in frames(path):
            point = centred_face(frame,detector)
            if point is None:
                budget -= 1
                if budget < 0:
                    return None
            points.append(point)
        valid = [i for i,p in enumerate(points) if p is not None]
        if not sufficient(valid):
            return None
    return aligned(path,points,reference,interpolation)


def aligned(path,points,reference,interpolation=cv2.INTER_LINEAR,start=0):
    valid=[i for i,p in enumerate(points) if p is not None]
    known=np.array([points[i] for i in valid]).reshape(-1,8)
    xy=np.stack([np.interp(np.arange(len(points)),valid,col) for col in known.T],axis=1).reshape(-1,4,2)
    patches=[]
    from itertools import islice
    for i,frame in enumerate(islice(frames(path),start,start+len(points))):
        k=min(i,len(xy)-1-i,6)
        stable=xy[i-k:i+k+1].mean(axis=0)
        stable+=xy[i].mean(axis=0)-stable.mean(axis=0)
        transform,_=cv2.estimateAffinePartial2D(stable,reference,method=cv2.LMEDS)
        if transform is None or not np.isfinite(transform).all():
            return None
        centre=transform[:,:2]@stable[3]+transform[:,2]
        transform[:,2]-=np.rint(centre)-48
        patches.append(cv2.warpAffine(cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY),transform,(96,96),flags=interpolation))
    return np.stack(patches)


def decode(ids,tokens):
    pieces=[]
    prev=None
    for i in ids:
        if i!=prev and i not in (0,len(tokens)-1):
            pieces.append(tokens[i])
        prev=i
    return "".join(pieces).replace("▁"," ").strip()


class Reader:
    def __init__(self):
        opts=ort.SessionOptions()
        opts.intra_op_num_threads=4
        self.session=ort.InferenceSession(str(models/"lipread_ctc.int8.onnx"),opts,providers=["CPUExecutionProvider"])
        self.tokens=json.loads((models/"tokens.json").read_text())
        face=np.load(models/"mean.npy",allow_pickle=False)
        self.reference=np.stack([face[a:b].mean(axis=0) for a,b in [(36,42),(42,48),(31,36),(48,68)]])
        self.detector=vision.FaceDetector.create_from_options(vision.FaceDetectorOptions(
            base_options=mp.tasks.BaseOptions(model_asset_path=str(models/"blaze.tflite"))))

    def patches(self,video,interpolation=cv2.INTER_LINEAR,retry=False):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"silent.mp4"
            subprocess.run(["ffmpeg","-v","error","-i",str(video),"-map","0:v:0","-an","-map_metadata","-1",
                            "-vf","fps=25,scale='min(1280,iw)':-2","-crf","12",path],check=True)
            crops=crop(path,self.detector,self.reference,interpolation,retry)
        return crops

    def read(self,video):
        patches=self.patches(video)
        return "" if patches is None else self.infer(patches[:,4:92,4:92])[0]

    def logits(self, part):
        x=(part.astype(np.float32)/255-.421)/.165
        probs=self.session.run(["log_probs"],{"video":x[None,None]})[0]
        return probs.reshape(-1,len(self.tokens))

    def infer(self,crops):
        text, peaks, _ = self.details(crops)
        return text, peaks

    def details(self,crops,alternatives=None):
        # Split evenly to stay below the limited positional encoding table.
        texts=[]
        peaks=[]
        strengths=[]
        offset=0
        for part in np.array_split(crops,(len(crops)+499)//500):
            values=self.logits(part)
            ids=values.argmax(axis=1)
            texts.append(decode(ids,self.tokens))
            first=True
            for frame,idx in enumerate(ids):
                if idx in (0,len(self.tokens)-1) or (frame and idx==ids[frame-1]):continue
                piece=self.tokens[idx]
                if piece.startswith("▁") or first:
                    if alternatives is not None and piece.startswith("▁") and values[frame,idx] < -.16:
                        from context_review import GRAMMAR
                        if piece[1:] in GRAMMAR:
                            row = values[frame]
                            others = [self.tokens[j][1:] for j in row.argsort()[-2:-5:-1]
                                      if row[j] >= row[idx]-2 and self.tokens[j].startswith("▁")
                                      and self.tokens[j][1:] in GRAMMAR]
                            alternatives[offset+frame] = (piece[1:], others)
                    peaks.append(offset+frame)
                    strengths.append(1.)
                    first=False
                strengths[-1]=min(strengths[-1],float(np.exp(values[frame,idx])))
            offset+=len(part)
        return " ".join(texts).strip(),peaks,strengths


if __name__=="__main__":
    reader=Reader()
    try:
        print(reader.read(Path(sys.argv[1])))
    finally:
        reader.detector.close()
