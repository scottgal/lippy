#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
base=https://assets.science.nasa.gov/content/dam/science/cds/svs/a010000/a012300/a012350/12350_ATom
mkdir -p data/nasa
for name in ozone pollution greenhouse Snakes_on_Plane; do
  curl --retry 2 --max-time 45 -fsSL "${base}_${name}-captions-en_US.vtt" -o "data/nasa/$name.vtt"
  file=$name
  if [[ "$name" == greenhouse ]]; then file=greenhouse_V3; fi
  .venv/bin/yt-dlp --ignore-config --no-playlist --quiet --no-overwrites --socket-timeout 30 --retries 2 -o "data/nasa/$name.webm" "${base}_$file.webm"
done
