# avatar-reels

Turn a news topic into a 30-second talking-avatar reel with Claude Code: **your AI twin** speaks the script (Google Flow Omni via [gflow](https://github.com/ffroliva/gflow-cli)), in **your voice** (ElevenLabs), with kinetic type, real logos, 3D headline cards, whip transitions and a sound-effects mix, all rendered in code. No editor and no After Effects.

[![demo](docs/demo.jpg)](docs/demo.mp4)

▶ [Watch the demo reel](docs/demo.mp4), made with this repo: script, voice, clips, edit and sound.

## Quick start
```bash
git clone https://github.com/BerqiaMouad/avatar-reels && cd avatar-reels && claude
```
Then type **"set me up"**. Claude runs `setup/doctor.sh`, installs what's missing, and tells you the three things only you can do:
1. Sign in to Google Flow once: `gflow auth login`.
2. Paste your ElevenLabs key + voice id into `.env`.
3. Drop a front photo of yourself in `me/avatar.jpg`. Claude then builds your studio plates (6 angles).

Then: **"make a reel about <topic>"**, or **"find today's topic"**.

## What you need
- A Mac (Apple Silicon recommended) with [Homebrew](https://brew.sh) and [Claude Code](https://claude.com/claude-code)
- A Google account with Flow credits (≈110 credits per 30 s reel)
- An ElevenLabs account (best with a cloned voice)

## How a reel is made
topic (fresh, not burned) → facts + script → voice + word timings → speaking clips per sentence (4 camera angles) → lip-sync alignment → 60 fps plates + person matte → animated page (canvas, every value a function of time) → stills check → render + SFX mix → you watch. It never posts for you.

See `CLAUDE.md` and `.claude/skills/new-reel/SKILL.md` for the full process, and `examples/encryption-cracks/` for a real reel's script, facts, shots and page.

Contributions welcome: see CONTRIBUTING.md.

MIT licensed. Bundled fonts are OFL; Clash Display is downloaded from Fontshare during setup.
