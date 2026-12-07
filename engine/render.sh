#!/bin/bash
# engine/render.sh <slug> [stills 0.4,6.9,...]   full render -> reels/<slug>/<slug>.mp4 (+ _sheet.jpg), or layout stills only
set -euo pipefail; source "$(dirname "$0")/env.sh"; S=$1; cd "$REPO/reels/$S"; PORT=${PORT:-8811}
if [ "${2:-}" = stills ]; then PORT=$PORT node "$REPO/engine/capture.mjs" --page page.html --stills "$3"; exit 0; fi
PORT=$PORT node "$REPO/engine/capture.mjs" --page page.html --out renders/video.mp4
PAY=$("$PY" -c "import json;p=json.load(open('renders/meta.json')).get('payoff');print(round(p,3) if p else '')")
"$PY" "$REPO/engine/mix.py" renders/sfx-cues.json renders/mix.wav ${PAY}
ffmpeg -v error -y -i renders/video.mp4 -i renders/mix.wav -map 0:v -map 1:a -c:v copy -c:a aac -b:a 256k -shortest "$S.mp4"
D=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$S.mp4")
ffmpeg -v error -y -i "$S.mp4" -vf "fps=16/$D,scale=270:480,tile=8x2" -frames:v 1 "${S}_sheet.jpg"
echo "wrote reels/$S/$S.mp4 (${D}s)"
