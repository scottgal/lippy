"""Independent quality checks on silent video. No reconstruction of hidden pixels."""
import base64
from pathlib import Path

import cv2
import numpy as np
import onnxruntime as ort

MODELS = Path(__file__).resolve().parents[1] / "models/profile"
STRIDE = 5  # five observations per second on the reader's 25 Hz timeline


def crop_head(frame, box):
    h, w = frame.shape[:2]
    x, y, right, bottom = np.clip(box, 0, 1) * [w, h, w, h]
    side = 1.1 * max(right-x, bottom-y)
    size = max(1, round(side))
    left, top = round((x+right-side)/2), round((y+bottom-side)/2)
    pad = max(0, -left, -top, left+size-w, top+size-h)
    image = cv2.copyMakeBorder(frame, pad, pad, pad, pad, cv2.BORDER_REPLICATE) if pad else frame
    return image[top+pad:top+pad+size, left+pad:left+pad+size]


def tensor(frame, size, detector=False):
    method = cv2.INTER_LINEAR if detector else (cv2.INTER_AREA if size < len(frame) else cv2.INTER_LANCZOS4)
    image = cv2.resize(frame, (size, size), interpolation=method)
    rgb = image[:, :, ::-1].transpose(2, 0, 1)[None].astype(np.float32)
    return {"images": rgb/255 if detector else rgb/127.5-1}


def classify(yaw, concentration, visible, score, pixels):
    if score < .4:
        return "unclear"
    if pixels < 12:
        return "small"
    if concentration < 2:
        return "uncertain"
    if abs(yaw) > 105:
        return "away"
    if abs(yaw) >= 60:
        return "profile"
    if visible < 15:
        return "unclear"
    return "front" if abs(yaw) <= 35 else "angled"


def thumbnail(frame, box):
    h, w = frame.shape[:2]
    x, y, u, v = box * [w, h, w, h]
    width = max(32, round(max((u-x)*2.2, (v-y)*3.2)))
    region = cv2.getRectSubPix(frame, (width, width//2), ((x+u)/2, (y+v)/2))
    ok, encoded = cv2.imencode(".jpg", cv2.resize(region, (192, 96)), [cv2.IMWRITE_JPEG_QUALITY, 88])
    return base64.b64encode(encoded).decode("ascii") if ok else None


def readable_spans(observations):
    # Never bridge a missing mouth, pose change, or a jump to another head.
    start = None
    for i in range(len(observations)+1):
        state = observations[i]["State"] if i < len(observations) else None
        if start is not None and i < len(observations) and observations[i].get("cut"):
            if i-start >= 6:
                yield start*STRIDE, i*STRIDE
            start = None
        if state in ("front", "angled"):
            if start is None:
                start = i
        elif start is not None:
            if i-start >= 6:
                yield start*STRIDE, i*STRIDE
            start = None


class Visibility:
    def __init__(self, folder=MODELS):
        options = ort.SessionOptions()
        options.intra_op_num_threads = 3
        options.add_session_config_entry("session.intra_op.allow_spinning", "0")
        self.head, self.pose, self.marks = [
            ort.InferenceSession(str(folder / (name + ".onnx")), options, providers=["CPUExecutionProvider"])
            for name in ("head", "pose", "marks")]

        from visual_cast import Cast
        self.cast = Cast(folder/"face.onnx") if (folder/"face.onnx").exists() else None

    def observe(self, frame, focus, previous):
        h, w = frame.shape[:2]
        boxes = self.head.run(None, tensor(frame, 640, True))[0][0]
        heads = boxes[(boxes[:, 0] == 7) & (boxes[:, 5] >= .7)]
        if focus is not None:
            px, py = focus
            heads = [b for b in heads if b[1] <= px <= b[3] and b[2] <= py <= b[4]]
        if len(heads) == 2 and self.cast is not None:
            return [self.candidate(frame, boxes, head[1:5], None, True) for head in heads]
        if len(heads) != 1:
            return [({"State": "multiple" if len(heads) else "lost"}, None)]
        return [self.candidate(frame, boxes, heads[0][1:5], previous, False)]

    def candidate(self, frame, boxes, box, previous, pair):
        h, w = frame.shape[:2]
        x, y, right, bottom = box
        mouths = boxes[(boxes[:, 0] == 19) & (boxes[:, 1] >= x) & (boxes[:, 3] <= right)
                       & (boxes[:, 2] >= y) & (boxes[:, 4] <= bottom)]
        mouth = max(mouths, key=lambda b:b[5], default=None)
        if mouth is None or mouth[5] < .4:
            return {"State":"unclear"}, None
        roi = mouth[1:5]
        crop = crop_head(frame, box)
        vec, kappa = self.pose.run(None, tensor(crop, 64))
        yaw = np.degrees(np.arctan2(vec[0, 1], vec[0, 0]))
        marks, logits = self.marks.run(None, tensor(crop, 96))
        visible = (logits[0, 48:68].argmax(axis=1) == 2).sum()
        state = classify(yaw, kappa[0,0], visible, mouth[5], (roi[2]-roi[0])*w)
        if state not in ("front","angled","profile"):
            return {"State": state}, None
        if previous is not None:
            jump = np.linalg.norm((roi[:2]+roi[2:]-previous[:2]-previous[2:])*[w/2,h/2])
            if jump > max((right-x)*w, (bottom-y)*h)*.4:
                return {"State":"lost"}, None
            roi = .75*roi + .25*previous
        result = {"State": state}
        if self.cast is not None and state != "profile":
            result["vector"], result["gap"] = self.cast.measure(crop, marks[0])
            if pair:
                result["focus"] = [float((x+right)/2),float((y+bottom)/2)]
        return result, roi

    def scan(self, video, focus):
        cap = cv2.VideoCapture(str(video))
        rows = []
        previous = None
        try:
            fps = cap.get(cv2.CAP_PROP_FPS)
            if not 0 < fps < 1000:
                raise ValueError("Unknown video frame rate")
            # Keep only the last anchor. Thumbnails always use original frames.
            frame_index = 0
            next_sample = 0
            while frame_index < 300:
                ok, frame = cap.read()
                if not ok:
                    break
                while round(frame_index*fps/25) <= next_sample and frame_index < 300:
                    if frame_index % STRIDE == 0:
                        group = self.observe(frame, focus, previous)
                        previous = group[0][1] if len(group) == 1 else None
                        rows.append([row for row,_ in group])
                        for row,_ in group:
                            row["Images"] = []
                    for row,roi in group:
                        if roi is not None:
                            row["Images"].append(thumbnail(frame, roi))
                    frame_index += 1
                next_sample += 1
        finally:
            cap.release()
        if not rows:
            raise ValueError("No visibility samples")
        from visual_cast import route
        return route(rows)
