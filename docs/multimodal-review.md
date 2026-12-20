# Do small vision models use lip movement?

The [sentence experiment](sentence-scores.md) used older text models because they were available locally. Here the question is whether a newer vision model benefits from seeing the mouth after Auto-AVSR has already proposed the words.

## Results

The visual reader alone made 118 edits across 499 caption words. Lower counts are better. The [per-clip results](multimodal-review.csv) include all 18 clips.

| Local model and Ollama ID prefix | Text edits | Ordered edits | Shuffled edits | Words changed by shuffling | Median ordered request |
|---|---:|---:|---:|---:|---:|
| [Qwen3.5 0.8B](https://huggingface.co/Qwen/Qwen3.5-0.8B) `f3817196d142` | 120 | 119 | 119 | 0/54 | 243 ms |
| [Gemma 4 E2B](https://huggingface.co/google/gemma-4-E2B) `7fbdbf8f5e45` | 121 | 120 | 120 | 0/54 | 498 ms |
| [Qwen3.5 4B](https://huggingface.co/Qwen/Qwen3.5-4B) `2a654d98e6fb` | 118 | 119 | 121 | 2/54 | 1,517 ms |

Adding the ordered image changed 9, 4 and 12 final words respectively compared with text alone. The two smaller models produced the same final words after shuffling. The larger one benefited slightly from ordering but still failed to beat the visual baseline. These are reused clips with one fixed permutation. There is little evidence here that a contact sheet supplies useful motion information.

Latency is median warm HTTP round-trip on the Apple M5, including inference and excluding initial model load, clip processing and image encoding. Rotate condition order by region. Runs are single passes with local caching and varying load. These timings compare the three installed builds on this workload only.

## Design

Use all 18 silent interview clips from the [visibility trial](visibility-holdout.md). Keep the same 54 disputed words from the [three-crop experiment](candidates.md). Use each model's existing local Ollama build. Group gaps by speaker and visible interval, giving 20 requests per condition. The text contains the same nearby words, blanks and candidate lists in all three conditions.

- **Text** supplies the hypotheses without any image.
- **Ordered** adds a lossless image with a row of eight aligned 96 × 96 greyscale mouth patches per disputed word. From a 25 Hz timeline, take offsets −6, −4, −2, 0, 2, 4, 6 and 8 around the approximate CTC anchor. Clamp to the visible interval.
- **Shuffled** permutes those same pixels within each row in the order 5, 1, 7, 3, 8, 4, 2, 6.

All three use a single constrained answer per region, with the visual reading retained on “unsure”. These are hypothetical replacements, including hidden guesses. This differs from the two-order Gemma check in the player and the direct token scores in the earlier trial. The local Python GGUF loader failed on the installed Qwen3.5 0.8B and Gemma 4 E2B model blobs, so this comparison uses the same Ollama interface for all models.

The test uses a contact sheet. It cannot establish how well native video encoders read lips. All conditions start with visual hypotheses, so even the text condition depends on the video. Position bias remains possible. An improvement over text alone could come from static appearance. Compare to the shuffled control before attributing anything to order.

## Other candidates

[LiquidAI LFM3-VL-2B](https://huggingface.co/LiquidAI/LFM3-VL-2B) accepts video and offers local deployment options. Its documented llama.cpp path fixes video at 2 fps. Use an implementation with explicit frame sampling to preserve short movements. Liquid [describes a paired-frame encoder](https://www.liquid.ai/blog/lfm3) so a native video run would answer a different question from our contact sheets.

[SmolVLM2 500M Video](https://huggingface.co/HuggingFaceTB/SmolVLM2-500M-Video-Instruct) is a compact video-specific comparator. [VALLR](https://github.com/MarshallT-99/VALLR) takes a speech-specific approach, predicting phonemes from mouth video before decoding words. These are research candidates. No timings or Lippy accuracy measurements for these three.

## Reproduce

Start from the saved [candidate trial](candidates.md) inputs. Archive earlier multimedia predictions under `data/context-trial/multimodal`. Run with these local Ollama tags installed. The code uses loopback with redirects and proxies disabled. Only the score command reads reference captions.

```bash
.venv/bin/python research/multimodal_trial.py prepare
.venv/bin/python research/multimodal_trial.py predict qwen3.5:0.8b gemma4:e2b qwen3.5:4b
.venv/bin/python research/multimodal_trial.py score qwen3.5:0.8b gemma4:e2b qwen3.5:4b
```

[Native video follow-up](native-video.md) tested the same positions with LFM3-VL-2B.
