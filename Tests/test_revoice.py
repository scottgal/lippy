import importlib.util
from pathlib import Path
import tempfile
import unittest
import wave

import numpy as np


@unittest.skipUnless(importlib.util.find_spec("espeakng_loader"), "Optional voice dependency")
class VoiceTrackTests(unittest.TestCase):
    def test_voice_ids_and_silence_between_spans(self):
        from revoice import render, RATE
        class Fake:
            def speech(self, text, voice):
                return np.full(960, (voice+1)*.1, dtype=np.float32)

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"test.wav"
            render(Fake(), [dict(Start=2, End=3, Voice=0, Text="first"),
                            dict(Start=6, End=7, Voice=1, Text="second")], path)
            with wave.open(str(path)) as f:
                self.assertEqual(f.getframerate(), RATE)
                samples = np.frombuffer(f.readframes(f.getnframes()), "<i2")
            frame = RATE//25
            self.assertFalse(samples[:2*frame].any())
            self.assertFalse(samples[3*frame:6*frame].any())
            self.assertEqual(len(samples), 7*frame)
            self.assertGreater(samples[6*frame], samples[2*frame])
