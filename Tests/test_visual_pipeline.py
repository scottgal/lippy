import io
import itertools
import json
from unittest.mock import patch, Mock
import unittest
from collections import Counter

import numpy as np
from beam import prefix
from news_samples import windows


class VisualPipelineTests(unittest.TestCase):
    def test_reused_worker_checks_every_stream_and_recovers(self):
        from visual_review import serve
        reader = Mock()
        reader.patches.return_value = None
        inputs = io.StringIO('{"video":"silent"}\n{"video":"audio"}\n{"video":"last"}\n')
        out = io.StringIO()
        video = '{"streams":[{"codec_type":"video"}]}'
        audio = '{"streams":[{"codec_type":"video"},{"codec_type":"audio"}]}'
        with patch("sys.stdin", inputs), patch("sys.stdout", out), patch(
                "visual_review.subprocess.check_output", side_effect=[video,audio,video]):
            serve(reader)
        first, rejected, last = map(json.loads, out.getvalue().splitlines())
        self.assertEqual([], first)
        self.assertIn("video-only", rejected["error"])
        self.assertEqual([], last)
        self.assertEqual(2, reader.patches.call_count)

    def test_focus_rejects_static_and_splits_gaps_and_jumps(self):
        from focus import stretches
        points = np.array([[0,0],[10,0],[5,4],[5,8]])
        moving = [(points, .2*(i%2)) for i in range(24)]
        self.assertEqual([], list(stretches([moving[0]]*30)))
        self.assertEqual([], list(stretches(moving[:18])))
        samples = moving + [None]*5 + moving + [(p+12,a) for p,a in moving]
        self.assertEqual([(0,24),(29,24),(53,24)], [(i,len(r)) for i,r in stretches(samples)])

    def test_beam_sums_collapsed_paths(self):
        probs = np.array([[.1,.7,.2],[.55,.1,.35],[.1,.85,.05],[.2,.7,.1]])
        mass = Counter()
        for ids in itertools.product(range(3),repeat=len(probs)):
            collapsed = tuple(i for i,_ in itertools.groupby(ids) if i)
            mass[collapsed] += np.prod([p[i] for p,i in zip(probs,ids)])
        self.assertEqual(prefix(probs,width=100),mass.most_common(1)[0][0])

    def test_remove_stage_directions_and_microphone_checks(self):
        text = """1
00:00:02,010 --> 00:00:05,000
.
TEST.

2
00:00:06,000 --> 00:00:08,000
(applause)

3
00:00:09,000 --> 00:00:13,000
>> Prime Minister:
Good evening.
"""
        self.assertEqual(list(windows(text)),[(9.,13.,'Good evening.')])

    def test_visual_turns_require_one_active_and_one_quiet_mouth(self):
        from visual_turns import winner
        moving = (.16,.045)
        still = (.02,.005)
        self.assertEqual(winner([still,moving]),1)
        self.assertEqual(winner([moving,still]),0)
        self.assertIsNone(winner([still,still]))
        self.assertIsNone(winner([moving,moving]))
        self.assertIsNone(winner([moving,None]))
