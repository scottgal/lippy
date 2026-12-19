#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
mkdir -p data/nasa models
base=https://assets.science.nasa.gov/content/dam/science/cds/svs/a010000
fetch_interview() {
    curl --retry 2 -fsSL "$base/$1-en_US.vtt" -o "data/nasa/$2.vtt"
    .venv/bin/yt-dlp --ignore-config --no-playlist --quiet --no-overwrites -o "data/nasa/$2.webm" "$base/$1${3:-}.webm"
}
fetch_interview a015000/a015040/Jeremy_Perkins_Roman_canned roman
fetch_interview a014800/a014844/Karen_St_Germain nisar
if ! test -s models/ggml-base.en.bin; then
    curl -fLsS --retry 2 https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-base.en.bin -o models/ggml-base.en.bin.part
    mv models/ggml-base.en.bin.part models/ggml-base.en.bin
fi
fetch_interview a013900/a013985/Tom_Statler_canned dart _1
fetch_interview a014100/a014176/JWST_CannedInterview_KlausPontoppidan webb
