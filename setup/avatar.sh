#!/bin/bash
# setup/avatar.sh  -> me/plates/{front,high,side,top,close,room}.jpg from me/avatar.jpg with gflow (Nano Banana Pro, ~6 images)
# Every reel's speaking clips are generated FROM these plates, so they fix your set, chair, outfit and angles. Re-run with --force to redo.
set -euo pipefail; REPO="$(cd "$(dirname "$0")/.." && pwd)"; cd "$REPO"; export GFLOW_CLI_UPDATE_CHECK=0
[ -f me/avatar.jpg ] || { echo "put a sharp front photo of yourself at me/avatar.jpg first"; exit 1; }
mkdir -p me/plates; F=${1:-}
SET="${SET:-a minimal warm ivory photo studio with a seamless ivory backdrop and floor, one oak and cream boucle lounge armchair, soft large window light from the left}"
LOOK=$(cat me/look.txt 2>/dev/null || echo "wearing a plain black crew-neck sweater, black trousers and black sneakers"); echo "$LOOK" > me/look.txt
gen(){ [ -f me/plates/$1.jpg ] && [ "$F" != --force ] && { echo "$1 exists"; return; }
  gflow image generate --model nano-pro --aspect 9:16 $2 --out-file me/plates/$1.png "$3" && sips -s format jpeg me/plates/$1.png --out me/plates/$1.jpg >/dev/null && rm me/plates/$1.png && echo "$1 ok"; }
P="the exact person from the reference photo (same face, hair, glasses if any, beard if any), $LOOK, sitting relaxed in the armchair with legs crossed, in $SET. Photorealistic, 35mm, natural skin, no text."
gen front "--ref me/avatar.jpg" "Front wide three-quarter shot, full body, camera at chest height: $P"
gen close "--ref me/avatar.jpg" "Medium close-up from the chest up, looking into the lens: $P"
gen high  "--ref me/plates/front.jpg --ref me/avatar.jpg" "Same scene as image 1, now from a high angle in front looking down about 45 degrees, full body, lots of floor visible: $P"
gen side  "--ref me/plates/front.jpg --ref me/avatar.jpg" "Same scene as image 1, now a clean side profile at seated eye level, full body: $P"
gen top   "--ref me/plates/front.jpg --ref me/avatar.jpg" "Same scene as image 1, now a true top-down overhead shot, camera directly above looking straight down: $P"
gen room  "--ref me/plates/front.jpg" "Exactly image 1 with the person removed: the same empty armchair in the same studio, same framing and light. Nobody in the frame."
echo "check the 6 plates in me/plates (same face, same chair, same light). Redo one with: rm me/plates/<name>.jpg && setup/avatar.sh"
