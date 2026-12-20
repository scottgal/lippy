import unittest
from unittest.mock import Mock, patch

from visibility import classify, readable_spans
from visual_review import adaptive


def samples(state, count=1):
    return [{"State": state} for _ in range(count)]


class VisibilityTests(unittest.TestCase):
    def test_mouth_and_pose_both_required(self):
        self.assertEqual(classify(0, 3, 20, .2, 24), "unclear")
        self.assertEqual(classify(0, 3, 14, .9, 24), "unclear")
        self.assertEqual(classify(-60, 3, 20, .9, 24), "profile")
        self.assertEqual(classify(45, 3, 15, .9, 24), "angled")
        self.assertEqual(classify(0, 1, 20, .9, 24), "uncertain")
        self.assertEqual(classify(0, 3, 20, .9, 11), "small")

    def test_no_bridging_or_short_fragments(self):
        rows = samples("front", 5) + samples("lost") + samples("front", 6)
        rows += samples("profile") + samples("angled", 7)
        self.assertEqual(list(readable_spans(rows)), [(30, 60), (65, 100)])

    @patch("visual_review.subprocess.check_output",
           return_value='{"streams":[{"codec_type":"video"},{"codec_type":"audio"}]}')
    def test_audio_rejected_before_scan(self, probe):
        reader = Mock()
        with self.assertRaisesRegex(ValueError, "video-only"):
            adaptive(reader, "unsafe", None)
        reader.visibility.scan.assert_not_called()

    @patch("visual_review.video_stream")
    @patch("visual_review.subprocess.run")
    @patch("visual_review.evidence")
    def test_partial_reading_is_shifted_and_clipped(self, decode, ffmpeg, probe):
        reader = Mock()
        reader.visibility.scan.return_value = samples("lost", 5) + samples("front", 6) + samples("lost")
        decode.return_value = ([{"Frame": 2, "RegionStart": 1, "RegionEnd": 50}, {"Frame": 30}], None)
        result = adaptive(reader, "silent", None)
        self.assertEqual(result["Words"], [{"Frame": 27, "RegionStart": 26, "RegionEnd": 55}])
        ffmpeg.assert_called_once()
        decode.assert_called_once()

    @patch("visual_review.video_stream")
    @patch("visual_review.evidence")
    def test_profile_never_reaches_decoder(self, decode, probe):
        reader = Mock()
        reader.visibility.scan.return_value = samples("profile", 20)
        self.assertEqual(adaptive(reader, "silent", None)["Words"], [])
        decode.assert_not_called()
