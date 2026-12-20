# Can context settle a visual disagreement?

On the cached Roman excerpt the three crops offered **in**, **to** and **on**. The decoder's centre crop picked *in*. The player showed an ellipsis because neither other crop agreed. The old review rule skipped the word entirely.

The experiment asks local Gemma 4 E2B to fill a blank using only the proposed words or to abstain. It gets up to twelve words on either side from the same speaker and visible region. Other unsupported words become gaps. It receives no filenames, captions, images or audio. The original crop votes, strengths and word stay intact.

Ordinary review requires at least two crop votes and the same answer in both option orders. The experimental exception for a single vote requires grammar words throughout the option list and two supported neighbours on each side. With three or more options, also rotate the list because reversing three options leaves the middle one in place. Review still has a four-word, twelve-second budget per request. Missing local Ollama or a missing model leaves the visual reading alone.

For Roman, Gemma picked **on** in all three orders. That was the only qualifying gap across 40 cached interview clips. It was also the example motivating the rule. The player keeps the ellipsis until **Show guesses** reveals the alternatives. Revoicing skips the gap.

## What did it cost in wrong words?

Score the underlying transcript including guesses, before display filtering. For each replacement, change just that slot in the raw visual sequence and recompute word edit distance to the publisher caption. Count reductions, increases and ties separately. Score the final sequence again because edits can interact. A tie can still change the meaning. The `supported_possible` column counts individually improvable slots with two or more votes and single alphabetic options, before context, ordering or time limits.

| Run | Caption words | Visual edits | Reviewed edits | Helped | Hurt | Tied |
|---|---:|---:|---:|---:|---:|---:|
| [Pilot, ordinary review](context-pilot-review.csv) | 1,017 | 430 | 427 | 7 | 4 | 9 |
| [Pilot, including gaps](context-pilot-gaps.csv) | 1,017 | 430 | 426 | 8 | 4 | 9 |
| [Current player, six interviews](context-visual.csv) | 499 | 118 | 122 | 2 | 6 | 4 |

The current player reproduced all 18 [previous visual transcripts](visibility-holdout.md) exactly before review. Accepting suggestions would raise WER from 23.6% to 24.4%. No single-vote grammar gap qualified on those clips. These results concern ordinary review. Normal subtitles and synthetic voices now retain the visual reading. **Show guesses** exposes the suggested alternatives without changing the visual confidence.

The pilot replays cached CTC scores from an earlier visual pipeline on four interviews. Both pilot runs use the same clips. Only 17 supported slots had a single-word alternative that could reduce the error count. Many errors have no good candidate for the language model to select.

## Does agreement mean certainty?

In [twelve constructed text probes](context-probes.csv) the model chose the expected preposition on eight straightforward phrases. It also made a choice in three of four intentionally ambiguous phrases. Something could be *in* or *on* the box. Reordering the answers tests sensitivity to position. It cannot tell us where the object actually was.

## Reproduce

Use the cached interview scores from `scripts/visual_cache.py` and the [six-interview fixture](visibility-holdout.md). Archive previous `data/context-trial` results first. Run with local Ollama and gemma4:e2b (tested model ID prefix `7fbdbf8f5e45`). The player can skip requests on timeout, so timing and service availability can affect results.

```bash
.venv/bin/python research/context_trial.py cached
.venv/bin/python research/context_trial.py collect
for variant in review gaps; do
    .venv/bin/python research/context_trial.py predict --group pilot --variant "$variant"
    .venv/bin/python research/context_trial.py score --group pilot --variant "$variant"
done
.venv/bin/python research/context_trial.py predict
.venv/bin/python research/context_trial.py score
.venv/bin/python research/context_probes.py
```

[What happens if we give Gemma more visual alternatives?](candidates.md)
