"""Decode cached outputs before loading caption references."""
import json
import sys
from pathlib import Path
import numpy as np
from metrics_visual import words, edits, pilot_reference
from research.artifacts import pilot_scores

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root/'workers'))
from beam import beam_text
from lipread import decode
from visual_review import align

data = root/'data'
folder = data/'decoder'
tokens = json.loads((root/'models/visual/tokens.json').read_text())
variants = ['baseline','temporal','beam','average','combined','majority']
rows = []
for file in sorted((folder/'v2').glob('*.npz')):
    row = dict.fromkeys(variants,'')
    row.update(id=file.stem, stable=[], strong=[])
    rows.append(row)
    with pilot_scores(file) as cache:
        if not cache.files:
            continue
        centre,top,bottom,filtered = [np.exp(cache[k]) for k in ('centre','top','bottom','temporal')]
    def greedy(p):
        return decode(p.argmax(axis=1),tokens)
    mean = (centre+top+bottom)/3
    row.update(baseline=greedy(centre),temporal=greedy(filtered),beam=beam_text(centre,tokens),
               average=greedy(mean),combined=beam_text(mean,tokens))
    base = words(row['baseline'])
    if base:
        triples = list(zip(base,align(base,words(greedy(top))),align(base,words(greedy(bottom)))))
        row['stable'] = [a==b==c for a,b,c in triples]
        strengths = []
        ids = centre.argmax(axis=1)
        for frame,idx in enumerate(ids):
            if idx in (0,len(tokens)-1) or (frame and idx==ids[frame-1]):
                continue
            if not strengths or tokens[idx].startswith('▁'):
                strengths.append(1.)
            strengths[-1] = min(strengths[-1],float(centre[frame,idx]))
        if len(strengths)==len(base):
            row['strong'] = [ok and score>=.85 for ok,score in zip(row['stable'],strengths)]
        row['majority'] = ' '.join(b if b==c else a for a,b,c in triples)
(folder/'decoded.json').write_text(json.dumps(rows,indent=2))
if not rows:
    raise ValueError('Run scripts/visual_cache.py first')
for group in ('pilot','later'):
    errors = dict.fromkeys(variants,0)
    total = 0
    counts = [[0,0],[0,0],[0,0]]
    for row in rows:
        name = row['id']
        if (group=='later') != (folder/(name+'.mp4')).exists():
            continue
        ref = pilot_reference(root, name)
        total += len(ref)
        for key in variants:
            errors[key] += edits(ref,words(row[key]))
        hyp = words(row['baseline'])
        if hyp:
            for i,(a,b,stable) in enumerate(zip(hyp,align(hyp,ref),row['stable'])):
                counts[stable][0] += a==b
                counts[stable][1] += 1
                if row['strong'] and row['strong'][i]:
                    counts[2][0] += a==b
                    counts[2][1] += 1
    print(group,total,errors,'disputed/stable/strong',counts)
