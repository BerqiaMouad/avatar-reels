#!/bin/bash
# One-shot installer for everything the doctor checks (macOS, Apple Silicon recommended). Safe to re-run.
set -euo pipefail; REPO="$(cd "$(dirname "$0")/.." && pwd)"; cd "$REPO"
say(){ printf "\n\033[1m==> %s\033[0m\n" "$*"; }
command -v brew >/dev/null || { echo "Homebrew missing: install it from https://brew.sh then re-run"; exit 1; }
say "system tools (ffmpeg, node, uv, whisper-cpp)"
for p in ffmpeg node uv whisper-cpp; do brew list $p >/dev/null 2>&1 || brew install $p; done
say "python venv (.venv): torch, opencv, librosa, scipy"
[ -d .venv ] || uv venv -p 3.11 .venv
uv pip install -p .venv/bin/python -q torch torchvision opencv-python numpy librosa scipy certifi soundfile
say "headless Chromium for frame capture (playwright)"
npm ls -g playwright >/dev/null 2>&1 || npm i -g playwright
npx -y playwright install chromium
say "gflow CLI (Google Flow: Omni speaking clips, Nano Banana images)"
command -v gflow >/dev/null || uv tool install gflow-cli
say "whisper model for lip-sync read-back"
mkdir -p .models; [ -f .models/ggml-small.bin ] || curl -L --fail -o .models/ggml-small.bin https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-small.bin
say "Clash Display font (Fontshare)"
if [ ! -f fonts/ClashDisplay-700.ttf ]; then T=$(mktemp -d); curl -sL --fail -o "$T/c.zip" https://api.fontshare.com/v2/fonts/download/clash-display
  unzip -q -o "$T/c.zip" -d "$T"; cp "$(find "$T" -name 'ClashDisplay-Bold.ttf' | head -1)" fonts/ClashDisplay-700.ttf; cp "$(find "$T" -name 'ClashDisplay-Semibold.ttf' | head -1)" fonts/ClashDisplay-600.ttf; rm -rf "$T"; fi
say "matting model (Robust Video Matting, first download ~100 MB)"
.venv/bin/python -c "import torch; torch.hub.load('PeterL1n/RobustVideoMatting','resnet50',trust_repo=True,verbose=False); print('RVM ok')"
[ -f .env ] || { cp .env.example .env; echo "created .env: add your ElevenLabs key + voice id"; }
say "done. Next: run setup/doctor.sh"
