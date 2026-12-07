#!/bin/bash
# engine/clips.sh <slug>  -> one gflow Omni speaking clip per line of reels/<slug>/clips.txt
# clips.txt lines:  NAME|ANGLE|SECONDS|exact words      ANGLE = front | high | side | top   (SECONDS <= 10)
# Spell names phonetically in the words (Open A I, A I). Waits 100 s between submits (keeps Flow's bot check away).
set -euo pipefail; source "$(dirname "$0")/env.sh"; D="$REPO/reels/$1"; P="$REPO/me/plates"
desc(){ case $1 in front) echo "front wide three-quarter, full body";; high) echo "high angle from the front looking down about 45 degrees, full body, lots of floor";;
  side) echo "clean side profile at seated eye level, full body";; top) echo "true top-down overhead, camera directly above looking straight down";; esac; }
LOOK=$(cat "$REPO/me/look.txt" 2>/dev/null || echo "same clothes as in the reference images")
first=1
while IFS='|' read -r NAME ANGLE DUR WORDS; do
  [ -z "${NAME// }" ] || [[ $NAME == \#* ]] && continue
  [ -f "$D/say/$NAME.mp4" ] && { echo "$NAME exists"; continue; }
  [ $first = 1 ] || sleep 100; first=0
  gflow video r2v --ref "$P/$ANGLE.jpg" --ref "$REPO/me/avatar.jpg" --ref "$P/close.jpg" --model omni-1.2-flash --duration "$DUR" --resolution 720p \
    --max-credits $(( DUR * 3 + 3 )) --out-file "$D/say/$NAME.mp4" \
    "Image 1 is the exact shot: same camera angle ($(desc $ANGLE)), same chair, same studio, same light, $LOOK. The person's face, hair and glasses (if any) are EXACTLY the person in images 2 and 3: keep their identity perfectly in every frame. Static locked-off tripod, the camera does not move at all. They talk with confident small natural hand gestures at real-time speed. Right at the start they say, clearly and at a natural fast pace, exactly these words in English: \"$WORDS\" Then they stop talking and keep looking at the camera." \
    > "$D/say/$NAME.log" 2>&1 && echo "$NAME ok $(date +%H:%M:%S)" || echo "$NAME FAILED (see say/$NAME.log)"
done < "$D/clips.txt"
gflow credits list 2>&1 | tail -3
