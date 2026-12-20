"""Exploratory visibility follow-up on the fixed transfer windows, without language review."""
from collections import Counter
import csv
import json
import sys

from transfer_trial import OUT, checked, digest, reference, words, edits


def read():
    from alignment_trial import Reader
    from visual_review import adaptive
    reader = Reader()
    try:
        with (OUT/'confirmed.jsonl').open('x') as out:
            for item in json.loads((OUT/'manifest.json').read_text()):
                path = OUT/(item['clip']+'.mp4')
                if digest(path) != item['video']:
                    raise ValueError('Video changed')
                if hasattr(reader, 'visibility') and reader.visibility.cast:
                    reader.visibility.cast.prototypes.clear()
                result = adaptive(reader,path,None)
                states = Counter(r['State'] for r in result['Samples'])
                pred = ' '.join(r['Word'] for r in result['Words'])
                print(json.dumps(dict(selection=item, states=states, text=pred)), file=out, flush=True)
    finally:
        reader.detector.close()


def score():
    manifest = json.loads((OUT/'manifest.json').read_text())
    rows = list(map(json.loads,(OUT/'predictions.jsonl').read_text().splitlines()))
    checked(manifest, rows)
    followup = list(map(json.loads,(OUT/'confirmed.jsonl').read_text().splitlines()))
    if [r['selection'] for r in followup] != manifest:
        raise ValueError('Different or missing windows')
    out = csv.writer(sys.stdout,lineterminator='\n')
    out.writerow(['clip','recording','event','reference_words','automatic','automatic_words',
                  'adaptive','adaptive_words','front_samples','total_samples'])
    for row, result in zip(rows,followup):
        item = row['selection']
        truth = reference(item)
        a = words(row['automatic']['text'] or '')
        b = words(result['text'])
        out.writerow([item['clip'],item['recording'],item['event'],len(truth),edits(truth,a),
                      len(a),edits(truth,b),len(b),result['states'].get('front',0),
                      sum(result['states'].values())])


if __name__ == '__main__':
    {'predict':read, 'score':score}[sys.argv[1]]()
