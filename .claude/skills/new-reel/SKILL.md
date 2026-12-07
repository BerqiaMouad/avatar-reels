---
name: new-reel
description: Make one 25-35 s talking-avatar reel end to end: find a fresh topic (not burned), facts, script, voice, gflow speaking clips, lip-sync, plates, animated page, stills check, render. Use for "make a reel", "next video", "find today's topic", "reel about X".
---
# New reel (run `setup/doctor.sh` first: READY or stop)

## 1. Topic (skip if the user gave one)
- Today's date first. Search news from the last 0-48 h in the user's niche.
- Freshness test per candidate with `yt-dlp --print "%(view_count)s | %(upload_date)s | %(title)s" "ytsearch8:<topic>"`: long videos with big views but Shorts with tiny views = demand + an empty lane (pick). Many 100K+ Shorts already = burned (skip).
- Sendable test: would a viewer DM this to one specific friend? Pick one, say why in 3 lines.

## 2. Facts + script
- `bash engine/new_reel.sh <slug>`. FACTS.md: each fact + 2 sources + a DO NOT SAY list.
- script.txt: 70-90 words (~30 s). Hook in the first 4 s = a contradiction in plain words (no jargon). Beats joined by but / therefore. Last line short and quotable.
- `bash engine/voice.sh <slug>` prints `index:word@seconds`; keep it for timings.

## 3. Speaking clips (background, ~4 min each)
- `reels/<slug>/clips.txt`, one line per sentence group of 3-9 s: `NAME|front|5|exact words` (angles: front, high, side, top; vary them; names phonetic: "Open A I"). SECONDS = speech length + ~1 s, max 10.
- State the credit cost (≈ 3 × total seconds + 3 per clip), then run `bash engine/clips.sh <slug>` in the background. Write the page while it runs.
- As each clip lands: `bash engine/align.sh <slug> NAME t0 t1` (t0 = its first word's start, t1 = next clip's first word + 0.04). The whisper line must read back the words.

## 4. Plates
- `beats.json`: `{"name","end": last word end + 0.9, "shots": [{"plate": "say/NAME_al.mp4", "win": t0, "to": next t0}, ... last without "to"]}`.
- `bash engine/plates.sh <slug>` (cuts, 60 fps frames, person matte, chair masks).

## 5. The page (`reels/<slug>/page.html`, copied from examples/encryption-cracks)
Edit only the block inside `E.start(...)`. Building blocks in the example:
- `CUT` (shot boundaries), `END`, `SC` full-screen scenes `{in, out, enter, exit}` with `whipL | whipR | whipUp | pageUp`; put scenes over footage cuts so cuts are hidden; bare cuts get blur bridges in `fx`.
- `SEAT` = one slow camera push per seated shot (zoom ≤ 1.18).
- `giant(c,t,{txt,tLand,sx,sy,wf})` = huge word rising behind the head on its spoken word. `tone(c,t,i0,i1,x,y,size)` = serif caption of spoken words i0..i1, top-left.
- `logo(c,t,{n,t0,sx,sy,wf,world})` = real logo landing (svg in assets/logos, add the name to `LDS` + `ASP`); get official svgs from the company press kit or Wikimedia Commons. `chromeMark` shows how to draw a mark in code.
- `floatCard(c,t,t0,cx,cy,{yaw0,yaw1,roll,fromX}, draw)` = 3D floating card (headline/browser/post) with blur-in; inside: `chrome()` browser frame, typed headline + red marker ellipse, `xhead()` X post header, `bar()` typed pill.
- Scenes in the example: gold slam words + black silhouette, dark scrolling rows + glass card with a scramble-to-answer, ivory timeline with a moving pin.
- `foot()` = source line. `sfx()` = one event per visual hit (event names in engine/mix.py `EV`). `window.PAYOFF` = time of the last big word (riser + hit).
- Layout: text inside x 60-900, y 200-1440; one gold accent per screen; nothing over the face.

## 6. Check + render
- `bash engine/render.sh <slug> stills 0.4,2.6,6.9,...` → look at `renders/still_*.jpg` (one per scene); fix overlaps, cut-off text, unreadable lines.
- `bash engine/render.sh <slug>` → `reels/<slug>/<slug>.mp4` + `_sheet.jpg`. Check ~-14 LUFS and watch the sheet.
- Show the user the mp4. Apply notes, re-render. When approved: `bash engine/clean.sh <slug>`. Never post.
