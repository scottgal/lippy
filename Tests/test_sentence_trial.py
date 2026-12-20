import math
import unittest
import numpy as np

from sentence_trial import best, hypotheses, likelihood
from beam import word_cuts


class SentenceTrialTests(unittest.TestCase):
    def test_causal_likelihood_includes_the_last_token(self):
        scores = np.log([[.8,.2],[.1,.9]])
        self.assertAlmostEqual(likelihood(scores, [0,1,0]), math.log(.02))
        self.assertAlmostEqual(likelihood(scores+1000, [0,1,0]), math.log(.02))
        with self.assertRaises(ValueError):
            likelihood(scores, [0,1])

    def test_joint_choices_include_right_context_and_stop_at_boundaries(self):
        entries = [dict(Word=w, Options=[w, 'OTHER'], Speaker=s, RegionStart=r)
                   for w,s,r in [('IN',1,0),('THE',1,0),('BOX',1,0),('NEW',2,0),('END',2,40)]]
        seen = []
        regions = list(hypotheses(entries, {i:[0,-1] for i in (0,1,3,4)}, seen.append))
        self.assertEqual([len(r['candidates']) for r in regions], [4,2,2])
        self.assertEqual(seen[:4], ['In the box.', 'In other box.', 'Other the box.', 'Other other box.'])

    def test_change_must_beat_evidence_and_penalty(self):
        base = dict(choices=[0], ctc=0, language=-10)
        alt = dict(choices=[1], ctc=-1, language=-8)
        self.assertGreater(best(alt,'language'), best(base,'language'))
        self.assertLess(best(alt,'combined'), best(base,'combined'))

    def test_leading_fragment_keeps_later_word_aligned(self):
        logits = np.eye(4)[[1,0,2,0]]
        tokens = ['blank', "'", '▁NEXT', 'end']
        self.assertIsNone(word_cuts([{},{}], logits, tokens))
        self.assertEqual(word_cuts([{},{}], logits, tokens, initial_piece=True), [0,1,4])
