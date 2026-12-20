#!/bin/bash
# Use a known speaking clip with a cue around 1.75 seconds. First-run downloads apply.
set -euo pipefail
if [[ $# != 2 ]]; then echo "Usage: $0 lippy.dmg speaking-clip" >&2; exit 2; fi
qa=$(mktemp -d)
cleanup() {
    if [[ -d "$qa/volume/lippy.app" ]]; then hdiutil detach "$qa/volume" || return; fi
    rm -rf "$qa"
}
trap cleanup EXIT
mkdir "$qa/Test Home"
cp "$2" "$qa/input.${2##*.}"
fixture="$qa/input.${2##*.}"
mkdir "$qa/volume"
hdiutil attach -readonly -nobrowse -mountpoint "$qa/volume" "$1"
ditto "$qa/volume/lippy.app" "$qa/lippy.app"
hdiutil detach "$qa/volume"
cd "$qa"
codesign --verify --strict --deep lippy.app
run_player() {
    env -i PATH=/usr/bin:/bin:/usr/sbin:/sbin HOME="$qa/Test Home" TMPDIR="$TMPDIR" \
        RML_CAPTION_TEST="$fixture" ./lippy.app/Contents/MacOS/lippy "$@" | tee playback.log
    grep -q 'Live subtitles visible' playback.log
}
run_player --install-research-tools
run_player
