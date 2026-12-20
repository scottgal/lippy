"""Fixed-slot local comparison with text, ordered mouth crops and shuffled controls."""
import base64
import json
import subprocess
import tempfile
import time
import urllib.request
from itertools import groupby

import cv2
import numpy as np

from context_trial import OUT, FOLDER, SOURCES, digest, evidence_path, reference, trial_score
from crop_support import fixed_slots
from artifacts import atomic, publish, verify, visual_pipeline

DEST = OUT/'multimodal'
MODES = ('text', 'ordered', 'shuffled')


def inputs():
    full, filtered = [list(map(json.loads, evidence_path('visual', key).read_text().splitlines()))
                      for key in ('beam', 'unanimous')]
    if [r['selection'] for r in filtered] != json.loads((FOLDER/'manifest.json').read_text()):
        raise ValueError('Incomplete trial')
    for a,b in zip(full, filtered, strict=True):
        if a['selection'] != b['selection']:
            raise ValueError('Mismatched clips')
        entries = b['entries']
        slots = [i for i,*_ in fixed_slots(a['entries'],entries) if len(entries[i]['Options']) > 1]
        yield b, slots


def patch_inputs(row, start):
    return dict(selection=row['selection'], entries=row['entries'], start=start, pipeline=visual_pipeline())


def load_patches(row, start):
    path = DEST/f"{row['selection']['clip']}-{start}.npy"
    return np.load(verify(path, patch_inputs(row, start)), allow_pickle=False)


def prepare():
    from lipread import Reader
    reader = Reader()
    try:
        for row, slots in inputs():
            item = row['selection']
            path = FOLDER/(item['clip']+'.mp4')
            if digest(path) != item['video']:
                raise ValueError('Video changed')
            if slots:
                for start,end in sorted({(row['entries'][i]['RegionStart'], row['entries'][i]['RegionEnd']) for i in slots}):
                    dest = DEST/f"{item['clip']}-{start}.npy"
                    with tempfile.TemporaryDirectory() as folder:
                        part = folder+'/visible.mp4'
                        subprocess.run(['ffmpeg','-v','error','-ss',str(start/25),'-i',path,
                                        '-t',str((end-start)/25),'-map','0:v:0','-an','-map_metadata','-1',
                                        '-vf','fps=25','-crf','12',part], check=True)
                        patches = reader.patches(part, retry=True)
                        if patches is None:
                            raise ValueError(f'No patches for {path} at {start}')
                        with atomic(dest) as stream:
                            np.save(stream, patches)
                        publish(dest, patch_inputs(row, start))
            print(item['clip'],len(slots),flush=True)
    finally:
        reader.detector.close()


def sheet(patches, offsets, shuffled):
    rows = []
    for offset in offsets:
        indices = np.clip(offset + np.arange(-6, 10, 2), 0, len(patches)-1)
        if shuffled:
            indices = indices[[4,0,6,2,7,3,1,5]]
        rows.append(np.hstack(patches[indices]))
    ok, image = cv2.imencode('.png', np.vstack(rows))
    if not ok:
        raise ValueError('Image encoding failed')
    return base64.b64encode(image).decode()


def ask(client, model, text, choices, image):
    prompt = ('Review uncertain words in silent lip reading. If an image is present each row '
              'shows eight mouth frames for one gap, in gap order. Use the evidence available. '
              'Pick the exact best listed word per gap, or unsure when ambiguous. '
              + json.dumps(dict(sentence=text, options=choices)))
    message = dict(role='user',content=prompt)
    if image:
        message['images'] = [image]
    schema = dict(type='object', required=list(choices), additionalProperties=False,
                  properties={k:dict(type='string',enum=v+['unsure']) for k,v in choices.items()})
    body = dict(model=model,stream=False,think=False,format=schema,
                options=dict(temperature=0,seed=7,num_predict=100,num_ctx=4096), messages=[message])
    req = urllib.request.Request('http://127.0.0.1:11434/api/chat',json.dumps(body).encode(),
                                 {'Content-Type':'application/json'})
    start = time.perf_counter()
    with client.open(req, timeout=120) as response:
        reply = json.load(response)
    elapsed = time.perf_counter()-start
    result = json.loads(reply['message']['content'])
    if set(result)!=set(choices) or any(result[k] not in v+['unsure'] for k,v in choices.items()):
        raise ValueError('Unlisted answer')
    return result, elapsed


def predict(model):
    from visual_review import NoRedirect
    client = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    ask(client,model,'[a] is here',{'a':['he','she']},sheet(np.zeros((1,96,96),np.uint8), [0], False))
    with (DEST/(model+'.jsonl')).open('x') as out:
        n = 0
        for row, slots in inputs():
            entries = row['entries']
            answers = {m:{} for m in MODES}
            times = {m:[] for m in MODES}
            for (start,_), block in groupby(enumerate(entries), key=lambda p:(p[1]['RegionStart'],p[1].get('Speaker'))):
                region = list(block)
                ids = [i for i,w in region if i in slots]
                if not ids:
                    continue
                patches = load_patches(row, start)
                offsets = [entries[i]['Frame']-start for i in ids]
                choices = {f'g{i}':[w.lower() for w in entries[i]['Options']] for i in ids}
                text = ' '.join(f'[g{i}]' if i in ids else w['Word'].lower() if w['Votes']>=2 else '…'
                                for i,w in region)
                order = MODES[n%3:]+MODES[:n%3]
                for mode in order:
                    image = None if mode=='text' else sheet(patches, offsets, mode=='shuffled')
                    result, seconds = ask(client,model,text,choices,image)
                    times[mode].append(seconds)
                    for i in ids:
                        opts = choices[f'g{i}']
                        word = result[f'g{i}']
                        answers[mode][str(i)] = opts.index(word) if word in opts else -1
                n += 1
            print(json.dumps(dict(row=row,answers=answers,times=times)),file=out,flush=True)


def evaluate(entries, slots, answers, truth):
    if set(answers) != {str(i) for i in slots}:
        raise ValueError('Missing or extra decisions')
    result = [dict(w) for w in entries]
    for i in slots:
        choice = answers[str(i)]
        if type(choice) != int or not -1 <= choice < len(entries[i]['Options']):
            raise ValueError('Choice outside visual shortlist')
        if choice > 0:
            result[i]['Choice'] = choice
    return trial_score(result, truth)


def score(models):
    import csv
    import sys
    results = []
    for model in models:
        saved = list(map(json.loads,(DEST/(model+'.jsonl')).read_text().splitlines()))
        for (row, slots), run in zip(inputs(),saved, strict=True):
            if row != run['row']:
                raise ValueError('Changed visual evidence')
            truth = reference(row['selection'], FOLDER, SOURCES)
            for mode in MODES:
                answers = run['answers'][mode]
                metrics = evaluate(row['entries'], slots, answers, truth)
                times = run['times'][mode]
                results.append(dict(model=model, mode=mode, clip=row['selection']['clip'],
                                    slots=len(slots), unsure=sum(c<0 for c in answers.values()),
                                    calls=len(times), seconds=round(sum(times),4), **metrics))
        for mode in MODES:
            rows = [r for r in results if r['model']==model and r['mode']==mode]
            times = [t for r in saved for t in r['times'][mode]]
            print(model,mode,{k:sum(r[k] for r in rows) for k in
                  ('slots','unsure','calls','visual','reviewed','fixed','harmed','neutral')},
                  'median ms',round(1000*np.median(times)),file=sys.stderr)
    writer = csv.DictWriter(sys.stdout,results[0].keys(),lineterminator='\n')
    writer.writeheader()
    writer.writerows(results)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['prepare','predict','score'])
    parser.add_argument('models', nargs='*', choices=None)
    args = parser.parse_args()
    DEST.mkdir(parents=True,exist_ok=True)
    if args.action == 'prepare':
        prepare()
    elif not args.models or any(m not in ('qwen3.5:0.8b','qwen3.5:4b','gemma4:e2b','qwen3-vl:2b')
                                for m in args.models):
        parser.error('Supply a local trial model tag')
    elif args.action == 'predict':
        for model in args.models:
            predict(model)
    else:
        score(args.models)
