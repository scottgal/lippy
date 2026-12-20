import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np

from lipread import frames
from visual_review import adaptive
from visibility import Visibility


class ClockTests(unittest.TestCase):
    def test_visibility_and_decoder_receive_the_same_ffmpeg_frames(self):
        with tempfile.TemporaryDirectory() as folder:
            for fps in (5, 10, 15, 25, 30, 60):
                with self.subTest(fps=fps):
                    path = Path(folder)/'numbered.mp4'
                    src = np.arange(2*fps,dtype=np.uint8)*2
                    subprocess.run(['ffmpeg','-v','error','-y','-f','rawvideo','-pixel_format','gray',
                                    '-s','32x32','-r',str(fps),'-i','-','-crf','0',path],
                                   input=np.repeat(src,1024).tobytes(),check=True)
                    expected = subprocess.check_output(['ffmpeg','-v','error','-i',path,'-vf','fps=25',
                        '-f','rawvideo','-pix_fmt','bgr24','-'])[::32*32*3]
                    scanner = Visibility.__new__(Visibility)
                    scan = []
                    def observe(frame, focus, previous):
                        scan.append(frame[0,0,0])
                        return [({'State':'front'},None)]
                    scanner.observe = observe
                    reader = Mock(visibility=scanner)
                    decoded = []
                    def evidence(_, video, **kwargs):
                        decoded.extend(f[0,0,0] for f in frames(video))
                        return [],None
                    with patch('visual_review.evidence',side_effect=evidence):
                        adaptive(reader,path,None)
                    self.assertEqual(len(decoded),50)
                    self.assertEqual(scan,decoded[::5])
                    np.testing.assert_allclose(decoded,list(expected),atol=2)
