"""Frozen visual encoder, masked feature prediction, leave one interview out."""
import csv
import json
import sys
from artifacts import arrays, atomic, digest, publish, save_arrays, verify

import numpy as np

from attention_trial import ROOT, DEST, quantized_encoder
from visibility_holdout import FOLDER, SOURCES, reference, words, edits

OUT = ROOT/'data/jepa/v2'
WIDTH = 5
STEP = 40
METHODS = ('clean', 'grey', 'pixels', 'linear', 'learned', 'oracle')


def gaps(n):
    return np.array([np.arange(i, i+WIDTH) for i in range(18, n-WIDTH, STEP)])


def interpolate(x, indices):
    a = x[indices[:, 0]-1, None].astype(np.float32)
    b = x[indices[:, -1]+1, None].astype(np.float32)
    t = np.arange(1, WIDTH+1, dtype=np.float32).reshape(1, WIDTH, *([1]*(x.ndim-1))) / (WIDTH+1)
    return a + t*(b-a)


def corrupt(x, indices, blend=False):
    result = x.copy()
    result[indices] = np.rint(interpolate(x, indices)) if blend else 107
    return result


def settings():
    visual = ROOT/'models/visual'
    return dict(version=2, model=digest(visual/'lipread_ctc.int8.onnx'),
                tokens=digest(visual/'tokens.json'), manifest=digest(FOLDER/'manifest.json'),
                width=WIDTH, step=STEP, start=18, grey=107, normalization=[.421,.165])


def inputs(name, config):
    return dict(config, clip=name, crops=digest(DEST/(name+'.npz')))


def prediction_inputs(groups, config):
    return dict(config, folds=groups, crops={name:inputs(name,config)['crops'] for name in groups},
                predictor='ridge-residual-v1', methods=list(METHODS))


def collect():
    encoder = quantized_encoder()
    config = settings()
    for name in recordings(json.loads((FOLDER/'manifest.json').read_text())):
        source = inputs(name, config)
        with np.load(DEST/(name+'.npz')) as data:
            for j,key in enumerate(data.files):
                x = data[key]
                idx = gaps(len(x))
                if not idx.size:
                    raise ValueError('Region too short')
                arrays = {'idx':idx}
                for label,frames in [('clean',x), ('grey',corrupt(x,idx)), ('pixels',corrupt(x,idx,True))]:
                    video = ((frames.astype(np.float32)/255-.421)/.165)[None,None]
                    logits,hidden = encoder.run(None, {'video':video})
                    arrays[label] = hidden[0]
                    arrays[label+'_ids'] = logits.argmax(1)
                save_arrays(OUT/f'{name}-{j}.npz',dict(source,region=j),**arrays)
                print(name,j,len(x),len(idx),flush=True)


def projection():
    """Reuse the exact dynamic quantisation and CTC projection from the export."""
    import onnx
    import onnxruntime as ort
    m = onnx.load(ROOT/'models/visual/lipread_ctc.int8.onnx')
    hidden = '/encoder/after_norm/LayerNormalization_output_0'
    m.graph.value_info.append(onnx.helper.make_tensor_value_info(hidden,onnx.TensorProto.FLOAT,[1,'frames',768]))
    head = onnx.utils.Extractor(m).extract_model([hidden],['log_probs'])
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 2
    session = ort.InferenceSession(head.SerializeToString(),opts,providers=['CPUExecutionProvider'])
    return lambda x: session.run(None,{hidden:x[None]})[0].argmax(1)


def fit(parts):
    # Learn a correction to the masked encoder. Scale the ridge penalty
    # by the mean energy per feature, with no caption-based tuning.
    x = np.concatenate([p['grey'][p['idx'].ravel()] for p in parts]).astype(np.float64)
    y = np.concatenate([p['clean'][p['idx'].ravel()] for p in parts]).astype(np.float64)
    gram = x.T@x
    penalty = np.trace(gram)/len(gram)
    return np.linalg.solve(gram+np.eye(len(gram))*penalty, x.T@(y-x)).astype(np.float32)


def recordings(manifest):
    groups = {}
    for item in manifest:
        name, speaker = item['clip'], item['recording']
        if name in groups or speaker not in SOURCES:
            raise ValueError('Duplicate clip or unknown recording')
        groups[name] = speaker
    if any(list(groups.values()).count(s) != 3 for s in SOURCES):
        raise ValueError('Expected three clips per recording')
    return groups


def load_parts(name, config=None):
    source = inputs(name, config if config is not None else settings())
    with np.load(DEST/(name+'.npz'), allow_pickle=False) as data:
        for j,key in enumerate(data.files):
            n = len(data[key])
            with arrays(OUT/f'{name}-{j}.npz', dict(source,region=j)) as saved:
                part = dict(saved)
            if not np.array_equal(part['idx'], gaps(n)) or any(
                    part[m].shape != (n,768) or part[m+'_ids'].shape != (n,)
                    for m in ('grey','pixels','clean')):
                raise ValueError(f'Invalid cached region {name}-{j}')
            yield part


def predict():
    from lipread import decode
    tokens = json.loads((ROOT/'models/visual/tokens.json').read_text())
    project = projection()
    groups = recordings(json.loads((FOLDER/'manifest.json').read_text()))
    config = settings()
    provenance = prediction_inputs(groups, config)
    clips = {name: list(load_parts(name, config)) for name in groups}
    results = []
    for speaker in dict.fromkeys(groups.values()):
        train = [p for name,parts in clips.items() if groups[name] != speaker for p in parts]
        weight = fit(train)
        for name,parts in clips.items():
            if groups[name] != speaker:
                continue
            row = dict(clip=name,recording=speaker,frames=0,missing=0,changed_neighbours=0)
            for method in METHODS:
                row[method]=''
                row[method+'_sse']=0.
            for p in parts:
                idx = p['idx']
                left = idx[:,0]-1
                row['changed_neighbours'] += int(np.sum(np.any(p['clean'][left]!=p['grey'][left],axis=1)))
                row['frames'] += len(p['clean'])
                row['missing'] += idx.size
                p['linear'] = p['grey'].copy()
                p['linear'][idx] = interpolate(p['grey'],idx)
                p['learned'] = p['grey'].copy()
                p['learned'][idx] += p['grey'][idx] @ weight
                # Deliberately impossible upper-quality replacement at the gaps only.
                p['oracle'] = p['grey'].copy()
                p['oracle'][idx] = p['clean'][idx]
                for method in METHODS:
                    ids = project(p[method])
                    if method+'_ids' in p and not np.array_equal(ids,p[method+'_ids']):
                        raise ValueError('Changed CTC path')
                    row[method] += ' '+decode(ids,tokens)
                    row[method+'_sse'] += float(np.sum((p[method][idx]-p['clean'][idx])**2,dtype=np.float64))
            results.append(row)
    by_clip = {row['clip']: row for row in results}
    results = [by_clip[name] for name in groups]
    path = OUT/'predictions.json'
    with atomic(path) as f:
        f.write(json.dumps(results, indent=2, allow_nan=False).encode())
    publish(path, provenance)


def score():
    manifest = json.loads((FOLDER/'manifest.json').read_text())
    provenance = prediction_inputs(recordings(manifest), settings())
    rows = json.loads(verify(OUT/'predictions.json', provenance).read_text())
    if [(r['clip'], r['recording']) for r in rows] != list(recordings(manifest).items()):
        raise ValueError('Clip mismatch')
    for item,r in zip(manifest,rows):
        truth = reference(item,FOLDER,SOURCES)
        r['reference_words'] = len(truth)
        for method in METHODS:
            r[method] = edits(truth,words(r[method]))
    output = csv.DictWriter(sys.stdout,fieldnames=list(rows[0]),lineterminator="\n")
    output.writeheader()
    output.writerows(rows)


if __name__=='__main__':
    {'collect':collect,'predict':predict,'score':score}[sys.argv[1]]()
