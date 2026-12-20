"""Compare whole-span local language scores against fixed visual options."""
import argparse
from itertools import groupby, product
import json
from metrics_visual import pilot_reference
import math
from pathlib import Path

import numpy as np

from candidate_trial import streams_for
from context_trial import OUT, ROOT, evidence_path
from crop_support import fixed_slots
from beam import word_cuts, word_scores

METHODS = ('ctc', 'language', 'combined')
PENALTY = math.log(3)


def likelihood(logits, tokens):
    """Score every token after the fixed prefix from the preceding row."""
    if len(tokens) < 2 or len(logits) != len(tokens)-1:
        raise ValueError('Mismatched causal scores')
    picked = logits[np.arange(len(logits)), tokens[1:]]
    maximum = logits.max(axis=1)
    partition = np.exp(logits-maximum[:, None]).sum(axis=1, dtype=np.float64)
    value = float(np.sum(picked-maximum-np.log(partition)))
    if not math.isfinite(value):
        raise ValueError('Nonfinite language score')
    return value


def model_score(model, sentence):
    ids = [model.token_bos()] + model.tokenize(sentence.encode(), add_bos=False)
    if ids[0] < 0 or len(ids)-1 > model.n_ctx():
        raise ValueError('Missing prefix or excessive context length')
    model.reset()
    model.eval(ids[:-1])
    return likelihood(model.scores[:len(ids)-1], ids)


def crop_scores(row, group, tokens, slots):
    result = {}
    for offset, span, centre, upper, lower in streams_for(row, group, tokens):
        cuts = word_cuts(span, centre, tokens, initial_piece=True)
        for j, entry in enumerate(span):
            if offset+j not in slots:
                continue
            if cuts is None:
                raise ValueError('Cannot align word scores')
            crops = [word_scores(values[cuts[j]:cuts[j+1]], tokens)
                     for values in (centre, upper, lower)]
            def log_support(option):
                return sum(math.log(max(.01, c.get(option, 0))) for c in crops)/3
            result[offset+j] = [log_support(o) for o in entry['Options']]
    return result


def hypotheses(entries, visual, scorer):
    # Never cross a speaker change or a visibility break, even for the same identity.
    for _, region in groupby(enumerate(entries),
                             key=lambda p: (p[1].get('Speaker'), p[1].get('RegionStart'))):
        region = list(region)
        slots = [i for i, _ in region if i in visual]
        if not slots:
            continue
        candidates = []
        for choices in product(*(range(len(visual[i])) for i in slots)):
            selected = dict(zip(slots, choices))
            text = ' '.join(w['Options'][selected[i]] if i in selected else w['Word']
                            for i, w in region).lower()
            sentence = text[:1].upper()+text[1:]+'.'
            ctc = sum(visual[i][choice] for i, choice in selected.items())
            candidates.append(dict(choices=choices, language=scorer(sentence), ctc=ctc))
        yield dict(slots=slots, candidates=candidates)


def best(candidate, method):
    value = sum(candidate[k] for k in ('ctc','language') if method in (k, 'combined'))
    return value - PENALTY*sum(c != 0 for c in candidate['choices'])


def predict(path, name):
    from llama_cpp import Llama
    tokens = json.loads((ROOT/'models/visual/tokens.json').read_text())
    from contextlib import closing
    with closing(Llama(model_path=str(path), n_ctx=512, n_batch=512, n_threads=4, n_gpu_layers=-1,
               logits_all=True, verbose=False)) as model:
        for group in ('pilot','visual'):
            full, filtered = [list(map(json.loads, evidence_path(group, variant).read_text().splitlines()))
                              for variant in ('beam','unanimous')]
            with (OUT/f'{group}-{name}-likelihood.jsonl').open('x') as out:
                for a, b in zip(full, filtered, strict=True):
                    if dict(a, entries=b['entries']) != b:
                        raise ValueError('Different clips')
                    entries = b['entries']
                    slots = {i for i, *_ in fixed_slots(a['entries'], entries)
                             if len(entries[i]['Options']) > 1}
                    visual = crop_scores(b, group, tokens, slots)
                    regions = list(hypotheses(entries, visual, lambda s: model_score(model, s)))
                    print(json.dumps(dict(evidence=b, regions=regions)), file=out, flush=True)


def score(name):
    import csv
    import sys
    from context_trial import reference, FOLDER, SOURCES, words, trial_score
    rows = []
    for group in ('pilot','visual'):
        saved = list(map(json.loads, (OUT/f'{group}-{name}-likelihood.jsonl').read_text().splitlines()))
        inputs = list(map(json.loads, evidence_path(group, 'unanimous').read_text().splitlines()))
        if [x['evidence'] for x in saved] != inputs:
            raise ValueError('Missing or changed evidence')
        if group == 'visual':
            if [r['selection'] for r in inputs] != json.loads((FOLDER/'manifest.json').read_text()):
                raise ValueError('Incomplete visual set')
        elif [r['clip'] for r in inputs] != [f'{k}-{i:03}' for k in ('dart','nisar','roman','webb') for i in range(10)]:
            raise ValueError('Incomplete pilot set')
        for item in saved:
            source = item['evidence']
            if group == 'pilot':
                key = source['clip']
                truth = pilot_reference(ROOT, key)
            else:
                key = source['selection']['clip']
                truth = reference(source['selection'], FOLDER, SOURCES)
            row = dict(group=group, clip=key, recording=key.split('-')[0],
                       reference_words=len(truth), visual_words=len(source['entries']),
                       combined_reviewed_words=len(source['entries']))
            for method in METHODS:
                entries = [dict(w) for w in source['entries']]
                for region in item['regions']:
                    winner = max(region['candidates'], key=lambda c: best(c, method))
                    for i, choice in zip(region['slots'], winner['choices'], strict=True):
                        entries[i]['Choice'] = choice
                metrics = trial_score(entries, truth)
                row['visual'] = metrics['visual']
                for field in ('reviewed','fixed','harmed','neutral'):
                    row[method+'_'+field] = metrics[field]
            rows.append(row)
        from paired_report import interval
        current = [r for r in rows if r['group'] == group]
        print(group, 'paired delta and 95% interval', interval(current, 'visual', 'combined_reviewed'), file=sys.stderr)
        print(group, {k:sum(r[k] for r in rows if r['group']==group)
                      for k in row if k not in ('group','clip','recording')}, file=sys.stderr)
    writer = csv.DictWriter(sys.stdout, rows[0].keys(), lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['predict','score'])
    parser.add_argument('name', choices=['smollm','llama'])
    parser.add_argument('--model', type=Path)
    args = parser.parse_args()
    if args.action == 'score':
        score(args.name)
    elif args.model:
        predict(args.model, args.name)
    else:
        parser.error('predict requires --model pointing to a local GGUF')
