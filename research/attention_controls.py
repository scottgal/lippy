"""Bypass player visibility to isolate decoder errors on disrupted mouth crops."""
import csv
import sys

import numpy as np

from attention_trial import DEST, load, quantized_encoder, render
from visibility_holdout import SOURCES


def live_spans(crops, minimum=12):
    """Split on exact repeated frames, retaining the original frame once."""
    if not len(crops):
        return
    changes = np.any(crops[1:] != crops[:-1], axis=(1,2))
    boundaries = [0, *(np.flatnonzero(changes)+1), len(crops)]
    start = 0
    for a,b in zip(boundaries, boundaries[1:]):
        if b-a < minimum:
            continue
        if a+1-start >= minimum:
            yield start, a+1
        start = b
    if len(crops)-start >= minimum:
        yield start, len(crops)


def guarded(crops, read):
    for a,b in live_spans(crops):
        ctc, attention = read(crops[a:b])
        if ctc.strip():
            yield a,b,attention()


def run():
    import torch
    from lipread import decode
    torch.set_num_threads(4)
    tokens, model, decoder = load()
    encoder = quantized_encoder()

    def read(crops):
        logp, hidden = encoder.run(None,{'video':((crops.astype(np.float32)/255-.421)/.165)[None,None]})
        greedy = decode(logp.reshape(-1,len(tokens)).argmax(1),tokens)

        def attention():
            top = decoder(torch.from_numpy(hidden[0]))[0]
            return render(top.yseq.tolist(),tokens)
        return greedy, attention

    output = csv.writer(sys.stdout,lineterminator='\n')
    output.writerow(['recording','control','frames','ctc_words','joint_words','guarded_words','guarded_end'])
    with torch.inference_mode():
        for speaker in SOURCES:
            with np.load(DEST/f'{speaker}-1.npz') as data:
                part = max((data[k] for k in data.files),key=len)
            middle = len(part)//2
            window = part[max(0,middle-50):middle+50]
            for mode in ('frozen','shuffled','tail'):
                if mode == 'frozen':
                    crops = np.repeat(part[middle:middle+1],len(window),axis=0)
                elif mode == 'shuffled':
                    crops = window[np.random.default_rng(7).permutation(len(window))]
                else:
                    crops = window.copy()
                    crops[50:] = crops[49]
                ctc, attention = read(crops)
                joint = attention()
                supported = list(guarded(crops,read))
                end = max((b for a,b,text in supported),default=0)
                if end > (50 if mode == 'tail' else 0):
                    raise ValueError(f'Unsupported interval on {speaker} {mode}')
                count = sum(len(text.split()) for a,b,text in supported)
                output.writerow([speaker,mode,len(window),len(ctc.split()),len(joint.split()),count,end])
                sys.stdout.flush()


if __name__ == '__main__':
    run()
