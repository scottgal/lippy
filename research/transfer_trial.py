"""Three disjoint caption windows per interview. Prepare, predict and score separately."""
import csv
from artifacts import digest
import json
from artifacts import selection
import re
import subprocess
import sys

from transfer_sources import OUT, SOURCES
from metrics_visual import edits, words

METHODS = ('baseline', 'automatic', 'flow')
FRACTIONS = (.2, .5, .8)


def seconds(stamp):
    h, m, s = stamp.split(':')
    return int(h)*3600 + int(m)*60 + float(s)


def windows(vtt):
    batch = []
    for block in re.split(r'\n\s*\n', vtt.replace('\ufeff','').strip()):
        lines = block.strip().splitlines()
        if len(lines)<3 or not lines[0].isdigit():
            continue
        a,b = map(seconds, lines[1].split(' --> '))
        text = ' '.join(lines[2:]).replace('[slate]', '').strip()
        if not text:
            continue
        if batch and (a-batch[-1][1] > 1 or b-batch[0][0] > 12):
            yield batch
            batch = []
        batch.append((a,b,text))
    if batch:
        yield batch


def select(vtt):
    candidates = [b for b in windows(vtt) if 5 <= b[-1][1]-b[0][0] <= 12]
    if len(candidates) < 3:
        raise ValueError('Too few caption windows')
    chosen = [candidates[round(f*(len(candidates)-1))] for f in FRACTIONS]
    if any(a[-1][1]>b[0][0] for a,b in zip(chosen,chosen[1:])):
        raise ValueError('Overlapping selections')
    return chosen


def prepare(folder=None, sources=SOURCES):
    folder = folder or OUT
    if any((folder / name).exists() for name in ('predictions.jsonl', 'visibility.jsonl')):
        raise FileExistsError('Archive this run before preparing a new selection')
    manifest = []
    for key, (event, _, _) in sources.items():
        vtt = folder/f'{key}.vtt'
        for i, batch in enumerate(select(vtt.read_text())):
            clip = f'{key}-{i}'
            start, end = batch[0][0], batch[-1][1]
            video = folder/f'{clip}.mp4'
            subprocess.run(['ffmpeg','-v','error','-y','-ss',str(start),'-i',folder/f'{key}.webm',
                            '-t',f'{end-start:.3f}','-map','0:v:0','-an','-map_metadata','-1',
                            '-vf','scale=960:-2','-crf','15',video],check=True)
            manifest.append(dict(clip=clip, recording=key, event=event, start=start, end=end,
                                 window=i, video=digest(video), captions=digest(vtt)))
    (folder/'manifest.json').write_text(json.dumps(manifest,indent=2))


def predict():
    from alignment_trial import Reader, trial, baseline, automatic, flow
    reader = Reader()
    try:
        with (OUT/'predictions.jsonl').open('x') as output:
            for i,item in enumerate(json.loads((OUT/'manifest.json').read_text())):
                path = OUT/(item['clip']+'.mp4')
                if digest(path) != item['video']:
                    raise ValueError('Video changed')
                methods = [baseline,automatic,flow]
                try:
                    row = trial(reader, path, methods[i%3:]+methods[:i%3])
                except ValueError as error:
                    if not str(error).startswith('Multiple prominent faces'):
                        raise
                    row = dict(clip=item['clip'], reason='multiple faces',
                               **{key:dict(text=None) for key in METHODS})
                row['selection'] = item
                print(json.dumps(row),file=output,flush=True)
    finally:
        reader.detector.close()


def checked(manifest, rows):
    keys = selection(manifest, SOURCES)
    if [r['clip'] for r in rows] != keys:
        raise ValueError('Missing, duplicate or reordered clips')
    for item,row in zip(manifest, rows):
        if row['selection'] != item or any('text' not in row.get(k,{}) for k in METHODS):
            raise ValueError('Trial changed or missing a method')


def reference(item, folder=None, sources=SOURCES):
    folder = folder or OUT
    key = item['recording']
    if key not in sources or item['event'] != sources[key][0]:
        raise ValueError('Recording or event mismatch')
    vtt = folder / (key + '.vtt')
    if digest(vtt) != item['captions']:
        raise ValueError('Captions changed')
    # Older manifests identified a window by start/end only. Never infer
    # the recording or a negative list index from a filename.
    candidates = select(vtt.read_text())
    if 'window' in item:
        index = item['window']
        if type(index) is not int or not 0 <= index < len(candidates):
            raise ValueError('Invalid window index')
        batch = candidates[index]
    else:
        matched = [b for b in candidates if (b[0][0], b[-1][1]) == (item['start'], item['end'])]
        if len(matched) != 1:
            raise ValueError('Caption boundaries changed')
        batch = matched[0]
    if batch[0][0] != item['start'] or batch[-1][1] != item['end']:
        raise ValueError('Caption boundaries changed')
    return words(' '.join(c[2] for c in batch))


def score():
    manifest = json.loads((OUT/'manifest.json').read_text())
    rows = list(map(json.loads,(OUT/'predictions.jsonl').read_text().splitlines()))
    checked(manifest,rows)
    result = []
    for item,row in zip(manifest,rows):
        truth = reference(item)
        values = {k:item[k] for k in ('clip','recording','event','start','end')}
        values['reference_words'] = len(truth)
        for key in METHODS:
            hypothesis = words(row[key]['text'] or '')
            values[key] = edits(truth,hypothesis)
            values[key+'_words'] = len(hypothesis)
        result.append(values)
    writer = csv.DictWriter(sys.stdout,result[0].keys(),lineterminator='\n')
    writer.writeheader()
    writer.writerows(result)


if __name__ == '__main__':
    {'prepare': prepare, 'predict': predict, 'score': score}[sys.argv[1]]()
