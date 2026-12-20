# Voice selection pilot

For Lippy on Apple Silicon, I compared two English KittenTTS 0.8 models with the existing Python ONNX Runtime, three CPU threads, eSpeak NG for pronunciation and the same eight preset voices. The [Micro](https://huggingface.co/KittenML/kitten-tts-micro-0.8) and [Nano](https://huggingface.co/KittenML/kitten-tts-nano-0.8-int8) cards list Apache 2.0. The downloaded [sherpa-onnx archives](https://github.com/k2-fsa/sherpa-onnx/releases/tag/tts-models) include additional assets. The Mac installer extracts only model, tokens, voice bank and licence. The eSpeak NG loader and language data install separately.

| Model | Archive | Session setup | Median generation | Exact round trips |
|---|---:|---:|---:|---:|
| kitten-micro-en-v0_8 | 44.4 MB | 295 ms | 92 ms | 40/40 |
| kitten-nano-en-v0_8-int8 | 31.2 MB | 165 ms | 85 ms | 38/40 |

Setup was measured once per model after imports, Micro first. Generation is the median for the first sentence over eight voices, with no playback, time fitting or process startup. For each combination, call workers/revoice.py's Synth(folder).speech(text, voice) with IDs 0 through 7. Save the 24 kHz mono output as signed 16-bit PCM, resample to 16 kHz, pad the end with 400 ms of silence and run Lab.Listen with ggml-base.en.bin on each synthetic file separately.

- We're right on the edge of something new.
- The keys are in my pocket.
- Please do not open the door.
- We meet at seven thirty tomorrow.
- She put the book on the table.

Ignore punctuation and case and treat 730 and 7.30 as seven thirty. Nano voice 4 lost “new” on the first sentence and added “by” on the second in the automatic transcription. Either synthesis or ASR could explain those differences. This small development check does not measure naturalness, human preference, timing under compression or visual recognition. The app uses Micro because its modest extra size and runtime were acceptable. No recognition of synthetic speech is performed during playback.

[KittenTTS 2 Pico](https://huggingface.co/KittenML/kitten-tts-2-pico) and [2 Nano](https://huggingface.co/KittenML/kitten-tts-2-nano) are candidates for a smaller build. Their 4 MB and 8.8 MB English INT4 weights exclude voice packs and text processing. The default kittenml 0.9.9 Python wheel declares Torch and Transformers among its dependencies. A minimal standalone ONNX front end needs separate testing. Neither model was benchmarked here.
