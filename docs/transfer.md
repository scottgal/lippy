# Does mesh alignment help on new interviews?

The 40 NASA excerpts in the [alignment pilot](part-2-experiments.md) came from four recordings. NISAR accounted for 46 of the 54 fewer edits. To check the result before changing any more settings, we fixed three methods and a caption-window selection rule, then applied them to six other NASA interviews.

## First run

![Per-speaker word error rates. Five of the six speakers improve under mesh alignment.](transfer.svg)

| Recording | Reference words | Detector edits | Automatic edits | Flow edits |
|---|---:|---:|---:|---:|
| Prykull | 96 | 37 | 36 | 36 |
| Douglas-Bradshaw | 83 | 26 | 27 | 28 |
| Denevi | 105 | 25 | 17 | 19 |
| Petro | 102 | 34 | 25 | 27 |
| Young | 79 | 26 | 24 | 26 |
| Viall | 72 | 48 | 36 | 35 |
| **Total** | **537** | **196** | **165** | **171** |

[Scores for every excerpt](transfer.csv). All methods returned words in 16 of 18 windows. Automatic alignment lowered pooled word error rate from 36.5% to 30.7%. It improved five interviews and made one additional error on Douglas-Bradshaw. Removing each recording in turn left a reduction of 4.09 to 7.56 percentage points. Optical flow raised the full-rate mesh result to 31.8% WER.

The observed reduction was 5.77 percentage points. A paired percentile bootstrap resampling whole interviews gives a 95% interval of 1.71 to 10.29 points. Drawing whole events instead gives 1.79 to 8.99. These are sensitivity checks with only six recordings and three events. Read them alongside the individual results. Six interviews cannot establish performance on arbitrary footage. The script enumerates all ordered resamples, recomputing the pooled edit rate each time.

## Scope and selection

| NASA SVS event | Two separately recorded interviews |
|---|---|
| [Lucy launch](https://svs.gsfc.nasa.gov/13950/) | Cory Prykull and Donya Douglas-Bradshaw |
| [2022 lunar eclipse](https://svs.gsfc.nasa.gov/14151/) | Brett Denevi and Noah Petro |
| [2024 solar eclipse](https://svs.gsfc.nasa.gov/14551/) | Alex Young and Nicholeen Viall |

These speakers were outside the Lippy development pilot. All six still come from NASA interview productions. We cannot establish whether an upstream pretrained model has seen a recording. Once these results are used to tune anything, retire this cohort from independent evaluation.

Group consecutive caption cues until a gap exceeds one second or the group would exceed 12 seconds. Drop empty slate cues. Keep groups lasting 5–12 seconds. Select the groups nearest 20%, 50% and 80% of each ordered list, using rounded zero-based indices. Require three non-overlapping windows per interview. Never select by face visibility, recognition quality or words of interest.

Prepare silent 960-pixel-wide excerpts, then normalise to 25 fps. Compare the same three paths on each excerpt, rotating their execution order. Reuse inference only for identical centre-crop bytes within an excerpt.

- **Detector** uses BlazeFace alone.
- **Automatic** is the primary comparison. Use the full-rate face mesh when consistent with the detector, otherwise use detector alignment.
- **Flow** is exploratory. Fit alternate frames and track landmarks into the real intervening images using Lucas–Kanade optical flow. Fall back to linear midpoints for unreliable tracks.

All three use the same 88 × 88 centre crop and visual-only greedy decoder. This isolates alignment. It omits the player’s visibility routing, three-crop review, speaker assignment and language model. Captions supply timing boundaries and an imperfect scoring reference. Abstentions count as deleting every reference word. The comparison measures literal agreement with the published captions.

## Reproduce locally

From the project root with the Python environment, visual models and FFmpeg installed, run the following in order. Only the first step downloads media. The remaining steps run locally.

```bash
.venv/bin/python research/transfer_sources.py
.venv/bin/python research/transfer_trial.py prepare
.venv/bin/python research/transfer_trial.py predict
.venv/bin/python research/transfer_trial.py score > data/transfer/scores.csv
.venv/bin/python research/paired_report.py data/transfer/scores.csv
.venv/bin/python research/source_check.py data/transfer/scores.csv baseline automatic
```

Preparation records the boundaries and hashes of the clips and captions. Prediction checks video hashes and writes a new local results file without opening the captions. Scoring requires all 18 selections in order, matching hashes and every method. For a repeat, archive the original data/transfer directory before starting. Raw media and prediction text stay out of the repository.

Recorded SHA-256 prefixes for the initial run were `5028d50308ee` for lipread.py, `620764b943d5` for face_mesh.py, `a840a3eb810d` for flow_alignment.py, `d6813e131416` for alignment_trial.py, `da02d72ee472` for the ONNX recogniser and `64184e229b26` for the face landmarker.

## What happens when a track drops out?

The primary comparison feeds each excerpt to the reader as a single piece. The player can split the same film into separate visible stretches. We investigated this **after** inspecting the 18 scores, so treat the rest as development work.

The original player visibility pass recovered 28 words on Prykull’s first clip and 11 on Viall’s final clip. The latter cuts from the interview to images of the Sun. It also rejected all three Petro excerpts. On a diagnostic sample of 21 frames of Petro’s last clip, the independent mouth detector passed all 21, yet the visibility model reported fewer than 15 of 20 lip points visible on every one. Refitting the mouth detector on a padded face crop passed those same 21. Repeating a detector that already passed would fix nothing.

**Two distinct timescales matter.**

- At 25 fps, estimate the four alignment anchors between two reliable meshes when the landmarker misses one or two frames. Reject an end gap, multiple faces, a larger gap, excessive movement or disagreement with the detector. The video still supplies the pixels throughout. A rejected mesh falls back to the existing detector alignment when available.
- At 5 Hz, consider an isolated uncertain landmark score only when the independent mouth box is present and the head faces forward. The box must agree with the interpolated centre and width from two frontal neighbours. Require matching face vectors, no detected cut and no two-person selection. Retain the uncertain observation label. A run of failures remains a gap.

### Can we measure how far off the interpolation is?

On each interview’s middle clip, hide one or two observations every ten frames starting at index five. Only score sites with a measured mesh at every position before removal. Compare interpolated and original mouth centres in 960-pixel-wide source coordinates. This is a measurement against the tracker itself. Natural failures can be harder, and the tracked centre is not anatomical ground truth.

The rule accepted 119 of 147 single-frame gaps and 112 of 146 two-frame gaps. Single-frame median errors ranged from 0.28 to 1.18 pixels per interview. Two-frame medians ranged from 0.41 to 1.68 pixels. There were only two accepted two-frame gaps on Young, so keep [the counts and tails](mesh-gaps.csv) beside the medians. In particular, the 95th percentile for two frames on Prykull was 4.83 pixels.

```bash
.venv/bin/python research/mesh_gap_trial.py
.venv/bin/python research/transfer_visibility.py predict
.venv/bin/python research/transfer_visibility.py score >data/transfer/confirmed.csv
.venv/bin/python research/source_check.py data/transfer/confirmed.csv automatic adaptive
.venv/bin/python research/transfer_controls.py
```

Prediction creates `data/transfer/confirmed.jsonl` exclusively. Archive it before repeating prediction. The visibility run measures the player’s visual worker without optional language review. Store it separately from [the original visibility pass](transfer-visibility.csv). The [initial alignment scores](transfer.csv) predate missing-landmark interpolation. New runs use the current code.

### What changed in the subtitles?

Across the 537 reference words the original visibility pass made 254 edits (47.3% WER). The [short-gap version](transfer-bridge.csv) made 247 (46.0%). Two Denevi excerpts accounted for all seven saved edits. No other excerpt changed its edit count. All three Petro excerpts still returned no words. Both versions produced text for 15 of 18 excerpts. This is exploratory, using the same footage that revealed the problem.

The alignment-only comparison made 165 edits (30.7%) on these clips. Visibility routing can still discard useful stretches, and clip splitting also changes the encoder context and re-encoding. Don't attribute all 82 excess edits to one model.

### When the models disagree

Petro had no reliable neighbours to bridge. Could we check each disputed observation using the pixels already there? For a single frontal face with a detected mouth and a weak landmark vote, fit a fresh MediaPipe mesh on the padded head crop. Image mode prevents tracking state carrying over from a previous crop. Require exactly one mesh. Map its lip points back to the frame and compare them with the independent mouth box.

The corner span must be between half and 1.5 times the box width, and the centre must fall within a quarter of that width of the box centre. In a central patch 65% of the span wide and 22% high, require at least 12 grey levels between the 10th and 90th percentiles. This rejects flat masks even when the mesh predicts plausible lips behind them. These are experimental thresholds. A patterned covering could still pass. The usual speaker, cut and minimum duration checks still apply.

| Visual worker | Clips returning words | Edits / caption words | WER |
|---|---:|---:|---:|
| [Short gaps](transfer-bridge.csv) | 15/18 | 247/537 | 46.0% |
| [With a second check](transfer-confirmed.csv) | 18/18 | 145/537 | 27.0% |

Compare the `adaptive` columns. Eight clips improved, ten had unchanged edit counts and none got worse. Petro accounted for 75 of 102 saved edits. Excluding Petro, edits fell from 145 to 118 across 435 words (33.3% to 27.1%). We used these recordings to diagnose the failure. Test on unseen speakers and sources before treating this as an estimate of general performance.

On Petro’s third excerpt a solid mask over the mouth throughout yielded zero words. Covering seconds 3–6 yielded 20 words in two regions, frames [0, 75) and [150, 225) at 25 fps. The control requires speech on both sides and rejects any overlap. The fully masked Roman interview, carriage footage and two cartoon controls also yielded zero words. Both cartoons failed at face detection, so they tell us nothing about the mesh’s ability to reject obstructions.

[The frozen follow-up on six new interviews](visibility-holdout.md) recovered one more previously rejected speaker.
