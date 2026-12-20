# What if the right word never reaches the language model?

The [context trial](context-review.md) surfaced seven supported positions where switching to a listed alternative could have reduced errors on 499 caption words. We tested whether the reader had discarded useful alternatives before it ever asked Gemma.

## A smaller search around each uncertain word

Start from the same three crop readings. Keep the centre word, crop votes, timings, original options and strengths fixed. For a word with at least two votes, strength below 0.85 and fewer than three alphabetic options, go back to the centre crop’s CTC scores.

1. Locate the first token of each word in the greedy path. Split between the preceding word’s last token onset and the next word’s first token onset.
2. Inside each window keep eight likely token sequences, considering the top twelve tokens per frame plus the blank and repeat transitions. Sum paths spelling the same single alphabetic word.
3. If the original word survives, append alternatives scoring at least a tenth as much as that word, up to three options in total. These relative scores are uncalibrated.
4. Run the same local Gemma review with its existing limit of four disputed positions per clip. Compare against review with the grammar gap rule enabled. Captions are opened for scoring after prediction.

The boundaries are approximate. The search cannot insert a missing word or fix a mistaken word boundary. An alphabetic sequence can still be nonsense. The pilot proposed both *smart / small* and *collision / collisionion*.

## Results

A **fixable position** is a supported slot where one listed substitution in isolation would lower edit distance. It is an opportunity count, not a prediction of how many errors the system can remove. A change can also affect which four slots receive review.

| Clips | Fixable positions | Corrections | New errors | Total edits |
|---|---:|---:|---:|---:|
| [40 pilot, original](context-pilot-gaps.csv) | 17 | 8 | 4 | 426 |
| [40 pilot, expanded](candidates-pilot.csv) | 32 | 12 | 9 | 427 |
| [18 newer clips, original](context-visual.csv) | 7 | 2 | 6 | 122 |
| [18 newer clips, expanded](candidates-visual.csv) | 14 | 3 | 5 | 120 |

On the pilot, 124 new options reached 99 positions. Gemma selected a newly added option 23 times. Nine reduced errors, six increased errors and eight tied. Existing choices changed too, so counting only the new selections would have missed the overall regression.

Across the newer six speakers, the search added 84 options at 63 positions. Of the nine newly proposed words Gemma chose, one helped, one hurt and seven tied. The overall result beat the previous review by two edits but still lost to the raw visual reading (118 edits on 499 caption words). We reused both sets from the earlier experiment. This is a paired development comparison.

Keep the expanded search in the experiment runner. The player continues to show the visual reading by default. The follow-up below holds the reviewed positions fixed.

## Does the same alternative appear in another crop?

Take the first four eligible positions per clip from the unfiltered beam run. For each extra option, search the same frame window in the upper and lower crops. Count support when the word scores at least 10% as much as that crop’s best single alphabetic word. The three views share the same frames and recogniser, so they can repeat the same mistake.

We kept the original visual options. No rejected suggestion was replaced with a lower-ranked one. If only the original word remained, the slot went unused. Identical prompts reused their previous decisions. Changed lists went to local Gemma in both orders with a twelve-second timeout per call. This tests selection quality, not playback latency.

| Clips | Required crops | Added options | Fixable positions | Helped | Hurt | Total edits |
|---|---|---:|---:|---:|---:|---:|
| Pilot | Centre | 124 | 32 | 12 | 9 | 427 |
| Pilot | [Centre + either](crop-support-pilot.csv) | 106 | 30 | 11 | 9 | 428 |
| Pilot | [All three](crop-unanimous-pilot.csv) | 60 | 29 | 11 | 6 | 425 |
| Newer | Centre | 84 | 14 | 3 | 5 | 120 |
| Newer | [Centre + either](crop-support-visual.csv) | 77 | 14 | 2 | 5 | 121 |
| Newer | [All three](crop-unanimous-visual.csv) | 63 | 14 | 2 | 5 | 121 |

Requiring all three was a follow-up after seeing the two-crop result. It removed 21 of 84 extra options on the newer interviews without losing a fixable position. Only ten of those fourteen positions were among the 58 reserved review slots. Even then Gemma made two corrections and introduced five errors. The visual reader alone made 118 edits. Keep this as an experiment.

One example shows why removing a bad option can still hurt. On Masek the choices were *folks*, *first* and *far*. Gemma chose *first*, which helped. After filtering out *far*, it stopped agreeing on *first* and the reader kept *folks*.

Run after the unfiltered comparison below, in this order because each stage reuses the preceding decisions.

```bash
for group in pilot visual; do
    .venv/bin/python research/candidate_trial.py "$group" --corroborate 1
    .venv/bin/python research/crop_support.py predict "$group"
    .venv/bin/python research/crop_support.py score "$group"
    .venv/bin/python research/candidate_trial.py "$group" --corroborate 2
    .venv/bin/python research/crop_support.py predict "$group" --variant unanimous
    .venv/bin/python research/crop_support.py score "$group" --variant unanimous
done
```

## Reproduce

Start with the [context trial](context-review.md#reproduce) outputs. The pilot uses the existing score cache. The six-interview run checks the video hashes, reruns the player and verifies that all visual entries match before saving raw scores locally. Archive the previous experiment outputs before repeating. Keep the original context trial files.

```bash
.venv/bin/python research/candidate_trial.py collect
for group in pilot visual; do
    .venv/bin/python research/candidate_trial.py "$group"
    .venv/bin/python research/context_trial.py predict --group "$group" --variant beam
    .venv/bin/python research/context_trial.py score --group "$group" --variant beam
done
```

[Whole-sentence scoring](sentence-scores.md) tested the same shortlists with local SmolLM and Llama token probabilities.
