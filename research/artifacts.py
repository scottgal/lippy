"""Local research artifacts. A matching filename alone never proves provenance."""
from contextlib import contextmanager
from functools import lru_cache
import hashlib
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np

SCHEMA = 1


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


@contextmanager
def atomic(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        stage = Path(tmp.name)
        try:
            yield tmp
            tmp.close()
            stage.replace(path)
        finally:
            stage.unlink(missing_ok=True)


def stamp(path, inputs):
    return dict(schema=SCHEMA, inputs=inputs, sha256=digest(path))


def publish(path, inputs):
    with atomic(path.with_suffix(path.suffix+'.meta')) as f:
        f.write(json.dumps(stamp(path, inputs), sort_keys=True).encode())


def verify(path, inputs):
    meta = path.with_suffix(path.suffix+'.meta')
    if not meta.is_file() or not path.is_file() or json.loads(meta.read_text()) != stamp(path, inputs):
        raise ValueError(f'Missing or stale artifact {path}. Rebuild it from the selected inputs.')
    return path


def save_arrays(path, inputs, *arrays, **named):
    with atomic(path) as f:
        np.savez(f, *arrays, **named)
    publish(path, inputs)


def arrays(path, inputs):
    return np.load(verify(path, inputs), allow_pickle=False)


def selection(manifest, sources):
    """Validate the ordered three-window design, including legacy manifests."""
    keys = []
    for recording, source in sources.items():
        for index in range(3):
            keys.append(f'{recording}-{index}')
            if len(keys) > len(manifest):
                raise ValueError('Missing clips')
            item = manifest[len(keys)-1]
            if (item['clip'] != keys[-1] or item.get('recording',recording) != recording
                    or item.get('event',source[0]) != source[0] or item.get('window',index) != index):
                raise ValueError('Mismatched or reordered clips')
    if len(keys) != len(manifest):
        raise ValueError('Extra clips')
    return keys


def pilot_inputs(video):
    return dict(video=digest(video), clip=video.stem, pipeline=visual_pipeline())


@lru_cache(maxsize=1)
def visual_pipeline():
    root = Path(__file__).resolve().parents[1]
    files = ['models/visual/'+name for name in ('mean.npy','tokens.json','blaze.tflite','lipread_ctc.int8.onnx')]
    files += ['models/face_landmarker.task','workers/lipread.py','workers/video_clock.py',
              'workers/visual_review.py','workers/visibility.py']
    return {name:digest(root/name) for name in files}


def pilot_scores(path):
    data = path.parents[2]
    candidates = [data/f/(path.stem+'.mp4') for f in ('visual-pilot','decoder')]
    videos = [p for p in candidates if p.is_file()]
    if len(videos) != 1:
        raise ValueError(f'Expected one source video for {path}')
    return arrays(path, pilot_inputs(videos[0]))
