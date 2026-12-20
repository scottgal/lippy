# Getting Lippy

*Five experiments in how much of a conversation survives when you take the sound away.*

Working outline for Mostlylucid. Continue the series on decomposing seemingly frontier capabilities into small, testable local jobs. Lippy is the research fixture. Each piece should give a developer a question they can take to a different system, one experiment they can reproduce, and a reason to doubt the most impressive result.

## The thread through all five pieces

We’ll follow twelve frames around a single word in a NASA interview. The visual reader puts the speaker “right **in** the edge”. A second candidate is **on**. Eventually we’ll hear a perfectly fluent voice say “right **on** the edge”. At which point did we learn something about the recording?

Use the [viral edit](https://x.com/gaudali/status/2133963730170118227/video/1) to pose the question. Use the NASA material to investigate it. Return to the edit at the end. Keep its suggested dialogue out of every test and out of the headline. The edit offers no independently verified transcript.

The reader should be able to follow three things through the series. What did we observe? What did we infer? What would persuade us we were wrong?

## 1. Breaking It Down

*I took the sound off a lip-reading video. Then I took the lip-reading off it. Once the captions, the enlarged inset and the suggested conversation were gone, what could I actually see?*

1. **Strip back the edit.** Isolate the upper panel and account for the displayed half-speed playback. Explain what stays baked into the pixels, including the tracking box and reflections. Acknowledge the uncertainty in the original timing.
2. **Find the face, then cover the mouth.** YuNet found a face in 246 of 250 sampled frames in the edit. On a clear NASA control it found 46 out of 46, even after we blacked out the mouth. Ask what a successful detector actually detected.
3. **Measure what the reader gets.** Walk from a DEIM head box through pose, landmark visibility, mouth width and a run of usable frames. Show the two isolated frontal candidates that would be easy to cherry-pick.
4. **Give silence a score.** In a separate 5 Hz run, the reader returned 28 words on the clear control, none under full cover, and two stretches separated by the three-second mask. It returned no words on the viral excerpt. This measures the decision to attempt a reading. It says nothing about the correctness of the 28 words.

**Lead figure.** A four-second silent loop of the NASA face with its mesh, followed by the identical interval with a moving time cursor and the mouth obscured from seconds three to six of the source. Keep the detector results visible below both. The first surprise should be how much of the face still tracks.

**Next experiment.** Vary obstruction length and its position relative to the 200 ms sampling interval. Count missed obstructions and words emitted during them. A control that always starts exactly on a sample boundary flatters the method.

**Evidence.** [Profile and occlusion pilot](profile-trial.md), [visibility checks](../workers/visibility.py), [repeatable mask controls](../scripts/check_visibility.py).

## 2. Enhance! — How many pixels does a word need?

**Start with the [experiment notebook](part-2-experiments.md).** We did get the P back at 32 pixels across the aligned patch, but only with mesh alignment. At eight pixels Florida becomes “the world of Christ”. The cartoon tests fail earlier, at face detection.

*The face looks sharper. I can see the outline of the lips. So why did the transcription get worse?*

1. **Spend the pixels.** Measure the mouth in the source frame. Follow the eyes and nose through alignment into a 96 × 96 patch, then the 88 × 88 input to the visual recogniser. Show how the same input size can start with radically different amounts of information.
2. **Follow a word through Auto-AVSR.** Draw a small matrix of frame scores for the Roman example. Explain CTC blanks, repeated tokens and the approximate timing of a word. Show where greedy decoding discards the runner-up.
3. **Make the prettier version compete.** Keep the decoder fixed while comparing linear and bicubic sampling. Then hold the visual scores fixed while comparing greedy decoding, temporal smoothing and prefix beam search.
4. **Keep the reversal in the story.** On 40 pilot clips, three-crop averaging plus beam search reduced caption edits from 552 to 542. On 20 more windows it produced 176 edits against greedy’s 173. Those windows share sources with the pilot. Readers should see why we kept the simpler decoder.

**Lead figure.** A contact sheet with mouth widths of 128, 64, 32, 16 and 8 source pixels, all displayed at one size. Leave room for the decoded text and errors underneath. Populate the results only after running the sweep.

**Next experiment.** Downsample once per condition. Branch the exact same pixels into linear, bicubic, sharpening and one neural restoration path. Score paired changes by speaker. Include a frozen-mouth control in case restoration invents useful-looking motion. The existing interpolation trial cannot answer the neural restoration question.

**Evidence.** [Alignment and visual decoding](../workers/lipread.py), [decoder comparison](../scripts/decoder_trial.py), [crop trial](../scripts/mouth_trial.py), [pilot results](../README.md#visual-decoder-comparison).

## 3. Putting Words Into People’s Mouths — In or on?

*All three views of the mouth agreed on “in”. I moved the crop by a few pixels and asked the same model three times. How many witnesses did I really have?*

1. **Give the reader the blank.** “We’re right ___ the edge of being able to…” Ask them to complete it before showing a single frame. They’ve just demonstrated how far language alone can get them.
2. **Recover the evidence we threw away.** At frame 120 in the re-encoded Roman control, the centre crop favoured IN. ON was still in the scores. Show the two token peaks alongside the three crop readings. Correlated agreement is useful for measuring stability.
3. **Change the question, keep the pixels.** Local Gemma picked IN from indexed choices. Asked for a listed word, it picked ON in both orders. The publisher caption says “on”. Disclose that this example informed the prompt design.
4. **Show the losses as well.** In an earlier, separate multimodal review trial, three one-edit improvements were cancelled by one three-edit regression. That was a different reviewer. Freeze the newer text-only method before evaluating it.

**Lead figure.** Reveal four rows in sequence — visual candidates, context choice, publisher caption, then the rest of the sentence. Leave the misread “pack” and “Florida” visible. A satisfying preposition can distract us from the larger errors.

**Next experiment.** Compare vision alone, context alone, constrained reranking and misleading context on held-out speakers. Record helpful and harmful substitutions separately. Give numbers, names and negations their own error counts. Plot error against the fraction of words retained as we abstain more often.

**Architectural connection.** This is the natural place to bring in StyloBot. When several detectors share an input or model, what genuinely new information does another score contribute?

**Evidence.** [Candidate extraction](../workers/visual_review.py), [constrained reviewer](../workers/context_review.py), [earlier trial](../README.md#experiments).

## 4. Who Said That? — Two moving mouths and one sentence

*I put two interviews next to each other. Both people are talking. At 9.385 seconds I switched the soundtrack. What changed in the pictures? Absolutely nothing.*

1. **Separate three questions.** Is this the same face returning after a cut? Is this person making speech-like movements? Which face corresponds to a sound? Each needs its own labels and failure cases.
2. **Follow a face across a cut.** Show the five landmarks used for alignment, a similarity comparison with a previous appearance and an anonymous speaker number. A constructed A–B–A edit reused the first voice. The last A repeated the same footage, which makes this a basic plumbing test.
3. **Let two people move.** Compare mouth opening relative to width over time. Put a listener smiling, chewing and interrupting in the test set. If both mouths are moving, silent video may support multiple possibilities.
4. **Run the separate audio experiment.** Use the studio pair to explain diarisation, Light-ASD and deliberate shifts in synchrony. The first two assignments agreed with the edit, the third was ambiguous, and reversing the audio yielded no assignments. Keep the audio path isolated from visual transcription.

**Lead figure.** A split-screen loop with anonymous tracks above a common timeline. Reveal the audio switch only after readers have guessed. Plot mouth motion and synchrony separately.

**Next experiment.** Use new footage for the returning A, move people between seats and introduce an off-camera voice. Count identity switches, wrong-speaker words and unassigned turns. A correct sentence attributed to the wrong person is a serious error even when word error rate is zero.

**Evidence.** [Visual matching](../workers/visual_cast.py), [constructed duet](../scripts/duet.py), [audio comparison](../README.md#active-speaker-matching-and-subtitle-trials).

## 5. I Didn’t Say That — What happens when a guess gets a voice?

*In the subtitles I can put square brackets round “on”. How do you pronounce a square bracket?*

1. **Play the same hypothesis twice.** Start with a consented clip and show the uncertain transcript. Then play the same words in a fluent synthetic voice. Make the synthetic origin explicit throughout. Ask what the listener remembers about the uncertainty.
2. **Explain what synthesis adds.** Take the time span, selected words and anonymous speaker number through pronunciation, KittenTTS Micro, duration fitting and silence. A voice adds rhythm and emphasis for which the silent footage may contain little evidence.
3. **Expose the wrong benchmark.** A recogniser transcribed all 40 Micro test utterances as intended after normalisation. That tells us how clearly we can voice a sentence. We could deliver a completely false sentence just as clearly.
4. **Return to the car window.** Show the empty result beside the stages that would have to guess to fill it. End on the distinction between a readable mouth, a plausible sentence and a publishable quotation.

**Lead experiment, still to run.** Randomly assign readers to plain text, uncertainty-marked text or clearly labelled synthetic speech. Use identical candidate wording across conditions. Ask which words they would quote, which they think were inferred and how sure they are. Include known wrong substitutions. Keep each participant from seeing the same clip twice.

**Closing figure.** For each presentation, compare actual word accuracy with readers’ willingness to quote the sentence. The interesting result could be no difference. Decide the scoring rule before collecting responses.

**Evidence.** [Voice pilot](voices.md), [timing and omitted words](../Runner/VoiceSpan.cs), [synthesis](../workers/revoice.py).

## Before publication

- Keep pilot findings, software checks and proposed experiments visibly separate. Record the commit, model files and input transformations for every figure.
- Lock predictions before opening reference text. Publisher captions are provisional labels. Verify key phrases independently and retain genuine disagreements.
- Reserve whole speakers and recordings for evaluation. Bootstrap by speaker and recording so repeated degradations of a clip stay together. Report coverage alongside errors, including false words per minute of no-speech control.
- Confirm permissions and attribution for every excerpt. Use consenting speakers for deliberately false readings. Label synthetic audio in the media itself so the warning survives a repost.
