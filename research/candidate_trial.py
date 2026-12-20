"""Replay the three existing visual score streams without opening references."""
import json
from artifacts import arrays, pilot_scores, publish, visual_pipeline
import numpy as np

from context_trial import OUT, ROOT, FOLDER, digest

CACHE = OUT / 'scores'


def score_inputs(row):
    # Candidate generation adds alternatives after visual inference.
    keys = ('Word', 'Frame', 'RegionStart', 'RegionEnd', 'Speaker')
    spans = [{k:w.get(k) for k in keys} for w in row['entries']]
    return dict(selection=row['selection'], spans=spans, pipeline=visual_pipeline())


def collect():
    from lipread import Reader
    from visual_review import adaptive

    class RecordingReader(Reader):
        contextual = True

        def logits(self, part):
            scores = super().logits(part)
            self.streams.append(scores)
            return scores

    CACHE.mkdir(exist_ok=True, parents=True)
    reader = RecordingReader()
    try:
        baseline = list(map(json.loads, (OUT/'visual.jsonl').read_text().splitlines()))
        manifest = json.loads((FOLDER/'manifest.json').read_text())
        if [r['selection'] for r in baseline] != manifest:
            raise ValueError('Incomplete baseline')
        for row in baseline:
            item = row['selection']
            path = FOLDER / (item['clip']+'.mp4')
            if digest(path) != item['video']:
                raise ValueError('Video changed')
            if hasattr(reader, 'visibility'):
                reader.visibility.cast.prototypes.clear()
            reader.streams = []
            entries = adaptive(reader, path, None)['Words']
            if entries != row['entries']:
                raise ValueError(f"Different baseline on {path}")
            dest = CACHE / (item['clip']+'.npz')
            with dest.open('xb') as out:
                np.savez(out, *reader.streams)
            publish(dest, score_inputs(row))
            print(item['clip'], len(reader.streams), flush=True)
    finally:
        reader.detector.close()


def streams_for(row, group, tokens):
    from lipread import decode
    entries = row['entries']
    if group == 'pilot':
        path = ROOT/'data/decoder/v2'/(row['clip']+'.npz')
    else:
        path = CACHE/(row['selection']['clip']+'.npz')
    with (pilot_scores(path) if group == 'pilot' else arrays(path, score_inputs(row))) as scores:
        streams = []
        if group == 'pilot':
            if scores.files:
                streams.append(('centre', 'top', 'bottom'))
        else:
            # A silent segment may return before the upper/lower crops run.
            cursor = 0
            while cursor < len(scores.files):
                name = scores.files[cursor]
                has_words = decode(scores[name].argmax(axis=1), tokens)
                if has_words:
                    streams.append(scores.files[cursor:cursor+3])
                cursor += 3 if has_words else 1
            if cursor != len(scores.files):
                raise ValueError(f'Incomplete score streams in {path}')
        pos = 0
        for key, upper, lower in streams:
            centre = scores[key]
            text = decode(centre.argmax(axis=1), tokens).split()
            span = entries[pos:pos+len(text)]
            if text != [w['Word'] for w in span]:
                raise ValueError(f'Unmatched region in {path}')
            yield pos, span, centre, scores[upper], scores[lower]
            pos += len(text)
        if pos != len(entries):
            raise ValueError(f'Incomplete replay of {path}')


def generate(group, *, corroborate=0):
    from beam import expand
    tokens = json.loads((ROOT/'models/visual/tokens.json').read_text())
    rows = list(map(json.loads, (OUT/f'{group}.jsonl').read_text().splitlines()))
    for row in rows:
        for _, span, centre, upper, lower in streams_for(row, group, tokens):
            sides = (upper, lower) if corroborate else None
            expand(span, centre, tokens, sides=sides, required=corroborate)
    variant = ('beam', 'supported', 'unanimous')[corroborate]
    with (OUT/f'{group}-{variant}.jsonl').open('x') as output:
        for row in rows:
            print(json.dumps(row), file=output)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['collect', 'pilot', 'visual'])
    parser.add_argument('--corroborate', type=int, choices=[0,1,2], default=0)
    args = parser.parse_args()
    if args.action == 'collect':
        collect()
    else:
        generate(args.action, corroborate=args.corroborate)
