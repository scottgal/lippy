"""Paired review of the expanded and filtered shortlists at fixed positions."""
import json
import urllib.request
from itertools import islice

from context_trial import evidence_path, review_path, score
from context_review import choose, review_slots


def validate_subset(full, filtered):
    if len(full) != len(filtered):
        raise ValueError('Mismatched positions')
    for old, new in zip(full, filtered):
        options = new['Options']
        if (dict(new, Options=old['Options']) != old or not options
                or options[0] != old['Word']
                or options != [o for o in old['Options'] if o in options]):
            raise ValueError('Expected a filtered shortlist')


def fixed_slots(full, filtered):
    validate_subset(full, filtered)
    positions = {id(w): i for i, w in enumerate(full)}
    for word, sentence, _, gap in islice(review_slots(full), 4):
        i = positions[id(word)]
        yield i, sentence, gap


def predict(group, variant):
    from visual_review import NoRedirect
    client = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())

    def read(path):
        return list(map(json.loads, path.read_text().splitlines()))

    source = read(evidence_path(group, 'beam'))
    prior_variant = 'supported' if variant == 'unanimous' else 'beam'
    original = read(review_path(group, prior_variant))
    filtered = read(evidence_path(group, variant))
    with review_path(group, variant).open('x') as out:
        for row, old, new in zip(source, original, filtered, strict=True):
            clean = [{k:v for k,v in w.items() if k != 'Choice'} for w in old['entries']]
            if (row != dict(old, entries=row['entries']) or row != dict(new, entries=row['entries'])
                    or (variant == 'supported' and clean != row['entries'])):
                raise ValueError('Mismatched clip')
            validate_subset(row['entries'], clean)
            validate_subset(clean, new['entries'])
            for i, sentence, gap in fixed_slots(row['entries'], new['entries']):
                target = new['entries'][i]
                prior = old['entries'][i]
                if target['Options'] == prior['Options']:
                    if 'Choice' in prior:
                        target['Choice'] = prior['Choice']
                    continue
                if gap:
                    raise ValueError('Expansion cannot change a single-vote gap')
                options = [o.lower() for o in target['Options']]
                if len(options) < 2:
                    continue
                first = choose(sentence, options, client, 12)
                if first and first == choose(sentence, options[::-1], client, 12):
                    target['Choice'] = options.index(first)
            print(json.dumps(new), file=out, flush=True)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['predict','score'])
    parser.add_argument('group', choices=['pilot','visual'])
    parser.add_argument('--variant', choices=['supported', 'unanimous'], default='supported')
    args = parser.parse_args()
    if args.action == 'predict':
        predict(args.group, args.variant)
    else:
        score(args.group, args.variant)
