"""Silent, frame-locked visualisation. Its output must never feed a decoder."""
from pathlib import Path
import json
import subprocess
import sys
import cv2
import mediapipe as mp
import numpy as np

vision = mp.tasks.vision
model = Path(__file__).resolve().parents[1]/'models/face_landmarker.task'
connections = vision.FaceLandmarksConnections


def edges(*names):
    pairs = set()
    for name in names:
        for c in getattr(connections,'FACE_LANDMARKS_'+name):
            pairs.add(tuple(sorted((c.start,c.end))))
    return np.array(sorted(pairs))


mesh = edges('TESSELATION')
outline = edges('LEFT_EYE','RIGHT_EYE','FACE_OVAL','LEFT_EYEBROW','RIGHT_EYEBROW','NOSE')
lips = edges('LIPS')


def paint(frame, points):
    # Blend only within the face bounds. Coordinates use four subpixel bits.
    h,w = frame.shape[:2]
    lo = np.maximum(0,np.floor(points.min(0)).astype(int)-8)
    hi = np.minimum([w,h],np.ceil(points.max(0)).astype(int)+8)
    roi = frame[lo[1]:hi[1],lo[0]:hi[0]]
    if not roi.size:
        return
    p = np.rint((points-lo)*16).astype(np.int32)
    size = hi[0]-lo[0]
    layer = roi.copy()
    if size >= 70:
        cv2.polylines(layer,p[mesh],False,(255,226,106),1,cv2.LINE_AA,4)
        opacity = min(.36,size/440)
        cv2.addWeighted(layer,opacity,roi,1-opacity,0,roi)
    layer[:] = roi
    cv2.polylines(layer,p[outline],False,(245,255,135),1,cv2.LINE_AA,4)
    for idx in [10,152,234,454,33,263,1,168,70,300]:
        cv2.circle(layer,tuple(p[idx]),21,(255,255,192),-1,cv2.LINE_AA,4)
    cv2.addWeighted(layer,.74,roi,.26,0,roi)
    layer[:] = roi
    thickness = 2 if size>240 else 1
    cv2.polylines(layer,p[lips],False,(70,30,90),thickness+2,cv2.LINE_AA,4)
    cv2.addWeighted(layer,.50,roi,.50,0,roi)
    cv2.polylines(roi,p[lips],False,(145,134,255),thickness,cv2.LINE_AA,4)
    for idx in ([61,291,0,17,13,14] if size>120 else [61,291]):
        cv2.circle(roi,tuple(p[idx]),24 if size>160 else 14,(217,229,255),-1,cv2.LINE_AA,4)


def locate(detector,frame,time):
    h,w = frame.shape[:2]
    image = mp.Image(image_format=mp.ImageFormat.SRGB,data=cv2.cvtColor(frame,cv2.COLOR_BGR2RGB))
    return [np.array([(p.x*w,p.y*h) for p in face]) for face in detector.detect_for_video(image,time).face_landmarks]


def tracker():
    opts = vision.FaceLandmarkerOptions(base_options=mp.tasks.BaseOptions(model_asset_path=str(model)),
        running_mode=vision.RunningMode.VIDEO,num_faces=3)
    return vision.FaceLandmarker.create_from_options(opts)


def analyse(frame, detectors, time, tiled):
    h,w = frame.shape[:2]
    if not tiled:
        return locate(detectors[0],frame,time)
    # Overlapping tiles retain small faces at press conferences.
    width = w//2
    middle = (w-width)//2
    faces = []
    for detector,x in zip(detectors,[middle,0,w-width]):
        region = frame[:,x:x+width] if x==middle else frame[:int(h*.8),x:x+width]
        for points in locate(detector,region,time):
            points[:,0] += x
            if not any(np.linalg.norm(points[1]-other[1])<np.ptp(other[:,0])*.55 for other in faces):
                faces.append(points)
    return faces


def render(source, dest, start, duration):
    from contextlib import ExitStack
    info = json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0',
              '-show_entries','stream=width,height:stream_side_data=rotation','-of','json',source]))['streams'][0]
    w,h = info['width'],info['height']
    if any(abs(side.get('rotation',0))==90 for side in info.get('side_data_list',[])):
        w,h=h,w
    scale = min(1,1280/max(w,h))
    w,h = max(2,round(w*scale/2)*2),max(2,round(h*scale/2)*2)
    raw = ['-f','rawvideo','-pix_fmt','bgr24']
    decode = ['ffmpeg','-v','error','-ss',start,'-i',source,'-t',duration,'-map','0:v:0','-an',
              '-vf',f'fps=25,scale={w}:{h}',*raw,'pipe:1']
    encode = ['ffmpeg','-v','error','-y',*raw,'-s',f'{w}x{h}','-r','25','-i','pipe:0','-an',
              '-c:v','libx264','-preset','veryfast','-bf','0','-g','25','-crf','14','-pix_fmt','yuv420p',dest]
    count = visible = 0
    with ExitStack() as stack:
        detectors = [stack.enter_context(tracker()) for _ in range(3)]
        with subprocess.Popen(decode,stdout=subprocess.PIPE) as src, subprocess.Popen(encode,stdin=subprocess.PIPE) as dst:
            tiled = False
            while buf := src.stdout.read(w*h*3):
                frame = np.frombuffer(buf,np.uint8).reshape(h,w,3).copy()
                if count==0:
                    first = analyse(frame,detectors,0,False)
                    tiled = w>1.35*h and (not first or max(np.ptp(p[:,0]) for p in first)<.2*w)
                faces = analyse(frame,detectors,40*count+1,tiled)
                for points in faces:
                    paint(frame,points)
                dst.stdin.write(frame)
                visible += bool(faces)
                count += 1
            dst.stdin.close()
            if src.wait() or dst.wait() or not count:
                raise RuntimeError('Cannot render face mesh')
    print(json.dumps(dict(frames=count,visible=visible)))


if __name__=='__main__':
    render(*sys.argv[1:])
