import unittest
from reconstruct import reconstruct


class ReconstructionTests(unittest.TestCase):
    def test_low_agreement_abstains(self):
        reconstruct([dict(Word="NO", Votes=1, Options=["NO"])] * 6,
                    lambda *_: self.fail("Unexpected language request"))

    def test_stable_words_and_untrusted_output(self):
        for value in ["a whole sentence", "123", "", None, "ON"]:
            entries = [dict(Word=w, Votes=1 if w == "IN" else 3, Options=[w])
                       for w in "WE WERE IN THE BUS".split()]
            reconstruct(entries, lambda *_: {"2": value, "0": "THEY"})
            self.assertEqual(entries[2].get("Suggestion"), "ON" if value == "ON" else None)
            self.assertEqual(entries[2]["Word"], "IN")
            self.assertNotIn("Suggestion", entries[0])
