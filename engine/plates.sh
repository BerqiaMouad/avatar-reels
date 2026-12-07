#!/bin/bash
# engine/plates.sh <slug>  -> cuts the aligned clips on beats.json "shots" into 60 fps plates + person matte + chair masks (~5 min)
set -euo pipefail; source "$(dirname "$0")/env.sh"; cd "$REPO/reels/$1"
OUT=$("$PY" - "$REPO" <<'PYEOF'
import json,sys
B=json.load(open('beats.json')); S=B['shots']; ROOM=sys.argv[1]+'/me/plates/room.jpg'
ends=[s['to'] for s in S[:-1]]+[B['end']]; fr=[0]+[round(e*60) for e in ends]; segs=[]; skip=[]
for i,s in enumerate(S):
  p=s['plate']; n=fr[i+1]-fr[i]
  if p in('room','void'): segs.append(f"{ROOM}:0:{n}"); skip.append(str(i))
  else: segs.append(f"{p}:{max(0,round((fr[i]/60-s.get('win',0))*60))}:{n}")
print(' '.join(segs) + '|' + (','.join(skip) or '-1'))
PYEOF
)
SEGS=${OUT%|*}; SKIP=${OUT#*|}
IN=(); F=""; i=0; CF=""; acc=0
for s in $SEGS; do IFS=: read -r c a d <<< "$s"
  if [[ $c == *.jpg || $c == *.png ]]; then IN+=(-loop 1 -framerate 60 -t $(( (a + d) / 60 + 2 )) -i "$c"); else IN+=(-i "$c"); fi
  F+="[$i:v]fps=60,tpad=stop_mode=clone:stop_duration=2,trim=start_frame=$a:end_frame=$((a+d)),setpts=PTS-STARTPTS,scale=1080:1920:flags=lanczos,setsar=1,format=yuv420p[s$i];"
  [ $i -gt 0 ] && CF+="$acc,"; acc=$((acc+d)); i=$((i+1)); done
for ((k=0;k<i;k++)); do F+="[s$k]"; done; F+="concat=n=$i:v=1[v]"
ffmpeg -v error -y "${IN[@]}" -filter_complex "$F" -map "[v]" -c:v libx264 -crf 12 -frames:v $acc edit60.mp4
rm -rf assets/v60 assets/m60 matte; mkdir -p assets/v60 assets/v
ffmpeg -v error -y -i edit60.mp4 -q:v 2 assets/v60/%04d.jpg
echo "{\"n\":$(ls assets/v60 | wc -l | tr -d ' ')}" > assets/v60/count.json
"$PY" -c "import json;json.dump({'fps':60,'n':0,'map':[[0,0],[100.0,100.0]],'jumps':[],'cuts':[round(int(x)/60,4) for x in '${CF%,}'.split(',') if x]},open('assets/v/meta.json','w'))"
"$PY" "$REPO/engine/matte_video.py" edit60.mp4 matte --model rvm --cuts "${CF%,}" > matte.log 2>&1
SKIP=$SKIP "$PY" "$REPO/engine/chairmask.py" "${CF%,}"
echo "plates ready ($acc frames)"
