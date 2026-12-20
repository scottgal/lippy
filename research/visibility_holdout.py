"""Paired visibility ablation on six previously unused NASA interviews."""
import csv
import json
from artifacts import selection
import sys
from concurrent.futures import ThreadPoolExecutor

from transfer_sources import OUT, fetch
from transfer_trial import prepare, reference, digest, words, edits

FOLDER = OUT.parent / 'holdout'
METHODS = ("bridge", "confirmed")
SOURCES = {key: (event, name, name) for key, event, name in [
    ('jackson', 13867, 'GlennJackson_canned_1'),
    ('masek', 13920, 'Jeff_Masek_canned'),
    ('nelson', 13943, 'Nelson_Canned'),
    ('jon', 14044, 'Jon_Canned_Webb'),
    ('fryar', 14084, 'GOEST_CannedInterview_KevinFryar'),
    ('ott', 14119, 'Earth_canned_LesleyOtt'),
]}


def setup():
    if any((FOLDER / f"{method}.jsonl").exists() for method in METHODS):
        raise FileExistsError("Archive the holdout before repeating preparation")
    FOLDER.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(lambda key: fetch(key, SOURCES, FOLDER), SOURCES))
    prepare(FOLDER, SOURCES)


def predict(method):
    if method not in METHODS:
        raise ValueError("Unknown visibility method")
    from alignment_trial import Reader
    from visual_review import adaptive
    from visibility import Visibility

    reader = Reader()
    try:
        reader.visibility = Visibility()
        if method == 'bridge':
            reader.visibility.confirm = lambda *args: False
        with (FOLDER / f'{method}.jsonl').open('x') as output:
            for item in json.loads((FOLDER/'manifest.json').read_text()):
                path = FOLDER / (item['clip']+'.mp4')
                if digest(path) != item['video']:
                    raise ValueError('Video changed')
                reader.visibility.cast.prototypes.clear()
                result = adaptive(reader, path, None)
                text = ' '.join(r['Word'] for r in result['Words'])
                print(json.dumps(dict(selection=item, method=method, text=text)),
                      file=output, flush=True)
    finally:
        reader.detector.close()


def paired(manifest, runs):
    selection(manifest, SOURCES)
    for method in METHODS:
        if [r['selection'] for r in runs[method]] != manifest or any(
                r['method'] != method or not isinstance(r['text'], str) for r in runs[method]):
            raise ValueError(f'Incomplete or mismatched {method} predictions')
    return zip(manifest, *(runs[m] for m in METHODS), strict=True)


def score():
    manifest = json.loads((FOLDER/'manifest.json').read_text())
    runs = {m: list(map(json.loads, (FOLDER/f'{m}.jsonl').read_text().splitlines()))
            for m in METHODS}
    rows = []
    for item, *results in paired(manifest, runs):
        truth = reference(item, FOLDER, SOURCES)
        row = {k: item[k] for k in ('clip', 'recording', 'event', 'start', 'end')}
        row['reference_words'] = len(truth)
        for result in results:
            method = result['method']
            hypothesis = words(result['text'])
            row[method] = edits(truth, hypothesis)
            row[method+'_words'] = len(hypothesis)
        rows.append(row)
    from paired_report import aggregate, interval
    for method in METHODS:
        n, errors, spoken = aggregate(rows, method)
        print(f'{method} {errors}/{n} edits ({100*errors/n:.1f}% WER), '
              f'{spoken}/{len(rows)} clips with words', file=sys.stderr)
    delta, lo, hi = interval(rows, *METHODS)
    print(f'Paired change {delta:+.2f} pp (95% interval {lo:+.2f} to {hi:+.2f})',
          file=sys.stderr)
    writer = csv.DictWriter(sys.stdout, rows[0].keys(), lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)


if __name__ == '__main__':
    command = sys.argv[1]
    if command in METHODS:
        predict(command)
    else:
        {'prepare': setup, 'score': score}[command]()
