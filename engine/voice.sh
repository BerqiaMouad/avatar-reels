#!/bin/bash
# engine/voice.sh <slug> -> voice.wav + words.json (prints word indexes for timing)
set -euo pipefail; source "$(dirname "$0")/env.sh"; "$PY" "$REPO/engine/voice.py" "$REPO/reels/$1"
