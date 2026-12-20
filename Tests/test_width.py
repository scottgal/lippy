import json
import unittest
from unittest.mock import patch

import cv2
import numpy as np

from source_check import compare
from width_trial import projected_width, restored, score


class WidthTests(unittest.TestCase):
    def test_width_tracks_rotation_and_scale_but_ignores_translation(self):
        edges = np.array([[[2., 3.], [5., 7.]]]*2)
        transforms = [[[0,-2,150],[2,0,-36]], [[1,0,-4],[0,1,8]]]
        np.testing.assert_allclose([10, 5], projected_width(edges, transforms))

    def test_all_paths_preserve_time_and_source_samples(self):
        low = np.zeros((2, 17, 17), dtype=np.uint8)
        low[1] = 255
        before = low.copy()
        for mode, sharp in [(cv2.INTER_LINEAR, False), (cv2.INTER_CUBIC, False),
                            (cv2.INTER_CUBIC, True)]:
            result = restored(low, mode, sharp)
            self.assertEqual((2, 96, 96), result.shape)
            np.testing.assert_equal(result[0], 0)
            np.testing.assert_equal(result[1], 255)
            np.testing.assert_equal(low, before)

    def test_excluded_rows_are_visible_and_empty_predictions_are_deletions(self):
        with patch('pathlib.Path.read_text', return_value='hello there') as ref:
            result = list(score(map(json.dumps, [{'clip':'a','excluded':'no track'},
                {'clip':'b','predictions':{'native':'hello there','8_cubic':''}}])))
        ref.assert_called_once()
        self.assertIn('excluded', result[0])
        self.assertEqual({'native':0,'8_cubic':2}, result[1]['errors'])

    def test_leave_out_all_windows_of_one_recording(self):
        rows = [dict(clip=k, reference_words=10, a=4, b=n)
                for k,n in [('x-001',0), ('x-002',1), ('y-001',5)]]
        report = {r['group']:r for r in compare(rows, 'a', 'b')}
        self.assertEqual(6, report['all']['saved'])
        self.assertEqual(-1, report['without x']['saved'])
        self.assertEqual(2, report['without y']['clips'])
        with self.assertRaises(ValueError):
            list(compare(rows+rows,'a','b'))
