#!/bin/bash
# engine/clean.sh <slug>  -> deletes regenerable intermediates (frames, mattes, temp renders), keeps the mp4, clips and page
set -euo pipefail; source "$(dirname "$0")/env.sh"; cd "$REPO/reels/$1"
B=$(du -sk . | cut -f1); rm -rf assets/v60 assets/m60 assets/p60 matte edit60.mp4 renders/video.mp4 renders/mix.wav renders/still_*.jpg
echo "freed $(( (B - $(du -sk . | cut -f1)) / 1024 )) MB"
