"""Experimental landmark interpolation. The decoder always sees original frames."""
import cv2
import numpy as np


def flow_midpoint(first, middle, last, a, b):
    """Track from both neighbours into a real middle frame. Reject inconsistent tracks."""
    midpoint = (a + b) / 2
    h, w = middle.shape[:2]
    ends = np.vstack((a, b))
    left, top = np.maximum(0, np.floor(ends.min(0)).astype(int) - 32)
    right, bottom = np.minimum([w, h], np.ceil(ends.max(0)).astype(int) + 32)
    if right-left < 32 or bottom-top < 32:
        return midpoint
    def grey(frame):
        return cv2.cvtColor(frame[top:bottom, left:right], cv2.COLOR_BGR2GRAY)
    target = grey(middle)
    def track(frame, coords):
        p = (coords - [left, top]).astype(np.float32)
        tracked, status, _ = cv2.calcOpticalFlowPyrLK(grey(frame), target, p, None,
                                                       winSize=(21, 21), maxLevel=2)
        return tracked + [left, top], status.ravel().astype(bool)
    f, good_f = track(first, a)
    r, good_r = track(last, b)
    estimate = (f + r) / 2
    limit = max(1.5, .05 * np.linalg.norm(midpoint[0] - midpoint[1]))
    valid = good_f & good_r & (np.linalg.norm(f - r, axis=1) <= limit)
    valid &= np.linalg.norm(estimate - midpoint, axis=1) <= limit
    return np.where(valid[:, None], estimate, midpoint)
