# Avatar Reels: Claude's operating manual

This repo turns a topic into a 25-35 s vertical talking-avatar reel: your AI avatar speaks (Google Flow Omni clips via `gflow`), your voice (ElevenLabs), with premium kinetic type, real logos, animated headline cards, whip transitions and a sound-effects mix, rendered frame by frame in code.

## Gate: every session starts here
1. Run `bash setup/doctor.sh`. Read every ✘ line.
2. If anything is missing, fix it IN THIS ORDER before any reel work, doing what you can yourself and telling the user exactly what only they can do:
   - tools / venv / fonts / whisper / matting → run `bash setup/install.sh` (long first run; run it in the background and report progress).
   - `gflow` signed in → the user runs `gflow auth login` (a browser opens once; they sign in with the Google account that has Flow credits). Do not try to sign in for them.
   - `.env` → `cp .env.example .env` and ask the user to paste their ElevenLabs API key and voice id INTO THE FILE themselves. Never ask for keys in chat, never print `.env`.
   - sound effects → `.venv/bin/python setup/sfx.py` (one time).
   - avatar → ask the user for a sharp, well-lit front photo saved as `me/avatar.jpg`, ask what they wear (write it to `me/look.txt`), then `bash setup/avatar.sh`. Show the 6 plates in `me/plates/` and redo any where the face or chair drifts.
3. Re-run the doctor until it prints READY. Then follow `.claude/skills/new-reel/SKILL.md`.

## Rules
- Never post anywhere. The reel is done when the user has watched it; posting is theirs.
- Costs: ~110 Flow credits and ~1 min of ElevenLabs per 30 s reel. Say the cost before generating clips; never regenerate clips without asking.
- No music in reels: voice + sound effects only.
- Real company/product logos, never the name typed as plain text. Headlines, posts and browser windows are animated cards, never flat text.
- Every claim on screen carries a small source line; FACTS.md lists what NOT to say.
- Delete intermediates when a reel is approved: `engine/clean.sh <slug>`.
