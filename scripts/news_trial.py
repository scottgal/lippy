"""Fixed first two caption windows per event, including cutaways and abstentions."""
import json
import sys
from collections import Counter
from metrics_visual import words, edits
from leaders import folder, data, sources

sys.path.insert(0, str(data.parent/'workers'))
from visual_review import Reader, evidence, align

samples = data/'samples'
retry = '--player' in sys.argv
out = folder/('player.jsonl' if retry else 'readings.jsonl')
pending = [json.loads((folder/(s+'.json')).read_text())[:2] for s in sources if (folder/(s+'.json')).exists()]
rows = [json.loads(line) for line in out.read_text().splitlines()] if out.exists() else []
if retry and not rows and (folder/'readings.jsonl').exists():
    # The player fallback cannot affect successful first-pass detections.
    rows = [r for r in map(json.loads,(folder/'readings.jsonl').read_text().splitlines()) if r['entries']]
    out.write_text(''.join(json.dumps(r)+'\n' for r in rows))
done = {r['id'] for r in rows}
reader = Reader()
try:
    with out.open('a') as stream:
        for events in pending:
            for item in events:
                name = item['id']
                if name in done:
                    continue
                try:
                    entries,_ = evidence(reader,samples/'video'/(name+'.mp4'),retry=retry)
                except ValueError as error:
                    if 'Multiple prominent faces' not in str(error):
                        raise
                    entries = []
                row = dict(id=name,entries=entries)
                rows.append(row)
                print(json.dumps(row),file=stream,flush=True)
finally:
    reader.detector.close()

total = errors = empty = 0
counts = Counter()
for row in rows:
    ref = words((samples/'references'/(row['id']+'.txt')).read_text())
    hyp = words(' '.join(e['Word'] for e in row['entries']))
    total += len(ref)
    errors += edits(ref,hyp)
    if not hyp:
        empty += 1
    elif len(hyp)==len(row['entries']):
        for a,b,e in zip(hyp,align(hyp,ref),row['entries']):
            counts['strong' if e['Votes']==3 and e['Strength']>=.85 else 'uncertain', a==b] += 1
print(len(rows),'clips',empty,'abstained',errors,'edits',total,'words',counts)
