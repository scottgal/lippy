import base64
import unittest

import cv2
import numpy as np

from multimodal_trial import evaluate, sheet


class MultimodalTests(unittest.TestCase):
    def test_shuffling_preserves_pixels_within_each_row(self):
        patches = np.arange(36, dtype=np.uint8).reshape(36,1,1)
        def image(shuffle):
            png = base64.b64decode(sheet(patches, [6,24], shuffle))
            return cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_GRAYSCALE)
        ordered, shuffled = image(False), image(True)
        np.testing.assert_array_equal(ordered[0], np.arange(0,16,2))
        np.testing.assert_array_equal(ordered, np.sort(shuffled, axis=1))
        self.assertTrue((ordered != shuffled).any(axis=1).all())

    def test_abstention_preserves_visual_and_rejects_extra_decisions(self):
        entries = [dict(Word='IN', Options=['IN','ON'], Votes=2)]
        self.assertEqual(1, evaluate(entries,[0],{'0':-1},['on'])['reviewed'])
        self.assertEqual(0, evaluate(entries,[0],{'0':1},['on'])['reviewed'])
        self.assertNotIn('Choice',entries[0])
        for answers in ({},{'0':2},{'0':True},{'0':0,'1':1}):
            with self.assertRaises(ValueError):
                evaluate(entries,[0],answers,['on'])

    def test_native_video_preserves_eight_samples_at_two_hz(self):
        import json
        import subprocess
        from native_video_trial import encode
        patches = np.broadcast_to((np.arange(16,dtype=np.uint8)*15)[:,None,None], (16,96,96))
        for shuffled, order in [(False, range(8)), (True, [4,0,6,2,7,3,1,5])]:
            video = base64.b64decode(encode(patches, 6, shuffled))
            streams = json.loads(subprocess.check_output(
                ['ffprobe','-v','error','-show_streams','-of','json','pipe:0'], input=video))['streams']
            self.assertEqual([(s['codec_type'], s['avg_frame_rate']) for s in streams], [('video','2/1')])
            raw = subprocess.check_output(['ffmpeg','-v','error','-i','pipe:0','-pix_fmt','gray',
                                           '-f','rawvideo','pipe:1'], input=video)
            frames = np.frombuffer(raw, np.uint8).reshape(8,96,96)
            np.testing.assert_allclose(frames[:,0,0], np.array(order)*30, atol=1)
