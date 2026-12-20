"""Diagnostic for Disney+ GIF nJL8W5glu3o8PRC6ys only. No caption pixels reach the reader."""
import hashlib
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageSequence

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'workers'))
from lipread import Reader


def manual(path):
    if hashlib.sha256(Path(path).read_bytes()).hexdigest() != (
            "663a7250de1771d1b44bc88550d4caca087e02bd479aa83e3b272ca550aaf46f"):
        raise ValueError("Manual coordinates only apply to the recorded GIF")
    with Image.open(path) as source:
        if source.size != (480, 270) or source.n_frames != 25:
            raise ValueError("Expected the 25-frame, 480x270 Disney+ GIF")
        crops = []
        ends = []
        for i, frame in enumerate(ImageSequence.Iterator(source)):
            # Hand annotation in source pixels. Exclude the subtitle band below y=213.
            x, y = (285, 145) if i < 10 else (276, 166) if i == 10 else (270, 176)
            patch = np.asarray(frame.convert("L"))[y-36:y+36, x-36:x+36]
            crops.append(cv2.resize(patch, (96,96), interpolation=cv2.INTER_LINEAR))
            ends.append((ends[-1] if ends else 0) + frame.info["duration"])
    indices = np.searchsorted(ends, np.arange(0, ends[-1], 40), side="right")
    return np.stack(crops)[indices,4:92,4:92]


if __name__ == "__main__":
    reader = Reader()
    try:
        crops = manual(sys.argv[1])
        print(len(crops), repr(reader.infer(crops)[0]))
    finally:
        reader.detector.close()
