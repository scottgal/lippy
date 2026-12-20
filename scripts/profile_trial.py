"""Offline research only. Compare head, pose and mouth cues. No transcript or audio input."""
import argparse
import sys
import json
from collections import Counter
from pathlib import Path
from time import perf_counter

import cv2
import numpy as np
import onnxruntime as ort


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "workers"))
from visibility import crop_head, tensor


def route(row):
    """Exploratory only. Never interpret a route as permission to emit words."""
    if row["heads"] != 1:
        return "unresolved"
    if row["mouth"] < .4:
        return "mouth_uncertain"
    if abs(row["yaw"]) >= 60:
        return "profile_review"
    if abs(row["yaw"]) <= 35 and row["visible"] >= 15:
        return "frontal_candidate"
    return "unresolved"


class Trial:
    def __init__(self, folder):
        options = ort.SessionOptions()
        options.intra_op_num_threads = 3
        options.add_session_config_entry("session.intra_op.allow_spinning", "0")
        self.head, self.pose, self.marks = [
            ort.InferenceSession(str(folder / (name + ".onnx")), options, providers=["CPUExecutionProvider"])
            for name in ("head", "pose", "marks")]
        self.face = cv2.FaceDetectorYN.create(str(folder/"yn.onnx"), "", (640, 640), .5)

    def measure(self, frame):
        self.face.setInputSize(frame.shape[1::-1])
        found = self.face.detect(frame)[1]
        boxes = self.head.run(None, tensor(frame, 640, True))[0][0]
        heads = boxes[(boxes[:, 0] == 7) & (boxes[:, 5] >= .7)]
        row = {"face": found is not None, "heads": len(heads)}
        if not len(heads):
            return row
        # Largest head for diagnostics only. This does not identify a speaker.
        box = max(heads, key=lambda b: (b[3]-b[1])*(b[4]-b[2]))[1:5]
        crop = crop_head(frame, box)
        vec, kappa = self.pose.run(None, tensor(crop, 64))
        yaw = np.degrees(np.arctan2(vec[0, 1], vec[0, 0]))
        _, logits = self.marks.run(None, tensor(crop, 96))
        visible = (logits[0, 48:68].argmax(axis=1) == 2).sum()
        x, y, right, bottom = box
        mouths = boxes[(boxes[:, 0] == 19) & (boxes[:, 1] >= x) & (boxes[:, 3] <= right)
                       & (boxes[:, 2] >= y) & (boxes[:, 4] <= bottom)]
        return dict(row, yaw=float(yaw), concentration=float(kappa[0, 0]), visible=int(visible),
                    mouth=float(max(mouths[:, 5], default=0)))

    def run(self, path, limit, stride, block=None):
        video = cv2.VideoCapture(str(path))
        rows = []
        try:
            for i in range(limit):
                if not video.grab():
                    break
                if i % stride == 0:
                    ok, frame = video.retrieve()
                    if not ok:
                        raise ValueError(f"Unreadable frame {i}")
                    if block:
                        x, y, w, h = block
                        frame[y:y+h, x:x+w] = 0
                    rows.append(dict(frame=i, **self.measure(frame)))
        finally:
            video.release()
        if not rows:
            raise ValueError(f"No frames in {path}")
        return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", type=Path, nargs="+")
    parser.add_argument("--models", type=Path, default=Path("models/profile"))
    parser.add_argument("--stride", type=int, default=1)
    parser.add_argument("--limit", type=int, default=250)
    parser.add_argument("--block", type=int, nargs=4, metavar=("X", "Y", "WIDTH", "HEIGHT"),
                        help="Cover a fixed region in memory as a negative control")
    args = parser.parse_args()
    if args.stride < 1 or args.limit < 1:
        parser.error("stride and limit must be positive")
    trial = Trial(args.models)
    for path in args.video:
        start = perf_counter()
        rows = trial.run(path, args.limit, args.stride, args.block)
        print(json.dumps(dict(clip=path.name, seconds=perf_counter()-start, block=args.block,
                         routes=Counter(map(route, rows)), rows=rows)), flush=True)
