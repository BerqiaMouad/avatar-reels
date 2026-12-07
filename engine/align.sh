#!/bin/bash
# engine/align.sh <slug> <NAME> <t0> <t1>  -> say/<NAME>_al.mp4 lip-synced to voice.wav[t0..t1] + whisper read-back
set -euo pipefail; source "$(dirname "$0")/env.sh"; cd "$REPO/reels/$1"
"$PY" "$REPO/engine/align.py" "say/$2.mp4" voice.wav "$3" "$4" "say/$2_al.mp4" 2>&1 | grep -v Warning
W=$(mktemp -t w).wav; ffmpeg -v error -y -i "say/$2.mp4" -ac 1 -ar 16000 "$W"
whisper-cli -m "$REPO/.models/ggml-small.bin" -f "$W" -nt -np 2>/dev/null | tr -s ' \n' ' '; echo; rm -f "$W"
