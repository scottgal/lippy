import unittest

from attention_trial import METHODS, checked, render
from visibility_holdout import SOURCES


class AttentionTests(unittest.TestCase):
    def test_attention_keeps_repeated_tokens_and_trims_boundaries(self):
        tokens = ['<blank>', '▁A', 'B', '<eos>']
        self.assertEqual('ABB A', render([3,1,2,2,1,3],tokens))
        with self.assertRaises(ValueError):
            render([3,1,2],tokens)

    def test_missing_decoder_or_changed_baseline_invalidates_comparison(self):
        manifest = [dict(clip=f'{key}-{i}') for key in SOURCES for i in range(3)]
        baseline = [dict(selection=item, entries=[dict(Word='A')]) for item in manifest]
        rows = [dict(selection=item, parts=[dict.fromkeys(METHODS,'A')]) for item in manifest]
        checked(rows,manifest,baseline)
        with self.assertRaises(ValueError):
            checked(rows[:-1],manifest,baseline)
        rows[0]['parts'][0]['int8_ctc'] = 'B'
        with self.assertRaises(ValueError):
            checked(rows,manifest,baseline)
        rows[0]['parts'][0]['int8_ctc'] = 'A'
        del rows[0]['parts'][0]['fp32_joint']
        with self.assertRaises(ValueError):
            checked(rows,manifest,baseline)

    def test_no_attention_call_for_empty_ctc_or_freeze(self):
        import numpy as np
        from attention_controls import guarded
        def read(frames):
            return '', lambda: self.fail('Attention ran on blank CTC')
        moving = np.arange(48).reshape(48,1,1)
        self.assertEqual([], list(guarded(moving, read)))
        self.assertEqual([], list(guarded(moving*0, lambda _: self.fail('Frozen frames reached encoder'))))

    def test_freeze_does_not_join_visible_neighbours(self):
        import numpy as np
        from attention_controls import guarded
        seq = np.arange(60).reshape(60,1,1)
        seq[20:40] = seq[19]
        spans = guarded(seq, lambda a: ('speech', lambda: str(len(a))))
        self.assertEqual([(0,20,'20'),(40,60,'20')],list(spans))
