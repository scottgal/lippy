# Getting Lippy, Part 2 experiment notebook

## Where did the P come from?

Use the Roman interview from Part 1. On the same clear control, the old detector gives “back” and the mesh gives “back”. Shrink the stabilised mesh patch to 32 × 32, enlarge it and the model gives “pack”. Make the same change with detector alignment and it still gives “back”. No new observation of the speaker was made.

| Patch side | Detector edits | Mesh edits | Mesh reading |
|---:|---:|---:|---|
| 96 | 9 | 5 | in the edge … back this thing up |
| 64 | 9 | 6 | on the edge … back this thing up |
| 32 | 9 | 4 | on the edge … pack this thing up |
| 16 | 19 | 9 | to the edge … balance it up |
| 8 | 26 | 24 | to the angel … the down of the world of Christ |

Each row uses the same 32 caption words. The eight-pixel mesh version still produces 30 words despite 24 edits. There was no LLM pass. The numbers refer to the **whole aligned square**, including surrounding skin. We have yet to measure a controlled sweep of actual lip widths before detection.

Use the re-encoded 9.43 s control in `data/adaptive/clear.mp4`. The similarly named pilot clip has different compression and yields different words. Hold alignment fixed within each column, area-downsample from 96, bicubic back to 96 and decode the central 88 pixels at 25 fps. No resizing at 96. This tests a change in sampling after alignment. It cannot establish that bicubic interpolation restored information. Compare enlargers on identical reduced inputs before claiming a benefit.

## A missing observation is different from a missing frame

[The six-speaker gap trial](transfer.md#what-happens-when-a-track-drops-out) deliberately hides tracked landmarks on real frames. At 25 fps we can usually estimate the mouth centre across one or two missing measurements when the detector agrees. The original pixels still contain the speech. Deleting the video frames themselves would remove the evidence, so keep that as a separate future trial.

What if the tracker rejects an entire interview? On Petro there were no reliable neighbours to interpolate between. [Fitting a fresh mesh to the head crop](transfer.md#when-the-models-disagree) recovered all three excerpts. Covering the mouth for three seconds split the subtitles exactly around the mask. Try a patterned obstruction next to see whether texture fools the check.

[Six new speakers](visibility-holdout.md) gave a much better headline number and a more interesting explanation. Every one of the 71 saved edits came from Jonathan Gardner. The other 15 transcripts were identical. We got better at deciding when to let the reader have a go.

## The cartoon that wouldn't talk

[Disney+ Simpsons GIF](https://giphy.com/gifs/disneyplus-the-simpsons-disney-nJL8W5glu3o8PRC6ys) at 480 × 270. Eight of eight visibility samples lost the head. The ordinary reader also failed to align it. The ConsoleImage Wiggum block-rendered loop lost all ten samples. Both gave zero words. The latter already has several transformations applied and has no verified speech reference.

The first GIF has a printed “D’oh!” at the bottom. For a separate diagnostic, bypass detection and track a 72 × 72 mouth box by hand through the 25 GIF frames. Exclude the caption. Sampling with the original durations produced 38 inputs to the decoder. It returned an empty string. This short interjection, profile, hand crop and drawing style all confound the result. No cartoon WER.

At the same 480 × 270 frame size the NASA clip passed 48 of 48 visibility checks and produced 30 words. A big drawing can have plenty of pixels and still fail before transcription. Use the NASA sweep for the actual resolution claim. Link the GIF source. No source media is checked in.

## How much work does alignment earn?

The player already had a dense MediaPipe mesh. The default reader now uses eye centres, nose and mouth centre to align the original pixels. BlazeFace provides the initial track and fallback. YuNet is a separate diagnostic. Its two mouth corners gave median absolute frame-to-frame changes in mouth width divided by eye distance of 0.00459 clear and 0.00464 fully covered across 226 frames each. The corner estimates moved even when the mouth was hidden.

| Centre-crop method | First 20, 493 words | Next 20, 524 words | Total edits |
|---|---:|---:|---:|
| Detector | 257 | 173 | 430 |
| Full-rate mesh with fallback | 243 | 133 | 376 |
| Mesh every other frame, linear midpoint | 243 | 140 | 383 |
| Padded face crop then full mesh | 244 | 145 | 389 |
| Padded face crop then alternate mesh | 244 | 140 | 384 |
| Alternate mesh with optical flow | 241 | 137 | 378 |

A missing transcript counts as deleting every reference word. Each row produced words on 14 and 17 clips respectively. The two sets use different excerpts from the same four NASA sources. Both have been used for development. The second set reversed the apparent flow advantage. Keep the full-rate default. These figures are descriptive and do not establish significance or accuracy on new speakers.

- On the first 20, requiring a mesh throughout without fallback produced crops for 12 and cost 260 edits. Among the 12 both could process, detector and mesh made 90 and 73 edits respectively in 306 words. Checking the track against the detector also rejected a suspect mesh on roman-004. Keep the denominator visible.
- In the face-first trial take a fixed region around the track of the nose with a margin of 2.1 times the 90th percentile eye distance. Restore the landmarks to source coordinates before the final warp. A mouth alone gives the face model no eyes or nose.
- For skipped observations keep the real intervening picture. Track four anchors into it from both sides with [pyramidal Lucas–Kanade](https://docs.opencv.org/4.x/d4/dee/tutorial_optical_flow.html). Reject inconsistent estimates per point and revert to the linear midpoint. This interpolates positions. Creating synthetic video frames for low frame rates is a different experiment.
- On the fully masked clip the optical flow path returned no words. With three seconds covered the ungated reader still inserted “out” by the boundary. The default visibility pass excluded the interval. Measure timing in isolation before quoting a speedup. Some experimental runs overlapped.

## Reproduce locally

Use the local Python environment, FFmpeg, the visual models, the prepared pilot, decoder clips and Roman control. The benchmark writes per-clip results as JSON lines and totals to stderr. See [paired errors](part-2-alignment.csv) for the individual clips.

```bash
.venv/bin/python research/alignment_trial.py data/visual-pilot/{dart,nisar,roman,webb}-*.mp4
.venv/bin/python research/alignment_trial.py data/decoder/{dart,nisar,roman,webb}-*.mp4
.venv/bin/python research/resolution_trial.py data/cartoon/homer.gif ../mostlylucid.consoleimage/samples/wiggum_loop.gif
.venv/bin/python research/cartoon_control.py data/cartoon/homer.gif
```

The [hand-crop script](../research/cartoon_control.py) checks the exact GIF hash. The resolution script can run without the two GIF arguments. Keep the size experiment separate from the visibility checks and from any later neural restoration experiment.

## Does the result depend on one recording?

[Follow-up on six other speakers](transfer.md). Keep that study separate from these development numbers. The primary score is the change from detector to mesh on the same windows.

All 40 excerpts are development data, including the so-called additional set. Their captions have already informed decisions. Count each recording once when checking sensitivity. Removing a source from a score after tuning does not make the other sources independent validation.

| Source | Caption words | Detector edits | Mesh + fallback | Saved |
|---|---:|---:|---:|---:|
| DART | 282 | 168 | 162 | 6 |
| NISAR | 214 | 114 | 68 | 46 |
| Roman | 284 | 51 | 44 | 7 |
| Webb | 237 | 97 | 102 | −5 |

Removing Roman leaves a gain of 47 edits in 733 words. Removing NISAR leaves just eight in 803. Don't sell a general five-point improvement. A real benchmark must reserve unseen recordings and speakers before selecting the method, publish the failures as well as WER, and keep the model, cropping, routing and scoring fixed until all predictions are committed.

```bash
.venv/bin/python research/source_check.py docs/part-2-alignment.csv detector automatic
```

## Measuring the mouth itself

Follow-up to the square patch sweep. Fit a mesh once at full resolution and measure the distance between mouth corners 61 and 291 before and after applying each alignment matrix. For each target, pick one reduced square side for the entire clip by rounding 96 × target / median aligned lip width. A 46.22 px mouth on Roman-000 requires a 66 px patch to reach 31.78 px. An 8 px mouth requires a 17 px patch. That explains why the earlier 8 × 8 result is much worse.

The unit is approximate median lip width **after alignment and before enlargement**. This isolates resampling. Lippy has the benefit of clean landmarks here, which it would lack in a genuine distant recording. Require one face throughout and at least 32 px median width before and after alignment. Eleven clips failed tracking. The remaining 29 contributed 776 words. Use [all 40 rows, including exclusions](part-2-width.csv).

| Median mouth width | Linear edits | Bicubic edits | Bicubic + unsharp mask edits |
|---|---:|---:|---:|
| Native | 152 | 152 | 152 |
| 32 px | 160 | 154 | 157 |
| 16 px | 171 | 167 | 169 |
| 8 px | 235 | 233 | 232 |

For each size the three paths share identical area-downsampled pixels. The unsharp mask adds 75% of the difference from a Gaussian blur (5 × 5, sigma 1). All use the same central 88 × 88 decoder input. At 16 px bicubic improves Roman by three edits and hurts Webb by seventeen. No new default follows from a lucky P.

To reproduce, start with the two groups of silent clips from the alignment experiment. Prepare each once using the same FFmpeg settings as alignment_trial.py (25 fps, CRF 12, video only, maximum width 1280). Preserve the original IDs. Run the two stages separately.

```bash
.venv/bin/python research/width_trial.py data/alignment/*-0*.mp4 data/width/additional/*-0*.mp4 >data/width/predictions.jsonl
.venv/bin/python research/width_trial.py --score <data/width/predictions.jsonl >data/width/scores.jsonl
```

## Where did the right word go?

[Replaying the CTC scores](candidates.md) doubled the number of fixable positions on the newer clips from seven to fourteen. The visual transcript still beat both language reviews. Keep candidate generation and candidate selection separate in the article.

[Scoring the whole visible stretch](sentence-scores.md) changed *in* to *on* with Llama 3.2 1B. The newer interviews saved just three edits across 499 caption words. The interview-level interval includes no gain.

[Shuffle the mouth frames](multimodal-review.md). Qwen3.5 0.8B changed nine word selections when given mouth images. Shuffling the frames changed none. Seeing an image and using motion are separate questions.

[Native slow-motion video](native-video.md) changed one of 54 final choices when shuffled. The entire apparent gain came from *events* versus *effects* in one interview.

[Testing the phoneme stage](phoneme-trial.md) changed ten decisions when we shuffled the video. Ordered frames still did worse than a frozen face. Sensitivity to motion alone does not establish recognition accuracy.

## How many words can a frozen face say?

[Restoring Auto-AVSR’s attention decoder](attention.md) saved 24 edits with the same compact encoder. It also produced 83 words from six frozen mouths. Keep both numbers together.
