#!/usr/bin/env python3
"""High-quality person matte for a video range (Apple Silicon / MPS).

  studio/tools/matting/.venv/bin/python studio/tools/matting/matte_video.py IN.mp4 OUT_DIR \
      [--range A:B ...] [--margin 4] [--model matanyone2] [--cuts 827,1502] [--mov] [--rgba]

Ranges are SOURCE frame numbers, A inclusive, B exclusive (same convention as the edits' SEGS). Overlapping or touching
ranges (after the margin) are merged; every range is split at camera cuts (auto-detected + --cuts) and each shot is
matted from scratch (the temporal models reset their memory per shot).

Writes, named by 0-based SOURCE frame number:
  OUT_DIR/alpha/%05d.png   8-bit grey alpha (drop-in for the old Apple Vision mattes)
  OUT_DIR/fg/%05d.png      decontaminated foreground colour (straight, not premultiplied): composite as fg*a + bg*(1-a)
                           with THIS fg instead of the source frame, and the light halo / dark fringe from the room is gone
  OUT_DIR/rgba/%05d.png    (--rgba) fg + alpha in one straight-alpha RGBA PNG
  OUT_DIR/shot_A-B.mov     (--mov) ProRes 4444 with alpha per shot (fg + alpha), 10-bit
  OUT_DIR/manifest.json    shots, model, settings, timing

Models: matanyone2 (default, best: CVPR 2026 memory-propagation matting; first-frame mask = BiRefNet-HR-matting clipped to an RVM person prior; NON-COMMERCIAL licence),
        rvm (Robust Video Matting resnet50, ~10x faster, softer hair), birefnet_hr (per-frame 2048 px, slow, flickers).
Post: edge-aware temporal smoothing (alpha averaged with neighbours only where the picture did not move),
      alpha floor/ceiling clean-up, blur-fusion foreground estimation (Forte & Pitie 2021) for colour decontamination.
"""
import os, sys, json, time, argparse, subprocess, threading, queue, collections
import numpy as np, cv2

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mlib


def probe(path):
    o = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-count_packets', '-show_entries',
                        'stream=width,height,r_frame_rate,nb_read_packets', '-of', 'json', path], capture_output=True, text=True).stdout
    s = json.loads(o)['streams'][0]
    n, d = s['r_frame_rate'].split('/')
    return int(s['width']), int(s['height']), float(n) / float(d), int(s['nb_read_packets'])


def read_frames(path, a, b, w, h):
    """Yield frames a..b-1 (0-based source frame numbers) as uint8 RGB, frame-exact."""
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', path, '-vf', f'trim=start_frame={a}:end_frame={b},setpts=PTS-STARTPTS',
                          '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], stdout=subprocess.PIPE, bufsize=w * h * 3 * 4)
    sz = w * h * 3
    for _ in range(a, b):
        buf = p.stdout.read(sz)
        if len(buf) < sz: break
        yield np.frombuffer(buf, np.uint8).reshape(h, w, 3)
    p.stdout.close(); p.wait()


def detect_cuts(path, a, b, w, h, thr=28.0):
    """Camera cuts inside [a,b): frame n is a cut if the 96x54 grey frame differs from n-1 by > thr (mean abs, 0-255)
    and by > 4x the local median difference."""
    prev, diffs = None, []
    for f in read_frames(path, a, b, w, h):
        g = cv2.resize(cv2.cvtColor(f, cv2.COLOR_RGB2GRAY), (96, 54), interpolation=cv2.INTER_AREA).astype(np.float32)
        diffs.append(0.0 if prev is None else float(np.abs(g - prev).mean())); prev = g
    d = np.array(diffs); cuts = []
    for i in range(1, len(d)):
        loc = np.median(d[max(1, i - 15):i + 15]) + 1e-3
        if d[i] > thr and d[i] > 4 * loc: cuts.append(a + i)
    return cuts


def shots_from(ranges, margin, nframes, cuts):
    rs = sorted((max(0, a - margin), min(nframes, b + margin)) for a, b in ranges)
    merged = []
    for a, b in rs:
        if merged and a <= merged[-1][1]: merged[-1][1] = max(merged[-1][1], b)
        else: merged.append([a, b])
    shots = []
    for a, b in merged:
        cs = [c for c in sorted(set(cuts)) if a < c < b]
        edges = [a] + cs + [b]
        shots += [(edges[i], edges[i + 1]) for i in range(len(edges) - 1)]
    return shots


class Writer(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True); self.q = queue.Queue(maxsize=16); self.start()

    def run(self):
        while True:
            job = self.q.get()
            if job is None: break
            path, img = job
            cv2.imwrite(path, img, [cv2.IMWRITE_PNG_COMPRESSION, 1])
            self.q.task_done()

    def put(self, path, img): self.q.put((path, img))

    def close(self): self.q.put(None); self.join()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('input'); ap.add_argument('out_dir')
    ap.add_argument('--range', action='append', default=[], help='A:B source frames (B exclusive); repeatable; default whole clip')
    ap.add_argument('--seconds', action='store_true', help='--range values are seconds instead of frames')
    ap.add_argument('--margin', type=int, default=4, help='extra frames matted before/after each range (default 4)')
    ap.add_argument('--model', default='matanyone2', choices=['matanyone2', 'best', 'rvm', 'birefnet_hr'])
    ap.add_argument('--max-size', type=int, default=720, help='matanyone2 processing short side (default 720: same edges as 1080 in tests, ~4x faster; 1080 = native)')
    ap.add_argument('--keep-objects', action='store_true', help='keep every salient object BiRefNet finds (mic arms, chairs); default clips the first mask to the person')
    ap.add_argument('--cuts', default='', help='extra camera-cut frame numbers, comma separated')
    ap.add_argument('--no-autocut', action='store_true')
    ap.add_argument('--no-smooth', action='store_true', help='skip the edge-aware temporal smoothing')
    ap.add_argument('--no-fg', action='store_true', help='skip foreground decontamination output')
    ap.add_argument('--rgba', action='store_true', help='also write straight-alpha RGBA PNGs')
    ap.add_argument('--mov', action='store_true', help='also write ProRes 4444 + alpha .mov per shot')
    args = ap.parse_args()

    W, H, fps, N = probe(args.input)
    ranges = []
    for r in args.range or [f'0:{N}']:
        a, b = r.split(':')
        a, b = (round(float(a) * fps), round(float(b) * fps)) if args.seconds else (int(a), int(b))
        ranges.append((a, b))
    cuts = [int(c) for c in args.cuts.split(',') if c.strip()]
    pre = shots_from(ranges, args.margin, N, [])
    if not args.no_autocut:
        for a, b in pre: cuts += detect_cuts(args.input, a, b, W, H)
    shots = shots_from(ranges, args.margin, N, cuts)
    print(f'{args.input}: {W}x{H} @ {fps:g} fps, {N} frames; cuts {sorted(set(cuts))}; shots {shots}', flush=True)

    out = args.out_dir
    for d in ['alpha'] + ([] if args.no_fg else ['fg']) + (['rgba'] if args.rgba else []):
        os.makedirs(f'{out}/{d}', exist_ok=True)
    name = 'matanyone2' if args.model == 'best' else args.model
    if name == 'matanyone2': model = mlib.MatAnyone2(max_size=args.max_size, person_only=not args.keep_objects)
    elif name == 'rvm': model = mlib.RVM('resnet50')
    else: model = mlib.BiRefNet('ZhengPeng7/BiRefNet_HR-matting')

    wr = Writer()
    log = {'input': os.path.abspath(args.input), 'size': [W, H], 'fps': fps, 'model': name, 'ranges': ranges, 'margin': args.margin,
           'cuts': sorted(set(cuts)), 'shots': [], 'naming': '0-based source frame number, %05d',
           'smooth': not args.no_smooth, 'fg': 'blur-fusion decontaminated' if not args.no_fg else None}
    T0 = time.time(); total = 0
    for a, b in shots:
        t0 = time.time(); model.reset()
        mov = None
        if args.mov:
            mov = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgba', '-s', f'{W}x{H}', '-r', f'{fps:g}',
                                    '-i', '-', '-c:v', 'prores_ks', '-profile:v', '4444', '-pix_fmt', 'yuva444p10le', '-vendor', 'apl0',
                                    f'{out}/shot_{a:05d}-{b:05d}.mov'], stdin=subprocess.PIPE)
        # stream: keep a 3-frame window (prev, cur, next) for the temporal smoothing
        buf_img, buf_a = [], []

        def emit(n, img, al):
            al = mlib.clean_alpha(al)
            a8 = (al * 255 + .5).clip(0, 255).astype(np.uint8)
            wr.put(f'{out}/alpha/{n:05d}.png', a8)
            if not args.no_fg or args.rgba or mov:
                fg = mlib.blur_fusion_fg(img, a8.astype(np.float32) / 255)
                if not args.no_fg: wr.put(f'{out}/fg/{n:05d}.png', fg[:, :, ::-1].copy())
                if args.rgba: wr.put(f'{out}/rgba/{n:05d}.png', np.dstack([fg[:, :, ::-1], a8]))
                if mov: mov.stdin.write(np.dstack([fg, a8]).tobytes())

        frames = read_frames(args.input, a, b, W, H)
        n = a
        cache = collections.deque()
        def tee():
            for f in frames:
                cache.append(f)
                yield f
        for i, (al, _) in enumerate(model.run(tee())):
            img = cache.popleft()
            buf_img.append(img); buf_a.append(al)
            if args.no_smooth:
                emit(a + i, img, al); buf_img.clear(); buf_a.clear(); continue
            if len(buf_a) == 2 and i == 1:      # first frame of shot: one-sided
                emit(a, buf_img[0], mlib.temporal_smooth([buf_a[0], buf_a[0], buf_a[1]], [buf_img[0], buf_img[0], buf_img[1]]))
            if len(buf_a) == 3:
                emit(a + i - 1, buf_img[1], mlib.temporal_smooth(buf_a, buf_img))
                buf_img.pop(0); buf_a.pop(0)
        if not args.no_smooth and buf_a:
            if len(buf_a) == 1: emit(b - 1, buf_img[0], buf_a[0])
            else: emit(b - 1, buf_img[-1], mlib.temporal_smooth([buf_a[-2], buf_a[-1], buf_a[-1]], [buf_img[-2], buf_img[-1], buf_img[-1]]))
        if mov: mov.stdin.close(); mov.wait()
        dt = time.time() - t0; total += b - a
        log['shots'].append({'in': a, 'out': b, 'frames': b - a, 'sec': round(dt, 1), 's_per_frame': round(dt / max(1, b - a), 3)})
        print(f'shot {a}-{b}: {b - a} frames in {dt:.0f}s ({dt / max(1, b - a):.2f} s/frame)', flush=True)
    wr.close()
    log['total_frames'] = total; log['total_sec'] = round(time.time() - T0, 1)
    json.dump(log, open(f'{out}/manifest.json', 'w'), indent=1)
    print(f'done: {total} frames in {time.time() - T0:.0f}s -> {out}')


if __name__ == '__main__':
    main()
