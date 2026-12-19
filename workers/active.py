"""Estimate active face tracks for prepared audio intervals using Light-ASD."""
import json
from pathlib import Path
import sys
import wave

import cv2
import mediapipe as mp
import numpy as np
import python_speech_features as psf
from scipy.optimize import linear_sum_assignment
from scipy.ndimage import uniform_filter1d
from scipy.signal import butter, sosfilt
import torch

root = Path(__file__).resolve().parents[1]
repo = root / ".runtime" / "Light-ASD"
sys.path.insert(0, str(repo))
from model.Model import ASD_Model

FPS = 25
vision = mp.tasks.vision


def detect(video):
    opts = vision.FaceLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(root/"models"/"face_landmarker.task")),
        running_mode=vision.RunningMode.VIDEO, num_faces=5)
    tracks = []
    previous = None
    with vision.FaceLandmarker.create_from_options(opts) as detector:
        for i, frame in enumerate(frames(video)):
            h, w = frame.shape[:2]
            small = cv2.resize(frame, (32, 18)).astype(float)
            cut = previous is not None and np.mean(abs(previous-small)) > 32
            previous = small
            rgb = mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
            boxes = []
            aperture = []
            for face in detector.detect_for_video(rgb, 40*i).face_landmarks:
                points = np.array([(p.x*w,p.y*h) for p in face])
                a,b = points.min(axis=0), points.max(axis=0)
                x,y = (a+b)/2
                size = max(b-a)
                if size >= 32:
                    boxes.append(np.array([x,y,size]))
                    aperture.append(np.linalg.norm(points[13]-points[14])/size)
            # Keep local track numbers only. Break at cuts, jumps and detection gaps.
            live = [t for t in tracks if t[-1][0]==i-1 and not cut]
            matches = {}
            if live and boxes:
                dist = np.array([[np.linalg.norm(t[-1][1]-b)/b[2] for b in boxes] for t in live])
                rows,cols = linear_sum_assignment(dist)
                matches = {c:live[r] for r,c in zip(rows,cols) if dist[r,c]<.5}
            for j,box in enumerate(boxes):
                if j not in matches:
                    tracks.append([])
                    matches[j] = tracks[-1]
                matches[j].append((i,box,aperture[j]))
    return [t for t in tracks if len(t)>=10]


def frames(path):
    cap = cv2.VideoCapture(str(path))
    try:
        if not cap.isOpened() or abs(cap.get(cv2.CAP_PROP_FPS)-FPS)>.01:
            raise ValueError("Expected 25 fps video")
        while True:
            ok,frame = cap.read()
            if not ok:
                return
            yield frame
    finally:
        cap.release()


def score(tracks,video,audio):
    with wave.open(str(audio)) as wav:
        if (wav.getframerate(),wav.getnchannels(),wav.getsampwidth())!=(16000,1,2):
            raise ValueError("Expected 16 kHz mono PCM")
        samples = np.frombuffer(wav.readframes(wav.getnframes()),dtype="<i2")
    band = sosfilt(butter(3,[200,3500],btype="bandpass",fs=16000,output="sos"),samples)
    power = np.mean(band[:len(band)//640*640].reshape(-1,640)**2,axis=1)
    loudness = np.log1p(power)
    loudness -= uniform_filter1d(loudness,15)
    features = psf.mfcc(samples,samplerate=16000)
    boxes = {}
    crops = [[] for _ in tracks]
    for n,t in enumerate(tracks):
        for k,(i,box,_) in enumerate(t):
            smooth = np.median([v for _,v,_ in t[max(0,k-3):k+4]],axis=0)
            boxes.setdefault(i,[]).append((n,smooth))
    for i,frame in enumerate(frames(video)):
        for n,(x,y,s) in boxes.get(i,[]):
            scale = 112/(.70*s)
            mat = np.array([[scale,0,56-scale*x],[0,scale,56-scale*(y+.2*s)]])
            face = cv2.warpAffine(frame,mat,(112,112),borderValue=(110,110,110))
            crops[n].append(cv2.cvtColor(face,cv2.COLOR_BGR2GRAY))
    torch.set_num_threads(3)
    weights = torch.load(repo/"weight"/"pretrain_AVA_CVPR.model",map_location="cpu",weights_only=True)
    model = ASD_Model()
    model.load_state_dict({k[6:]:v for k,v in weights.items() if k.startswith("model.")})
    model.eval()
    results = []
    with torch.inference_mode():
        for t,faces in zip(tracks,crops):
            start=t[0][0]
            length=min(len(faces),len(features)//4-start,len(loudness)-start)
            values=[]
            for a in range(0,length,100):
                b=min(length,a+100)
                sound=torch.tensor(features[(start+a)*4:(start+b)*4],dtype=torch.float32)[None]
                image=torch.tensor(np.stack(faces[a:b]),dtype=torch.float32)[None]
                ae=model.forward_audio_frontend(sound)
                ve=model.forward_visual_frontend(image)
                shift=min(13,(b-a)//3)
                # Same face and soundtrack, but offset the audio in each direction.
                # Ignore wrapped edges when comparing matched and shifted scores.
                logits=[]
                for delta in (0,shift,-shift):
                    av=model.forward_audio_visual_backend(torch.roll(ae,delta,1),ve)
                    out=torch.nn.functional.linear(av,weights["lossAV.FC.weight"],weights["lossAV.FC.bias"])
                    logits.append(out[:,1].numpy().copy())
                if shift:
                    logits[1][:shift]=np.nan
                    logits[2][-shift:]=np.nan
                values.extend(np.stack(logits,axis=1))
            mouth = np.array([v for _,_,v in t[:length]])
            mouth -= uniform_filter1d(mouth,15)
            results.append(np.column_stack((values,mouth,loudness[start:start+length])) if values else [])
    return results


def assign(turn, tracks, scores):
    a,b=round(turn["Start"]*FPS),round(turn["End"]*FPS)
    candidates=[]
    for n,(t,values) in enumerate(zip(tracks,scores),1):
        start=t[0][0]
        part=values[max(0,a-start):max(0,b-start)]
        if len(part)>=10 and len(part)>=.55*(b-a):
            raw=np.asarray(part)
            sync=float(np.mean(raw[:,0]-np.nanmean(raw[:,1:3],axis=1)))
            corr=0.
            for lag in (0,1,2):
                lip,energy=raw[:len(raw)-lag,3],raw[lag:,4]
                if np.std(lip)>.005 and np.std(energy)>.05:
                    corr=max(corr,float(np.corrcoef(lip,energy)[0,1]))
            candidates.append((float(np.mean(raw[:,0])),n,sync,corr))
    candidates.sort(reverse=True)
    reason="matched"
    if len(turn["Speakers"])!=1:
        reason="overlap"
    elif b-a<10:
        reason="short interval"
    elif not candidates:
        reason="insufficient face coverage"
    elif candidates[0][0]<=0:
        reason="weak audiovisual evidence"
    elif candidates[0][2]<.15:
        reason="timing check failed"
    elif candidates[0][3]<.20:
        reason="weak lip motion agreement"
    elif any(candidates[0][0]-other[0]<.5 and candidates[0][3]-other[3]<.1
             for other in candidates[1:]):
        reason="ambiguous faces"
    return dict(Face=candidates[0][1] if reason=="matched" else None,
                Reason=reason, Candidates=[dict(Face=n,Score=round(v,3),Sync=round(sync,3),Motion=round(corr,3)) for v,n,sync,corr in candidates])


def overlay(video,path,tracks,turns,results):
    boxes={}
    for n,t in enumerate(tracks,1):
        for i,box,_ in t:
            boxes.setdefault(i,[]).append((n,box))
    writer=None
    for i,frame in enumerate(frames(video)):
        if writer is None:
            writer=cv2.VideoWriter(str(path),cv2.VideoWriter_fourcc(*"mp4v"),FPS,frame.shape[1::-1])
            if not writer.isOpened():
                raise ValueError("Cannot write overlay")
        current=next(((t,r) for t,r in zip(turns,results) if t["Start"]<=i/FPS<t["End"]),None)
        for n,(x,y,s) in boxes.get(i,[]):
            selected=current and current[1]["Face"]==n
            color=(140,255,185) if selected else (255,192,178)
            p,q=int(x-s*.48),int(y-s*.55)
            cv2.rectangle(frame,(p,q),(int(x+s*.48),int(y+s*.55)),color,3 if selected else 1)
            text=f"F{n}" + (f" / V{current[0]['Speakers'][0]}" if selected else "")
            cv2.putText(frame,text,(max(0,p),max(22,q-5)),cv2.FONT_HERSHEY_SIMPLEX,.65,color,2,cv2.LINE_AA)
        writer.write(frame)
    if writer: writer.release()


if __name__=="__main__":
    video,audio,intervals,target=map(Path,sys.argv[1:])
    turns=json.loads(intervals.read_text())
    tracks=detect(video)
    scores=score(tracks,video,audio) if tracks else []
    results=[assign(t,tracks,scores) for t in turns]
    cap=cv2.VideoCapture(str(video))
    width=cap.get(cv2.CAP_PROP_FRAME_WIDTH)
    cap.release()
    for turn,result in zip(turns,results):
        if result["Face"] is not None:
            track=tracks[result["Face"]-1]
            xs=[box[0] for i,box,_ in track if turn["Start"]<=i/FPS<turn["End"]]
            result["Side"]="left" if np.median(xs)<width/2 else "right"
    overlay(video,target,tracks,turns,results)
    print(json.dumps(results,allow_nan=False))
