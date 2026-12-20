"""Exact enumeration of a paired, recording-level percentile bootstrap for small studies."""
import csv
from itertools import product
import sys
from pathlib import Path

import numpy as np


def aggregate(rows, method):
    n = sum(int(r['reference_words']) for r in rows)
    if n <= 0:
        raise ValueError('A recording needs at least one reference word')
    errors = sum(int(r[method]) for r in rows)
    spoken = sum(int(r[method+'_words']) > 0 for r in rows)
    return n, errors, spoken


def interval(rows, base, candidate, unit='recording'):
    by_source = {}
    for row in rows:
        by_source.setdefault(row[unit], []).append(row)
    if not 2 <= len(by_source) <= 6:
        raise ValueError('Exact interval requires 2 to 6 groups')
    groups = []
    for group in by_source.values():
        n, a, _ = aggregate(group, base)
        _, b, _ = aggregate(group, candidate)
        groups.append((n, b-a))
    # Draw the same group IDs for both methods, keeping every window in a draw.
    # For six groups there are only 6**6 possible ordered resamples.
    def delta(sample):
        return 100*sum(d for _,d in sample)/sum(n for n,_ in sample)
    values = [delta(sample) for sample in product(groups, repeat=len(groups))]
    return delta(groups), *np.percentile(values, [2.5, 97.5])


def report(rows):
    if len({r['clip'] for r in rows}) != len(rows):
        raise ValueError('Duplicate clip')
    methods = ('baseline', 'automatic', 'flow')
    for source in sorted({r['recording'] for r in rows}) + [None]:
        group = [r for r in rows if source is None or source == r['recording']]
        print(source or 'all', 'words', aggregate(group,'baseline')[0])
        for method in methods:
            n, errors, spoken = aggregate(group,method)
            print(f'  {method}: {errors} edits, {errors/n:.1%} WER, {spoken}/{len(group)} with words')
    for a,b in [('baseline','automatic'),('automatic','flow')]:
        for unit in ['recording','event']:
            d,lo,hi = interval(rows,a,b,unit)
            print(f'{b} minus {a}, by {unit}: {d:+.2f} pp [{lo:+.2f}, {hi:+.2f}]')


if __name__ == '__main__':
    with Path(sys.argv[1]).open() as f:
        report(list(csv.DictReader(f)))
