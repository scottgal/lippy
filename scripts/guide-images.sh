#!/bin/bash
# Keep captures separate from the checked-in illustrations until the runs pass.
set -eu
cd "$(dirname "$0")/.."
out="$(mktemp -d "$PWD/data/guide-XXXXXX")"
echo "Capturing in $out"
dotnet build Viewer -c Debug
RML_LAB=1 dotnet run --project Viewer --no-build -- --ux-test --script Tests/manual.yaml --output "$out"
RML_LAB=1 RML_FIXTURE=studio-pair dotnet run --project Viewer --no-build -- --ux-test --script Tests/active.yaml --output "$out/audio"
RML_FIXTURE=roman-000 dotnet run --project Viewer --no-build -- --ux-test --script Tests/adaptive.yaml --output "$out/adaptive"
RML_FIXTURE=roman-000 dotnet run --project Viewer --no-build -- --ux-test --script Tests/automatic.yaml --output "$out/player"
if cmp -s "$out/reading.png" "$out/guesses.png"; then
    echo "The caption did not change. Check the pause time before updating the manual." >&2
    exit 1
fi
cp "$out/adaptive/crop.png" Viewer/Guide/mouth.png
cp "$out/player"/{header,controls}.png "$out"/{library,reading,guesses,key,mesh,slider,setup,tools,prediction,score}.png "$out/audio/turns.png" Viewer/Guide/
