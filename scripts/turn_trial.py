"""Compare a two-person fallback on previously abstained silent clips only."""
import json
import sys
from leaders import data, folder
from metrics_visual import edits, words

sys.path.insert(0, str(data.parent/'workers'))
from visual_turns import read_turns
from lipread import Reader

samples = data/'samples'
names = [r['id'] for r in map(json.loads,(folder/'player.jsonl').read_text().splitlines()) if not r['entries']]
names += ['starmer-004','canada-002','sept-010','clinton-020']
reader = Reader()
out = folder/'sides.jsonl'
try:
    with out.open('w') as dst:
        for name in names:
            entries = read_turns(reader,samples/'video'/(name+'.mp4'))
            print(json.dumps(dict(id=name,entries=entries)),file=dst,flush=True)
finally:
    reader.detector.close()

for row in map(json.loads,out.read_text().splitlines()):
    if row['entries']:
        hyp = words(' '.join(e['Word'] for e in row['entries']))
        ref = words((samples/'references'/(row['id']+'.txt')).read_text())
        print(row['id'],{e['Side'] for e in row['entries']},len(hyp),edits(ref,hyp),len(ref))
