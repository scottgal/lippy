"""Check whether one recording drives a change. Positive saved edits favour the candidate."""
import csv
import sys
from pathlib import Path


def compare(rows, baseline, candidate):
    def metrics(group, label):
        total = sum(int(r['reference_words']) for r in group)
        a, b = (sum(int(r[key]) for r in group) for key in (baseline, candidate))
        return dict(group=label, clips=len(group), words=total, baseline=a, candidate=b,
                    saved=a-b, wer_delta_pp=round(100*(b-a)/total, 2) if total else None)
    if not rows or len(set(r['clip'] for r in rows)) != len(rows):
        raise ValueError("Expected one row per unique clip")
    groups = {}
    for row in rows:
        source = row.get("recording") or row["clip"].rsplit("-", 1)[0]
        groups.setdefault(source, []).append(row)
    yield metrics(rows, 'all')
    for source, group in sorted(groups.items()):
        yield metrics(group, source)
    if len(groups) > 1:
        for source in sorted(groups):
            yield metrics([r for k,g in groups.items() if k != source for r in g], 'without '+source)


if __name__ == '__main__':
    path, baseline, candidate = sys.argv[1:]
    with Path(path).open() as f:
        result = list(compare(list(csv.DictReader(f)), baseline, candidate))
    writer = csv.DictWriter(sys.stdout, result[0].keys(), lineterminator='\n')
    writer.writeheader()
    writer.writerows(result)
