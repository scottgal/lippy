# Do phonemes help choose a word?

The [VALLR paper](https://arxiv.org/abs/2503.21408) separates predicting speech sounds from turning them into English. We tested a narrower question. Can its visual network resolve disagreements between alternatives the existing reader already produced?

Use only the [published V1 visual checkpoint and architecture](https://github.com/MarshallT-99/VALLR/tree/9793489136bc00293242a5410def05ba2806e16f). No second-stage language model. These are results for a constrained reranker using Lippy’s own crops and approximate timings. They do not measure standalone VALLR transcription accuracy or reproduce LRS3.

## First run

The [18 silent clips](visibility-holdout.md) contain 499 publisher-caption words. Keep the [54 previously selected disputed positions](multimodal-review.md). For one position there was no reliable face crop. Of the other 53, sixteen had at least one option missing from the pronunciation dictionary and three had a pronunciation too long for the available CTC steps. Keep the original word whenever we cannot fairly compare every option. All 499 reference words still count.

| Input | Edits | Changes that helped | Hurt | Tied |
|---|---:|---:|---:|---:|
| Original visual transcript | 118 | — | — | — |
| Ordered | 122 | 3 | 7 | 7 |
| Shuffled | 121 | 5 | 8 | 5 |
| Frozen | 118 | 5 | 5 | 4 |

[Per-clip results](phoneme-trial.csv) count each change individually and score the complete transcript separately. Shuffling changed ten decisions and freezing changed eight. The model responds to motion, but the ordered sequence failed to beat either control. Eleven of seventeen ordered substitutions used fewer phonemes than the original word. The model has only eight output steps. Pronunciation length and errors in the approximate word boundaries could both matter.

## Timing sensitivity

After seeing the first result we moved each extraction window by four frames (160 ms) in either direction. The [earlier window](phoneme-shift-4.csv) produced 123 edits on 34 comparable positions and the [later window](phoneme-shift4.csv) produced 122 on 35. Both counts are for the full 499-word transcript. This tests a uniform offset, not word-specific timing errors. Keep the visual reader alone in playback.

## Method

1. Use the 25 fps silent stream. Take sixteen consecutive frames from five before the first CTC token through ten after. Shift the window inside the visible interval at a boundary. Require one detected face on at least thirteen frames and reject ambiguous windows.
2. Use median eye and nose positions for a fixed, roll-corrected 224 × 224 RGB crop across the window. This differs from the upstream face cropper. For controls, apply one fixed permutation or repeat the ninth frame. No audio is decoded.
3. Run VideoMAE, the temporal convolutions, adapter and 40-class CTC head. The [upstream forward pass](https://github.com/MarshallT-99/VALLR/blob/9793489136bc00293242a5410def05ba2806e16f/Models/VALLR.py) uses only the classifier from Wav2Vec2. Load that classifier directly and skip the unused encoder. Median warm ordered inference on the Apple M5 was 120 ms per window, excluding crop extraction.
4. Take the first CMUdict pronunciation and remove stress digits, following the [training dataset code](https://github.com/MarshallT-99/VALLR/blob/9793489136bc00293242a5410def05ba2806e16f/Data/dataset.py). Sum CTC paths for each possible pronunciation. Require a unique winner with at least three times the original likelihood. This is an experimental decision rule. The score is not calibrated confidence.
5. Save decisions before opening the reference captions. These interviews have already been used for development.

## Reproduce

Start from the [candidate experiments](candidates.md) with PyTorch installed (tested with 2.16.0 on MPS). Download the [research checkpoint linked by the authors](https://drive.google.com/file/d/14u7MRTxXL1psHMnlssw_Drq-zRMGC7zD/view) as `data/phoneme/weights.pth`. The experiment checks the SHA-256 and loads tensors only. Keep the model and Python dependencies out of the app. Archive prior predictions and decisions before rerunning.

```bash
.venv/bin/python -m pip install --target data/phoneme/lib transformers==4.46.3 cmudict==1.1.3
for shift in 0 -4 4; do
    .venv/bin/python research/phoneme_trial.py prepare --shift "$shift"
    for step in predict review; do
        PYTHONPATH=data/phoneme/lib .venv/bin/python research/phoneme_trial.py "$step" --shift "$shift"
    done
    .venv/bin/python research/phoneme_trial.py score --shift "$shift"
done
```
