import io
import json
import unittest
from unittest.mock import Mock

from context_review import add_alternatives, rerank


def answer(word):
    return io.BytesIO(json.dumps({"message":{"content":json.dumps({"word":word})}}).encode())


class ContextTests(unittest.TestCase):
    def setUp(self):
        self.words = [dict(Word=w, Options=[w], Strength=.63, Votes=3, Frame=i)
                      for i,w in enumerate("RIGHT IN THE EDGE".split())]
        add_alternatives(self.words, {1:("IN", ["ON"])})
        self.client = Mock()

    def test_order_consensus_preserves_original(self):
        self.client.open.side_effect = [answer("on"), answer("on")]
        rerank(self.words, self.client)
        self.assertEqual(self.words[1], dict(Word="IN", Strength=.63, Frame=1, Votes=3,
                                           Options=["IN","ON"], Choice=1))
        prompts = [json.loads(c.args[0].data)["messages"][0] for c in self.client.open.call_args_list]
        self.assertIn("['in', 'on']", prompts[0]["content"])
        self.assertIn("['on', 'in']", prompts[1]["content"])
        self.assertNotIn("images", prompts[0])

    def test_disagreement_or_unavailable_service_preserves_reading(self):
        for responses in ([answer("on"), answer("in")], [answer("under")], [answer("unsure")],
                          [TimeoutError()], [io.BytesIO(b"not json")]):
            self.client.open.side_effect = responses
            rerank(self.words, self.client)
            self.assertNotIn("Choice", self.words[1])

    def test_context_cannot_cross_hidden_interval(self):
        self.words[-1]["RegionStart"] = 20
        rerank(self.words, self.client)
        self.client.open.assert_not_called()

    def test_no_replacement_for_guesses_or_strong_tokens(self):
        self.words[1]["Votes"] = 1
        self.words[2]["Strength"] = .99
        add_alternatives(self.words, {2:("THE", ["A"])})
        rerank(self.words, self.client)
        self.client.open.assert_not_called()
