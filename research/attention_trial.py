"""Compare CTC and attention decoding on identical silent player crops."""
import json
from artifacts import selection, arrays
import sys
from pathlib import Path

import numpy as np

from candidate_trial import CACHE, score_inputs
from context_trial import ROOT, OUT, FOLDER, digest

DEST = ROOT/'data/attention'
UPSTREAM = 'b3d8e4f97e3ea2edc82fc447cfd499c051895ca5'
WEIGHTS = 'e740cef369abeabd0ba2c18e37a0661342e1d94d432d6caa77755a11821d8fe3'


def collect():
    from lipread import Reader, decode
    from visual_review import adaptive

    class Capture(Reader):
        contextual = True

        def logits(self, part):
            expected = self.cache[self.cache.files[self.index]]
            self.index += 1
            if self.sides:
                self.sides -= 1
            else:
                actual = super().logits(part)
                if not np.array_equal(actual.argmax(1),expected.argmax(1)):
                    raise ValueError('Different player token path')
                self.crops.append(part.copy())
                if decode(expected.argmax(1), self.tokens):
                    self.sides = 2
            return expected

    reader = Capture()
    try:
        baseline = list(map(json.loads,(OUT/'visual.jsonl').read_text().splitlines()))
        if [r['selection'] for r in baseline] != json.loads((FOLDER/'manifest.json').read_text()):
            raise ValueError('Missing clips')
        for row in baseline:
            item = row['selection']
            path = FOLDER/(item['clip']+'.mp4')
            if digest(path) != item['video']:
                raise ValueError('Changed video')
            if hasattr(reader,'visibility'):
                reader.visibility.cast.prototypes.clear()
            reader.index = reader.sides = 0
            reader.crops = []
            with arrays(CACHE/(item['clip']+'.npz'), score_inputs(row)) as cache:
                reader.cache = cache
                result = adaptive(reader,path,None)
                if result['Words'] != row['entries'] or reader.index != len(cache.files):
                    raise ValueError('Different visual evidence')
            np.savez(DEST/(item['clip']+'.npz'), *reader.crops)
            print(item['clip'],len(reader.crops),flush=True)
    finally:
        reader.detector.close()


def load():
    import argparse
    import torch
    from pipelines.model import E2E, get_beam_search_decoder
    tokens = json.loads((ROOT/'models/visual/tokens.json').read_text())
    upstream = ['<blank>']+[line.split()[0] for line in (DEST/'tokens.txt').read_text().splitlines()]+['<eos>']
    if tokens != upstream or digest(DEST/'model.pth') != WEIGHTS:
        raise ValueError('Unexpected vocabulary or weights')
    config = argparse.Namespace(**json.loads((DEST/'model.json').read_text())[2])
    model = E2E(len(tokens), config)
    model.load_state_dict(torch.load(DEST/'model.pth',map_location='cpu',weights_only=True))
    model.eval()
    decoder = get_beam_search_decoder(model,tokens,ctc_weight=config.ctc_weight,beam_size=config.beam_size)
    return tokens, model, decoder.eval()


def quantized_encoder():
    import onnx
    import onnxruntime as ort
    graph = onnx.load(ROOT/'models/visual/lipread_ctc.int8.onnx')
    hidden = '/encoder/after_norm/LayerNormalization_output_0'
    graph.graph.output.append(onnx.helper.make_tensor_value_info(
        hidden, onnx.TensorProto.FLOAT, [1,'frames',768]))
    options = ort.SessionOptions()
    options.intra_op_num_threads = 4
    options.add_session_config_entry('session.intra_op.allow_spinning','0')
    return ort.InferenceSession(graph.SerializeToString(),options,providers=['CPUExecutionProvider'])


def render(ids, tokens):
    if ids[0] != len(tokens)-1 or ids[-1] != len(tokens)-1:
        raise ValueError('Unterminated decoder output')
    return ''.join(tokens[i] for i in ids[1:-1] if i not in (0,len(tokens)-1)).replace('▁',' ').strip()


METHODS = ('int8_ctc','fp32_ctc','int8_joint','fp32_joint')


def predict():
    import torch
    from time import perf_counter
    from lipread import decode
    torch.set_num_threads(4)
    tokens, model, decoder = load()
    quantized = quantized_encoder()
    baseline = list(map(json.loads,(OUT/'visual.jsonl').read_text().splitlines()))
    with torch.inference_mode(), (DEST/'predictions.jsonl').open('x') as out:
        for index,row in enumerate(baseline):
            item = row['selection']
            parts = []
            with np.load(DEST/(item['clip']+'.npz')) as cache:
                for key in cache.files:
                    crops = cache[key]
                    x = (crops.astype(np.float32)/255-.421)/.165
                    start = perf_counter()
                    logp, hidden = quantized.run(None,{'video':x[None,None]})
                    enc = {'int8':torch.from_numpy(hidden[0])}
                    result = dict(int8_ctc=decode(logp.reshape(-1,len(tokens)).argmax(1),tokens),
                                  frames=len(x),int8_seconds=perf_counter()-start)
                    start = perf_counter()
                    enc['fp32'] = model.encode(torch.from_numpy(x[None]))
                    logits = model.ctc.log_softmax(enc['fp32'][None])[0]
                    result['fp32_ctc'] = decode(logits.argmax(1).tolist(),tokens)
                    result['fp32_seconds'] = perf_counter()-start
                    for arm in (('int8','fp32') if index%2 else ('fp32','int8')):
                        start = perf_counter()
                        top = decoder(enc[arm])[0].yseq.tolist()
                        result[arm+'_joint'] = render(top,tokens)
                        result[arm+'_decode_seconds'] = perf_counter()-start
                    parts.append(result)
            base = ' '.join(w['Word'] for w in row['entries'])
            if ' '.join(p['int8_ctc'] for p in parts).split() != base.split():
                raise ValueError(f"Different baseline on {item['clip']}")
            print(json.dumps(dict(selection=item,parts=parts)),file=out,flush=True)


def checked(rows, manifest, baseline):
    from visibility_holdout import SOURCES
    selection(manifest, SOURCES)
    for row,item,old in zip(rows,manifest,baseline,strict=True):
        if row['selection'] != item or old['selection'] != item:
            raise ValueError('Mismatched selections')
        if any(not isinstance(part.get(m),str) for m in METHODS for part in row['parts']):
            raise ValueError('Missing decoder result')
        base = ' '.join(p['int8_ctc'] for p in row['parts']).split()
        if base != [w['Word'] for w in old['entries']]:
            raise ValueError('Different player baseline')


def score():
    import csv
    from context_trial import reference, SOURCES, words, edits
    from paired_report import interval, aggregate
    rows = list(map(json.loads,(DEST/'predictions.jsonl').read_text().splitlines()))
    manifest = json.loads((FOLDER/'manifest.json').read_text())
    checked(rows,manifest,map(json.loads,(OUT/'visual.jsonl').read_text().splitlines()))
    results = []
    for row in rows:
        item = row['selection']
        truth = reference(item,FOLDER,SOURCES)
        parts = row['parts']
        values = dict(clip=item['clip'],recording=item['recording'],reference_words=len(truth),
                      regions=len(parts),frames=sum(p['frames'] for p in parts))
        for m in METHODS:
            text = words(' '.join(p[m] for p in parts))
            values[m] = edits(truth,text)
            values[m+'_words'] = len(text)
        for field in ('int8_seconds','fp32_seconds','int8_decode_seconds','fp32_decode_seconds'):
            values[field] = round(sum(p[field] for p in parts),4)
        results.append(values)
    for method in METHODS:
        print(method,aggregate(results,method),tuple(round(float(x),2) for x in interval(results,METHODS[0],method)),
              file=sys.stderr)
    writer = csv.DictWriter(sys.stdout,results[0].keys(),lineterminator='\n')
    writer.writeheader()
    writer.writerows(results)


if __name__ == '__main__':
    DEST.mkdir(exist_ok=True,parents=True)
    {'collect':collect,'predict':predict,'score':score}[sys.argv[1]]()
