"""Test LFM3-VL on short silent video sequences, one fixed word at a time."""
import base64
import json
from pathlib import Path
import subprocess
import tempfile
import time
import urllib.request

import numpy as np

from multimodal_trial import DEST, MODES, inputs, score, load_patches
from visual_review import NoRedirect

TAG = 'lfm3-vl-2b'
client = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())


def encode(patches, offset, shuffled):
    # Pack the exact eight sampled images at the encoder's 2 Hz input cadence.
    indices = np.clip(offset + np.arange(-6, 10, 2), 0, len(patches)-1)
    if shuffled:
        indices = indices[[4,0,6,2,7,3,1,5]]
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/'mouth.mp4'
        subprocess.run(['ffmpeg','-v','error','-f','rawvideo','-pix_fmt','gray','-s','96x96',
                        '-r','2','-i','pipe:0','-an','-c:v','libx264','-crf','0','-pix_fmt','yuv420p',
                        path], input=patches[indices].tobytes(), check=True)
        return base64.b64encode(path.read_bytes()).decode()


def ask(text, options, video):
    parts = []
    if video:
        parts.append(dict(type='video_url',video_url=dict(url='data:video/mp4;base64,'+video)))
    prompt = ('Choose the most plausible listed word for the blank in this silent lip reading. '
              'If provided, the video shows the mouth during the missing word in slow motion. '
              'Choose unsure when ambiguous. '+json.dumps(dict(sentence=text,options=options)))
    parts.append(dict(type='text',text=prompt))
    schema = dict(type='object',required=['word'],additionalProperties=False,
                  properties=dict(word=dict(type='string',enum=options+['unsure'])))
    body = dict(messages=[dict(role='user',content=parts)],temperature=0,seed=7,max_tokens=64,chat_template_kwargs=dict(enable_thinking=False),
                response_format=dict(type='json_schema',json_schema=dict(name='choice',schema=schema)))
    req = urllib.request.Request('http://127.0.0.1:18743/v1/chat/completions',
                                 json.dumps(body).encode(),{'Content-Type':'application/json'})
    start = time.perf_counter()
    with client.open(req, timeout=60) as response:
        reply = json.load(response)
    elapsed = time.perf_counter()-start
    choice = json.loads(reply['choices'][0]['message']['content'])['word']
    if choice not in options+['unsure']:
        raise ValueError('Unlisted answer')
    return options.index(choice) if choice in options else -1, elapsed


def predict():
    ask('___ is here', ['he','she'], encode(np.zeros((8,96,96),np.uint8), 6, False))
    with (DEST/(TAG+'.jsonl')).open('x') as out:
        n = 0
        for row, slots in inputs():
            entries = row['entries']
            answers, times = ({m:{} for m in MODES}, {m:[] for m in MODES})
            for i in slots:
                word = entries[i]
                start = word['RegionStart']
                patches = load_patches(row, start)
                offset = word['Frame']-start
                options = [o.lower() for o in word['Options']]
                text = ' '.join('___' if j==i else w['Word'].lower() if w['Votes']>=2 else '…'
                                for j,w in enumerate(entries) if w['RegionStart']==start
                                and w.get('Speaker')==word.get('Speaker'))
                for mode in MODES[n%3:]+MODES[:n%3]:
                    video = None if mode=='text' else encode(patches,offset,mode=='shuffled')
                    decision, elapsed = ask(text,options,video)
                    answers[mode][str(i)] = decision
                    times[mode].append(elapsed)
                n += 1
            print(json.dumps(dict(row=row,answers=answers,times=times)),file=out,flush=True)


if __name__ == '__main__':
    import sys
    {'predict':predict, 'score':lambda:score([TAG])}[sys.argv[1]]()
