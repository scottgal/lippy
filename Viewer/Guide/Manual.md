# lippy

## Get started

Drop a video or animated GIF into the player, or choose Open video. Use recordings you have permission to analyse. For a first try, look for one person facing the camera, with their eyes, nose and lips in view.

![Open video, viewing options and help](header.png)

### Animated GIFs

The player reads one loop, then stops. Press Play to replay it. It makes a temporary silent video at 25 frames per second, rounding frame delays to that timeline. Short or low-resolution animations may give no reading.

### Try a sample in the source build

Select Samples, choose NASA · Roman telescope and pick clip 000. Select Open sample. The face labels come from a few frames and can miss a change of shot.

![Sample picker set to NASA Roman telescope, clip 000](library.png)

### Revoice or play silently

Click Revoice as soon as you open a video. Playback starts automatically when the voices are ready. For silent playback with coloured subtitles, wait for Play to turn purple and click it instead. Pause to inspect a frame, or drag the blue dot to a different point and press Play again.

![Play and Revoice buttons, position slider and elapsed and total time](controls.png)

The player works locally. It uses mouth movements alone, even if your file has sound. Treat every reading as a guess. Check the source before quoting anyone.

Open this guide with ? or F1. Done or Escape returns to your clip. Playback stays paused.

Lippy assigns synthetic voices automatically. Mute silences them. A voice can switch after a cut, and simultaneous speech may be skipped. The voices read bracketed guesses and leave hidden words silent.

## Read the colours

Choose ••• for viewing options. The player compares three slightly different views of the mouth. Green means all three agree and the model gave strong scores to the parts of that word. Amber means weaker evidence. Even a green word can be wrong.

![Evidence key with Show guesses and Face mesh](key.png)

### What does … mean?

When neither of the other views supports a word, the player replaces it with an ellipsis. A single ellipsis can hide several words.

![A caption with two gaps around getting down](reading.png)

Choose Show guesses to see the original suggestions in amber. Hide guesses puts the gaps back.

![The same reading with the two guesses revealed](guesses.png)

In this example the speaker’s reference caption includes “send it down to Florida”. The reader missed “Florida” and repeated “for”. Revealing a guess gives you more to inspect, without making it more reliable.

### Why is a word in brackets?

An amber word like [on] is a context guess. When local Ollama has Gemma 4 E2B, lippy asks which of the visual alternatives fits the sentence. Choose Show guesses to compare [in / on]. The first word is the original reading. Brackets never mean the speaker’s words have been verified.

### Lip detail

Choose ••• and then Lip detail. The small window follows the mouth during playback. Pause or drag the timeline to inspect a frame. Choose Lip detail to hide or show the window. Hiding it keeps the same visibility checks.

![Magnified mouth with a front view label](mouth.png)

Side view means you can inspect the lips but lippy will leave the subtitles blank. It also pauses readings when the mouth is too small, covered or hard to track. Subtitles can resume after a steady, clearer view. A front view alone cannot confirm the words.

## Choose a face

Choose •••, pause and click near the centre of a face. The green square marks the fixed area where the centre of the face should stay. The reader uses a wider crop to see the whole face. It stays in the same place after a camera cut. Pause and click again if the speaker moves, or choose Clear area to return to automatic reading. Changing the area clears the previous subtitles. A different person entering the square can produce words too.

## Face mesh

Choose ••• and then Face mesh to trace visible faces. The blue-green lines follow facial landmarks. The coral outlines follow the inner and outer lips.

![Close-up of a face with the mesh and lip contours on the NASA sample](mesh.png)

![Wireframe opacity slider beside Hide mesh](slider.png)

### Save an animation

Pause at the first frame you want. Right-click Face mesh or Hide mesh and choose Save mesh GIF or Save mesh MP4. The export includes up to four seconds of silent video with the mesh at its current opacity. Use MP4 for smoother motion and smaller files.

### Inspect the fit

Pause and drag the position slider to inspect the fit. Choose Hide mesh for the original image. Use the small slider beside Hide mesh to fade the lines while playing or paused. The slider changes only the overlay. The lip reader always sees the original pixels.

Several faces can have outlines at once. The lines alone cannot tell you who is speaking. If the outline jumps between faces, try isolating one speaker in Experiments.

## Set up a trial

Open a clip, then choose Experiments. Pause on a clear frame and click the speaker’s face. Adjust Zoom to keep the whole face inside the box. Leave Zoom at 1× for the full picture.

![Speaker, time range and video settings before preparing a clip](setup.png)

### Start with the original

Choose From and To for a section up to 30 seconds long. Start with Native and None. Select Prepare clip to lock the settings. New trial reopens them.

### Change one setting

For a fair comparison, keep the same time range and crop. Crop width measures the entire selected picture. The mouth may occupy only a small part of it.

Try Freeze video or No evidence under Control to see whether the reader offers unsupported words.

## Compare readings

After Prepare clip, choose Read lips for a single reading. Select Source, Degraded or Restored to inspect the available versions.

![Prepared trial with the visual reading options](tools.png)

### Inspect disagreements

Compare silent crops shows disagreements. Select a disputed word to inspect nearby frames. Read bicubic mouth crops tests another way of resizing the mouth.

### Optional review in the source build

Review silent crops with Gemma needs the local model and Ollama. It considers the mouth images and the listed visual alternatives. It can still choose the wrong word.

Choose Back to player to return to silent playback. You can reopen Experiments to continue the same trial while the clip stays open.

## Check a prediction

Select a reading to copy it into the prediction box. Edit it if needed. Choose Commit prediction to lock it, or clear the box and choose Commit abstention if you can’t tell.

![Selected visual prediction, editable text and commit button](prediction.png)

Choose Reveal reference. A complete sample with a reference uses its saved caption. For your own clip or a shorter selection, choose a UTF-8 text file containing only the words in that section.

![Reference caption with word and character error rates](score.png)

WER counts word errors. CER counts character errors. Lower is better. Missing, extra and substituted words all count. Check the timing and wording of the reference before drawing conclusions.

Choose Benchmarks for saved comparisons. New trial starts another attempt.

## Compare voices (source build)

Audio is optional and separate. In Experiments, choose a recording with sound, such as studio-pair in the sample list. Select Enable separate audio comparison before Prepare clip. The public speech excerpts in the library are silent.

Choose Find speakers to estimate voice intervals. Match voices to faces estimates which face goes with a voice. The labels apply only to this trial.

![Voice intervals and controls for transcribing or selecting a turn](turns.png)

Select a coloured interval to inspect it. Transcribe turns uses Whisper on the audio and enables Save SRT. New trial from turn sets the time range for a fresh experiment. Check the face crop before preparing it.

Neither the voices nor the Whisper transcript feed the silent reader.

## Troubleshooting

### No clear reading

Try a closer, brighter shot of a single face. A profile, microphone, mask, cutaway or several moving mouths can leave too little evidence. A missing caption does not prove silence.

### Play is grey

The timeline fills while the player reads the video. Longer videos take more time. You can open another file at any point.

### A video will not open

Try a local MP4 with a known duration. In a source build, check that FFmpeg, ffprobe and VLC are installed.

### Models or samples are missing

Use Open video with your own recordings. The Samples menu is available in the source build. First-run setup installs video tools and visual models under ~/Library/Application Support/lippy.

For a source build, keep the development Mac app inside the project folder. The viewer uses the local Python environment, models and samples there. The project README has the setup steps. The visual model is for non-commercial research.
