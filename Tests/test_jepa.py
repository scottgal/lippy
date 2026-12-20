import unittest
import numpy as np

from jepa_trial import corrupt, fit, gaps, interpolate, recordings, SOURCES
from jepa_extent import extent


class JepaTests(unittest.TestCase):
    def test_folds_use_recording_metadata_and_reject_duplicates(self):
        items = [dict(clip=f"sample-{i}-{j}",recording=speaker)
                 for i,speaker in enumerate(SOURCES) for j in range(3)]
        self.assertEqual(recordings(items)["sample-0-1"], next(iter(SOURCES)))
        with self.assertRaises(ValueError):
            recordings(items[:-1])
        with self.assertRaises(ValueError):
            recordings(items[:-1]+items[:1])

    def test_missing_pixels_cannot_influence_either_input(self):
        x = np.arange(100, dtype=np.uint8).reshape(100,1,1)
        idx = gaps(len(x))
        self.assertEqual(idx.tolist(), [list(range(18,23)),list(range(58,63))])
        other = x.copy()
        other[idx] = 250
        for blend in (False,True):
            np.testing.assert_array_equal(corrupt(x,idx,blend),corrupt(other,idx,blend))
        np.testing.assert_array_equal(corrupt(x,idx,True),x)
        self.assertTrue(np.all(corrupt(x,idx)[idx] == 107))

    def test_vector_crossfade_uses_neighbours(self):
        x = np.zeros((60,3),np.float32)
        x[23] = 6
        x[18:23] = 99
        np.testing.assert_allclose(interpolate(x,gaps(len(x)))[0,:,0], np.arange(1,6))

    def test_identity_target_needs_no_correction(self):
        x = np.arange(120,dtype=np.float32).reshape(60,2)
        np.testing.assert_array_equal(fit([dict(idx=gaps(len(x)),grey=x,clean=x)]),np.zeros((2,2)))

    def test_overlapping_windows_are_counted_once_and_clipped(self):
        idx = gaps(245)
        self.assertEqual(int(extent(245,idx,0).sum()),30)
        self.assertFalse(extent(245,idx,8)[151])
        self.assertTrue(extent(245,idx,9)[151])
        self.assertTrue(extent(245,idx,40).all())
