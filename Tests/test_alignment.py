import unittest
from unittest.mock import MagicMock, patch

import numpy as np

import lipread


class AlignmentTests(unittest.TestCase):
    def setUp(self):
        self.frame = np.zeros((64, 64, 3), np.uint8)
        self.points = np.array([[12., 12.], [32., 12.], [22., 20.], [22., 29.]])

    def track(self, detections):
        with patch("face_mesh.model") as model, patch("face_mesh.tracker", MagicMock()), \
             patch("face_mesh.locate", side_effect=detections), \
             patch("face_mesh.alignment_points", side_effect=lambda p: p), \
             patch("lipread.frames", return_value=[self.frame]*2):
            model.is_file.return_value = True
            return lipread.mesh_points("clip", [self.points]*2)

    def test_requires_same_single_face_throughout(self):
        p = self.points
        self.assertEqual(2, len(self.track([[p], [p]])))
        for invalid in ([], [p, p], [p+40], [p*np.nan], [p*0]):
            self.assertIsNone(self.track([[p], invalid]))

    def test_missing_model_does_not_open_tracker(self):
        with patch("face_mesh.model") as model, patch("face_mesh.tracker") as tracker:
            model.is_file.return_value = False
            self.assertIsNone(lipread.mesh_points("clip", [self.points]))
            tracker.assert_not_called()

    def test_whole_clip_fallback_on_failed_transform(self):
        detector = MagicMock()
        face = MagicMock()
        face.keypoints = [MagicMock(x=x/64, y=y/64) for x,y in self.points]
        detector.detect.return_value.detections = [face]
        dense = [self.points+1]*12
        expected = np.zeros((12,96,96), np.uint8)
        with patch("lipread.frames", return_value=[self.frame]*12), \
             patch("lipread.mesh_points", return_value=dense) as mesh, \
             patch("lipread.aligned", side_effect=[None, expected]) as align:
            self.assertIs(expected, lipread.crop("clip", detector, self.points))
            self.assertIs(dense, align.call_args_list[0].args[1])
            self.assertIs(mesh.call_args.args[1], align.call_args_list[1].args[1])

    def test_mesh_cannot_override_ambiguous_faces(self):
        detector = MagicMock()
        face = MagicMock()
        face.bounding_box.width = 30
        detector.detect.return_value.detections = [face, face]
        with patch("lipread.frames", return_value=[self.frame]*12), patch("lipread.mesh_points") as mesh:
            with self.assertRaisesRegex(ValueError, "Multiple prominent"):
                lipread.crop("clip", detector, self.points)
            mesh.assert_not_called()

    def test_face_window_clips_at_image_edges_and_preserves_offsets(self):
        points = self.points + [80, 40]
        self.assertEqual((60, 18, 130, 90), lipread.face_bounds([points, None], 130, 90))
        frames = [np.zeros((90, 130, 3), dtype=np.uint8)] * 3
        relative = points - [60, 18]
        with patch("face_mesh.model"), patch("face_mesh.tracker"), \
             patch("face_mesh.locate", return_value=[[0]]) as locate, \
             patch("face_mesh.alignment_points", return_value=relative), \
             patch("lipread.frames", return_value=frames):
            actual = lipread.mesh_points("clip", [points]*3, face_first=True)
            np.testing.assert_array_equal(actual, [points]*3)
            self.assertEqual((72, 70, 3), locate.call_args.args[1].shape)

    def test_half_rate_samples_both_ends_and_interpolates_geometry_only(self):
        p = self.points
        with patch("face_mesh.model"), patch("face_mesh.tracker"), \
             patch("face_mesh.locate", return_value=[[0]]) as locate, \
             patch("face_mesh.alignment_points", side_effect=[p, p+2, p+3]), \
             patch("lipread.frames", return_value=[self.frame]*4):
            points = lipread.mesh_points("clip", [p]*4, half_rate=True)
            np.testing.assert_array_equal(points, [p, p+1, p+2, p+3])
            self.assertEqual([0, 80, 120], [call.args[2] for call in locate.call_args_list])

    def test_flow_uses_observed_motion_even_with_equal_endpoints(self):
        from flow_alignment import flow_midpoint
        import cv2
        texture = np.random.default_rng(12).integers(0, 256, (120, 120, 3), np.uint8)
        p = self.points + 40
        shifted = cv2.warpAffine(texture, np.float32([[1,0,1],[0,1,0]]), (120,120))
        estimate = flow_midpoint(texture, shifted, texture, p, p)
        np.testing.assert_allclose(estimate, p+[1,0], atol=.15)

    def test_flow_falls_back_on_no_texture(self):
        from flow_alignment import flow_midpoint
        p = self.points
        actual = flow_midpoint(self.frame, self.frame, self.frame, p, p+2)
        np.testing.assert_array_equal(actual, p+1)

    def test_missing_mesh_points_interpolate_from_real_neighbours(self):
        p = self.points
        for gap in (1, 2):
            points = [p] + [None]*gap + [p+gap+1]
            anchors = [p+i for i in range(gap+2)]
            filled = lipread.bridge_mesh(points, anchors)
            np.testing.assert_allclose(filled, anchors)
            self.assertIsNone(points[1])
        with patch("face_mesh.model"), patch("face_mesh.tracker"), \
             patch("face_mesh.locate", side_effect=[[p], [], [], [p+3]]), \
             patch("face_mesh.alignment_points", side_effect=lambda a:a), \
             patch("lipread.frames", return_value=[self.frame]*4):
            np.testing.assert_allclose(lipread.mesh_points("clip", anchors), anchors)

    def test_do_not_interpolate_endpoints_long_gaps_or_disagreement(self):
        p = self.points
        for points in [[None,p], [p,None], [p,None,None,None,p], [p,None,p+30]]:
            self.assertIsNone(lipread.bridge_mesh(points, [p]*len(points)))
        for middle in [None, p+20]:
            self.assertIsNone(lipread.bridge_mesh([p,None,p], [p,middle,p]))
