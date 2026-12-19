"""Index visible faces at three instants. No audio or captions used."""
import json
import cv2
import mediapipe as mp
from leaders import data

samples = data/'samples'
catalog = samples/'visibility.json'
models = data.parent/'models/visual'
vision = mp.tasks.vision


def classify(path, detector):
    video = cv2.VideoCapture(str(path))
    try:
        n = int(video.get(cv2.CAP_PROP_FRAME_COUNT))
        observed = []
        for fraction in (.15,.5,.85):
            video.set(cv2.CAP_PROP_POS_FRAMES,int(n*fraction))
            ok,frame = video.read()
            if not ok:
                raise ValueError(str(path))
            rgb = mp.Image(image_format=mp.ImageFormat.SRGB,data=cv2.cvtColor(frame,cv2.COLOR_BGR2RGB))
            widths = sorted([d.bounding_box.width for d in detector.detect(rgb).detections], reverse=True)
            observed.append(widths)
        if any(len(w)>1 and w[1]>.65*w[0] for w in observed):
            return 'Multiple faces'
        if all(observed):
            return 'One prominent face'
        if any(observed):
            return 'Partial view'
        return 'No clear close-up'
    finally:
        video.release()


if __name__ == '__main__':
    labels = json.loads(catalog.read_text()) if catalog.exists() else {}
    with vision.FaceDetector.create_from_options(vision.FaceDetectorOptions(
            base_options=mp.tasks.BaseOptions(model_asset_path=str(models/'blaze.tflite')))) as detector:
        for path in sorted((samples/'video').glob('*.mp4')):
            if path.stem not in labels:
                labels[path.stem] = classify(path, detector)
    tmp = catalog.with_suffix('.tmp')
    labels = {k:('No clear close-up' if v=='No face detected' else v) for k,v in labels.items() if (samples/"video"/(k+".mp4")).exists()}
    tmp.write_text(json.dumps(labels,indent=2))
    tmp.replace(catalog)
    from collections import Counter
    print(Counter(labels.values()))
