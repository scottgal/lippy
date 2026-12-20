"""Produce visual-only outputs for decoder comparisons. Never open transcripts here."""
import json
import subprocess
import sys
from pathlib import Path
import numpy as np

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'workers'))
sys.path.insert(0, str(root/'research'))
from artifacts import pilot_inputs, save_arrays, verify
from lipread import Reader

data = root / 'data'
folder = data / 'decoder'
folder.mkdir(exist_ok=True)
reader = Reader()


def cache(video):
    dest = folder / 'v2' / (video.stem + '.npz')
    inputs = pilot_inputs(video)
    if dest.exists():
        try:
            verify(dest, inputs)
            return
        except ValueError:
            print(f'Rebuilding {dest}', file=sys.stderr)
    try:
        crops = reader.patches(video)
    except ValueError as error:
        if 'Multiple prominent faces' not in str(error):
            raise
        crops = None
    if crops is None:
        save_arrays(dest, inputs)
        return
    centre = crops[:,4:92,4:92]
    # Three-frame temporal denoising. Reject large changes to avoid blurring speech.
    values = centre.astype(np.float32)
    residual = np.diff(values, axis=0)
    change = .25 * residual * np.exp(-(residual / 14)**2)
    values[:-1] += change
    values[1:] -= change
    save_arrays(dest, inputs, centre=reader.logits(centre), top=reader.logits(crops[:,1:89,4:92]),
             bottom=reader.logits(crops[:,7:95,4:92]), temporal=reader.logits(values.round().astype(np.uint8)))
    print(video.stem, flush=True)


try:
    for video in sorted((data/'visual-pilot').glob('*.mp4')):
        cache(video)
    for row in json.loads((data/'corpus/windows.json').read_text()):
        if row['Speaker'] not in ['roman','nisar','webb','dart'] or not 5 <= int(row['Id'].split('-')[1]) < 10:
            continue
        video = folder / (row['Id'] + '.mp4')
        if not video.exists():
            subprocess.run(['ffmpeg','-v','error','-ss',str(row['Start']),'-i',data/'nasa'/(row['Speaker']+'.webm'),
                            '-t',str(row['End']-row['Start']),'-map','0:v:0','-an','-map_metadata','-1',
                            '-vf','scale=960:-2','-crf','15',video],check=True)
        cache(video)
finally:
    reader.detector.close()
