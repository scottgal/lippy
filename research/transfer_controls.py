"""Obstruct the specific interview where face visibility most often failed."""
from collections import Counter
from pathlib import Path
import subprocess
import tempfile

from alignment_trial import Reader
from transfer_sources import OUT
from visual_review import adaptive


def check(reader, folder):
    # Enclose the union of sampled lip contours on the 960-pixel-wide Petro excerpt.
    mask = 'drawbox=x=370:y=142:w=124:h=100:color=black:t=fill'
    for name, effect in [('covered', mask), ('partial', mask+":enable='between(t,3,6)'")]:
        clip = folder / (name+'.mp4')
        subprocess.run(['ffmpeg','-v','error','-i',OUT/'petro-2.mp4','-map','0:v:0',
                        '-an','-map_metadata','-1','-vf',effect,'-crf','14',clip],check=True)
        result = adaptive(reader,clip,None)
        words = result['Words']
        regions = sorted(set((word['RegionStart'],word['RegionEnd']) for word in words))
        print(name,len(words),regions,Counter(r['State'] for r in result['Samples']),flush=True)
        if name == 'covered' and words:
            raise RuntimeError('Decoded a hidden mouth')
        if name == 'partial':
            if any(end > 75 and start < 150 for start, end in regions):
                raise RuntimeError('Decoded a region overlapping the mask')
            if not (any(end <= 75 for _, end in regions) and
                    any(start >= 150 for start, _ in regions)):
                raise RuntimeError('Expected speech on both sides of the mask')


if __name__ == '__main__':
    reader = Reader()
    try:
        with tempfile.TemporaryDirectory() as folder:
            check(reader, Path(folder))
    finally:
        reader.detector.close()
