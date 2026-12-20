"""Small CTC prefix beam with blank/nonblank paths kept separate."""
from collections import defaultdict
import numpy as np


def prefixes(probabilities, width=8, top=12):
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
    return beam


def prefix(probabilities, width=8, top=12):
    return next(iter(prefixes(probabilities, width, top)))


def beam_text(probs, tokens):
    ids = prefix(probs)
    return ''.join(tokens[i] for i in ids if i != len(tokens)-1).replace('▁',' ').strip()


def word_scores(logits, tokens):
    """Pool alternate CTC paths spelling the same single word in a fixed window."""
    scores = defaultdict(float)
    for seq, pair in prefixes(np.exp(logits)).items():
        if not seq or not tokens[seq[0]].startswith('▁') or len(tokens)-1 in seq:
            continue
        word = ''.join(tokens[i] for i in seq)[1:]
        if word.isalpha():
            scores[word] += sum(pair)
    return scores


def word_options(logits, tokens, original):
    scores = word_scores(logits, tokens)
    if original not in scores:
        return []
    floor = scores[original] * .1
    return [w for w in sorted(scores, key=scores.get, reverse=True)
            if w != original and scores[w] >= floor]


def corroborated(candidate, side_scores, required=1):
    votes = sum(scores.get(candidate, 0) > 0 and scores[candidate] >= .1 * max(scores.values())
                for scores in side_scores)
    return votes >= required


def word_cuts(entries, logits, tokens, *, initial_piece=False):
    ids = logits.argmax(axis=1)
    peaks = [i for i, idx in enumerate(ids)
             if idx not in (0, len(tokens)-1) and (not i or ids[i-1] != idx)]
    starts = [j for j, i in enumerate(peaks) if (initial_piece and j == 0) or tokens[ids[i]].startswith('▁')]
    if not starts or starts[0] != 0 or len(starts) != len(entries):
        return
    # Split blank runs between the last token of one word and the next onset.
    return [0] + [(peaks[i-1]+peaks[i]+1)//2 for i in starts[1:]] + [len(ids)]


def expand(entries, logits, tokens, *, sides=None, required=1):
    """Only expand uncertain supported words. Leave crop votes and timing untouched."""
    if sides is not None and (len(sides) != 2 or any(s.shape != logits.shape for s in sides)):
        raise ValueError('Expected two synchronized crop score streams')
    cuts = word_cuts(entries, logits, tokens)
    if cuts is None:
        return
    for entry, start, end in zip(entries, cuts, cuts[1:]):
        options = entry['Options']
        if (entry['Votes'] < 2 or entry['Strength'] >= .85 or len(options) >= 3
                or not all(o.isalpha() for o in options)):
            continue
        extra = [w for w in word_options(logits[start:end], tokens, entry['Word'])
                 if w not in options][:3-len(options)]
        if extra and sides is not None:
            # Filter the same shortlist. Never backfill from lower ranks.
            evidence = [word_scores(side[start:end], tokens) for side in sides]
            extra = [w for w in extra if corroborated(w, evidence, required)]
        options.extend(extra)
