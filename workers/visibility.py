"""Independent quality checks on silent video. No reconstruction of hidden pixels."""
import base64
import sys
from pathlib import Path

import cv2
import numpy as np
import onnxruntime as ort
from video_clock import FPS, STRIDE, WINDOW_FRAMES

MODELS = Path(__file__).resolve().parents[1] / "models/profile"


def head_region(frame, box):
    h, w = frame.shape[:2]
    x, y, right, bottom = np.clip(box, 0, 1) * [w, h, w, h]
    side = 1.1 * max(right-x, bottom-y)
    size = max(1, round(side))
    left, top = round((x+right-side)/2), round((y+bottom-side)/2)
    return left, top, size


def crop_head(frame, box):
    h, w = frame.shape[:2]
    left, top, size = head_region(frame, box)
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


def mouth_agrees(frame, roi, lips):
    """Require mesh agreement with the independently detected mouth and actual texture."""
    h, w = frame.shape[:2]
    x, y, u, v = roi * [w, h, w, h]
    width = u-x
    if width < 12 or v <= y or not np.isfinite(lips).all():
        return False
    span = np.linalg.norm(lips[0]-lips[1])
    if not .5*width <= span <= 1.5*width:
        return False
    centre = lips.mean(axis=0)
    if np.linalg.norm(centre - [(x+u)/2, (y+v)/2]) > .25*width:
        return False
    # Do not let the outline of a solid occluder count as lip texture.
    pixels = cv2.getRectSubPix(frame, (max(6, round(span*.65)), max(3, round(span*.22))),
                               tuple(map(float, centre)))
    gray = cv2.cvtColor(pixels, cv2.COLOR_BGR2GRAY)
    return bool(np.ptp(np.percentile(gray, [10,90])) >= 12)


def thumbnail(frame, box):
    h, w = frame.shape[:2]
    x, y, u, v = box * [w, h, w, h]
    width = max(32, round(max((u-x)*2.2, (v-y)*3.2)))
    region = cv2.getRectSubPix(frame, (width, width//2), ((x+u)/2, (y+v)/2))
    ok, encoded = cv2.imencode(".jpg", cv2.resize(region, (192, 96)), [cv2.IMWRITE_JPEG_QUALITY, 88])
    return base64.b64encode(encoded).decode("ascii") if ok else None


def repeated_mouth(previous, frame, roi):
    """Compare the same source pixels before tracking jitter or JPEG previews."""
    if previous is None or previous.shape != frame.shape:
        return False
    h, w = frame.shape[:2]
    x, y, u, v = np.rint(np.clip(roi, 0, 1) * [w, h, w, h]).astype(int)
    patch = frame[y:v, x:u]
    # Allow small codec changes in an otherwise repeated picture (8-bit BGR).
    return bool(patch.size and cv2.norm(previous[y:v, x:u], patch, cv2.NORM_L1) <= .15 * patch.size)


def mark_freezes(rows):
    """Exclude samples touching at least 12 consecutive near-identical frames."""
    run = 0
    for i, row in enumerate(rows):
        repeats = row.pop("repeats", ())
        if not repeats or (row["State"] not in ("front", "angled") and not row.get("weak_marks")):
            run = 0
            continue
        if row.get("cut"):
            run = 0
        for j, repeated in enumerate(repeats):
            run = run + 1 if repeated else 1
            if run == 12:
                first = (i * STRIDE + j - run + 1) // STRIDE
                for frozen in rows[first:i+1]:
                    frozen["State"] = "frozen"
            elif run > 12:
                row["State"] = "frozen"


def bridge_visibility(rows):
    """Check an isolated uncertain landmark sample against both neighbours."""
    for i in range(1, len(rows)-1):
        a, mid, b = rows[i-1:i+2]
        if mid["State"] != "unclear" or not mid.get("weak_marks") or a["State"] != "front" or b["State"] != "front":
            continue
        if mid.get("cut") or b.get("cut") or any("focus" in r for r in (a,mid,b)):
            continue
        if any("vector" not in r or "geometry" not in r for r in (a,mid,b)):
            continue
        if min(a["vector"] @ mid["vector"], b["vector"] @ mid["vector"],
               a["vector"] @ b["vector"]) < .5:
            continue
        # Interpolate the box centre and width, then check the independent detection.
        expected = (a["geometry"] + b["geometry"]) / 2
        if np.linalg.norm(a["geometry"]-b["geometry"]) > .6 * expected[2]:
            continue
        if np.linalg.norm(mid["geometry"]-expected) <= .3 * expected[2]:
            mid["bridge"] = True


def readable_spans(observations):
    # Never bridge a missing mouth, pose change, or a jump to another head.
    start = None
    for i in range(len(observations)+1):
        state = observations[i]["State"] if i < len(observations) else None
        if start is not None and i < len(observations) and observations[i].get("cut"):
            if i-start >= 6:
                yield start*STRIDE, i*STRIDE
            start = None
        if state in ("front", "angled") or (state == "unclear" and observations[i].get("bridge")):
            if start is None:
                start = i
        elif start is not None:
            if i-start >= 6:
                yield start*STRIDE, i*STRIDE
            start = None


class Visibility:
    def __init__(self, folder=MODELS):
        options = ort.SessionOptions()
        options.intra_op_num_threads = 4
        options.add_session_config_entry("session.intra_op.allow_spinning", "0")
        self.head = ort.InferenceSession(str(folder / "head.onnx"), options, providers=["CPUExecutionProvider"])
        options.intra_op_num_threads = 3
        self.pose, self.marks = [
            ort.InferenceSession(str(folder / (name + ".onnx")), options, providers=["CPUExecutionProvider"])
            for name in ("pose", "marks")]

        from visual_cast import Cast
        self.cast = Cast(folder/"face.onnx") if (folder/"face.onnx").exists() else None

        self.checker = None

    def confirm(self, frame, box, crop, roi):
        # Image mode is intentional. Never carry tracking state between uncertain crops.
        from face_mesh import model, mp, vision
        if self.checker is False or not model.is_file():
            return False
        try:
            if self.checker is None:
                options = vision.FaceLandmarkerOptions(
                    base_options=mp.tasks.BaseOptions(model_asset_path=str(model)),
                    running_mode=vision.RunningMode.IMAGE, num_faces=2)
                self.checker = vision.FaceLandmarker.create_from_options(options)
            image = mp.Image(image_format=mp.ImageFormat.SRGB,
                             data=cv2.cvtColor(crop, cv2.COLOR_BGR2RGB))
            faces = self.checker.detect(image).face_landmarks
        except (RuntimeError, ValueError, OSError) as error:
            print(f"Secondary mesh unavailable: {error}", file=sys.stderr)
            self.checker = False
            return False
        if len(faces) != 1:
            return False
        left, top, size = head_region(frame, box)
        lips = np.array([(faces[0][i].x, faces[0][i].y) for i in (61,291,13,14)])
        return mouth_agrees(frame, roi, lips*size + [left,top])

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
        weak = (state == "unclear" and abs(yaw) <= 35 and not pair and
                self.cast is not None and visible < 15)
        if state not in ("front","angled","profile") and not weak:
            return {"State": state}, None
        if previous is not None:
            jump = np.linalg.norm((roi[:2]+roi[2:]-previous[:2]-previous[2:])*[w/2,h/2])
            if jump > max((right-x)*w, (bottom-y)*h)*.4:
                return {"State":"lost"}, None
            roi = .75*roi + .25*previous
        if weak and self.confirm(frame, box, crop, mouth[1:5]):
            state, weak = "front", False
        result = {"State": state}
        if self.cast is not None and state != "profile":
            result["vector"], result["gap"] = self.cast.measure(crop, marks[0])
            if not pair:
                result["geometry"] = np.array([(mouth[1]+mouth[3])*w/2,
                                               (mouth[2]+mouth[4])*h/2, (mouth[3]-mouth[1])*w])
            if weak:
                result["weak_marks"] = True
                result["motion_roi"] = roi
                return result, None
            if pair:
                result["focus"] = [float((x+right)/2),float((y+bottom)/2)]
        return result, roi

    def scan(self, video, focus):
        cap = cv2.VideoCapture(str(video))
        rows = []
        previous = None
        last_frame = None
        try:
            fps = cap.get(cv2.CAP_PROP_FPS)
            if fps != FPS:
                raise ValueError(f"Visibility requires a {FPS} fps playback video")
            for frame_index in range(WINDOW_FRAMES):
                ok, frame = cap.read()
                if not ok:
                    break
                if frame_index % STRIDE == 0:
                    group = self.observe(frame, focus, previous)
                    previous = group[0][1] if len(group) == 1 else None
                    rows.append([row for row,_ in group])
                    for row,_ in group:
                        row["Images"] = []
                for row,roi in group:
                    # A weak sample may be bridged later. Measure motion even
                    # when we withhold its thumbnail and tracking anchor.
                    motion_roi = row.get("motion_roi", roi)
                    if motion_roi is not None and row["State"] != "profile":
                        row.setdefault("repeats", []).append(repeated_mouth(last_frame, frame, motion_roi))
                    if roi is not None:
                        row["Images"].append(thumbnail(frame, roi))
                last_frame = frame
        finally:
            cap.release()
        if not rows:
            raise ValueError("No visibility samples")
        from visual_cast import route
        routed = route(rows)
        mark_freezes(routed)
        bridge_visibility(routed)
        return routed
