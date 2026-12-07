"""One-time: generate the 19 sound effects the mixer uses with ElevenLabs sound effects, analyse them, write sfx/library.json.
.venv/bin/python setup/sfx.py   (re-run with --force to regenerate). Uses a few hundred ElevenLabs credits once. No music, ever."""
import json, pathlib, subprocess, sys, ssl, urllib.request, numpy as np
REPO = pathlib.Path(__file__).resolve().parent.parent; OUT = REPO / 'sfx'; (OUT / 'lib').mkdir(parents=True, exist_ok=True)
env = dict(l.split('=', 1) for l in (REPO / '.env').read_text().splitlines() if '=' in l and not l.startswith('#'))
try:
    import certifi; ctx = ssl.create_default_context(cafile=certifi.where())
except ImportError:
    ctx = ssl.create_default_context()
SR = 48000
# id -> (prompt, seconds). ids are what engine/mix.py asks for; keep them.
SFX = {
  'mx-shutter-camera':     ('single crisp DSLR camera shutter click, dry, close mic', 0.6),
  'mk-shutter':            ('mechanical camera shutter, one quick snap, punchy', 0.6),
  'mx-shutter-hard':       ('hard heavy camera shutter slam, one hit, tight transient', 0.6),
  'mx-whoosh-cine-normal': ('cinematic air whoosh pass-by, smooth, mid length, no tone', 1.0),
  'mk-whoosh-air':         ('soft fast air whoosh swipe, clean', 0.8),
  'mx-whoosh-fast-1':      ('very fast short whoosh swish, transition', 0.6),
  'mx-whoosh-high-fast-1': ('high pitched fast swish, light, UI card flying in', 0.5),
  'mx-whoosh-high-fast-2': ('quick bright swipe swoosh, short, UI motion', 0.5),
  'mx-click-cine':         ('deep clean cinematic UI click, single', 0.4),
  'mk-paper-slide':        ('sheet of paper sliding quickly across a desk', 0.7),
  'mk-hit-wood':           ('short punchy wooden knock hit, single, dry', 0.5),
  'mx-click-select-1':     ('soft modern interface select click, single', 0.3),
  'mx-click-select-2':     ('crisp tiny pop click, interface tap, single', 0.3),
  'mx-type-key':           ('one mechanical keyboard key press, close', 0.3),
  'mx-type-key-run':       ('fast typing on a mechanical keyboard, short burst', 1.5),
  'mx-gear-speed':         ('fast ratchet gear spinning, mechanical counter rolling', 1.2),
  'mk-gear-lock':          ('mechanical gear clunk lock into place, single', 0.6),
  'mk-impact-fast':        ('deep fast cinematic impact hit, short boom, no reverb tail', 1.0),
  'mk-riser-trailer':      ('short tense cinematic noise riser building up, no melody, ends abruptly', 1.5),
}
force = '--force' in sys.argv; lib = {}
for k, (prompt, dur) in SFX.items():
    wav = OUT / 'lib' / f'{k}.wav'
    if force or not wav.exists():
        req = urllib.request.Request('https://api.elevenlabs.io/v1/sound-generation', data=json.dumps({'text': prompt, 'duration_seconds': max(0.5, dur), 'prompt_influence': 0.6}).encode(),
                                     headers={'xi-api-key': env['ELEVENLABS_API_KEY'].strip(), 'Content-Type': 'application/json'})
        mp3 = urllib.request.urlopen(req, timeout=120, context=ctx).read(); tmp = wav.with_suffix('.mp3'); tmp.write_bytes(mp3)
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(tmp), '-ac', '1', '-ar', str(SR), str(wav)], check=True); tmp.unlink(); print('made', k)
    x = np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', str(wav), '-f', 'f32le', '-ac', '1', '-ar', str(SR), '-'], capture_output=True, check=True).stdout, np.float32)
    r = np.sqrt((x[:len(x) // 480 * 480].reshape(-1, 480) ** 2).mean(1)) + 1e-9
    lib[k] = {'file': f'lib/{k}.wav', 'family': k.split('-')[1], 'an': {'peak_t': round(float(r.argmax()) / 100, 3), 'arrive': round(float(np.argmax(r > r.max() * 0.3)) / 100, 3)}}
json.dump(lib, open(OUT / 'library.json', 'w'), indent=1); print(len(lib), 'sounds ->', OUT / 'library.json')
