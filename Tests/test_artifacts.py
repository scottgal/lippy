import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np

import jepa_trial as trial
from artifacts import atomic, save_arrays


class ArtifactTests(unittest.TestCase):
    def test_jepa_requires_same_input_model_and_valid_output(self):
        with TemporaryDirectory() as d, patch.object(trial, 'DEST', Path(d)), patch.object(trial, 'OUT', Path(d)/'v2'):
            src = Path(d)/'speaker.npz'
            dest = trial.OUT/'speaker-0.npz'
            cfg = dict(model='one')
            np.savez(src, np.zeros((30,88,88), np.uint8))
            inputs = dict(trial.inputs('speaker', cfg), region=0)
            data = dict(idx=trial.gaps(30))
            for key in ('clean','pixels','grey'):
                data[key] = np.zeros((30,768), np.float32)
                data[key+'_ids'] = np.zeros(30, int)
            save_arrays(dest, inputs, **data)
            self.assertEqual(len(list(trial.load_parts('speaker',cfg))), 1)
            with self.assertRaisesRegex(ValueError, 'stale'):
                list(trial.load_parts('speaker',dict(model='two')))
            save_arrays(dest, inputs, **dict(data, grey=data['grey'][:-1]))
            with self.assertRaisesRegex(ValueError, 'Invalid cached region'):
                list(trial.load_parts('speaker',cfg))
            save_arrays(dest, inputs, **data)
            dest.write_bytes(b'broken')
            with self.assertRaisesRegex(ValueError, 'stale'):
                list(trial.load_parts('speaker',cfg))
            save_arrays(dest, inputs, **data)
            for size in (30,110):
                np.savez(src, np.ones((size,88,88), np.uint8))
                with self.assertRaisesRegex(ValueError, 'stale'):
                    list(trial.load_parts('speaker',cfg))

    def test_interrupted_write_preserves_previous_result(self):
        with TemporaryDirectory() as d:
            dest = Path(d)/'results'
            dest.write_bytes(b'ok')
            with self.assertRaises(RuntimeError), atomic(dest) as stream:
                stream.write(b'partial')
                raise RuntimeError()
            self.assertEqual(dest.read_bytes(), b'ok')
            self.assertEqual(list(Path(d).iterdir()), [dest])

    def test_pilot_replay_requires_same_video_and_unambiguous_captions(self):
        from artifacts import pilot_inputs, pilot_scores
        from metrics_visual import pilot_reference
        with TemporaryDirectory() as d, patch('artifacts.visual_pipeline', return_value={}):
            root = Path(d)
            video = root/'data/visual-pilot/speaker.mp4'
            video.parent.mkdir(parents=True)
            video.write_bytes(b'first')
            cache = root/'data/decoder/v2/speaker.npz'
            save_arrays(cache, pilot_inputs(video), centre=np.arange(2))
            with pilot_scores(cache) as scores:
                self.assertEqual(scores['centre'].tolist(), [0, 1])
            video.write_bytes(b'other')
            with self.assertRaisesRegex(ValueError, 'stale'):
                pilot_scores(cache)
            for name in ('samples', 'corpus'):
                path = root/'data'/name/'references/speaker.txt'
                path.parent.mkdir(parents=True)
                path.write_text('One.')
            self.assertEqual(pilot_reference(root, 'speaker'), ['one'])
            path.write_text('two')
            with self.assertRaisesRegex(ValueError, 'Conflicting'):
                pilot_reference(root, 'speaker')

    def test_expanding_options_preserves_visual_scores_but_retiming_does_not(self):
        from candidate_trial import score_inputs
        row = dict(selection=dict(clip='example'), entries=[dict(Word='IN', Frame=2, Options=['IN'])])
        with patch('candidate_trial.visual_pipeline', return_value={}):
            stamp = score_inputs(row)
            row['entries'][0]['Options'].append('ON')
            self.assertEqual(stamp, score_inputs(row))
            row['entries'][0]['Frame'] += 1
            self.assertNotEqual(stamp, score_inputs(row))

    def test_selection_checks_metadata_even_with_matching_filenames(self):
        from artifacts import selection
        manifest = [dict(recording='a',clip=f'a-{i}',window=i,event=42) for i in range(3)]
        self.assertEqual(selection(manifest,{'a':(42,)}), ['a-0','a-1','a-2'])
        manifest[-1]['window'] = 0
        with self.assertRaises(ValueError):
            selection(manifest,{'a':(42,)})
