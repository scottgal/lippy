"""Run from repo root with PYTHONPATH=workers. Keep references out of decoding."""
import json
from pathlib import Path
from metrics_visual import words, edits
from visual_review import Reader, evidence


def main():
    data = Path('data/samples')
    output = Path('data/leaders/focus.jsonl')
    output.parent.mkdir(parents=True, exist_ok=True)
    jobs = [(f'starmer-{i:03}', .65, .39, 'speech') for i in range(5)]
    jobs += [('starmer-004', .29, .27, 'listener'), ('canada-002', .18, .22, 'mask'),
             ('starmer-004', .88, .70, 'background')]
    reader = Reader()
    try:
        with output.open('w') as out:
            for clip, x, y, label in jobs:
                result, _ = evidence(reader, data/'video'/f'{clip}.mp4', focus=(x,y))
                print(json.dumps(dict(clip=clip, focus=[x,y], label=label, result=result)), file=out, flush=True)
    finally:
        reader.detector.close()

    errors = count = 0
    for line in output.read_text().splitlines():
        row = json.loads(line)
        predicted = words(' '.join(w['Word'] for w in row['result']))
        if row['label'] != 'speech':
            print(row['label'], len(predicted), 'words')
            continue
        reference = words((data/'references'/(row['clip']+'.txt')).read_text())
        errors += edits(reference, predicted)
        count += len(reference)
    print(f'{errors} edits over {count} caption words ({errors/count:.1%} WER)')


if __name__ == '__main__':
    main()
