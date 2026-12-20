"""Lab-only VALLR visual phoneme evidence on the existing silent interview slots."""
import csv
import json
import math
import subprocess
import sys
import time
from itertools import groupby

import cv2
import numpy as np

from artifacts import arrays, save_arrays, visual_pipeline
from multimodal_trial import inputs, FOLDER, SOURCES, digest, evaluate, reference

ROOT = FOLDER.parent / 'phoneme'
DEST = ROOT
WEIGHTS = '967667d61e705b0bc78d40a3ec80dd7ec449aa1d4d90a5e83c0d4289309ef374'
PHONES = '_ AA AE AH AO AW AY B CH D DH EH ER EY F G HH IH IY JH K L M N NG OW OY P R S SH T TH UH UW V W Y Z ZH'.split()
MODES = ('ordered', 'shuffled', 'frozen')
PERM = np.random.default_rng(7).permutation(16)


def window(word, length):
    first, end = word['RegionStart'], min(length, word['RegionEnd'])
    if end-first < 16:
        return None
    start = max(first, min(word['Frame']-5, end-16))
    return range(start, start+16)


def faces(path, entries, slots, detector):
    from lipread import mp, centred_face
    raw = subprocess.check_output(['ffmpeg','-v','error','-i',path,'-map','0:v:0','-an',
                                   '-vf','fps=25','-pix_fmt','rgb24','-f','rawvideo','-'])
    cap = cv2.VideoCapture(str(path))
    h,w = (int(cap.get(k)) for k in (cv2.CAP_PROP_FRAME_HEIGHT, cv2.CAP_PROP_FRAME_WIDTH))
    cap.release()
    video = np.frombuffer(raw, np.uint8).reshape(-1,h,w,3)
    crops = {}
    for i in slots:
        indices = window(entries[i], len(video))
        if indices is None:
            continue
        landmarks = []
        for t in indices:
            frame = video[t]
            found = detector.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=frame)).detections
            if len(found) > 1:
                landmarks.clear()
                break
            pts = ([[p.x*w,p.y*h] for p in found[0].keypoints[:4]] if found else
                   centred_face(cv2.cvtColor(frame, cv2.COLOR_RGB2BGR), detector))
            if pts is not None:
                landmarks.append(pts)
        if len(landmarks) < 13:
            continue
        left,right,nose,_ = np.median(landmarks,axis=0)
        delta = right-left
        if delta[0] < 0:
            delta = -delta
        width = np.linalg.norm(delta)*2.65
        if width < 32:
            continue
        transform = cv2.getRotationMatrix2D(tuple(nose), math.degrees(math.atan2(*delta[::-1])),224/width)
        transform[:,2] += 112-nose
        crops[str(i)] = np.stack([cv2.warpAffine(video[t], transform, (224,224)) for t in indices])
    return crops


def crop_inputs(row, slots, shift):
    return dict(row=row, slots=slots, shift=shift, pipeline=visual_pipeline())


def prepare(shift=0):
    from lipread import Reader
    reader = Reader()
    try:
        for row,slots in inputs():
            item = row['selection']
            path = FOLDER/(item['clip']+'.mp4')
            if digest(path) != item['video']:
                raise ValueError('Video changed')
            shifted = [dict(w,Frame=w['Frame']+shift) for w in row['entries']]
            crops = faces(path,shifted,slots,reader.detector)
            save_arrays(DEST/(item['clip']+'.npz'), crop_inputs(row, slots, shift), **crops)
            print(item['clip'],len(crops),len(slots),flush=True)
    finally:
        reader.detector.close()


def load_visual(device):
    import torch
    from torch import nn
    from transformers import VideoMAEConfig, VideoMAEModel
    path = ROOT/'weights.pth'
    if digest(path) != WEIGHTS:
        raise ValueError('Unexpected VALLR checkpoint')
    state = torch.load(path, map_location='cpu', weights_only=True, mmap=True)
    # VALLR V1 forward uses only the classifier of the Wav2Vec2 module.
    # Load its ctc_head alias directly, without constructing the unused encoder.
    model = nn.Module()
    model.videomae = VideoMAEModel(VideoMAEConfig())
    layers = []
    for channels, kernel, stride in [(768,5,2),(256,3,2),(256,3,2),(256,3,3)]:
        layers.extend([nn.Conv1d(channels,256,kernel,stride,kernel//2), nn.BatchNorm1d(256), nn.ReLU()])
    model.downsampling = nn.Sequential(*layers, nn.AvgPool1d(5,8))
    model.adapter = nn.Sequential(nn.Linear(256,768), nn.ReLU())
    model.ctc_head = nn.Linear(768,len(PHONES))
    model.load_state_dict({k:v for k,v in state.items() if not k.startswith('wav2vec2.')}, strict=True)
    model.to(device).eval()

    @torch.inference_mode()
    def infer(images):
        tensor = torch.from_numpy(images).permute(0,3,1,2).unsqueeze(0).to(device,torch.float32)
        features = model.videomae(tensor).last_hidden_state.transpose(1,2)
        reduced = model.downsampling(features).transpose(1,2)
        return model.ctc_head(model.adapter(reduced))[0].log_softmax(-1).cpu()
    return infer


def predict(shift=0):
    import torch
    device = 'mps' if torch.backends.mps.is_available() else 'cpu'
    infer = load_visual(device)
    infer(np.zeros((16,224,224,3),np.uint8))
    with (DEST/'predictions.jsonl').open('x') as out:
        for row, slots in inputs():
            results = {}
            with arrays(DEST/(row['selection']['clip']+'.npz'), crop_inputs(row, slots, shift)) as crops:
                for key in crops.files:
                    seq = crops[key]
                    results[key] = {}
                    for mode, images in zip(MODES,(seq,seq[PERM],seq[[8]*16])):
                        start = time.perf_counter()
                        scores = infer(images)
                        results[key][mode] = dict(seconds=time.perf_counter()-start,logp=scores.tolist())
            print(json.dumps(dict(row=row,results=results,device=device),allow_nan=False),file=out,flush=True)


def pronunciations(options, lexicon, steps):
    targets = []
    for word in options:
        variants = lexicon.get(word.lower())
        if not variants:
            return None
        seq = [PHONES.index(p.rstrip('012')) for p in variants[0]]
        if not seq or len(seq)+sum(x == y for x,y in zip(seq,seq[1:])) > steps:
            return None
        targets.append(seq)
    return targets


def select(logp, targets):
    import torch
    scores = torch.tensor(logp, dtype=torch.float64)
    if not torch.isfinite(scores).all():
        raise ValueError('Invalid phoneme scores')
    costs = torch.nn.functional.ctc_loss(
        scores[:,None,:].expand(-1,len(targets),-1), torch.tensor(sum(targets,[])),
        [len(scores)]*len(targets), list(map(len,targets)), reduction='none').tolist()
    winner = int(np.argmin(costs))
    if costs[0]-costs[winner] < math.log(3) or costs.count(costs[winner]) != 1:
        return 0
    return winner


def review():
    import cmudict
    lexicon = cmudict.dict()
    saved = list(map(json.loads,(DEST/'predictions.jsonl').read_text().splitlines()))
    with (DEST/'decisions.jsonl').open('x') as out:
        for (row,slots), run in zip(inputs(), saved, strict=True):
            if run['row'] != row:
                raise ValueError('Changed evidence')
            answers = {m:{} for m in MODES}
            for i in slots:
                data = run['results'].get(str(i))
                targets = pronunciations(row['entries'][i]['Options'],lexicon,8)
                for mode in MODES:
                    answers[mode][str(i)] = select(data[mode]['logp'],targets) if data and targets else -1
            print(json.dumps(dict(row=row,answers=answers,faces=len(run['results']))),file=out)


def score():
    saved = list(map(json.loads,(DEST/'decisions.jsonl').read_text().splitlines()))
    rows = []
    for (row,slots), run in zip(inputs(), saved, strict=True):
        if run['row'] != row:
            raise ValueError('Changed evidence')
        item = row['selection']
        truth = reference(item,FOLDER,SOURCES)
        for mode in MODES:
            answers = run['answers'][mode]
            metrics = evaluate(row['entries'],slots,answers,truth)
            changed = sum(max(v,0)!=max(run['answers']['ordered'][k],0) for k,v in answers.items())
            rows.append(dict(clip=item['clip'],mode=mode,slots=len(slots),faces=run['faces'],
                             compared=sum(v>=0 for v in answers.values()),different=changed,
                             **{k:metrics[k] for k in ('reference_words','visual','reviewed','fixed','harmed','neutral')}))
    for mode in MODES:
        print(mode,{k:sum(r[k] for r in rows if r['mode']==mode) for k in list(rows[0])[2:]},file=sys.stderr)
    writer = csv.DictWriter(sys.stdout,rows[0].keys(),lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['prepare','predict','review','score'])
    parser.add_argument('--shift', type=int, choices=[-4,0,4], default=0)
    args = parser.parse_args()
    if args.shift:
        DEST = ROOT/f'shift{args.shift:+d}'
    DEST.mkdir(parents=True,exist_ok=True)
    if args.action == 'prepare':
        prepare(args.shift)
    elif args.action == 'predict':
        predict(args.shift)
    else:
        {'review':review,'score':score}[args.action]()
