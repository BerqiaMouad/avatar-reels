"""ElevenLabs voice-over with word timings.  python3 engine/voice.py reels/<slug>
Reads reels/<slug>/script.txt, writes voice.wav + words.json there. Needs ELEVENLABS_API_KEY and ELEVENLABS_VOICE_ID in .env."""
import json, base64, pathlib, urllib.request, sys, subprocess, ssl
REPO = pathlib.Path(__file__).resolve().parent.parent
env = dict(l.split("=", 1) for l in (REPO / ".env").read_text().splitlines() if "=" in l and not l.startswith("#"))
try:
    import certifi; ctx = ssl.create_default_context(cafile=certifi.where())
except ImportError:
    ctx = ssl.create_default_context()
out = pathlib.Path(sys.argv[1]); text = "[fast-paced, punchy storyteller] " + (out / "script.txt").read_text().strip()
body = {"text": text, "model_id": env.get("ELEVENLABS_MODEL", "eleven_v3"), "voice_settings": {"stability": 0.42, "similarity_boost": 0.84, "style": 0.36}}
req = urllib.request.Request(f"https://api.elevenlabs.io/v1/text-to-speech/{env['ELEVENLABS_VOICE_ID'].strip()}/with-timestamps?output_format=mp3_44100_192",
    data=json.dumps(body).encode(), headers={"xi-api-key": env["ELEVENLABS_API_KEY"].strip(), "Content-Type": "application/json"})
r = json.load(urllib.request.urlopen(req, timeout=180, context=ctx))
(out / "voice.mp3").write_bytes(base64.b64decode(r["audio_base64"]))
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(out / "voice.mp3"), "-ar", "48000", str(out / "voice.wav")], check=True)
a = r["alignment"]; words = []; cur = ""; st = pe = None; inb = False
for ch, s, e in zip(a["characters"], a["character_start_times_seconds"], a["character_end_times_seconds"]):
    if ch == "[": inb = True
    if inb:
        if ch == "]": inb = False
        continue
    if ch.isspace():
        if cur: words.append((cur, st, pe)); cur = ""
        continue
    if not cur: st = s
    cur += ch; pe = e
if cur: words.append((cur, st, pe))
json.dump([{"w": w, "s": round(s, 3), "e": round(e, 3)} for w, s, e in words], open(out / "words.json", "w"), indent=0)
print(len(words), "words, ends", round(words[-1][2], 2), "s")
print(" ".join(f"{i}:{w}@{s:.2f}" for i, (w, s, e) in enumerate(words)))
