import unittest

from phoneme_trial import PHONES, pronunciations, window, select


class PhonemeTests(unittest.TestCase):
    def test_shifted_window_never_leaves_visible_region(self):
        for anchor, expected in [(5,10),(18,13),(39,24)]:
            frames = window(dict(Frame=anchor,RegionStart=10,RegionEnd=40), 50)
            self.assertEqual(list(frames), list(range(expected, expected+16)))
        self.assertIsNone(window(dict(Frame=12,RegionStart=10,RegionEnd=40),25))

    def test_every_alternative_must_fit_including_repeated_phones(self):
        lex = {'one':[['W','AH1','N']], 'two':[['T','T']]}
        self.assertIsNone(pronunciations(['ONE','UNKNOWN'],lex,8))
        self.assertIsNone(pronunciations(['TWO'],lex,2))
        self.assertEqual(pronunciations(['ONE'],lex,3), [[PHONES.index(p) for p in ('W','AH','N')]])

    def test_ctc_requires_unique_improvement(self):
        import importlib.util
        if importlib.util.find_spec('torch') is None:
            self.skipTest('Optional phoneme experiment')
        self.assertEqual(1, select([[-9.,-6.,0.]], [[1],[2]]))
        self.assertEqual(0, select([[-9.,-1.,0.]], [[1],[2]]))
        self.assertEqual(0, select([[-9.,-6.,0.]], [[1],[2],[2]]))
