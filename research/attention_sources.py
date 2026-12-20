"""Download pinned research assets into the ignored lab directory, outside the app."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import subprocess

from attention_trial import DEST, UPSTREAM, WEIGHTS, digest

BASE = 'https://huggingface.co/spaces/mpc001/auto_avsr'
MODEL = 'https://huggingface.co/Amanvir/LRS3_V_WER19.1/resolve/c0b413f56b164565865a63f00774ee55a9738cc5'


def fetch(url, path, checksum=None):
    if not path.exists():
        path.parent.mkdir(exist_ok=True,parents=True)
        tmp = path.with_suffix(path.suffix+'.part')
        subprocess.run(['curl','-fsSL','--retry','2',url,'-o',tmp],check=True)
        if checksum and digest(tmp) != checksum:
            raise ValueError(f'Unexpected download for {path}')
        tmp.replace(path)
    if checksum and digest(path) != checksum:
        raise ValueError(f'Unexpected local file {path}')


def source(name):
    relative = Path(name)
    if relative.is_absolute() or '..' in relative.parts:
        raise ValueError('Invalid upstream path')
    fetch(f'{BASE}/raw/{UPSTREAM}/{name}', DEST/'src'/relative)


if __name__ == '__main__':
    fetch(f'{MODEL}/model.pth', DEST/'model.pth', WEIGHTS)
    fetch(f'{MODEL}/model.json', DEST/'model.json','e062e8c58579f54cb51087e639e674781189809905db4162efe0fe1325356d4f')
    fetch(f'{BASE}/raw/{UPSTREAM}/pipelines/tokens/unigram5000_units.txt',DEST/'tokens.txt',
          '29001d967ad290e28f6f1d7d47e07e314354bf67d3b1f494e936fa2fed9a9122')
    fetch(f'https://huggingface.co/api/spaces/mpc001/auto_avsr/revision/{UPSTREAM}', DEST/'tree.json')
    tree = json.loads((DEST/'tree.json').read_text())
    if tree['sha'] != UPSTREAM:
        raise ValueError('Unexpected source revision')
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(source,(f['rfilename'] for f in tree['siblings']
                              if f['rfilename'].endswith('.py') and
                              f['rfilename'].startswith(('espnet/','pipelines/model.py')))))
