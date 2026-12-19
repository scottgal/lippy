"""Inspect a single selected face. Output overlays are for inspection only."""
from pathlib import Path
import json
import math
import statistics
import sys

import cv2
import mediapipe as mp
import numpy as np

vision = mp.tasks.vision
model = Path(__file__).resolve().parents[1] / "models/face_landmarker.task"
options = vision.FaceLandmarkerOptions(
    base_options=mp.tasks.BaseOptions(model_asset_path=str(model)),
    running_mode=vision.RunningMode.VIDEO, num_faces=1)
rings = [[61,185,40,39,37,0,267,269,270,409,291,375,321,405,314,17,84,181,91,146],
         [78,191,80,81,82,13,312,311,310,415,308,324,318,402,317,14,87,178,88,95]]

def inspect(detector, path, output=None):
    capture = cv2.VideoCapture(str(path))
    fps = capture.get(cv2.CAP_PROP_FPS)
    if not capture.isOpened() or not fps:
        raise ValueError(f"Cannot decode {path}")
    count = 0
    widths = []
    writer = None
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        h,w = frame.shape[:2]
        image = mp.Image(image_format=mp.ImageFormat.SRGB,data=cv2.cvtColor(frame,cv2.COLOR_BGR2RGB))
        faces = detector.detect_for_video(image, round(1000*count/fps)).face_landmarks
        count += 1
        if faces:
            points = [(p.x*w,p.y*h) for p in faces[0]]
            widths.append(math.dist(points[61],points[291]))
            if output:
                for ring in rings:
                    pts = np.rint([points[i] for i in ring]).astype(np.int32)
                    cv2.polylines(frame,[pts],True,(90,255,190),max(1,w//600),cv2.LINE_AA)
                for i in (33,263,1):
                    cv2.circle(frame,tuple(map(round,points[i])),max(1,w//270),(255,175,180),-1)
        if output:
            if writer is None:
                writer = cv2.VideoWriter(output,cv2.VideoWriter_fourcc(*"mp4v"),fps,(w,h))
                if not writer.isOpened():
                    raise ValueError("Cannot create overlay video")
            writer.write(frame)
    capture.release()
    if writer:
        writer.release()
    if not count:
        raise ValueError("Empty video")
    return dict(id=path.stem,frames=count,detected=len(widths),
                median_px=round(statistics.median(widths),1) if widths else None)

if __name__=="__main__":
    path=Path(sys.argv[1])
    for video in sorted(path.glob("*.mp4")) if path.is_dir() else [path]:
        with vision.FaceLandmarker.create_from_options(options) as detector:
            print(json.dumps(inspect(detector,video,sys.argv[2] if len(sys.argv)>2 else None)),flush=True)
