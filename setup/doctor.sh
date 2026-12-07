#!/bin/bash
# Read-only readiness check. Prints one line per requirement with the fix. Exit 0 = ready to make a reel.
REPO="$(cd "$(dirname "$0")/.." && pwd)"; cd "$REPO"; export GFLOW_CLI_UPDATE_CHECK=0; BAD=0
ok(){ printf "  \033[32m✔\033[0m %s\n" "$1"; }; no(){ printf "  \033[31m✘\033[0m %s\n      fix: %s\n" "$1" "$2"; BAD=$((BAD+1)); }
chk(){ if eval "$2" >/dev/null 2>&1; then ok "$1"; else no "$1" "$3"; fi; }
echo "tools"
chk "macOS" '[ "$(uname)" = Darwin ]' "this kit is tested on macOS (Apple Silicon); Linux works with apt equivalents"
chk "Homebrew" 'command -v brew' "install from https://brew.sh"
chk "ffmpeg 6+" 'ffmpeg -version | head -1 | grep -Eq "version (n)?([6-9]|[1-9][0-9])"' "setup/install.sh  (brew install ffmpeg)"
chk "node 18+" 'node -e "process.exit(+process.versions.node.split(\".\")[0]>=18?0:1)"' "setup/install.sh  (brew install node)"
chk "uv" 'command -v uv' "setup/install.sh  (brew install uv)"
chk "python venv (.venv: torch, cv2, librosa, scipy)" '.venv/bin/python -c "import torch,torchvision,cv2,librosa,scipy,numpy,certifi"' "setup/install.sh"
chk "playwright + chromium" 'node -e "const p=require(require(\"child_process\").execSync(\"npm root -g\").toString().trim()+\"/playwright\");require(\"fs\").accessSync(p.chromium.executablePath())"' "setup/install.sh  (npm i -g playwright && npx playwright install chromium)"
chk "whisper-cli + model" 'command -v whisper-cli && [ -f .models/ggml-small.bin ]' "setup/install.sh"
chk "fonts (8 files)" '[ $(ls fonts/*.ttf 2>/dev/null | wc -l) -ge 8 ]' "setup/install.sh  (downloads Clash Display)"
chk "matting model cached" '.venv/bin/python -c "import torch,os;d=torch.hub.get_dir();assert any(\"RobustVideoMatting\" in x for x in os.listdir(d))"' "setup/install.sh"
echo "accounts"
chk "gflow installed" 'command -v gflow' "uv tool install gflow-cli"
if command -v gflow >/dev/null; then
  chk "gflow signed in to Google Flow" 'gflow auth status 2>&1 | grep -qiE "valid|ok|signed|active" && ! gflow auth status 2>&1 | grep -qiE "no saved|not signed|expired"' "gflow auth login   (opens a browser once; use the Google account that has Flow credits)"
  C=$(gflow credits list 2>/dev/null | grep -oE '│ +[0-9]+ +│' | grep -oE '[0-9]+' | head -1)
  if [ -n "$C" ] && [ "$C" -ge 40 ]; then ok "Flow credits: $C (a 30 s reel uses ~110)"; else no "Flow credits: ${C:-unknown}" "a 30 s reel needs ~110 credits: check gflow credits list / your Google AI plan"; fi
fi
set -a; [ -f .env ] && source .env; set +a
chk ".env has ELEVENLABS_API_KEY" '[ -n "${ELEVENLABS_API_KEY:-}" ]' "cp .env.example .env, paste your key from elevenlabs.io > Developers > API keys"
chk ".env has ELEVENLABS_VOICE_ID" '[ -n "${ELEVENLABS_VOICE_ID:-}" ]' "pick or clone a voice in ElevenLabs, paste its voice id into .env"
[ -n "${ELEVENLABS_API_KEY:-}" ] && chk "ElevenLabs key works" '! curl -s -H "xi-api-key: $ELEVENLABS_API_KEY" https://api.elevenlabs.io/v1/user | grep -q invalid_api_key' "the key in .env is rejected: make a new one"
chk "sound effects generated (sfx/library.json)" '.venv/bin/python -c "import json,os;l=json.load(open(\"sfx/library.json\"));assert len(l)>=19 and all(os.path.exists(\"sfx/\"+v[\"file\"]) for v in l.values())"' ".venv/bin/python setup/sfx.py   (ElevenLabs sound effects, one time)"
echo "your avatar"
chk "me/avatar.jpg (a clear front photo of you)" '[ -f me/avatar.jpg ]' "put a sharp, well-lit front photo of yourself at me/avatar.jpg"
chk "me/plates: front high side top close room" 'for p in front high side top close room; do [ -f me/plates/$p.jpg ] || exit 1; done' "setup/avatar.sh   (makes your studio plates with gflow, ~6 images)"
echo; if [ $BAD = 0 ]; then echo "READY: say \"make a reel about <topic>\" (or \"find today's topic\")"; else echo "$BAD thing(s) to fix before the first reel"; fi
exit $BAD
