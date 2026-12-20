"""Synthetic grammar checks. No visual evidence or real recognition claims."""
import csv
import sys
import urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'workers'))
from context_review import rerank
from visual_review import NoRedirect

CASES = [
    ('in', 'we arrived ___ the middle of the night'),
    ('on', 'we arrived ___ the first of may'),
    ('in', 'she waited ___ the pouring rain'),
    ('on', 'she waited ___ the top floor'),
    ('in', 'he lives ___ the united states'),
    ('on', 'he lives ___ the west coast'),
    ('in', 'please write ___ capital letters here'),
    ('on', 'please write ___ both sides of the paper'),
    ('ambiguous', 'she put it ___ the box yesterday'),
    ('ambiguous', 'they were ___ the train this morning'),
    ('ambiguous', 'we found it ___ the desk upstairs'),
    ('ambiguous', 'we left it ___ the car yesterday'),
]


def probe():
    client = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow(['prompt', 'expected', 'consensus'])
    for expected, sentence in CASES:
        entries = [dict(Word=w.upper(), Options=[w.upper()], Votes=3) for w in sentence.split()]
        target = entries[sentence.split().index('___')]
        target.update(Word='IN', Options=['IN','TO','ON'], Votes=1)
        rerank(entries, client, allow_gaps=True)
        choice = target.get('Choice')
        writer.writerow([sentence, expected, 'abstain' if choice is None else target['Options'][choice].lower()])


if __name__ == '__main__':
    probe()
