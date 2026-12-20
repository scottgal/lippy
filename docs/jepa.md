# Getting JEPA With It (Part 2.5)

A frozen Auto-AVSR feature prediction experiment inspired by [V-JEPA](https://arxiv.org/abs/2404.08471). This is separate from playback. The predictor is ridge regression. Encoder and decoder remain fixed. It predicts corrections only at the masked positions, from the contextual vectors computed on damaged input.

Use the 18 development clips and 22 cached centre-crop regions from [the attention experiment](attention.md). Reuse its environment, ONNX packages, model and original caption files. The following commands write to `data/jepa/v2`. Keep the .meta files beside each output. Predictions and scores validate the crop, model, token, mask and manifest inputs before reuse.

```sh
export PYTHONPATH=workers:research:scripts:data/attention/lib
.venv/bin/python research/jepa_trial.py collect
.venv/bin/python research/jepa_trial.py predict
.venv/bin/python research/jepa_trial.py score > docs/jepa.csv
.venv/bin/python research/jepa_probe.py
.venv/bin/python research/jepa_extent.py > docs/jepa-extent.csv
```

At 25 fps, mask five frames from zero-based index 18 and every 40 frames thereafter within each region. Leave a visible endpoint either side. Mask after alignment, before encoding. The grey level is 107 out of 255. Split by interview for fitting. All three extracts of the current speaker are excluded. Keep predictions independent of captions. Check that the extracted quantised CTC projection reproduces the full model's token path for each input. The oracle deliberately uses the clean targets, for diagnosis only.

[Clip scores](jepa.csv) include squared error sums over the masked coordinates. Divide the pooled sum by 580 × 768 to get mean squared error. Caption edit totals across 499 words were 118 clean, 149 grey, 183 pixel interpolation, 190 vector interpolation, 152 learned and 147 oracle. [Wider replacements](jepa-extent.csv) count unique rows including real neighbours. These tests do not estimate generalisation to new sources, real lost frames or natural occlusions.

The Jackson example was selected after scoring. On jackson-1 only the isolated gap 138–142 reverses invisible at row 151. The score at this position is a CTC token score, not a calibrated probability of a correct subtitle. The probe also writes paired raw 88 × 88 crops under the ignored data directory.
