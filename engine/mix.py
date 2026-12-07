"""Sound-effect mixer: one cue per on-screen event (renders/sfx-cues.json, written by the page), levels tuned by ear, voice ducking, -14 LUFS.
(pieces/trump-founded/src/mix.py: arrival/peak anchoring, 120 Hz HP, voice-band carve under words, FX_TRIM +1.5, -14 LUFS).
The page emits semantic events (renders/sfx-cues.json {t, e, n}); EV maps each to the approved sounds.
python src/mix_v3.py [events.json] [out.wav] [payoff_t]"""
import json, subprocess, sys, numpy as np, pathlib
SR = 48000; LIB = pathlib.Path(__file__).resolve().parent.parent / 'sfx'; lib = json.load(open(LIB / 'library.json'))
evf = sys.argv[1] if len(sys.argv) > 1 else 'renders/sfx-cues.json'; out = sys.argv[2] if len(sys.argv) > 2 else 'renders/audio_v3.wav'
SHUT = ['mx-shutter-camera', 'mk-shutter', 'mx-shutter-camera', 'mx-shutter-hard']; WH = ['mx-whoosh-cine-normal', 'mk-whoosh-air', 'mx-whoosh-fast-1']
cnt = {}
def rot(arr, k): cnt[k] = cnt.get(k, -1) + 1; return arr[cnt[k] % len(arr)]
EV = {   # event -> [(dt, id, db, opts)]   levels copied from trump-founded sfxCues (card/article/object/logo/number roll)
    'widget-birth':  lambda e: [(0, 'mx-click-cine', -11), (0, rot(['mx-whoosh-high-fast-1', 'mx-whoosh-high-fast-2'], 'card'), -14)],
    'card-birth':    lambda e: [(0.08, 'mk-paper-slide', -11), (0, 'mx-click-cine', -12)],
    'card-slide':    lambda e: [(0, rot(['mx-whoosh-high-fast-1', 'mx-whoosh-high-fast-2'], 'card'), -14 - 2 * min(e.get('n', 0), 2))] + ([(0, 'mx-click-cine', -11)] if e.get('n', 0) <= 1 else []),
    'giant-rise':    lambda e: [(0, rot(SHUT, 'shut'), -12)],
    'keyword-land':  lambda e: [(0, 'mx-shutter-hard', -10), (0, 'mk-hit-wood', -13)],
    'zoom-through':  lambda e: [(0, rot(WH, 'wh'), -15)],
    'zoom-through-bloom': lambda e: [(0, 'mx-whoosh-cine-normal', -13)],
    'label':         lambda e: [(0, 'mx-click-select-1', -13)],
    'strike':        lambda e: [(0, 'mx-click-select-2', -13)],
    'tick':          lambda e: [(0, 'mx-click-select-1', -13)],
    'row-type':      lambda e: [(0, 'mx-type-key', -17)],
    'typing':        lambda e: [(0, 'mx-type-key-run', -19, {'a': 'start'})],
    'counter-roll':  lambda e: [(0, 'mx-gear-speed', -16)],
    'counter-land':  lambda e: [(0, 'mk-gear-lock', -12)],
}
cues = [{'t': 0.0, 'f': 'mx-shutter-hard', 'db': -7}, {'t': 0.0, 'f': 'mk-impact-fast', 'db': -11}]   # frame 0: one punch
for e in json.load(open(evf)):
    for x in EV[e['e']](e): cues.append({'t': e['t'] + x[0], 'f': x[1], 'db': x[2], **(x[3] if len(x) > 3 else {})})
if len(sys.argv) > 3:                                     # THE payoff: 0.5 s swell straight into the loudest hit
    p = float(sys.argv[3]); cues = [c for c in cues if abs(c['t'] - p) > 0.1]
    cues += [{'t': p - 0.12, 'f': 'mk-riser-trailer', 'db': -8, 'tail': 0.55, 'stop': True}, {'t': p, 'f': 'mk-impact-fast', 'db': 0}, {'t': p, 'f': 'mk-hit-wood', 'db': -2}]
cues.sort(key=lambda c: c['t'])

def rd(f, af=None):
    cmd = ['ffmpeg', '-v', 'error', '-i', str(f)] + (['-af', af] if af else []) + ['-ac', '1', '-ar', str(SR), '-f', 'f32le', '-']
    return np.frombuffer(subprocess.run(cmd, capture_output=True, check=True).stdout, np.float32)
voice = rd('voice.wav')
r10 = lambda x: np.sqrt((x[:len(x) // 480 * 480].reshape(-1, 480) ** 2).mean(1))
vr = r10(voice); vmed = np.median(vr[vr > vr.max() * 10 ** (-40 / 20)]); speech = vr > vmed * 10 ** (-20 / 20)
FX_TRIM = 1.5
DUR = len(voice) / SR + 0.3; mix = np.zeros(int(DUR * SR) + SR, np.float32); mix[:len(voice)] += voice
for c in cues:
    e = lib[c['f']]; an = e['an']; fam = (e.get('family') or '') + ' ' + c['f']
    anchor = 0.0 if c.get('a') == 'start' else (an['peak_t'] if ('whoosh' in fam or 'riser' in fam) else an['arrive'])
    raw = rd(LIB / e['file'])
    if c.get('tail'):
        k = int(an['peak_t'] * SR); raw = raw[max(0, k - int(c['tail'] * SR)):k].copy(); anchor = len(raw) / SR
        f = int(0.02 * SR); raw[-f:] *= np.linspace(1, 0, f)
    t0 = c['t'] - anchor; over = speech[max(0, int(t0 * 100)):int((t0 + len(raw) / SR) * 100) + 1].any()
    af = 'highpass=f=120' + (',equalizer=f=550:t=o:w=1.8:g=-6' if over else '')
    s = np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', '-', '-af', af, '-f', 'f32le', '-'],
                                     input=raw.tobytes(), capture_output=True, check=True).stdout, np.float32)
    s = s / (r10(s).max() + 1e-9) * vmed * 10 ** ((c['db'] + FX_TRIM) / 20)
    i = int(round(t0 * SR))
    if i < 0: s = s[-i:]; i = 0
    s = s[:len(mix) - i]; mix[i:i + len(s)] += s
mix = mix[:int(DUR * SR)]; raw = out + '.raw.wav'
subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', '-', raw], input=mix.tobytes(), check=True)
m = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', raw, '-af', 'loudnorm=I=-14:TP=-1.5:LRA=20:print_format=json', '-f', 'null', '-'], capture_output=True, text=True).stderr
j = json.loads(m[m.rindex('{'):m.rindex('}') + 1]); gdb = -14 - float(j['input_i'])
subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', raw, '-af', f'volume={gdb:.2f}dB,alimiter=limit=0.84:attack=5:release=80:level=false', '-ac', '2', out], check=True)
pathlib.Path(raw).unlink(); print(f'{len(cues)} cues -> {out}, gain {gdb:+.2f} dB')
