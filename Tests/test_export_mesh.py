import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import numpy as np


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg required")
class MeshExportTests(unittest.TestCase):
    def test_silent_outputs_and_failed_replacement(self):
        from export_mesh import export

        def frames(source, start, duration, sink):
            for i in range(10):
                face = np.full((478, 2), 32.0 + i)
                sink(np.zeros((64, 96, 3), np.uint8), [face])

        with tempfile.TemporaryDirectory() as folder:
            for extension, count in (("mp4", 10), ("gif", 5)):
                target = Path(folder) / ("mesh test." + extension)
                with patch("export_mesh.render", frames):
                    export("unused", target, 1, .4, .85)
                streams = json.loads(subprocess.check_output(
                    ["ffprobe", "-v", "error", "-show_streams", "-of", "json", target]))["streams"]
                self.assertEqual([s["codec_type"] for s in streams], ["video"])
                self.assertEqual(int(streams[0]["nb_frames"]), count)
                self.assertAlmostEqual(float(streams[0]["duration"]), .4)
                before = target.read_bytes()
                with patch("export_mesh.render"), self.assertRaises(RuntimeError):
                    export("unused", target, 0, 1, .85)
                self.assertEqual(target.read_bytes(), before)
                with self.assertRaises(ValueError):
                    export(target, target, 0, 1, .85)
