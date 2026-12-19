"""Small CTC prefix beam with blank/nonblank paths kept separate."""
from collections import defaultdict
import numpy as np


def prefix(probabilities, width=8, top=12):
    beam = {(): (1., 0.)}
    for row in probabilities:
        best = np.argpartition(row, -min(top,len(row)))[-top:].tolist()
        scores = defaultdict(lambda: [0., 0.])
        for seq, (blank, active) in beam.items():
            total = blank + active
            scores[seq][0] += total * float(row[0])
            last = seq[-1] if seq else 0
            if last:
                scores[seq][1] += active * float(row[last])
            for idx in best:
                if idx:
                    scores[seq+(idx,)][1] += (blank if idx == last else total) * float(row[idx])
        ranked = sorted(scores, key=lambda seq: sum(scores[seq]), reverse=True)[:width]
        scale = sum(scores[ranked[0]])
        beam = {seq: tuple(x/scale for x in scores[seq]) for seq in ranked}
    return next(iter(beam))


def beam_text(probs, tokens):
    ids = prefix(probs)
    return ''.join(tokens[i] for i in ids if i != len(tokens)-1).replace('▁',' ').strip()
