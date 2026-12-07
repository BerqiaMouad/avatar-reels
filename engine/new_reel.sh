#!/bin/bash
# engine/new_reel.sh <slug>  -> reels/<slug>/ wired to the engine (symlinks), ready for script.txt
set -euo pipefail; source "$(dirname "$0")/env.sh"; S=${1:?slug}; D="$REPO/reels/$S"
mkdir -p "$D/say" "$D/renders" "$D/assets/v" "$D/assets/logos"
ln -sfn "$REPO/engine/engine.js" "$D/engine_s.js"; ln -sfn "$REPO/fonts" "$D/assets/fonts"
[ -f "$D/page.html" ] || cp "$REPO/examples/encryption-cracks/page.html" "$D/page.html"; cp -n "$REPO/template/logos/"* "$D/assets/logos/" 2>/dev/null || true
echo "reels/$S ready: write script.txt + FACTS.md, then engine/voice.sh $S"
