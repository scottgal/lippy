# Does the second visibility check travel?

The [development result](transfer.md#when-the-models-disagree) saved 102 edits, 75 on Petro alone. We froze the visual worker and took six further speakers from six different NASA events. All six interviews are from the same publisher. This tests new people and recordings within one production style.

## First result

**The second check recovered a whole interview.** The baseline returned nothing on all three Gardner excerpts. The second check produced 103 words against 97 caption words, with 26 edits (26.8% WER). The other 15 transcripts were identical character for character.

| NASA interview | Caption words | Baseline edits | Second check edits |
|---|---:|---:|---:|
| [Glenn Jackson](https://svs.gsfc.nasa.gov/13867/) | 84 | 10 | 10 |
| [Jeff Masek](https://svs.gsfc.nasa.gov/13920/) | 88 | 12 | 12 |
| [Bill Nelson](https://svs.gsfc.nasa.gov/13943/) | 60 | 15 | 15 |
| [Jonathan Gardner](https://svs.gsfc.nasa.gov/14044/) | 97 | 97 | 26 |
| [Kevin Fryar](https://svs.gsfc.nasa.gov/14084/) | 90 | 24 | 24 |
| [Lesley Ott](https://svs.gsfc.nasa.gov/14119/) | 80 | 31 | 31 |
| **All** | **499** | **189** | **118** |

Coverage rose from 15 to 18 clips and WER fell from 37.9% to 23.6%. The paired change was −14.23 percentage points, with a 95% bootstrap interval of −40.73 to 0.00. Dropping Gardner leaves both versions at 92 edits in 402 words (22.9%). Dropping any other interview leaves an improvement of 16.17–17.36 points.

The failure seen on Petro recurred on a new speaker. The evidence supports keeping the check for false rejections. It gives no evidence of better word choices on clips already being read. The frequency of these failures outside NASA interviews remains unknown. Keep these scores frozen if using Gardner to investigate the cause.

## Design

- Use the existing selection rule. Group adjacent captions into windows of 5–12 seconds and take the windows nearest 20%, 50% and 80% of the eligible list. Keep all 18, including cuts, poor views and abstentions.
- Prepare each clip once. FFprobe verified a single 960-pixel-wide video stream in each file, totalling 196 seconds. No audio or embedded subtitle streams. The prediction step checks video hashes and never opens the caption files.
- Run the same player worker twice in separate processes. Both use short-gap interpolation. In the baseline, the second mesh check always returns false. The candidate uses the normal player code. Clear speaker prototypes between clips. No language review.
- Score against the publisher captions after both runs finish. The primary measure is the change in total word edits divided by total reference words. A silent answer loses every reference word. Captions can paraphrase speech, and timing errors can affect the edges of a clip.
- Resample whole interviews together across both runs for a paired 95% percentile interval. Each interview is a different speaker and event. With six groups there are only 46,656 ordered resamples. Also drop each interview in turn to check whether a single one drives the result.

## Reproduce

With the visual models installed, run from the repository root. Archive any previous `data/holdout` directory first. The two prediction commands can run concurrently.

```bash
.venv/bin/python research/visibility_holdout.py prepare
.venv/bin/python research/visibility_holdout.py bridge
.venv/bin/python research/visibility_holdout.py confirmed
.venv/bin/python research/visibility_holdout.py score >data/holdout/scores.csv
.venv/bin/python research/source_check.py data/holdout/scores.csv bridge confirmed
```

[Run fingerprints](visibility-holdout.sha256) cover the worker, models and selection manifest. Re-encoding with another FFmpeg build can change the manifest's video hashes. The [clip scores](visibility-holdout.csv) include the original time boundaries. Video and transcript text stay local.
