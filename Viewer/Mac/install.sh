#!/bin/bash
# Invoked in a versioned user data directory, after first-run consent.
set -euo pipefail
umask 077
export PATH="/usr/bin:/bin:/usr/sbin:/sbin"
mkdir -p bin .runtime models/visual downloads
fetch() {
    local file="$1" sha="$2" url="$3"
    if [[ -f "$file" ]] && echo "$sha  $file" | shasum -a 256 --status -c; then return; fi
    curl --proto '=https' --proto-redir '=https' -fsSL --retry 3 --connect-timeout 20 --speed-limit 1024 --speed-time 90 "$url" -o "$file.part"
    echo "$sha  $file.part" | shasum -a 256 -c >&2
    mv -f "$file.part" "$file"
}

echo "Installing Python and vision libraries…"
fetch downloads/uv.tgz 9f29a3f22aff771cb5695eb5e3f77e359177e6d09ea0278b0aa3928ec6b63fb1 https://github.com/astral-sh/uv/releases/download/0.14.0/uv-aarch64-apple-darwin.tar.gz
tar -xf downloads/uv.tgz -C bin --strip-components 1 uv-aarch64-apple-darwin/uv
export UV_PYTHON_INSTALL_DIR="$PWD/python" UV_CACHE_DIR="$PWD/downloads/cache" UV_NO_CONFIG=1 UV_PYTHON_PREFERENCE=only-managed
bin/uv python install 3.11.18 --no-bin
if [[ ! -x .venv/bin/python ]]; then bin/uv venv --python 3.11.18 .venv; fi
bin/uv pip install --python .venv/bin/python --only-binary :all: --require-hashes -r requirements.txt
.venv/bin/python -c 'import mediapipe, cv2, onnxruntime, numpy'

echo "Installing FFmpeg and FFprobe…"
base=https://ffmpeg.martin-riedl.de/download/macos/arm64/1795207104_9.1
fetch downloads/ffmpeg.zip 1f66e9a690a7f1c9e60b012379f8869c11818d1797f45b21dbb2f2564ba61ae1 "$base/ffmpeg.zip"
fetch downloads/ffprobe.zip 6ef2df5f575042923a28537ab37adf936f28bf3e7b85de23a1447ed447ec1dbd "$base/ffprobe.zip"
for tool in ffmpeg ffprobe; do
    unzip -oq "downloads/$tool.zip" -d bin
    chmod +x "bin/$tool"
    "bin/$tool" -version >&2
done

echo "Installing VLC playback…"
fetch downloads/vlc.dmg fc6fac08d87f538517d44aca0c5e7a244b67c8c4cb589bf478363a7315fd5e0d https://download.videolan.org/pub/videolan/vlc/3.0.23/macosx/vlc-3.0.23-arm64.dmg
mount=$(mktemp -d)
hdiutil attach -readonly -nobrowse -mountpoint "$mount" downloads/vlc.dmg >&2
trap 'hdiutil detach "$mount" >&2' EXIT
ditto "$mount/VLC.app" .runtime/VLC.app
hdiutil detach "$mount" >&2
trap - EXIT

echo "Downloading the visual speech model…"
base=https://huggingface.co/eschmechel/auto-avsr-lrs3-vsr-int8-onnx/resolve/9359b251b8d9b8e2d63bada99013bb92eee3b087
fetch models/visual/tokens.json 97f0f20cfebadaf51f7cdb9e7a26835fa0fbd6a956701434e899a4f9934d979c "$base/tokens.json"
fetch models/visual/lipread_ctc.int8.onnx da02d72ee472eb3d7d50f7dd309bfe81973acb4cac8bb770dd86aa97872f195b "$base/lipread_ctc.int8.onnx"
fetch models/visual/mean.npy dbf68b2044171e1160716df7c53e8bbfaa0ee8c61fb41171d04cb6092bb81422 https://raw.githubusercontent.com/mpc001/auto_avsr/182b62837773ab01052d4ac21ef1d2203ea7d267/preparation/detectors/mediapipe/20words_mean_face.npy
base=https://storage.googleapis.com/mediapipe-models
fetch models/visual/blaze.tflite b4578f35940bf5a1a655214a1cce5cab13eba73c1297cd78e1a04c2380b0152f "$base/face_detector/blaze_face_short_range/float16/1/blaze_face_short_range.tflite"
fetch models/face_landmarker.task 64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff "$base/face_landmarker/face_landmarker/float16/1/face_landmarker.task"
echo "Installing head pose and mouth visibility models…"
bash profile.sh
echo "Installing local voices…"
bash voice.sh
.venv/bin/python -c 'import sys; sys.path.insert(0,"workers"); from revoice import Synth; Synth()'
echo "Checking the reader…"
.venv/bin/python -c 'import sys; sys.path.insert(0,"workers"); from visibility import Visibility; Visibility()'
.venv/bin/python -c 'import sys; sys.path.insert(0,"workers"); from lipread import Reader; from face_mesh import tracker; Reader().detector.close(); tracker().close()'
rm -rf downloads
