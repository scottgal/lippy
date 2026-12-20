"""Measure local context changes separately from visual-only predictions."""
import json
from artifacts import pilot_scores
from metrics_visual import pilot_reference
import sys
from pathlib import Path

from visibility_holdout import FOLDER, SOURCES
from transfer_trial import digest, reference, words, edits

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'workers'))
OUT = ROOT / 'data' / 'context-trial'


def collect():
    from lipread import Reader
    from visual_review import adaptive
    reader = Reader()
    reader.contextual = True
    try:
        with (OUT / 'visual.jsonl').open('x') as output:
            for item in json.loads((FOLDER/'manifest.json').read_text()):
                path = FOLDER / (item['clip']+'.mp4')
                if digest(path) != item['video']:
                    raise ValueError('Video changed')
                if hasattr(reader, 'visibility'):
                    reader.visibility.cast.prototypes.clear()
                result = adaptive(reader, path, None)
                print(json.dumps(dict(selection=item, entries=result['Words'])), file=output, flush=True)
    finally:
        reader.detector.close()


def cached():
    import numpy as np
    from lipread import Reader
    from visual_review import read_patches
    reader = Reader.__new__(Reader)
    reader.contextual = True
    reader.tokens = json.loads((ROOT/'models/visual/tokens.json').read_text())
    paths = sorted((ROOT/'data/decoder/v2').glob('*.npz'))
    if not paths:
        raise ValueError('Run scripts/visual_cache.py first')
    with (OUT/'pilot.jsonl').open('x') as output:
        for path in paths:
            if path.stem.startswith('atom-'):
                continue
            entries = []
            with pilot_scores(path) as cache:
                if cache.files:
                    scores = iter(cache[k] for k in ('centre','top','bottom'))
                    reader.logits = lambda _: next(scores)
                    entries = read_patches(reader, np.empty((len(cache['centre']), 96, 96), np.uint8))
            print(json.dumps(dict(clip=path.stem, entries=entries)), file=output)


def evidence_path(group, variant):
    suffix = f'-{variant}' if variant in ('beam', 'supported', 'unanimous') else ''
    return OUT/f'{group}{suffix}.jsonl'


def review_path(group, variant):
    name = f'{variant}-reviewed' if variant in ('beam', 'supported', 'unanimous') else variant
    return OUT/f'{group}-{name}.jsonl'


def predict(group, variant):
    import urllib.request
    from visual_review import NoRedirect
    from context_review import rerank
    client = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    rows = list(map(json.loads, evidence_path(group, variant).read_text().splitlines()))
    if group == 'visual' and [r['selection'] for r in rows] != json.loads((FOLDER/'manifest.json').read_text()):
        raise ValueError('Incomplete visual run')
    with review_path(group, variant).open('x') as output:
        for row in rows:
            rerank(row['entries'], client, allow_gaps=variant != 'review')
            print(json.dumps(row), file=output, flush=True)


def trial_score(entries, truth, baseline=None):
    base = [w['Word'] for w in entries]

    def distance(seq):
        return edits(truth, words(' '.join(seq)))

    original = distance(base)
    selected = base.copy()
    changes = dict(fixed=0, harmed=0, neutral=0, supported_possible=0, gap_changes=0)
    if baseline is not None:
        changes.update(expanded=0, added=0, new_fixed=0, new_harmed=0, new_neutral=0)
        if len(baseline) != len(entries):
            raise ValueError('Different slot count')
    for i, word in enumerate(entries):
        options = word['Options']
        if baseline is not None:
            prior = baseline[i]
            original_options = prior['Options']
            stripped = {k:v for k,v in word.items() if k != 'Choice'}
            if (dict(stripped, Options=original_options) != prior
                    or options[:len(original_options)] != original_options):
                raise ValueError('Candidate expansion changed visual evidence')
            changes['expanded'] += len(options) > len(original_options)
            changes['added'] += len(options) - len(original_options)
        if word['Votes'] >= 2 and len(options) > 1 and all(o.isalpha() for o in options):
            changes['supported_possible'] += any(distance(base[:i]+[o]+base[i+1:]) < original
                                       for o in options[1:])
        choice = word.get('Choice', 0)
        if choice > 0:
            changes['gap_changes'] += word['Votes'] == 1
            selected[i] = options[choice]
            d = distance(base[:i]+[selected[i]]+base[i+1:]) - original
            effect = 'fixed' if d < 0 else 'harmed' if d > 0 else 'neutral'
            changes[effect] += 1
            if baseline is not None and choice >= len(original_options):
                changes['new_'+effect] += 1
    return dict(reference_words=len(truth), visual=original, reviewed=distance(selected),
                **changes)


def score(group, variant):
    import csv
    rows = list(map(json.loads, review_path(group, variant).read_text().splitlines()))
    source = list(map(json.loads, evidence_path(group, variant).read_text().splitlines()))
    for before, after in zip(source, rows, strict=True):
        stripped = [{k:v for k,v in w.items() if k != 'Choice'} for w in after['entries']]
        if before != dict(after, entries=stripped):
            raise ValueError('Visual evidence changed during review')
    if group == 'pilot':
        expected = [f'{name}-{i:03}' for name in ('dart','nisar','roman','webb') for i in range(10)]
        if [r['clip'] for r in rows] != expected:
            raise ValueError('Incomplete pilot')
    else:
        manifest = json.loads((FOLDER/'manifest.json').read_text())
        if [r['selection'] for r in rows] != manifest:
            raise ValueError('Incomplete trial')
    baseline = list(map(json.loads, (OUT/f'{group}.jsonl').read_text().splitlines()))
    results = []
    for row, base in zip(rows, baseline, strict=True):
        if dict(row, entries=base['entries']) != base:
            raise ValueError('Candidate source mismatch')
        if group == 'pilot':
            key = row['clip']
            truth = pilot_reference(ROOT, key)
        else:
            key = row['selection']['clip']
            truth = reference(row['selection'], FOLDER, SOURCES)
        previous = base['entries'] if variant in ('beam', 'supported', 'unanimous') else None
        results.append(dict(clip=key, **trial_score(row['entries'], truth, previous)))
    writer = csv.DictWriter(sys.stdout, results[0].keys(), lineterminator='\n')
    writer.writeheader()
    writer.writerows(results)
    print({k:sum(r[k] for r in results) for k in results[0] if k!='clip'},file=sys.stderr)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['collect', 'cached', 'predict', 'score'])
    parser.add_argument('--group', choices=['visual', 'pilot'], default='visual')
    parser.add_argument('--variant', choices=['review', 'gaps', 'beam'], default='gaps')
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    if args.action in ('collect', 'cached'):
        {'collect': collect, 'cached': cached}[args.action]()
    else:
        {'predict': predict, 'score': score}[args.action](args.group, args.variant)
