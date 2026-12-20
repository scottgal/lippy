"""Anonymous local cast, reset at the start of each recording."""
import cv2
import numpy as np


class Cast:
    def __init__(self, path):
        self.matcher = cv2.FaceRecognizerSF.create(str(path), "")
        self.prototypes = []

    def measure(self, crop, marks):
        p = marks * len(crop)
        face = np.r_[np.zeros(4), p[36:42].mean(0), p[42:48].mean(0),
                     p[[30, 48, 54]].flatten(), 1].astype(np.float32)
        vector = self.matcher.feature(self.matcher.alignCrop(crop, face)).flatten()
        vector /= max(np.linalg.norm(vector), 1e-6)
        gap = np.linalg.norm(p[62]-p[66]) / max(np.linalg.norm(p[48]-p[54]), 1)
        return vector, float(gap)

    def role(self, vectors):
        representative = np.mean(vectors, axis=0)
        representative /= max(np.linalg.norm(representative), 1e-6)
        scores = [float(v @ representative) for v in self.prototypes]
        if scores and max(scores) >= .50:
            return int(np.argmax(scores))
        self.prototypes.append(representative)
        return len(self.prototypes)-1


def active_pair(rows, i):
    # Match by appearance within the neighbourhood. Avoid assigning by screen side.
    scores = []
    for candidate in rows[i]:
        if "vector" not in candidate:
            return None
        gaps = []
        for pair in rows[max(0,i-5):i+6]:
            if len(pair) != 2:
                continue
            matches = [r for r in pair if "vector" in r and r["vector"] @ candidate["vector"] >= .50]
            if len(matches) == 1:
                gaps.append(matches[0]["gap"])
        if len(gaps) < 5:
            return None
        scores.append(float(np.mean(np.abs(np.diff(gaps)))))
    if max(scores) < .022 or min(scores) > .016 or max(scores) < 2 * min(scores):
        return None
    return rows[i][int(np.argmax(scores))]


def route(rows):
    result = []
    for i, group in enumerate(rows):
        row = group[0] if len(group) == 1 else active_pair(rows, i)
        if row is None:
            row = {"State": "multiple", "Images": []}
        if result and "vector" in row and "vector" in result[-1]:
            row["cut"] = bool(row["vector"] @ result[-1]["vector"] < .40 or
                              ("focus" in row) != ("focus" in result[-1]))
        result.append(row)
    return result
