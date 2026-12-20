"""Controlled spatial sampling study. Run on silent 25 fps inputs, with captions kept apart."""
from pathlib import Path
import json
import sys

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'workers'))
from face_mesh import tracker, locate, alignment_points
from lipread import Reader, frames, aligned
from visual_review import video_stream
from metrics_visual import pilot_reference, edits, words


def track(path):
    points, corners = [], []
    with tracker() as detector:
        for i, frame in enumerate(frames(path)):
            faces = locate(detector, frame, i * 40)
            if len(faces) != 1:
                return None
            face = faces[0]
            points.append(alignment_points(face))
            corners.append(face[[61, 291]])
    if not points:
        return None
    return points, np.array(corners)


def projected_width(corners, matrices):
    offsets = corners[:, 1] - corners[:, 0]
    transformed = np.einsum('nij,nj->ni', np.asarray(matrices)[:, :, :2], offsets)
    return np.linalg.norm(transformed, axis=1)


def restored(low, interpolation, sharpen=False):
    high = np.stack([cv2.resize(frame, (96, 96), interpolation=interpolation) for frame in low])
    if sharpen:
        for frame in high:
            blurred = cv2.GaussianBlur(frame, (5, 5), 1.0)
            cv2.addWeighted(frame, 1.75, blurred, -.75, 0, dst=frame)
    return high


def test_clip(reader, path):
    row = dict(clip=path.stem)
    if video_stream(path)['avg_frame_rate'] != '25/1':
        raise ValueError('Expected silent 25 fps video')
    result = track(path)
    if result is None:
        return dict(row, excluded='incomplete single-face track')
    points, corners = result
    matrices = []
    patches = aligned(path, points, reader.reference, transforms=matrices)
    if patches is None or len(patches) != len(points):
        return dict(row, excluded='alignment failed')
    widths = projected_width(corners, matrices)
    median = np.median(widths)
    source = np.median(np.linalg.norm(corners[:,1]-corners[:,0], axis=1))
    row.update(source=round(float(source), 2), aligned=round(float(median), 2))
    if min(median, source) < 32:
        return dict(row, excluded='mouth narrower than 32 pixels')
    def decode(p):
        return reader.infer(p[:,4:92,4:92])[0]
    row['predictions'] = {'native':decode(patches)}
    row['sizes'] = {}
    for target in (32, 16, 8):
        side = round(96 * target / median)
        row['sizes'][target] = [side, round(float(median*side/96), 2)]
        low = np.stack([cv2.resize(p, (side, side), interpolation=cv2.INTER_AREA)
                        for p in patches])
        for name, method in [('linear', cv2.INTER_LINEAR), ('cubic', cv2.INTER_CUBIC),
                             ('sharp', cv2.INTER_CUBIC)]:
            row['predictions'][f'{target}_{name}'] = decode(restored(low, method, name=='sharp'))
    return row


def score(lines):
    for line in lines:
        row = json.loads(line)
        if 'predictions' in row:
            truth = pilot_reference(ROOT, row['clip'])
            row['words'] = len(truth)
            row['errors'] = {key: edits(truth, words(text)) for key,text in row.pop('predictions').items()}
        yield row


if __name__ == '__main__':
    if sys.argv[1:] == ['--score']:
        for row in score(sys.stdin):
            print(json.dumps(row))
    else:
        reader = Reader()
        try:
            for name in sys.argv[1:]:
                print(json.dumps(test_clip(reader, Path(name))), flush=True)
        finally:
            reader.detector.close()
