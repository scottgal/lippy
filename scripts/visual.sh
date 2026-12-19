#!/bin/bash
# Optional research-only assets. Review the linked terms in README.md first.
set -eu
cd "$(dirname "$0")/.."
.venv/bin/python -m pip install onnxruntime==1.32.0
mkdir -p models/visual
cd models/visual
base=https://huggingface.co/eschmechel/auto-avsr-lrs3-vsr-int8-onnx/resolve/9359b251b8d9b8e2d63bada99013bb92eee3b087
curl -fsSL --retry 2 "$base/tokens.json" -o tokens.json
curl -fsSL --retry 2 "$base/lipread_ctc.int8.onnx" -o lipread_ctc.int8.onnx
curl -fsSL --retry 2 https://raw.githubusercontent.com/mpc001/auto_avsr/182b62837773ab01052d4ac21ef1d2203ea7d267/preparation/detectors/mediapipe/20words_mean_face.npy -o mean.npy
curl -fsSL --retry 2 https://storage.googleapis.com/mediapipe-models/face_detector/blaze_face_short_range/float16/1/blaze_face_short_range.tflite -o blaze.tflite
shasum -a 256 -c <<'HASHES'
da02d72ee472eb3d7d50f7dd309bfe81973acb4cac8bb770dd86aa97872f195b  lipread_ctc.int8.onnx
97f0f20cfebadaf51f7cdb9e7a26835fa0fbd6a956701434e899a4f9934d979c  tokens.json
dbf68b2044171e1160716df7c53e8bbfaa0ee8c61fb41171d04cb6092bb81422  mean.npy
b4578f35940bf5a1a655214a1cce5cab13eba73c1297cd78e1a04c2380b0152f  blaze.tflite
HASHES
