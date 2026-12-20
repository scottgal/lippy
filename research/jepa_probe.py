"""Isolate a single gap and test a deliberately leaky perfect replacement."""
import json
import numpy as np

from jepa_trial import DEST, ROOT, OUT, gaps, corrupt, projection, quantized_encoder, fit, recordings, load_parts, FOLDER, settings
from lipread import decode


def probe():
    encoder, project = quantized_encoder(), projection()
    tokens = json.loads((ROOT/'models/visual/tokens.json').read_text())
    groups = recordings(json.loads((FOLDER/'manifest.json').read_text()))
    held_out = groups['jackson-1']
    config = settings()
    train = [part for name, speaker in groups.items() if speaker != held_out for part in load_parts(name,config)]
    w = fit(train)
    with np.load(DEST/'jackson-1.npz') as data:
        x = data['arr_0']
    idx = gaps(len(x))
    for label,which in [('clear',[]), *[(str(i), [i]) for i in range(len(idx))], ('all',list(range(len(idx))))]:
        y = corrupt(x,idx[which])
        logits,h = encoder.run(None,{'video':((y.astype(np.float32)/255-.421)/.165)[None,None]})
        ids = logits.argmax(1)
        print(label,tokens[ids[151]],[(t,round(float(logits[151,tokens.index('▁'+t)]),4)) for t in ('INVISIBLE','VISIBLE')])
        if label=='clear':
            base=h[0].copy()
        if label=='3':
            assert np.array_equal(x[151],y[151])
            np.stack((x,y),axis=1).tofile(OUT/'pair.raw')
            for method in ('grey','learned','perfect','perfect+151'):
                mixed=h[0].copy()
                if method=='learned':
                    mixed[idx[which]] += mixed[idx[which]] @ w
                if method.startswith('perfect'):
                    mixed[idx[which]]=base[idx[which]]
                if method=='perfect+151':
                    mixed[151]=base[151]
                result = project(mixed)
                print(method,tokens[result[151]],decode(result,tokens))


if __name__=='__main__':
    probe()
