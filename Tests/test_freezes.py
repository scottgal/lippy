import unittest
import numpy as np
from visibility import STRIDE, mark_freezes, readable_spans, repeated_mouth


def observations(frames, start, end):
    # Frame start is the last real image before the repetitions.
    return [dict(State="front", repeats=[start < f < end
                 for f in range(i, min(i+STRIDE, frames))])
            for i in range(0, frames, STRIDE)]


class FreezeTests(unittest.TestCase):
    def test_compression_noise_and_moving_background(self):
        a = np.zeros((40, 40, 3), dtype=np.uint8)
        b = a.copy()
        b[:8] = 255
        b[12:14, 10:30] = 1
        roi = np.array([.25, .25, .75, .75])
        self.assertTrue(repeated_mouth(a, b, roi))
        b[16:20, 10:30] = 15
        self.assertFalse(repeated_mouth(a, b, roi))
        self.assertFalse(repeated_mouth(a, a, np.zeros(4)))
        self.assertFalse(repeated_mouth(None, b, roi))

    def test_whole_clip_and_partial_last_sample(self):
        rows = observations(47, 0, 47)
        mark_freezes(rows)
        self.assertTrue(all(r['State'] == 'frozen' for r in rows))
        self.assertEqual([], list(readable_spans(rows)))

    def test_freeze_splits_at_sample_boundaries(self):
        rows = observations(100, 32, 67)
        mark_freezes(rows)
        self.assertEqual([(0, 30), (70, 100)], list(readable_spans(rows)))

    def test_short_holds_and_camera_cuts(self):
        for length, cut in [(11, False), (17, True)]:
            rows = observations(40, 0, length)
            rows[2]['cut'] = cut
            mark_freezes(rows)
            self.assertFalse(any(r['State'] == 'frozen' for r in rows))

    def test_exact_threshold_and_separate_runs(self):
        rows = observations(45, 0, 12) + observations(40, 0, 12)
        mark_freezes(rows)
        self.assertEqual([0, 1, 2, 9, 10, 11],
                         [i for i, r in enumerate(rows) if r['State'] == 'frozen'])

    def test_scan_blocks_static_mouth_even_with_moving_background(self):
        from unittest.mock import Mock, patch
        from visibility import Visibility
        from visual_review import adaptive
        scanner = Visibility.__new__(Visibility)
        roi = np.array([.25, .25, .75, .75])
        scanner.observe = lambda *args: [({'State': 'front'}, roi)]
        reader = Mock(visibility=scanner)
        frames = []
        for i in range(40):
            frame = np.full((40, 40, 3), i, dtype=np.uint8)
            frame[10:30, 10:30] = 50
            frames.append((True, frame))
        with patch('visibility.cv2.VideoCapture') as capture, \
             patch('visual_review.video_stream',return_value=dict(r_frame_rate='25/1',avg_frame_rate='25/1')), patch('visual_review.evidence') as decode:
            capture.return_value.get.return_value = 25
            capture.return_value.read.side_effect = frames + [(False, None)]
            result = adaptive(reader, 'static-mouth.mp4', None)
        decode.assert_not_called()
        self.assertEqual([], result['Words'])
        self.assertEqual(['frozen'] * 8, [s['State'] for s in result['Samples']])
        self.assertTrue(all(len(s['Images']) == STRIDE for s in result['Samples']))

    def test_weak_landmarks_cannot_bridge_a_freeze(self):
        from unittest.mock import patch
        from visibility import Visibility
        scanner = Visibility.__new__(Visibility)
        roi = np.array([.25, .25, .75, .75])
        def observe(frame, focus, previous):
            row = dict(State="front", vector=np.array([1., 0.]), geometry=np.array([20.,20.,20.]))
            if frame[0,0,0] % 15 == 10:
                row.update(State="unclear",weak_marks=True,motion_roi=roi)
                return [(row, None)]
            return [(row, roi)]
        scanner.observe = observe
        frames = [np.full((40,40,3),100,np.uint8) for _ in range(45)]
        for i,frame in enumerate(frames):
            frame[0,0] = i
        with patch('visibility.cv2.VideoCapture') as capture:
            capture.return_value.get.return_value = 25
            capture.return_value.read.side_effect = [(True, f) for f in frames]+[(False, None)]
            rows = scanner.scan('weak', None)
        self.assertEqual([], list(readable_spans(rows)))
        self.assertEqual(['frozen']*9, [r['State'] for r in rows])
