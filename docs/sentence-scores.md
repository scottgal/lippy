# Can we score the sentence instead of asking for a word?

On the Roman pilot clip the centre crop said *right in the edge*. We gave the language model every surviving version of the whole visible stretch, including the words after the ambiguous preposition. Llama 3.2 1B preferred *on* even after accounting for the visual score and a penalty for changing the original. The smaller SmolLM preferred *on* on language alone and kept *in* once the visual scores were added.

## Results

Total word edits against publisher captions, including guesses hidden in normal playback. Lower is better. The pilot has 1,017 reference words across four recordings. The newer set has 499 across six. Both are reused development sets.

| Method | 40 pilot clips | 18 newer clips |
|---|---:|---:|
| Visual transcript | 430 | 118 |
| [Gemma multiple choice](candidates.md) | 425 | 121 |
| CTC rescoring only | 429 | 118 |
| [SmolLM 135M](sentence-smollm.csv), language only | 425 | 117 |
| SmolLM + CTC | 425 | 117 |
| [Llama 3.2 1B](sentence-llama.csv), language only | 422 | 115 |
| Llama + CTC | 420 | 115 |

On the newer clips Llama alone improved five positions, hurt two and tied eleven. Adding visual scores reduced this to four improvements, one regression and nine ties. These are individual substitutions scored in isolation. Joint changes can interact. Ties can still change meaning.

The combined Llama score saved two edits on Gardner, one each on Masek and Ott, lost one on Fryar and broke even on Jackson and Nelson. WER fell from 23.65% to 23.05%. The paired 95% percentile bootstrap interval for the change was −1.43 to +0.37 percentage points, resampling entire interviews. On the pilot the change was −0.98 points (−1.41 to −0.43). With so few speakers and repeated experimentation, validate on new recordings before changing playback. Gemma and Llama differ in both model and scoring procedure, so these results cannot isolate the effect of prompting alone.

## Method

Use the [three-crop shortlists](candidates.md) and the same four reserved positions per clip as the multiple-choice run. Enumerate combinations separately within each uninterrupted speaker region. Keep every other visual word, including uncertain words. These clips can begin or end mid-sentence. Capitalise the first character, lowercase the rest and append a period.

For each combination, sum the natural log probabilities of all tokens including the final punctuation, conditioned on the beginning-of-sequence token and preceding tokens. Use the local GGUF directly with no chat prompt. No free generation, audio, captions or network calls. Different token counts can affect scores.

For each disputed word, take the mean log score across the three crops, using the same frame window and eight-path CTC beam. Each crop's scores are relative to its best path, floored at 0.01 for missing or weak candidates. Sum over disputed positions. The combined score adds this to the language score. Every rescoring method subtracts ln(3) per changed word. These are experimental weights, not calibrated probabilities. Save predictions before opening caption references.

## Reproduce locally

Start from the completed [candidate experiments](candidates.md), including the unanimous shortlists. Install the Python binding in the research environment. The runs used local Ollama model blobs with SHA-256 prefixes `eb2c714d40d4` (SmolLM) and `74701a8c35f6` (Llama). No weights are bundled. Archive earlier likelihood files under `data/context-trial` before repeating.

```bash
.venv/bin/python -m pip install llama-cpp-python==0.3.38
.venv/bin/python research/sentence_trial.py predict smollm --model "$SMOLLM_GGUF"
.venv/bin/python research/sentence_trial.py predict llama --model "$LLAMA_GGUF"
.venv/bin/python research/sentence_trial.py score smollm
.venv/bin/python research/sentence_trial.py score llama
```
