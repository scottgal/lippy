"""Timed geometry for the player. The overlay never enters the decoder."""
from pathlib import Path
import json
import subprocess
import sys
import cv2
import mediapipe as mp
import numpy as np
from video_clock import FPS, FRAME_MS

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


def locate(detector,frame,time):
    h,w = frame.shape[:2]
    image = mp.Image(image_format=mp.ImageFormat.SRGB,data=cv2.cvtColor(frame,cv2.COLOR_BGR2RGB))
    return [np.array([(p.x*w,p.y*h) for p in face]) for face in detector.detect_for_video(image,time).face_landmarks]


def alignment_points(face):
    """Map MediaPipe pixels to the reader's two eye centres, nose and mouth centre."""
    return np.array([face[[33, 133]].mean(0), face[[263, 362]].mean(0),
                     face[2], face[[61, 291, 13, 14]].mean(0)])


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


def render(source, start, duration, sink=None):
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
              '-vf',f'fps={FPS},scale={w}:{h}',*raw,'pipe:1']
    frames = []
    count = 0
    with ExitStack() as stack:
        detectors = [stack.enter_context(tracker()) for _ in range(3)]
        with subprocess.Popen(decode, stdout=subprocess.PIPE) as src:
            try:
                while buf := src.stdout.read(w*h*3):
                    frame = np.frombuffer(buf,np.uint8).reshape(h,w,3)
                    if not count:
                        first = analyse(frame,detectors,0,False)
                        tiled = w>1.35*h and (not first or max(np.ptp(p[:,0]) for p in first)<.2*w)
                    faces = analyse(frame,detectors,FRAME_MS*count+1,tiled)
                    count += 1
                    if sink is not None:
                        sink(frame, faces)
                        continue
                    # Flat arrays of x/y pairs at 1/16 pixel precision.
                    frames.append([np.rint(points*16).astype(np.int32).ravel().tolist() for points in faces])
            finally:
                src.stdout.close()
            if src.wait() or not count:
                raise RuntimeError("Cannot map faces")
    if sink is not None:
        return
    print(json.dumps(dict(Width=w,Height=h,Frames=frames,Mesh=mesh.ravel().tolist(),
                          Outline=outline.ravel().tolist(),Lips=lips.ravel().tolist()),separators=(",",":")))


if __name__=="__main__":
    render(*sys.argv[1:])
