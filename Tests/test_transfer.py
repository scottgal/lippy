import unittest
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory

from transfer_trial import METHODS, SOURCES, checked, select, digest, reference, prepare
from paired_report import aggregate, interval


class TransferTests(unittest.TestCase):
    def test_fixed_timing_ignores_caption_content(self):
        def vtt(word):
            return "WEBVTT FILE\n\n" + "\n\n".join(
                f"{i+1}\n00:00:{i*10:02}.000 --> 00:00:{i*10+8:02}.000\n{word}"
                for i in range(5))
        for word in ("hello", "a very different answer"):
            self.assertEqual([10,20,30], [b[0][0] for b in select(vtt(word))])

    def test_missing_windows_cannot_disappear_from_score(self):
        manifest = [dict(clip=f'{key}-{i}') for key in SOURCES for i in range(3)]
        rows = [dict(**r, selection=r, **{k:dict(text=None) for k in METHODS}) for r in manifest]
        checked(manifest, rows)
        for incomplete in [rows[1:], rows[::-1], rows+[rows[0]]]:
            with self.assertRaises(ValueError):
                checked(manifest,incomplete)
        rows[0]['selection'] = {}
        with self.assertRaises(ValueError):
            checked(manifest,rows)

    def test_pairing_keeps_all_windows_and_counts_abstentions(self):
        rows = [dict(recording=k,reference_words=n,a=n,b=e,a_words=0,b_words=4)
                for k,n,e in [('one',2,0),('one',8,5),('two',20,20)]]
        self.assertEqual((30,30,0), aggregate(rows,'a'))
        d,lo,hi = interval(rows,'a','b')
        self.assertAlmostEqual(-100/6, d)
        self.assertLess(lo, -45)
        self.assertGreater(hi, -2)
        self.assertEqual((0,0,0), interval(rows,'b','b'))

    def test_reference_belongs_to_the_selected_window(self):
        with TemporaryDirectory() as d, patch('transfer_trial.OUT', Path(d)):
            path = Path(d) / 'petro.vtt'
            path.write_text('\n\n'.join(
                f"{i+1}\n00:00:{i*10:02}.000 --> 00:00:{i*10+8:02}.000\nword {i}"
                for i in range(5)))
            item = dict(clip='petro-1', recording='petro', event=SOURCES['petro'][0],
                        captions=digest(path), start=20, end=28)
            self.assertEqual(reference(item), ['word','2'])
            self.assertEqual(reference(dict(item,clip='renamed',window=1)), ['word','2'])
            with self.assertRaisesRegex(ValueError, 'boundaries'):
                reference(dict(item, start=10))
            path.write_text('changed')
            with self.assertRaisesRegex(ValueError, 'Captions changed'):
                reference(item)

    def test_preparation_preserves_existing_predictions(self):
        with TemporaryDirectory() as d, patch('transfer_trial.OUT', Path(d)):
            path = Path(d) / 'predictions.jsonl'
            path.write_text('original')
            with self.assertRaises(FileExistsError):
                prepare()
            self.assertEqual(path.read_text(), 'original')

    def test_holdout_requires_matching_clips_and_distinct_methods(self):
        import visibility_holdout as trial
        manifest = [dict(clip=f'{key}-{i}') for key in trial.SOURCES for i in range(3)]
        runs = {m: [dict(selection=item, method=m, text='') for item in manifest]
                for m in trial.METHODS}
        self.assertEqual(len(list(trial.paired(manifest, runs))), 18)
        for bad in [runs['bridge'], runs['confirmed'][:-1], runs['confirmed'][::-1]]:
            with self.assertRaises(ValueError):
                trial.paired(manifest, dict(runs, confirmed=bad))
        with self.assertRaises(ValueError):
            trial.paired(manifest[:-1], {m: rows[:-1] for m, rows in runs.items()})
