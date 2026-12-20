# How much speech did the decoder throw away?

On the first Jackson excerpt, both greedy CTC runs ended with *wave lengthng*. The same compact encoder with Auto-AVSR’s attention decoder gave *wave length*. Changing precision alone left the pooled error count unchanged.

## Same pixels, four readings

Use the same 18 silent NASA excerpts, six speakers and 499 publisher-caption words as the [visibility comparison](visibility-holdout.md). Replay verified the greedy token path and player word entries against the cached run before scoring. All methods saw the same 22 centre-crop sequences at 88 × 88 and 25 Hz. No audio, external language model, prompts or caption text entered prediction.

| Encoder | Decoder | Edits | WER |
|---|---|---:|---:|
| Current quantised export | Greedy CTC | 118 | 23.65% |
| Full precision | Greedy CTC | 118 | 23.65% |
| Current quantised export | Joint | 94 | 18.84% |
| Full precision | Joint | 93 | 18.64% |

The [per-clip results](attention.csv) include all guesses before display filtering. With the compact encoder, joint decoding helped 11 clips, hurt two and left five edit counts unchanged. Each speaker improved in aggregate. The paired change was −4.81 percentage points, with a 95% percentile interval from −7.37 to −2.40 resampling whole interviews. Removing any one speaker left a gain of 3.82 to 5.60 points. These are repeatedly used development recordings, so the interval does not account for model selection. Test on fresh sources before shipping.

The [current export](https://huggingface.co/eschmechel/auto-avsr-lrs3-vsr-int8-onnx) quantises different operations differently. We exposed its final encoder activations in memory. Both joint runs used the same full-precision CTC projection and six-layer attention decoder, with beam width four, CTC weight 0.3 and attention weight 0.7 from the [checkpoint configuration](https://huggingface.co/Amanvir/LRS3_V_WER19.1/blob/main/model.json). The greedy comparison also changes runtime and export implementation. It cannot isolate rounding alone.

On the M5 using four CPU threads, median compact encoder plus greedy time was 0.88 seconds per excerpt. Joint decoding added a median 1.36 seconds. The combined median was 2.30 seconds. These exploratory timings exclude cropping, visibility analysis and model loading. Other jobs ran concurrently. The lab loaded the full checkpoint. Its attention tensors alone occupy about 258 MB and its CTC head another 16 MB. The player still ships the original reader.

## How many words can a frozen face say?

Bypass the player’s visibility checks to isolate the decoder. Take the middle 100 frames of the longest region from the middle excerpt of each interview. Freeze the middle frame, shuffle all frames, or hold frame 49 through the second half.

| Four-second input | Greedy words | Joint words | Guarded joint words |
|---|---:|---:|---:|
| Six frozen mouths | 0 | 83 | 0 |
| Six shuffled sequences | 0 | 60 | 0 |

The joint decoder produced words on every disrupted sequence. This prompted a lab guard. Split at runs of at least 12 identical frames, keeping the first copy. Discard fragments shorter than 12 frames. Require nonempty greedy CTC before invoking attention on each surviving fragment. In the [partial freezes](attention-controls.csv), all six clips produced words only in frames 0–49. None of the 22 original regions split or had empty CTC, so the guard preserves the measured result.

The guard was designed after seeing these failures. Motion, near-duplicates, compression noise or an obstruction can defeat it. A nonempty CTC transcript does not validate individual attention words. Caption timing, crop agreement and confidence for newly decoded words still need separate validation.

## Reproduce

The weights are restricted to non-commercial research. Use the [candidate trial](candidates.md) cache and an existing visual environment with PyTorch. The downloader stores the pinned [upstream inference code](https://huggingface.co/spaces/mpc001/auto_avsr/tree/b3d8e4f97e3ea2edc82fc447cfd499c051895ca5), token table and model under the ignored data directory. Archive existing predictions before repeating.

```bash
.venv/bin/python research/attention_sources.py
.venv/bin/python -m pip install --target data/attention/lib --no-deps six==1.17.0 onnx==1.24.0 ml_dtypes==0.7.0
.venv/bin/python research/attention_trial.py collect
PYTHONPATH=data/attention/src:data/attention/lib .venv/bin/python research/attention_trial.py predict
.venv/bin/python research/attention_trial.py score
PYTHONPATH=data/attention/src:data/attention/lib .venv/bin/python research/attention_controls.py
```
