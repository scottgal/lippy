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

    @patch("visual_review.video_stream",return_value=dict(r_frame_rate="25/1",avg_frame_rate="25/1"))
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

    @patch("visual_review.video_stream",return_value=dict(r_frame_rate="25/1",avg_frame_rate="25/1"))
    @patch("visual_review.evidence")
    def test_profile_never_reaches_decoder(self, decode, probe):
        reader = Mock()
        reader.visibility.scan.return_value = samples("profile", 20)
        self.assertEqual(adaptive(reader, "silent", None)["Words"], [])
        decode.assert_not_called()


class SpeakerTests(unittest.TestCase):
    def test_same_position_cut_splits_decoding_and_return_reuses_role(self):
        import numpy as np
        from visual_cast import Cast, route
        a, b = np.eye(2)
        gallery = Cast.__new__(Cast)
        gallery.prototypes = []
        rows = route([[dict(State="front", vector=v)] for v in [a]*6+[b]*6+[a]*6])
        spans = list(readable_spans(rows))
        self.assertEqual(spans, [(0,30),(30,60),(60,90)])
        self.assertEqual([gallery.role([rows[start//5]["vector"]]) for start,_ in spans], [0,1,0])

    def test_one_moving_mouth_wins_but_simultaneous_motion_abstains(self):
        import numpy as np
        from visual_cast import active_pair
        a,b = np.eye(2)
        rows = [[dict(vector=a,gap=.1*(i%2)), dict(vector=b,gap=.01)] for i in range(10)]
        rows[4].reverse()
        self.assertIs(active_pair(rows,4), rows[4][1])
        for i, pair in enumerate(rows):
            for row in pair:
                row["gap"] = .1*(i%2)
        self.assertIsNone(active_pair(rows,4))


class InterpolationTests(unittest.TestCase):
    def rows(self):
        import numpy as np
        rows = [dict(State="front", geometry=np.array([100.,50.,24.]),
                     vector=np.array([1.,0.])) for _ in range(9)]
        rows[4].update(State="unclear", weak_marks=True)
        return rows

    def test_isolated_landmark_miss_keeps_observed_label(self):
        from visibility import bridge_visibility
        rows = self.rows()
        bridge_visibility(rows)
        self.assertEqual(rows[4]["State"], "unclear")
        self.assertEqual(list(readable_spans(rows)), [(0,45)])

    def test_no_bridge_for_missing_mouth_cut_or_second_speaker(self):
        import numpy as np
        from visibility import bridge_visibility
        for index, changes in [(4,dict(weak_marks=False)), (4,dict(cut=True)),
                (5,dict(cut=True)), (3,dict(State="profile")), (5,dict(State="unclear",weak_marks=True)),
                (4,dict(vector=np.array([0.,1.]))), (4,dict(geometry=np.array([135,50,24]))),
                (3,dict(focus=[.2,.2]))]:
            rows = self.rows()
            rows[index].update(changes)
            bridge_visibility(rows)
            self.assertFalse(rows[4].get("bridge"))
            self.assertEqual(list(readable_spans(rows)), [])


class MouthConfirmationTests(unittest.TestCase):
    def setUp(self):
        import numpy as np
        from visibility import Visibility
        self.check = Visibility.__new__(Visibility)
        self.check.cast = Mock()
        self.check.cast.measure.return_value = (np.array([1.,0.]), .15)
        self.check.pose = Mock()
        self.check.pose.run.return_value = (np.array([[1.,0.]]), np.array([[5.]]))
        self.check.marks = Mock()
        self.logits = np.zeros((1,68,3))
        self.check.marks.run.return_value = (np.zeros((1,68,2)), self.logits)
        self.frame = np.zeros((100,100,3), np.uint8)
        self.frame[64:67] = 185
        self.head = np.array([.1,.1,.9,.9])
        self.mouth = np.array([[19,.35,.55,.65,.75,.9]])
        self.lips = np.array([[37.,65.],[63.,65.],[50.,62.],[50.,68.]])

    def test_matches_real_pixels_not_an_occluder_edge(self):
        import numpy as np
        from visibility import mouth_agrees
        roi = self.mouth[0,1:5]
        self.assertTrue(mouth_agrees(self.frame, roi, self.lips))
        for points in (self.lips+20, self.lips*np.nan, np.full((4,2),50.)):
            self.assertFalse(mouth_agrees(self.frame, roi, points))
        self.frame[60:70,39:61] = 0
        self.assertFalse(mouth_agrees(self.frame, roi, self.lips))

    def test_secondary_mesh_is_only_for_unresolved_frontal_views(self):
        import numpy as np
        self.check.confirm = Mock(return_value=True)
        def candidate(pair=False, previous=None):
            return self.check.candidate(self.frame, self.mouth, self.head, previous, pair)[0]
        self.assertEqual(candidate(pair=True)['State'], 'unclear')
        self.assertEqual(candidate(previous=np.zeros(4))['State'], 'lost')
        self.mouth[0,5] = .2
        self.assertEqual(candidate()['State'], 'unclear')
        self.mouth[0,5] = .9
        self.check.pose.run.return_value = (np.array([[0.,1.]]), np.array([[5.]]))
        self.assertEqual(candidate()['State'], 'profile')
        self.check.pose.run.return_value = (np.array([[1.,0.]]), np.array([[5.]]))
        self.logits[:,:,2] = 1
        self.assertEqual(candidate()['State'], 'front')
        self.check.confirm.assert_not_called()
        self.logits[:,:,2] = 0
        self.assertEqual(candidate()['State'], 'front')
        self.check.confirm.assert_called_once()
        self.check.confirm.return_value = False
        self.assertEqual(candidate()['State'], 'unclear')

    @patch('face_mesh.model')
    def test_secondary_rejects_missing_or_multiple_faces(self, model):
        from visibility import crop_head
        self.check.checker = Mock()
        roi = self.mouth[0,1:5]
        crop = crop_head(self.frame,self.head)
        model.is_file.return_value = False
        self.assertFalse(self.check.confirm(self.frame,self.head,crop,roi))
        self.check.checker.detect.assert_not_called()
        model.is_file.return_value = True
        for faces in ([], [[],[]]):
            self.check.checker.detect.return_value.face_landmarks = faces
            self.assertFalse(self.check.confirm(self.frame,self.head,crop,roi))
