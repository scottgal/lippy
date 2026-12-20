#!/bin/bash
set -euo pipefail
mkdir -p models/voice
archive=$(mktemp)
trap 'rm -f "$archive"' EXIT
name=kitten-micro-en-v0_8
curl --proto '=https' --proto-redir '=https' -fsSL --retry 3 --connect-timeout 20 --speed-limit 1024 --speed-time 90 "https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/$name.tar.bz2" -o "$archive"
echo "85faaea7511ca9d1d2f251fed0a4553bdf0d1ee046102fa60ddd8046c751f76f  $archive" | shasum -a 256 -c >&2
tar -xjf "$archive" -C models/voice --strip-components 1 "$name"/{model.onnx,tokens.txt,voices.bin,LICENSE}
