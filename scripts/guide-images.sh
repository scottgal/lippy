#!/bin/bash
# Keep captures separate from the checked-in illustrations until the runs pass.
set -eu
cd "$(dirname "$0")/.."
out="$(mktemp -d "$PWD/data/guide-XXXXXX")"
echo "Capturing in $out"
dotnet build Viewer -c Debug
dotnet run --project Viewer --no-build -- --ux-test --script Tests/manual.yaml --output "$out"
RML_FIXTURE=studio-pair dotnet run --project Viewer --no-build -- --ux-test --script Tests/active.yaml --output "$out/audio"
if cmp -s "$out/reading.png" "$out/guesses.png"; then
    echo "The caption did not change. Check the pause time before updating the manual." >&2
    exit 1
fi
cp "$out"/{header,library,controls,reading,guesses,key,mesh,slider,setup,tools,prediction,score}.png "$out/audio/turns.png" Viewer/Guide/
