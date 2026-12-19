#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
.venv/bin/python -m pip install torch==2.16.0 scipy==1.17.1 python_speech_features==0.6
mkdir -p .runtime
rev=ed38c232de5efe0261dbd68627c0ade7cdfe14eb
if ! test -d .runtime/Light-ASD; then
  git clone --no-checkout https://github.com/Junhua-Liao/Light-ASD.git .runtime/Light-ASD
  git -C .runtime/Light-ASD checkout --detach "$rev"
fi
test "$(git -C .runtime/Light-ASD rev-parse HEAD)" = "$rev"
