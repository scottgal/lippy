#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
.venv/bin/python -m pip install sherpa-onnx==2.0.4 numpy
mkdir -p models
cd models
base=https://github.com/k2-fsa/sherpa-onnx/releases/download
curl --retry 2 -fsSL "$base/speaker-segmentation-models/sherpa-onnx-pyannote-segmentation-3-0.tar.bz2" -o segmentation.tar.bz2
curl --retry 2 -fsSL "$base/speaker-recongition-models/wespeaker_en_voxceleb_resnet34.onnx" -o wespeaker.onnx
shasum -a 256 -c <<'HASHES'
24615ee884c897d9d2ba09bb4d30da6bb1b15e685065962db5b02e76e4996488  segmentation.tar.bz2
6928c40c3b5c695352998c261cb6f2250c4e52a991e324c0f63c2e10fe7c31f8  wespeaker.onnx
HASHES
tar xjf segmentation.tar.bz2
