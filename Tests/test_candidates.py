import unittest

import numpy as np

from beam import expand, word_options


class CandidateTests(unittest.TestCase):
    tokens = ['<blank>', '▁IN', '▁ON', '▁THE', 'S', '<end>']

    @staticmethod
    def scores(*rows):
        return np.log(np.maximum(rows, 1e-12))

    def test_single_word_paths_can_have_multiple_pieces(self):
        logits = self.scores([0,.6,.4,0,0,0], [.1,0,0,0,.9,0])
        options = word_options(logits, self.tokens, 'INS')
        self.assertIn('ONS', options)
        self.assertNotIn('INS', options)
        self.assertEqual([], word_options(logits, self.tokens, 'UNRELATED'))

    def test_only_weak_supported_slots_change(self):
        logits = self.scores([0,.6,.4,0,0,0], [1,0,0,0,0,0], [0,0,.4,.6,0,0])
        for votes, strength, expected in [(2,.6,['IN','ON']), (1,.6,['IN']), (3,.85,['IN'])]:
            entry = dict(Word='IN', Options=['IN'], Strength=strength, Votes=votes, Frame=0)
            other = dict(Word='THE', Options=['THE','A','AN'], Strength=.6, Votes=2)
            expand([entry, other], logits, self.tokens)
            self.assertEqual(entry, dict(Word='IN', Options=expected, Strength=strength, Votes=votes, Frame=0))
            self.assertEqual(other['Options'], ['THE','A','AN'])

    def test_mismatch_and_subword_fragments_do_not_expand(self):
        entry = dict(Word='IN', Options=['IN'], Strength=.6, Votes=2)
        expand([entry], self.scores([0,.6,.4,0,0,0], [0,0,0,1,0,0]), self.tokens)
        expand([entry], self.scores([0,.6,0,0,.4,0]), self.tokens)
        self.assertEqual(entry['Options'], ['IN'])

    def test_audit_attributes_new_choices_and_rejects_changed_votes(self):
        from context_trial import trial_score
        base = dict(Word='IN', Options=['IN'], Votes=3)
        word = dict(base, Options=['IN', 'ON'], Choice=1)
        result = trial_score([word], ['on'], [base])
        self.assertEqual((1, 1, 1), (result['expanded'], result['added'], result['new_fixed']))
        with self.assertRaises(ValueError):
            trial_score([dict(word, Votes=2)], ['on'], [base])
        with self.assertRaises(ValueError):
            trial_score([dict(word, Options=['ON','IN'])], ['on'], [base])

    def test_same_window_requires_support_and_never_backfills(self):
        centre = self.scores([0, .45, .30, .25, 0, 0])
        upper = self.scores([0, .6, .4, 0, 0, 0])
        lower = self.scores([0, .6, 0, .4, 0, 0])
        entry = dict(Word='IN', Options=['IN', 'AT'], Strength=.45, Votes=2)
        expand([entry], centre, self.tokens, sides=(lower, lower))
        self.assertEqual(entry['Options'], ['IN','AT'])
        expand([entry], centre, self.tokens, sides=(upper, lower), required=2)
        self.assertEqual(entry['Options'], ['IN','AT'])
        expand([entry], centre, self.tokens, sides=(upper, lower))
        self.assertEqual(entry['Options'], ['IN','AT','ON'])
        with self.assertRaises(ValueError):
            expand([entry], centre, self.tokens, sides=(upper, lower[:0]))

    def test_filter_does_not_spend_an_empty_slot_on_a_later_word(self):
        from crop_support import fixed_slots
        full = [dict(Word='IN', Options=['IN','ON'], Votes=2) for _ in range(5)]
        filtered = [dict(full[0], Options=['IN']), *full[1:]]
        self.assertEqual([i for i, _, _ in fixed_slots(full, filtered)], [0,1,2,3])
        filtered[0]['Options'].append('BY')
        with self.assertRaises(ValueError):
            list(fixed_slots(full, filtered))
