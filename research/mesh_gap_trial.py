"""Hide landmarks at fixed intervals. Compare estimated and observed mouth centres."""
from pathlib import Path
import csv
import sys
import subprocess
import tempfile

import cv2
import numpy as np

from transfer_sources import OUT, SOURCES
from alignment_trial import Reader, video_stream
from face_mesh import tracker, locate, alignment_points
from lipread import frames, bridge_mesh, mp


def anchors(path, detector):
    mesh, coarse = [], []
    with tracker() as landmarker:
        for index, frame in enumerate(frames(path)):
            h,w = frame.shape[:2]
            faces = locate(landmarker,frame,40*index)
            mesh.append(alignment_points(faces[0]) if len(faces)==1 else None)
            image = mp.Image(image_format=mp.ImageFormat.SRGB,
                             data=cv2.cvtColor(frame,cv2.COLOR_BGR2RGB))
            tracks = detector.detect(image).detections
            coarse.append(np.array([[int(p.x*w),int(p.y*h)] for p in tracks[0].keypoints[:4]])
                          if len(tracks)==1 else None)
    return mesh, coarse


def gaps(mesh, coarse, length):
    errors, attempted, accepted = [], 0, 0
    for start in range(5,len(mesh)-length,10):
        region = mesh[start-1:start+length+1]
        if any(p is None for p in region):
            continue
        attempted += 1
        recovered = bridge_mesh([region[0]]+[None]*length+[region[-1]],
                                coarse[start-1:start+length+1])
        if recovered is None:
            continue
        accepted += 1
        for j in range(1,length+1):
            errors.append(float(np.linalg.norm(recovered[j][3]-region[j][3])))
    return attempted, accepted, errors


if __name__ == '__main__':
    reader = Reader()
    writer = csv.writer(sys.stdout,lineterminator='\n')
    writer.writerow(['clip','gap_frames','eligible','accepted','median_px','p95_px'])
    try:
        for name in SOURCES:
            path = OUT/f'{name}-1.mp4'
            video_stream(path)
            with tempfile.TemporaryDirectory() as folder:
                normalized = Path(folder)/'silent.mp4'
                subprocess.run(['ffmpeg','-v','error','-i',path,'-an','-vf','fps=25',
                                '-crf','12',normalized],check=True)
                mesh, coarse = anchors(normalized, reader.detector)
            for length in (1,2):
                eligible, accepted, errors = gaps(mesh,coarse,length)
                stats = np.percentile(errors,[50,95]).round(2).tolist() if errors else ['','']
                writer.writerow([path.stem,length,eligible,accepted,*stats])
            sys.stdout.flush()
    finally:
        reader.detector.close()
