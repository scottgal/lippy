# Is a second visual model worth shipping?

Keep Auto-AVSR as the only speech recogniser in normal playback. The player still uses face tracking, visibility checks and mouth alignment. Language review stays in lab mode. The specialist visual reader made 118 word edits across 499 publisher-caption words. Adding 1.30 GB of LFM3 weights saved one edit in this experiment.

## Native video trial

We chose [LiquidAI LFM3-VL-2B](https://huggingface.co/LiquidAI/LFM3-VL-2B) because it encodes video frame pairs. We kept the [same 54 disputed positions](multimodal-review.md) across six interviews. One request per disputed word keeps each video tied to exactly one blank. Each model answer must be a listed option or unsure. The prompt includes words from the same speaker and visible interval. Unknown words remain gaps. No audio or reference captions enter prediction.

The [model card](https://huggingface.co/LiquidAI/LFM3-VL-2B#video-frame-rate-and-frame-limit) documents 2 fps sampling in llama.cpp. We took eight mouth patches at offsets −6, −4, −2, 0, 2, 4, 6, 8 on the 25 Hz timeline. We encoded these as four seconds of silent video at 2 fps. This preserves the sampled order at an artificial speed. The shuffled control uses the same eight frames in the order 5, 1, 7, 3, 8, 4, 2, 6. The server logged four vision batches per video on average, 436 across 108 clips and one warm-up video.

| Input to LFM3 | Edits | Helped | Hurt | Tied substitutions | Median warm request |
|---|---:|---:|---:|---:|---:|
| Text only | 118 | 4 | 4 | 14 | 155 ms |
| Ordered video | 117 | 3 | 2 | 11 | 344 ms |
| Shuffled video | 118 | 3 | 3 | 11 | 345 ms |

[Clip scores](native-video.csv) count every visual word including hidden guesses. Each substitution is also assessed in isolation. Video changed ten final decisions relative to text alone. Shuffling changed only one. In Fryar’s second excerpt, ordered video retained *events* while both other conditions selected *effects*. That single decision accounts for the entire difference between ordered and shuffled video. It is weak evidence for an advantage from motion.

This is a reused development set with one permutation. The [image-strip trial](multimodal-review.md) grouped gaps into requests and used a different runtime. Its timings are per region. These are per word on an Apple M5, excluding video preparation and model load. The [Llama sentence scorer](sentence-scores.md) reached 115 edits but its interval included no improvement. Neither result warrants a new default dependency.

## Reproduction

Use the mouth patches from `research/multimodal_trial.py prepare`. The trial used [llama.cpp b13547](https://github.com/ggml-org/llama.cpp/releases/tag/b13547) and the [pinned GGUF files](https://huggingface.co/LiquidAI/LFM3-VL-2B-GGUF/tree/1add221a5ea6c047fcf1eaaf2d247939d7cf8849). Keep the model files separate from the player. Launch the test server locally with FFmpeg and FFprobe available.

```bash
llama-server -m LFM3-VL-2B-Q4_K_M.gguf --mmproj mmproj-LFM3-VL-2B-Q8_0.gguf \
    --host 127.0.0.1 --port 18743 -c 4096 -np 1 --no-webui -lv 4 --no-cache-prompt
```

From the repository root, archive prior `lfm3-vl-2b.jsonl` predictions in `data/context-trial/multimodal` before repeating.

```bash
.venv/bin/python research/native_video_trial.py predict
.venv/bin/python research/native_video_trial.py score
```
