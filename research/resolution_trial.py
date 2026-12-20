"""Measure face routing separately from loss of detail in an already aligned patch."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from collections import Counter

import cv2
import numpy as np

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root/'workers'))
from visual_review import Reader, adaptive, evidence, video_stream
from lipread import crop
from metrics_visual import pilot_reference, edits, words


def inspect(reader, path):
    video_stream(path)
    result = adaptive(reader, path, None)
    entries, patches = evidence(reader, path, retry=True)
    print(json.dumps(dict(clip=path.stem, states=Counter(r['State'] for r in result['Samples']),
                          adaptive=[w['Word'] for w in result['Words']],
                          ordinary=[w['Word'] for w in entries],
                          aligned=patches is not None)), flush=True)
    return patches


def sweep(reader, patches, alignment):
    outputs = {}
    for width in (96, 64, 32, 16, 8):
        resized = patches if width == 96 else np.stack([
            cv2.resize(cv2.resize(p, (width,width), interpolation=cv2.INTER_AREA),
                       (96,96), interpolation=cv2.INTER_CUBIC) for p in patches])
        outputs[width] = reader.infer(resized[:,4:92,4:92])[0]
    truth = pilot_reference(root, 'roman-000')
    for width, text in outputs.items():
        print(json.dumps(dict(alignment=alignment, patch=width, text=text, errors=edits(truth, words(text)),
                              words=len(truth))), flush=True)


if __name__ == '__main__':
    reader = Reader()
    try:
        with tempfile.TemporaryDirectory() as folder:
            for name in sys.argv[1:]:
                path = Path(name)
                target = Path(folder)/(path.stem+'.mp4')
                subprocess.run(['ffmpeg','-v','error','-y','-i',path,'-map','0:v:0','-an',
                                '-map_metadata','-1','-vf','fps=25','-crf','12',target],check=True)
                inspect(reader, target)
            original = root/'data/adaptive/clear.mp4'
            target = Path(folder)/'roman-half.mp4'
            subprocess.run(['ffmpeg','-v','error','-i',original,'-an','-vf','scale=480:270',
                            '-crf','12',target],check=True)
            inspect(reader, target)
            patches = inspect(reader, original)
            sweep(reader, patches, "automatic")
            prepared = Path(folder)/'prepared.mp4'
            subprocess.run(['ffmpeg','-v','error','-i',original,'-an','-vf',
                            "fps=25,scale='min(1280,iw)':-2",'-crf','12',prepared],check=True)
            baseline = crop(prepared, reader.detector, reader.reference, use_mesh=False)
            sweep(reader, baseline, "detector")
    finally:
        reader.detector.close()
