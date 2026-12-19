#!/bin/bash
# Render a viewer screenshot in the calling terminal with ConsoleImage.
set -eu
root="$(cd "$(dirname "$0")/.." && pwd)"
renderer="${CONSOLEIMAGE:-$(command -v consoleimage || true)}"
if [ -z "$renderer" ]; then
    for config in Release Debug; do
        candidate="$root/../mostlylucid.consoleimage/ConsoleImage/bin/$config/net10.0/consoleimage"
        if [ -x "$candidate" ]; then renderer="$candidate"; break; fi
    done
fi
if [ -z "$renderer" ]; then
    echo 'Install consoleimage or set CONSOLEIMAGE to its executable path.' >&2
    exit 1
fi
case "${1:-mesh}" in
    mesh) file="$root/data/mesh-ui/paused.png" ;;
    pair) file="$root/data/mesh-pair/pair.png" ;;
    plain) file="$root/data/mesh-ui/plain.png" ;;
    *) file="$1" ;;
esac
if [ "$#" -gt 0 ]; then shift; fi
if [ ! -f "$file" ]; then echo "Missing screenshot: $file" >&2; exit 1; fi
if [ "$#" -eq 0 ]; then
    cols="$(tput cols 2>/dev/null || echo 100)"
    set -- --blocks -w "$((cols-1))"
fi
exec "$renderer" "$file" "$@"
