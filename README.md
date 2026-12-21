# lippy

> [!WARNING]
> **This is a research tool, not a product.**
>
> I make no guarantees it'll work on your machine, get a single word right or refrain from eating your dog.
>
> Lippy can put words into people's mouths and then read them back in a very convincing voice. Please don't use its output as evidence of what anybody said.

A local Avalonia player for silent lip reading. Open a video and click **Revoice**. Playback starts automatically with synthetic voices. **Play** alone keeps the video silent. No audio is extracted unless you explicitly enable a separate comparison. The optional comparison never supplies audio or Whisper text to the visual reader or its reviewer.

Open the [illustrated user guide](Viewer/Guide/Manual.md) or press **?** or **F1** inside the app. The guide and all 14 screenshots are embedded in the viewer and work offline. **Done** or **Escape** returns to the same clip.

For a wide shot, choose **•••**, pause and click a face to restrict reading to a fixed area. Choose **Clear area** to reset it. This experimental mode cannot identify speakers across cuts. On five development clips from one event it made 78 edits against 102 unverified caption words (76.5% WER). A listener, a masked face and an empty area each produced zero words in three spot checks. Reproduce with `PYTHONPATH=workers .venv/bin/python scripts/focus_trial.py` after preparing the Starmer and Canada samples.

## Download for Mac · Apple Silicon

[Download lippy 0.2.1 for Apple Silicon](https://github.com/scottgal/lippy/releases/download/v0.2.1/lippy-0.2.1-macos-arm64.dmg) · [Release notes](https://github.com/scottgal/lippy/releases/tag/v0.2.1)

Open the disk image and drag **lippy** into **Applications**. This build is ad hoc signed and unnotarized. macOS may block it. Check the SHA-256 against the release notes before opening it.

Upgrading from an earlier release runs setup again in a separate version folder. On first launch, review the [model terms](https://huggingface.co/eschmechel/auto-avsr-lrs3-vsr-int8-onnx) and choose **Install tools** for non-commercial research. Allow 2 GB of free space. Setup downloads Python via uv, pinned Python packages, FFmpeg and FFprobe, VLC, MediaPipe models, visibility and tracking models, Auto-AVSR weights and KittenTTS Micro voices. It checks downloads and sets up a private environment under `~/Library/Application Support/lippy/0.2.1`. Your recordings stay local. You can work offline after setup.

Open a video or animated GIF. Lippy reads it automatically. Choose **Play** for silent captions or **Revoice** to hear supported words in synthetic voices. Start with a well-lit face. You can also export a face mesh as a GIF or MP4. Captions and speaker assignments are experimental and may be wrong. Sample collections, separate audio experiments and Gemma review are available in the source checkout. If setup fails, use **Retry**. The setup log is in the version folder above.

## Build from source on macOS

Install .NET 10, Python 3.11, FFmpeg (including ffprobe) and VLC 3. Review the [visual model terms](https://huggingface.co/eschmechel/auto-avsr-lrs3-vsr-int8-onnx) before downloading the optional non-commercial research weights.

```sh
git clone https://github.com/scottgal/lippy.git
cd lippy
python3.11 -m venv .venv
.venv/bin/python -m pip install mediapipe==1.5.0 opencv-contrib-python==5.1.0.95
bash scripts/visual.sh
bash Viewer/Mac/profile.sh
.venv/bin/python -m pip install espeakng-loader==0.2.4
bash Viewer/Mac/voice.sh
curl -fL https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task -o models/face_landmarker.task
dotnet run --project Viewer
```

Choose **Open video**, then **Play**. No sample downloads, Whisper or language model are required for this path. Readings are experimental. Even a strong visual match can give the wrong words. Never treat the output as a verified quote.

![Face mesh on a NASA Roman Space Telescope interview](Viewer/Guide/mesh.png)

## Licence

Copyright © 2026 lippy contributors. Project code is licensed under the [GNU Affero General Public License, version 3 only](LICENSE) (SPDX identifier `AGPL-3.0-only`). Third-party dependencies, models and media retain their own terms. The guide includes cropped UI screenshots featuring the [NASA Scientific Visualization Studio Roman interview](https://svs.gsfc.nasa.gov/15040/). No agency endorsement is implied. Recordings, model weights and local benchmark data are excluded from this repository.

### Create the standalone Mac release

On an Apple Silicon Mac with .NET 10, Xcode command line tools and `rsvg-convert` (librsvg), run `scripts/release-mac.sh`. The disk image in `data/releases/` contains the single-file .NET player, embedded worker sources and installer, icon and licence. Release builds use the versioned support folder, independent of the checkout. After reviewing the research model terms, run `scripts/test-release-mac.sh data/releases/lippy-0.2.1-macos-arm64.dmg data/samples/video/roman-000.mp4` for a fresh installation and repeat playback test. This downloads the dependencies again in a temporary home.

## Play a video

For local development on macOS, run `scripts/mac-app.sh` after setup to build **lippy.app** in the project folder. Open it in Finder. Keep the app in that folder so it can find the local Python workers, weights, sample library and VLC. Rebuild it after code changes. To preload a file from the project root, use `open "lippy.app" --args "$PWD/data/samples/video/roman-000.mp4"`.

Install the visual model below, then choose **Samples → Open sample → Play** or **Open video → Play**. The player reads the whole clip automatically before enabling Play. **•••** opens optional overlays and word alternatives. Seeking reuses completed sections until another file opens. Timings are approximate and words can be lost at section boundaries. Use a clear view of one speaker.

Green words agree across three vertical crop positions and every emitted token in the centre crop scores at least 0.85 at its peak. Amber words have weaker evidence. When neither alternative crop supports the centre word, the player shows an amber ellipsis. **Show guesses** reveals those words. Colours indicate relative evidence, not a probability of being correct. Never use this as a verified quotation.

## Local re-voicing

See the [local model comparison](docs/voices.md) for measurements and limitations.

**Revoice** works while the clip is still processing. It assigns one of eight preset English voices to each recurring face, in order of appearance, cycling after eight. The player starts automatically. **Mute** silences the reading. Context substitutions are spoken and single-vote words are skipped. A voice can make an incorrect reading sound convincing.

The worker compares [OpenCV SFace](https://github.com/opencv/opencv_zoo/tree/main/models/face_recognition_sface) features for readable faces in the same video. Features stay in worker memory and reset for a new reading. The voice comes from a preset, without cloning or inferring gender. With two faces, the player looks for one moving mouth and a relatively still second mouth. It skips ambiguous pairs. Cuts, similar faces, moving cameras and simultaneous speech can cause mistakes.

The text-only worker runs [KittenTTS Micro 0.8](https://huggingface.co/KittenML/kitten-tts-micro-0.8) via ONNX Runtime with [eSpeak NG](https://github.com/espeak-ng/espeak-ng) for pronunciation. The [sherpa-onnx package](https://github.com/k2-fsa/sherpa-onnx/releases/tag/tts-models) is fetched and checked separately. Source builds can omit the two voice setup commands. No speaker audio or reference text is passed to this worker. A temporary mono track uses about 2.9 MB per minute. Timing is approximate. Very short slots are skipped to avoid overlapping the next caption.

## GIFs and player performance

Drop one video or animated GIF onto the player, or choose **Open video**. A GIF becomes a temporary silent, seekable H.264 clip for one cycle at 25 fps. Import accepts animations from 0.1 to 120 seconds, up to 128 MiB, with sides from 2 to 4096 pixels. To limit decoding work, canvas pixels times the larger of input and output frame counts must stay within 1.5 billion. The trial journal keeps the source GIF path.

The player shares one visual worker between sections and releases it after 60 seconds idle. Changing a file or focus cancels pending reads. Run `dotnet run -c Release --project Benchmark -- --player-perf clip.mp4 animation.gif` to compare the first 12 seconds of each input three times. It compares a warmed worker with a fresh worker using the player's visibility settings. Both times include silent preparation. It checks every word, timing, speaker, visibility sample and preview for equality. GIF import, warm-up and result comparison are outside the timed section.

## Adaptive playback (0.2.1)

Review the [model sources and pilot](docs/profile-trial.md) before installing. The Mac installer fetches the three visibility models separately. Source builds without them use the original reader. Set `RML_ADAPTIVE=0` to compare the original behaviour.

The player checks head pose and lip visibility five times a second. It sends stretches of at least six consecutive acceptable observations to the visual decoder. When a single frontal face has a detected mouth but too few visible lip landmarks, Lippy checks a fresh mesh on the head crop. The lips must match the detected position and width, with contrast inside the mouth area. A textured obstruction can still fool this check. An isolated weak landmark score can also pass when the mouth is still detected, its position agrees with the surrounding frontal views and all three face embeddings match. Detected cuts, missing mouth boxes and ambiguous pairs still interrupt the reading. A side view can still show a magnified crop. The **Lip detail** switch only controls display. The crop shows the source pixels enlarged, without generative enhancement. These checks can miss brief obstructions and reject usable speech. They added about three seconds per ten seconds of clear video on our development Mac.

### Core playback and lab review

[Testing the original attention decoder](docs/attention.md) cut errors on the interview set but produced words on frozen mouths. Attention decoding remains a separate experiment. The player checks for frozen mouths before decoding. It compares the same rectangle in consecutive frames on the 25 Hz timeline, even when the background moves. Twelve frames with mean absolute changes of at most 0.15 per 8-bit colour channel between neighbours interrupt both subtitles and revoicing. The gap rounds out to the 200 ms visibility samples. Very low frame rates can look frozen and heavy compression can disguise a freeze.

Run `.venv/bin/python research/freeze_trial.py --freeze data/holdout/*-1.mp4` to check compressed stills using the local interview clips. Omit `--freeze` and use `data/holdout/*-?.mp4` to check for false positives on the originals.

Normal playback uses the local visual reader and never requests a language model. **Show guesses** reveals the original low-support readings. Revoicing uses the supported visual words. No Ollama installation is required.

In the existing `RML_LAB=1` mode, the player can ask local Ollama at 127.0.0.1:11434 for text-only suggestions from `gemma4:e2b`. Set `RML_CONTEXT=0` to skip this lab comparison. The [sentence scores](docs/sentence-scores.md), [image-strip trials](docs/multimodal-review.md) [native video test](docs/native-video.md) and [phoneme trial](docs/phoneme-trial.md) are separate experiments. None of those model weights is bundled with Lippy.

## Face mesh

Open a clip and select **••• → Face mesh**. The cyan triangulation and coral lip contours follow MediaPipe face landmarks. The player maps faces at 25 fps and draws the wireframe over the original video. Move the small slider beside **Hide mesh** to change opacity during playback or while paused. Mapping a new section may take a few seconds. Select **Hide mesh** to return to the source. Install the face landmark model from the setup section below. The decoder never sees these graphics. Missing lines indicate a detection gap. A visible mesh does not establish who spoke.

For a two-person example use **Samples → Keir Starmer & Donald Trump → 004**. The renderer uses overlapping video regions on wider shots. Separate experimental code in `scripts/turn_trial.py` compares lip opening changes across two faces in two-second intervals. It requires one clearly moving mouth and one quiet mouth. On the 20 abstained public excerpts and four extra controls, it emitted three readings, reducing caption edits by just one overall. It remains outside the player. There is no audio-based speaker selection in silent playback.

After installing the samples, the debug checks below cover the mesh switch, paused captions, wide shots and playback across the 12-second boundary. The last check uses the local pair fixture generated by `scripts/duet.py`.

```sh
RML_FIXTURE=roman-000 RML_LAB=1 dotnet run --project Viewer -- --ux-test --script Tests/mesh.yaml --output data/mesh-ui
RML_FIXTURE=starmer-004 RML_LAB=1 dotnet run --project Viewer -- --ux-test --script Tests/pair_mesh.yaml --output data/mesh-pair
RML_MESH_TEST=data/samples/video/studio-pair.mp4 dotnet run --project Viewer
```

## Public speeches and press footage

After setting up Python and the visual model, run the following commands from the project root. Restart the viewer to refresh the library.

```sh
.venv/bin/python scripts/leaders.py
.venv/bin/python scripts/news_samples.py
.venv/bin/python scripts/index_samples.py
.venv/bin/python scripts/check_news.py
.venv/bin/python scripts/news_trial.py
.venv/bin/python scripts/news_trial.py --player
```

The downloader requests bounded excerpts of Wikimedia Commons files plus English TimedText tracks. A truncated source warning is expected at the end of a byte range. Only segments with both boundaries within 110 ms of the caption window are kept. Check individual source pages for credits and reuse terms. The 619 local excerpts from 16 events have one video stream each. Captions stay in separate text files. The [source list](scripts/leaders.py) maps event IDs to filenames and the generated `data/samples/news.json` records source links and timestamps. More than one person may appear in an event. Some tracks contain translations, timing offsets or non-speech descriptions. Three sampled frames provide a rough guide to visibility in the picker. The reader checks the full clip and can still abstain.

The first two excerpts from each event gave 765 edits against 882 caption words. Retrying failed detections on a centred square with checks for competing faces on either side reduced this to 735 edits. The retry is enabled in the player. It still abstained on 20/32 clips. Stronger words matched 98/138 aligned slots and weaker words matched 49/139. These results include omissions for abstentions. The evaluation uses full hypotheses before the display hides low-support words. Use `data/leaders/readings.jsonl` and `player.jsonl` only with the model and samples that produced them. Move both files aside before repeating with changed weights, inputs or preprocessing.

## Visual decoder comparison

Run `.venv/bin/python scripts/visual_cache.py` after the visual pilot and `.venv/bin/python scripts/decoder_trial.py` to compare the same cached video-derived scores. The cache uses local disk under `data/decoder`. The 40 pilot clips had 552 edits using greedy decoding, 554 with temporal denoising, 548 with CTC prefix beam search and 542 with beam search after averaging three crops. On 20 further windows from the same four NASA interview sources these methods gave 173, 175, 174 and 176 edits respectively against 524 caption words. Greedy decoding stays in the player.

On the additional windows, 331/380 crop-consistent words matched the aligned caption slot, rising to 288/314 among those also passing the token cutoff. This is an exploratory threshold chosen using these results. The measurements count exact matches after normalisation and attach insertions to adjacent slots. These windows share speakers with the pilot.

## Experiments

[Alignment check on six more interviews](docs/transfer.md) includes the fixed selection rule, scores per recording and a paired uncertainty calculation. In this caption comparison, full-rate mesh alignment reduced errors on five of six speakers. We kept the full-rate mesh with detector fallback.

Single-face reading automatically uses the eye, nose and mouth centres from the MediaPipe mesh when the track is continuous and agrees with the detector. If the mesh tracker drops one or two frames at 25 fps, it can interpolate the alignment anchors between stable neighbours, provided detector observations support the estimate. It falls back to detector alignment for the whole span if that fails. It never fabricates missing video frames. The wireframe can stay off. The recogniser still receives greyscale pixels.

Run `.venv/bin/python research/alignment_trial.py data/visual-pilot/{dart,nisar,roman,webb}-*.mp4` in Bash after preparing the silent pilot clips. The script compares seven alignments using the same centre-crop decoder, before context review. It times tracking and crop preparation separately from encoding and recognition. A null transcript means no crops were available and scores as all reference words deleted.

On 20 development clips (493 caption words), detector alignment made 257 edits, mesh alone 260, and automatic alignment 243. Both automatic and detector alignment produced crops for 14 clips, versus 12 for mesh alone. Median crop preparation on the M5 rose from 0.26 to 0.89 seconds. Earlier pilot figures used detector alignment. These results are from reused recordings.

Launch with `RML_LAB=1 dotnet run --project Viewer` to access **Experiments** for manual trials, speaker tools and benchmarks. **Read bicubic mouth crops** repeats visual decoding with cubic interpolation during face alignment. This changes how the 96×96 mouth region is sampled before extracting the 88×88 inputs. It is separate from whole-frame restoration.

Run `.venv/bin/python scripts/mouth_trial.py` after the visual pilot with local Gemma available. It saves predictions before reading captions. Across the same 40 pilot clips, linear sampling produced 552 edits, cubic sampling 546 and linear plus language suggestions 552, against 816 caption words. Five clips improved under cubic sampling. Language suggestions improved three clips by one edit each and hurt one clip by three edits. These are exploratory comparisons on reused footage with unverified captions. They do not establish an advantage on new speakers or test neural super-resolution.

## Silent reading

**roman-000 → Prepare clip → Review silent crops with Gemma** runs the full visual experiment. **Read lips** runs just the centre crop. **Compare silent crops** measures stability without calling a language model. Choose a single prominent face, including the eyes and nose. Click disputed words to seek near their estimated frame. The original and suggested readings remain separate.

The optional [Auto-AVSR CTC ONNX export](https://huggingface.co/eschmechel/auto-avsr-lrs3-vsr-int8-onnx) is restricted to non-commercial research by its model card. Model weights and recordings have separate terms. The setup script downloads and verifies weights, tokens, MediaPipe BlazeFace and the [Auto-AVSR mean face](https://github.com/mpc001/auto_avsr/tree/main/preparation/detectors/mediapipe) separately. No training is performed.

After the Python setup below, with the eight source recordings, segments and corpus prepared, run:

```sh
bash scripts/visual.sh
.venv/bin/python scripts/visual_trial.py
.venv/bin/python scripts/review_trial.py
dotnet run --project Viewer -- --ux-test --script Tests/player.yaml --output data/player-ui
RML_FIXTURE=roman-000 RML_LAB=1 dotnet run --project Viewer -- --ux-test --script Tests/review.yaml --output data/review-ui
```

The second trial and in-app Gemma button require a running local Ollama with gemma4:e2b installed. Visual review verifies the input has only one video stream. It sends the local model only a JPEG grid of mouth frames, a visual transcript with gaps and known alternatives from three vertical crop positions. No audio, speaker analysis, subtitle text, original filename or outside context is included. Only candidate indices are accepted. Unclear choices preserve the original word. Word timings are approximate CTC peaks, falling back to evenly spaced anchors when word counts differ. Long clips are processed in chunks of up to 500 frames. No gap recovery is attempted if the whole clip has insufficient face coverage.

In the silent pilot, 20 interview windows gave 51.9% pooled WER and 20 aircraft windows gave 91.0%. These include six and eleven abstentions respectively. The 12-clip review experiment had 154 word edits out of 273 reference words before and after review. Of the centre words that could be aligned, 102/120 stable slots and 17/54 disputed slots exactly matched the corresponding caption slot. Insertions are attached to neighbouring slots. These are descriptive counts from a small, reused sample with unverified captions. They do not calibrate individual predictions. The Benchmarks panel keeps these results separate from audio experiments.

## Start

Open lippy.slnx in Rider and run Viewer, or run `dotnet run --project Viewer` with .NET 10. Install ffmpeg and ffprobe on PATH and VLC 3 with its plugins. macOS looks for VLC.app in .runtime/ and /Applications. RML_VLC overrides the library directory. Use a matching native architecture. The project does not include VLC.

1. For a manual trial, open **Experiments**. Choose a sample clip or open a local video. Try atom-13 for a large face with a headset obstructing the lips and atom-05 for a cutaway with narration. Only analyse recordings you have permission to use.
2. Pause and click the face to centre a fixed crop. Choose a range of up to 30 seconds and press **Prepare clip**. The width control sets crop width, not mouth width. Source playback is muted. The source video remains visible to the human operator.
3. **Show lip landmarks** inspects the degraded stream. Green lines trace the lips. Dots mark the eyes and nose. Median width uses the distance between the two outer mouth corners in detected frames. It can be inaccurate in profile, under occlusion, across cuts or with multiple people. The overlay never feeds the models.
4. Compare independent readings. Click a reading to copy it to the caption, edit the prediction or leave it blank to abstain. Each model runs at most once per trial. Create a new trial to change processing. No numerical confidence is asserted.
5. Commit before revealing the reference. Whole NASA samples use the matching publisher caption automatically. For other clips or changed time ranges, choose a UTF-8 .txt transcript covering exactly the selected interval. An empty file denotes silence. Audio reveal plays the selected source, which may itself be noisy.

SQLite in the user local application data directory under ReadMyLips/trials.sqlite stores local source paths, parameters, readings, timings, predictions and scores. Reference text is read only at reveal and is not saved to SQLite. The worker boundary separates inputs by convention, not OS permissions. Use trusted scripts and a restricted account or container for formal blind evaluation. Temporary media is removed on normal window close.

## Local dependencies

From the project root, for a fresh macOS development checkout with Python 3.11:

```sh
python3.11 -m venv .venv
.venv/bin/python -m pip install mediapipe==1.5.0 opencv-contrib-python==5.1.0.95 yt-dlp==2026.12.12
mkdir -p models
curl -fL https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task -o models/face_landmarker.task
curl -fL https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-tiny.en.bin -o models/ggml-tiny.en.bin
bash scripts/samples.sh
python3 scripts/segment.py
.venv/bin/python workers/landmarks.py data/samples/video > data/samples/coverage.jsonl
```

Override the tracking interpreter with RML_TRACK_PYTHON. Set RML_WHISPER to a local GGML Whisper model for English. Audio is converted to mono at the selected sample rate and then 16 kHz for Whisper. Denoise uses FFmpeg afftdn. Bicubic doubles frame dimensions. Sharpen uses unsharp. FFmpeg re-encodes the selected video even at native size. Compare like-for-like baselines.

To override the installed visual reader, set RML_VISUAL to a trusted Python script or choose it in the picker. RML_PYTHON selects its interpreter. The script receives one silent MP4 path and prints one caption or an empty string to stdout. Send diagnostics to stderr. The optional workers/auto_avsr.py adapter targets the [Auto-AVSR Space pipeline](https://huggingface.co/spaces/mpc001/auto_avsr/blob/main/pipelines/pipeline.py). Supply a compatible local checkout via AVSR_ROOT and a video-only configuration via AVSR_CONFIG, including local weights and matching input frame rate. AVSR_DEVICE defaults to cuda:0. This adapter has not been tested with weights. Check model and dataset terms separately. Face tracking alone does not decode words.

## Sample provenance

Four [NASA Scientific Visualization Studio ATom interviews](https://svs.gsfc.nasa.gov/12350/), credited to NASA and the production team listed there. The downloader takes official WebM and WebVTT files directly from NASA. No YouTube cookies or credentials. [NASA media guidance](https://www.nasa.gov/nasa-brand-center/images-and-media/) applies. Files are excluded from Git. No blanket licence for training, commercial use or redistribution is assumed.

data/samples/manifest.csv records source, cue numbers and time offsets. The 20 caption-derived segments are development material only. Check timing, speaker visibility, microphones, names and numbers before using labels. On clip 13 the tracker finds a face throughout, even though a microphone obscures part of the lips. Clips 05 and 15 are visual controls with narration. Clips 02–04, 08, 17 and 18 include scene changes or partial visibility. Do not split related segments across training and evaluation. Reserve independent speakers for testing.

WER and CER are unit-cost edit distances divided by reference length. Scoring lowercases, strips punctuation except internal apostrophes and excludes spaces from CER. Silence has undefined rates and a separate false-speech indicator. No-evidence disables both models and tests manual abstention only. There is no trained fusion, calibration or held-out accuracy estimate.

## Verification

See [offline experiments and cache migration](research/README.md) for reproducibility checks.

Debug `--ux-test` sessions use Avalonia.Headless with Skia and VLC dummy output so they never activate a desktop window. Run `RML_FIXTURE=roman-000 dotnet run --project Viewer -- --ux-test --script Tests/automatic.yaml --output data/automatic` to verify automatic reading, Play availability and paused captions. For workbench tests also set `RML_LAB=1`. Native video surfaces require a separate desktop test.

```sh
scripts/test.sh
RML_FIXTURE=atom-13 RML_LAB=1 dotnet run --project Viewer -- --ux-test --script Tests/studio.yaml --output data/landmark-ui
RML_PLAYBACK_TEST=data/samples/video/atom-13.mp4 dotnet run --project Viewer
```

Debug builds include Mostlylucid.Avalonia.UITesting. RML_FIXTURE isolates the test database in a temporary folder. Tests/speech.yaml expects a four-second audiovisual fixture via RML_FIXTURE with a .txt suffix appended to its filename for the reference. The native playback check is separate from screenshots.

## Multiple speakers

On a fresh checkout, after the Python environment and NASA segments are ready, run:

```sh
bash scripts/speakers.sh
python3 scripts/conversation.py
```

Choose **atom-mix → Enable separate audio comparison → Prepare clip → Find speakers**. Leave the count on Auto or supply a known count from 1 to 8. The worker analyses only the prepared 16 kHz mono audio, including any degradation and denoising. It is disabled for silent, no-evidence and video-only trials. The count and speaker boundaries lock with the trial. New trial lets you rerun with different settings.

Select a coloured interval to seek. Gaps indicate no detected speech and pink indicates simultaneous voices. **Transcribe turns** runs English Whisper independently on each interval at least 450 ms long. Shorter intervals remain visible without a transcript. Overlap is a single shared reading of mixed audio. The **Turns** reading concatenates text for WER comparison with the whole-clip Whisper baseline. This measures transcription, not speaker assignment. **Save SRT** exports nonempty predictions in original video time. **New trial from turn** discards any uncommitted work and selects the source range for a fresh crop and experiment.

Voice numbers are anonymous and local to one prepared clip (maximum 30 seconds). They follow order of appearance. A visible person is not necessarily speaking. Face matching is optional after diarization. There is no audio source separation or cross-clip speaker tracking. The journal saves the intervals, count setting, timing and optional transcripts on commitment. Voice embeddings are not stored.

The worker uses [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx/blob/master/python-api-examples/offline-speaker-diarization.py) with pyannote segmentation 3.0 and WeSpeaker English ResNet34 ONNX weights. The setup script downloads and verifies these separately. Third-party models retain their own licences. Use RML_DIARIZE_PYTHON to override the interpreter.

The development montage concatenates four previously sampled ATom extracts in A–B–A–C order. The edit list lives in data/samples/references/atom-mix.json and the caption file is unverified. This is not a natural conversation or an independent benchmark. In the initial automatic run three voices were found, but the last voice began about three seconds early. Treat boundaries as estimates.

```sh
RML_FIXTURE=atom-mix RML_LAB=1 dotnet run --project Viewer -- --ux-test --script Tests/speakers.yaml --output data/speakers-ui
```

## Active speaker matching and subtitle trials

After the setup and speaker commands above, use the following from the project root. The download scripts require network access. Inference runs locally.

```sh
bash scripts/active.sh
bash scripts/tuning-sources.sh
python3 scripts/duet.py
python3 scripts/corpus.py
dotnet run --project Benchmark
dotnet run --project Benchmark -- --decode
```

Select **studio-pair → Enable separate audio comparison → Prepare clip → Find speakers → Match voices to faces**. Both videos move. The audible source switches from left to right at 9.385 seconds. This is a constructed comparison of independent interviews. The **duet** fixture uses headset footage with obstructed mouths and no whole-clip transcript. Keep the crop wide for both faces. Selecting an interval displays its candidate measurements. Green boxes indicate a proposed match, lavender boxes other tracks. Only local track numbers are used. They can reset across cuts or missed detections and can swap if people cross.

The optional [Light-ASD](https://github.com/Junhua-Liao/Light-ASD) checkout and AVA weights stay outside Git. Set RML_ACTIVE_PYTHON to override the interpreter. The worker receives processed silent video converted to 25 fps, the prepared mono WAV and anonymous diarization intervals. It tracks up to five faces with MediaPipe and compares three measurements.

- **ASD** is the mean raw Light-ASD speaking score. The top candidate must exceed zero.
- **Sync** measures the advantage over the same audio embeddings shifted in both directions, up to 520 ms. Minimum 0.15.
- **Lip** measures the correlation of relative mouth opening with speech-band energy over offsets of 0–80 ms. Minimum 0.20.

Intervals with simultaneous voices, fewer than ten frames or insufficient face coverage are left unassigned. A close rival within 0.5 ASD units requires a lip correlation margin of at least 0.1. These are exploratory gates, not calibrated probabilities. The side-by-side fixtures informed their design. On studio-pair the first two assignments agreed with the edit and the third was ambiguous. The reversed-audio control produced no assignments. This tests synchrony, not visual speech transcription. Visual-only WER is evaluated separately above.

### Subtitle comparison

The **Benchmarks** panel reads aggregate summary.json files under runs/. Each run also records windows, predictions before scoring, selected settings and errors per window. The corpus contains 225 non-overlapping windows made from 691 English cues across eight NASA interviews. Caption boundaries define the windows, so the experiment assumes known speech boundaries. The recogniser receives only PCM audio. Reference text stays in data/corpus/references and is read by the scoring stage. No model weights were trained.

The four ATom recordings provide 47 development windows. Model selection minimises the mean of the four speaker WERs. The first run compares English Tiny and Base with and without FFmpeg denoising. The second compares Tiny, Base, Base with beam search and Base with 250 ms of silence added at each end. Each run freezes its choice before evaluating two other speakers. Different pairs make the two evaluation scores unsuitable for direct comparison. Scores measure agreement with unverified publisher captions, including their edits and timing errors.

| Evaluation pair | Tiny baseline | Development choice | Held-out WER | Word edits |
|---|---:|---|---:|---:|
| [Roman](https://svs.gsfc.nasa.gov/15040/) and [NISAR](https://svs.gsfc.nasa.gov/14844/) | 5.11% | Base | 5.81% | 122 → 136 |
| [DART](https://svs.gsfc.nasa.gov/13985/) and [Webb](https://svs.gsfc.nasa.gov/14176/) | 9.23% | Base with beam search | 7.93% | 202 → 173 |

On DART, WER fell from 9.71% to 7.97%. On Webb it fell from 8.76% to 7.89%. With only two independent speakers per evaluation, inspect both speakers instead of treating windows as independent samples. For new tuning rounds reserve new speakers. The studio-pair fixture reuses Roman and NISAR for visual development, so these speakers must not be treated as unseen for audiovisual evaluation.

Tiny remains the default. Select Base + beam beside Whisper for the second profile. An RML_WHISPER path overrides bundled weight selection. On this Mac the second comparison averaged 89 ms per window for Tiny and 197 ms for Base with beam search, excluding model loading. Use the same hardware and audio inputs when benchmarking performance.

```sh
.venv/bin/python Tests/check_active.py
RML_FIXTURE=studio-pair RML_LAB=1 dotnet run --project Viewer -- --ux-test --script Tests/active.yaml --output data/active-ui
RML_LAB=1 dotnet run --project Viewer -- --ux-test --script Tests/report.yaml --output data/report-ui
```

## Refreshing the guide

With the Roman sample, studio-pair and local models installed, run `scripts/guide-images.sh`. It uses Mostlylucid.Avalonia.UITesting to capture named controls and the face region. Check the caption examples against the text in `Viewer/Guide/Manual.md` because timing and model output can vary. Use a level-two heading for each page, level-three headings for subsections, one line per paragraph and one image per line.

Run `RML_LAB=1 dotnet run --project Viewer -- --ux-test --script Tests/guide.yaml --output data/guide-ui` with `RML_FIXTURE=roman-000` to check every page, keyboard access and the compact window. Rebuild the Finder app after changing the guide.
