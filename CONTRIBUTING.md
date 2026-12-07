# Contributing

PRs welcome, especially:
- **New scenes / components** for `examples/` pages (headline cards, charts, maps, transitions). Keep them pure functions of time (`t`), so frames render deterministically.
- **New avatar sets** in `setup/avatar.sh` (other studios, outfits, angles).
- **Linux / Windows support** for `setup/install.sh` and `setup/doctor.sh`.
- **Better topic scouting** in `.claude/skills/new-reel/SKILL.md`.

Before opening a PR: run `bash setup/doctor.sh`, render a reel, and attach its `_sheet.jpg`. Never commit `.env`, `me/` or rendered reels (they're git-ignored).
