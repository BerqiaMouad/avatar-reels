"""Align an Omni clip that SPEAKS THE SAME LINE to our voice (DTW on MFCC, qprep2 method). Speed is hard-limited to
0.85-1.18x (no visible speed-up), so only small nudges; the clip must say the same words.
python3 sync.py clip.mp4 voice.wav t0 t1 out.mp4 [--fps 30] [--lead 0.025]
Writes out.mp4 = video only, duration t1-t0, frame k shows clip time map(t0 + k/fps + lead)."""
import sys, subprocess, json, numpy as np, librosa
from scipy.ndimage import gaussian_filter1d
clip, voice, t0, t1, out = sys.argv[1], sys.argv[2], float(sys.argv[3]), float(sys.argv[4]), sys.argv[5]
FPS, LEAD, SR, HOP = 60, 0.025, 16000, 160
LO, HI = 0.85, 1.18
H = HOP / SR

def wav(src, a=None, b=None):
    cmd = ['ffmpeg', '-v', 'error'] + (['-ss', str(a), '-to', str(b)] if a is not None else []) + ['-i', src, '-vn', '-ac', '1', '-ar', str(SR), '-f', 's16le', '-']
    return np.frombuffer(subprocess.run(cmd, capture_output=True, check=True).stdout, np.int16).astype(np.float32) / 32768

def feats(x):
    M = librosa.feature.mfcc(y=x, sr=SR, n_mfcc=20, n_fft=512, win_length=400, hop_length=HOP, n_mels=40, fmin=60, fmax=7600)[1:]
    M = (M - M.mean(1, keepdims=True)) / (M.std(1, keepdims=True) + 1e-6)
    e = np.log(librosa.feature.rms(y=x, frame_length=400, hop_length=HOP)[0] + 1e-5)
    e = np.clip((e - np.percentile(e, 5)) / (np.percentile(e, 95) - np.percentile(e, 5) + 1e-9), 0, 1)
    return np.vstack([M, 0.5 * librosa.feature.delta(M, width=5)]), e

xv, xc = wav(voice, t0, t1), wav(clip)
Fv, ev = feats(xv); Fc, ec = feats(xc)
def span(e, thr=0.35, need=5):
    on = np.convolve((e > thr).astype(float), np.ones(need), 'same') >= need - 0.5
    i = np.where(on)[0]; return (i[0], i[-1] + 1) if len(i) else (0, len(e))
v0, v1 = span(ev); c0, c1 = span(ec)          # DTW only between the two speech spans; outside them run at the same mean rate
Fs, Fcs = Fv[:, v0:v1], Fc[:, c0:c1]
an = Fs / np.linalg.norm(Fs, axis=0, keepdims=True); bn = Fcs / np.linalg.norm(Fcs, axis=0, keepdims=True)
C = (1 - an.T @ bn) + 0.5 * np.abs(ev[v0:v1, None] - ec[None, c0:c1])
_, wp = librosa.sequence.dtw(C=C, step_sizes_sigma=np.array([[1, 1], [1, 2], [2, 1]]))
wp = wp[::-1]; ms = np.full(v1 - v0, np.nan)
for i in range(len(ms)):
    sel = wp[:, 0] == i
    if sel.any(): ms[i] = wp[sel, 1].mean() + c0
r = (c1 - c0) / (v1 - v0); idx = np.arange(Fv.shape[1])
m = np.empty(len(idx)); ok = ~np.isnan(ms)
m[v0:v1] = np.interp(np.arange(len(ms)), np.arange(len(ms))[ok], ms[ok])
m[:v0] = np.linspace(0, c0, v0, endpoint=False);   # head starts on the clip's first frame (= the last move's landing still)
m[v1:] = c1 + (idx[v1:] - v1) * r
m = gaussian_filter1d(m, 6.0)                       # 60 ms: kill DTW jitter
d = np.clip(np.diff(m, prepend=m[0] - r), LO, HI)   # per-hop speed limited to LO..HI
m2 = np.cumsum(d); m2 += np.mean(m[v0:v1] - m2[v0:v1])  # same mean offset as the DTW path in speech
m = m2 * H
print(f'speech voice {v0*H:.2f}-{v1*H:.2f}s clip {c0*H:.2f}-{c1*H:.2f}s rate {r:.2f}x')
dur_c = len(xc) / SR
st = json.loads(subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v', '-show_entries', 'stream=width,height,r_frame_rate', '-of', 'json', clip], capture_output=True).stdout)['streams'][0]
w, h = st['width'], st['height']; cf = eval(st['r_frame_rate'])
raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', clip, '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-'], capture_output=True, check=True).stdout
frames = np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3)
p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{w}x{h}', '-r', str(FPS), '-i', '-',
                      '-c:v', 'libx264', '-crf', '14', '-pix_fmt', 'yuv420p', out], stdin=subprocess.PIPE)
n = int(round((t1 - t0) * FPS)); speeds = []
for k in range(n):
    tv = k / FPS + LEAD
    tc = float(np.clip(np.interp(tv, idx * H, m, right=m[-1] + (tv - idx[-1] * H) * r), 0, dur_c - 1e-3))
    speeds.append(tc)
    p.stdin.write(frames[min(int(round(tc * cf)), len(frames) - 1)].tobytes())
p.stdin.close(); p.wait()
sp = np.diff(speeds) * FPS
print(out, f'{n} f, clip used {speeds[0]:.2f}-{speeds[-1]:.2f}s of {dur_c:.2f}, speed median {np.median(sp):.2f}x max {sp.max():.2f}x')
