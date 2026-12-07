"use strict";
// Shared engine for the avatar-explainer versions (v1/v2/v3.html). Rules: ../AVATAR-EXPLAINER-BIBLE.md v0.3,
// devices/camera-study.md, devices/type-depth-study.md.
// Layers back -> front, all world-locked (they ride the camera): room plate (parallax 0.85) -> V.back -> plate masked
// to chair + person -> V.front -> screen FX (bloom, invert, person flash, grain). Motion blur = sub-frame accumulation.
const W = 1080, H = 1920, FPS = 60;
const E = window.E = { W, H, FPS, ax: 540, ay: 760 };
const cv = document.getElementById('c'), G = cv.getContext('2d');
const mk = () => { const c = document.createElement('canvas'); c.width = W; c.height = H; return c; };
const WORLD = mk(), wg = WORLD.getContext('2d'), ACC = mk(), ag = ACC.getContext('2d');
const MASK = mk(), mg = MASK.getContext('2d'), MID = mk(), md = MID.getContext('2d'), TMP = mk(), tg = TMP.getContext('2d');
E.mk = mk;

// ---------- math ----------
E.clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
E.lerp = (a, b, p) => a + (b - a) * p;
E.bez = (x1, y1, x2, y2) => {                                   // CSS cubic-bezier, bisection (robust for x1 near 1)
  const B = (a, b, t) => 3 * (1 - t) * (1 - t) * t * a + 3 * (1 - t) * t * t * b + t * t * t;
  return p => { if (p <= 0) return 0; if (p >= 1) return 1; let lo = 0, hi = 1, t = p;
    for (let i = 0; i < 28; i++) { t = (lo + hi) / 2; if (B(x1, x2, t) < p) lo = t; else hi = t; } return B(y1, y2, t); };
};
E.EZ = {                                                        // measured curves (camera/type studies)
  out: E.bez(0.16, 1, 0.3, 1), accent: E.bez(0.30, 0, 0.45, 1), build: E.bez(0.28, 0.42, 0.35, 0.90),
  through: E.bez(0.70, 0, 0.20, 1), fly: E.bez(0.97, 0.12, 0.43, 1.05), snapOut: E.bez(0.90, 0.20, 0.15, 0.85),
  inout: E.bez(0.45, 0, 0.55, 1), in: E.bez(0.4, 0, 1, 1), card: E.bez(0.2, 0.8, 0.3, 1), whipOut: E.bez(0.7, 0, 1, 0.5),
  lin: p => p,
};
E.prog = (t, t0, dur, ez = E.EZ.out) => ez(E.clamp((t - t0) / dur));
E.f = n => n / FPS;                                              // frames -> seconds

// ---------- camera track: keys {t, z, x, y, r, e} (e = the ease INTO this key), zoom in log space ----------
E.track = keys => { keys.forEach((k, i) => { if (i && k.t <= keys[i - 1].t) throw new Error('cam keys out of order @' + i + ' ' + k.t); });
  return t => E.cover(E.track0(keys)(t)); };
E.cover = c => {                                                  // the real Omni frame must always fill the screen
  const z = Math.max(1.0, c.z), ax = E.ax, ay = E.ay;
  return { ...c, z, x: E.clamp(c.x || 0, -(W - ax) * (z - 1), ax * (z - 1)), y: E.clamp(c.y || 0, -(H - ay) * (z - 1), ay * (z - 1)) };
};
E.track0 = keys => t => {
  if (t <= keys[0].t) return { ...keys[0] };
  let i = 1; while (i < keys.length - 1 && t > keys[i].t) i++;
  const a = keys[i - 1], b = keys[i], p = (b.e || E.EZ.lin)(E.clamp((t - a.t) / (b.t - a.t)));
  return { z: a.z * Math.pow(b.z / a.z, p), x: E.lerp(a.x || 0, b.x || 0, p), y: E.lerp(a.y || 0, b.y || 0, p), r: E.lerp(a.r || 0, b.r || 0, p) };
};

// ---------- lip-sync warp (voice time -> Omni time), pairs = one stretch each, jump at the next pair ----------
let MAP = [[0, 0], [1, 1]];
E.warp = t => { let i = 0; while (i < MAP.length - 2 && t >= MAP[i + 1][0]) i++; const a = MAP[i], b = MAP[i + 1];
  return a[1] + (t - a[0]) * (b[1] - a[1]) / Math.max(1e-6, b[0] - a[0]); };     // polyline; jumps = 1 ms steps (src/prep.py)
let JUMPS = [];
E.jumps = () => JUMPS;                                           // voice times where the footage jumps (hide each in a move)

// ---------- images (lazy, LRU) ----------
const READY = new Map(), PEND = new Map();
function need(src) {
  if (READY.has(src)) { const i = READY.get(src); READY.delete(src); READY.set(src, i); return Promise.resolve(i); }
  if (!PEND.has(src)) PEND.set(src, new Promise(r => { const i = new Image(); i.onload = () => i.decode().then(() => {
    READY.set(src, i); PEND.delete(src); if (READY.size > 140) READY.delete(READY.keys().next().value); r(i); }); i.onerror = () => r(null); i.src = src; }));
  return PEND.get(src);
}
let NF = 1, ROOM = null, CHAIR = null;
E.frameIdx = t => E.clamp(Math.round(E.warp(t) * FPS), 0, NF - 1) + 1;
const fsrc = i => `assets/v60/${String(i).padStart(4, '0')}.jpg`, asrc = i => `assets/m60/${String(i).padStart(4, '0')}.png`;   // m60 = person (choked) U chair

// ---------- glass material (works on any ctx under a world transform; backdrop = what is drawn so far) ----------
E.rr = (c, x, y, w, h, r) => { c.beginPath(); c.roundRect(x, y, w, h, Math.max(0, Math.min(r, h / 2, w / 2))); };
E.glass = (c, x, y, w, h, r, o = {}) => {
  const a = o.alpha ?? 1; if (a <= 0 || w < 1 || h < 1) return;
  c.save(); c.globalAlpha *= a;
  c.save(); c.shadowColor = `rgba(5,6,9,${o.shadow ?? 0.16})`; c.shadowBlur = 60; c.shadowOffsetY = 24; E.rr(c, x, y, w, h, r);
  c.fillStyle = 'rgba(244,242,236,0.02)'; c.fill(); c.restore();
  c.save(); E.rr(c, x, y, w, h, r); c.clip();
  const m = c.getTransform(); c.setTransform(1, 0, 0, 1, 0, 0); c.filter = `blur(${o.blur ?? 26}px)`; c.globalAlpha = 1;
  c.drawImage(c.canvas, 0, 0); c.filter = 'none'; c.setTransform(m);                    // frosted backdrop
  const gr = c.createLinearGradient(x, y, x + w * 0.4, y + h);
  gr.addColorStop(0, `rgba(255,255,255,${o.top ?? 0.78})`); gr.addColorStop(1, `rgba(250,248,243,${o.bottom ?? 0.6})`);
  c.fillStyle = gr; c.fillRect(x, y, w, h);
  if (o.header) { c.fillStyle = 'rgba(255,255,255,0.45)'; c.fillRect(x, y, w, o.header); c.fillStyle = 'rgba(17,19,23,0.06)'; c.fillRect(x, y + o.header, w, 1.5); }
  c.restore();
  E.rr(c, x + 0.75, y + 0.75, w - 1.5, h - 1.5, r); c.lineWidth = 1.5;                  // rim: white top, gold hairline
  const rim = c.createLinearGradient(x, y, x, y + h); rim.addColorStop(0, 'rgba(255,255,255,0.95)'); rim.addColorStop(0.5, 'rgba(212,168,83,0.35)'); rim.addColorStop(1, 'rgba(212,168,83,0.55)');
  c.strokeStyle = rim; c.stroke(); c.restore();
};
E.sheen = (c, t, t0, x, y, w, h, r, dur = 0.33) => {          // one diagonal sweep, once
  const p = (t - t0) / dur; if (p < 0 || p > 1) return;
  c.save(); E.rr(c, x, y, w, h, r); c.clip(); const sx = E.lerp(x - w * 0.4, x + w * 1.4, E.EZ.inout(p));
  const gr = c.createLinearGradient(sx - 140, y, sx + 140, y + h * 0.6);
  gr.addColorStop(0, 'rgba(255,255,255,0)'); gr.addColorStop(0.5, 'rgba(255,250,235,0.7)'); gr.addColorStop(1, 'rgba(255,255,255,0)');
  c.fillStyle = gr; c.fillRect(x, y, w, h); c.restore();
};

// ---------- type kit ----------
E.INK = '#111317'; E.GOLD = '#D4A853'; E.GOLD_HI = '#F5DFA4'; E.OBS = '#050609'; E.IVORY = '#F4F2EC'; E.GREY = '#8C877B'; E.SOFT = '#3A3C40';
E.F = {
  serif: s => `italic 400 ${s}px ISI`, serifUp: s => `400 ${s}px ISR`, clash: s => `700 ${s}px CLASH`, clash6: s => `600 ${s}px CLASH`,
  giant: (s, w = 900) => `${w} ${s}px BSD`, tight: (s, w = 800) => `${w} ${s}px IT`, ui: (s, w = 500) => `${w} ${s}px IN`,
};
E.width = (txt, font, ls = 0) => { G.save(); G.font = font; G.letterSpacing = ls + 'px'; const w = G.measureText(txt).width; G.restore(); return w; };
// per-letter x offsets (kerning kept: prefix widths)
E.track2 = font => /CLASH/.test(font) ? -0.022 * parseFloat(font.match(/(\d+(?:\.\d+)?)px/)[1]) : 0;   // display tracking -2.2 % for Clash
E.glyphs = (txt, font, ls = 0) => { const xs = []; for (let i = 0; i < txt.length; i++) xs.push(E.width(txt.slice(0, i), font, ls)); return xs; };
// letters rise out of a baseline mask: stagger st (s), each letter dur (s), from +rise px below
E.riseLetters = (c, txt, x, y, font, t, t0, o = {}) => {
  if (t < t0) return; const st = o.stagger ?? E.f(1), dur = o.dur ?? E.f(6), rise = o.rise ?? 150, ls = o.ls ?? E.track2(font);
  const xs = E.glyphs(txt, font, ls), tw = E.width(txt, font, ls), x0 = o.align === 'center' ? x - tw / 2 : o.align === 'right' ? x - tw : x;
  c.save(); c.font = font; c.letterSpacing = '0px'; c.textBaseline = 'alphabetic'; c.fillStyle = o.color || E.INK; c.globalAlpha *= o.alpha ?? 1;
  if (o.mask !== false) { const fs = parseFloat(font.match(/(\d+(?:\.\d+)?)px/)[1]); c.beginPath(); c.rect(x0 - 400, y - (o.cap ?? 2000), tw + 800, (o.cap ?? 2000) + (o.desc ?? (/[gjpqy,]/.test(txt) ? 0.24 : 0.015) * fs)); c.clip(); }
  const order = o.rtl ? [...txt].map((_, i) => txt.length - 1 - i) : [...txt].map((_, i) => i);
  order.forEach((i, k) => { const p = E.prog(t, t0 + k * st, dur, o.ease || E.EZ.out); if (p <= 0) return;
    c.save(); if (o.fade) c.globalAlpha *= p; c.fillText(txt[i], x0 + xs[i], y + rise * (1 - p)); c.restore(); });
  c.restore(); return { x0, w: tw };
};
// typed text with a gold spark leading the caret; fpc = frames per character
E.typeOn = (c, txt, x, y, font, t, t0, o = {}) => {
  if (t < t0) return 0; const fpc = o.fpc ?? 1.8, n = Math.min(txt.length, Math.floor((t - t0) * FPS / fpc) + 1), s = txt.slice(0, n);
  c.save(); c.font = font; c.textAlign = 'left'; c.fillStyle = o.color || E.SOFT; c.globalAlpha *= o.alpha ?? 1; c.fillText(s, x, y);
  if (n < txt.length && o.spark !== false) { const sx = x + E.width(s, font) + 6, sy = y - (o.size ?? 60) * 0.32;
    const gl = c.createRadialGradient(sx, sy, 0, sx, sy, 14); gl.addColorStop(0, 'rgba(245,223,164,1)'); gl.addColorStop(0.35, 'rgba(212,168,83,0.8)'); gl.addColorStop(1, 'rgba(212,168,83,0)');
    c.fillStyle = gl; c.beginPath(); c.arc(sx, sy, 14, 0, 7); c.fill(); }
  c.restore(); return n / txt.length;
};
// pixel-mosaic resolve, right to left: each letter 24 -> 12 -> 6 -> crisp over 4 f, starts 1.7 f after its right neighbour
E.mosaic = (c, txt, x, y, font, t, t0, o = {}) => {
  if (t < t0) return; const ls = E.track2(font), xs = E.glyphs(txt, font, ls), tw = E.width(txt, font, ls), x0 = o.align === 'center' ? x - tw / 2 : x;
  const size = o.size ?? 200; c.save(); c.font = font; c.fillStyle = o.color || E.INK;
  for (let i = txt.length - 1, k = 0; i >= 0; i--, k++) {
    const n = (t - t0) * FPS - k * 1.7; if (n < 0) continue;
    const glow = E.clamp(1 - n / 10);
    if (n >= 4) { c.save(); if (glow > 0) { c.shadowColor = `rgba(212,168,83,${0.6 * glow})`; c.shadowBlur = 30 * glow; } c.fillText(txt[i], x0 + xs[i], y); c.restore(); continue; }
    const blk = [24, 12, 6, 3][Math.floor(n)], gw = E.width(txt[i], font) + 20, gh = size * 1.3;
    tg.setTransform(1, 0, 0, 1, 0, 0); tg.clearRect(0, 0, W, H); tg.font = font; tg.fillStyle = o.color || E.INK; tg.fillText(txt[i], 10, gh * 0.85);
    const sw = Math.max(1, Math.ceil(gw / blk)), sh = Math.max(1, Math.ceil(gh / blk));
    const small = E.mosaic.s || (E.mosaic.s = document.createElement('canvas')); small.width = sw; small.height = sh;
    const sg = small.getContext('2d'); sg.imageSmoothingEnabled = true; sg.drawImage(TMP, 0, 0, gw, gh, 0, 0, sw, sh);
    c.save(); c.imageSmoothingEnabled = false; c.globalAlpha *= 0.5 + 0.5 * n / 4; c.drawImage(small, x0 + xs[i] - 10, y - gh * 0.85, gw, gh); c.restore();
  }
  c.restore();
};
// sticker label: rounded rect, rotated, pop 0 -> 1.18 (3 f) -> 1 (8 f)
E.sticker = (c, txt, x, y, t, t0, o = {}) => {
  if (t < t0) return; const n = (t - t0) * FPS, s = n < 3 ? 1.18 * E.EZ.out(n / 3) : E.lerp(1.18, 1, E.EZ.out((n - 3) / 5)) * (o.shrink ?? 1);
  const font = o.font || E.F.clash6(44), tw = E.width(txt, font), h = o.h ?? 84, w = tw + h * 0.9;
  c.save(); c.translate(x, y); c.rotate((o.rot ?? -4) * Math.PI / 180); c.scale(s, s);
  c.shadowColor = 'rgba(5,6,9,0.22)'; c.shadowBlur = 24; c.shadowOffsetY = 10; E.rr(c, -w / 2, -h / 2, w, h, h * 0.35); c.fillStyle = o.bg || E.OBS; c.fill();
  c.shadowColor = 'transparent'; c.lineWidth = 3; c.strokeStyle = E.IVORY; c.stroke();
  c.font = font; c.fillStyle = o.fg || E.IVORY; c.textAlign = 'center'; c.textBaseline = 'middle'; c.fillText(txt, 0, 3); c.restore();
};
// focus brackets: 4 corner squares, snap open +44% 3 f before tLand, hold, snap to fit
E.brackets = (c, x, y, w, h, t, tIn, tLand, o = {}) => {
  if (t < tIn) return; const open = t < tLand + E.f(9), k = open ? 1.44 : 1, pad = 0.02 * W, s = 0.012 * W;
  const bw = w * k + 2 * pad, bh = h * (open ? 1.2 : 1) + 2 * pad, x0 = x + w / 2 - bw / 2, y0 = y + h / 2 - bh / 2;
  c.save(); c.fillStyle = o.color || E.GOLD; c.globalAlpha *= o.alpha ?? 1;
  for (const [px, py] of [[x0, y0], [x0 + bw - s, y0], [x0, y0 + bh - s], [x0 + bw - s, y0 + bh - s]]) c.fillRect(px, py, s, s);
  c.restore();
};
// text on a tilted ellipse around the person; side 'back' | 'front' (draw in V.back and V.front)
E.ring = (c, txt, t, t0, o = {}) => {
  if (t < t0) return; const cx = o.cx ?? E.ax, cy = o.cy ?? 0.42 * H, rx = o.rx ?? 0.42 * W, ry = o.ry ?? 0.05 * H, tilt = (o.tilt ?? -6) * Math.PI / 180;
  const size = o.size ?? 0.05 * H, spin = (o.speed ?? 32) * Math.PI / 180, n = Math.min(txt.length, Math.floor((t - t0) * FPS * (o.fill ?? 1))), step = o.step ?? 0.11;
  c.save(); c.font = o.font || E.F.clash(size); c.textAlign = 'center'; c.textBaseline = 'middle';
  for (let i = 0; i < n; i++) {
    const th = (o.phase ?? 0) + (t - t0) * spin - i * step, sn = Math.sin(th), front = sn > 0;
    if ((o.side === 'front') !== front) continue;
    const px = cx + rx * Math.cos(th), py = cy + ry * sn, sc = 0.78 + 0.22 * sn;
    c.save(); c.translate(px, py); c.rotate(tilt); c.scale(sc, sc); c.globalAlpha *= (o.alpha ?? 1) * (0.82 + 0.18 * sn) * (o.fade ? E.clamp((t - t0) * 4) : 1);
    c.fillStyle = o.color || E.INK; c.fillText(txt[i], 0, 0); c.restore();
  }
  c.restore();
};


// ---------- scene helpers: real frame + cutout for full-screen scenes ----------
E.imgs = t => { const fi = E.frameIdx(t); return { plate: READY.get(fsrc(fi)), occ: READY.get(asrc(fi)) }; };
const CUT = mk(), cg = CUT.getContext('2d');
E.cutout = (t, mode = 'color') => {                      // person + chair from the real frame, full-frame canvas (screen coords = plate coords)
  const { plate, occ } = E.imgs(t); cg.setTransform(1, 0, 0, 1, 0, 0); cg.globalCompositeOperation = 'source-over'; cg.clearRect(0, 0, W, H);
  if (!occ) return CUT;
  if (mode === 'color' && plate) { cg.drawImage(plate, 0, 0, W, H); cg.globalCompositeOperation = 'destination-in'; cg.drawImage(occ, 0, 0, W, H); }
  else { cg.drawImage(occ, 0, 0, W, H); if (mode !== 'black') { cg.globalCompositeOperation = 'source-in'; cg.fillStyle = mode; cg.fillRect(0, 0, W, H); } }
  cg.globalCompositeOperation = 'source-over'; return CUT;
};
E.dirBlur = (c, img, dx, dy, n0 = 10, a = 1) => { const n = Math.max(n0, Math.min(48, Math.ceil(Math.hypot(dx, dy) / 5)));           // directional (motion) blur: n offset copies
  if (Math.hypot(dx, dy) < 1) { c.globalAlpha = a; c.drawImage(img, 0, 0); c.globalAlpha = 1; return; }
  for (let k = 0; k < n; k++) { const q = k / (n - 1) - 0.5; c.globalAlpha = a / n * 1.6; c.drawImage(img, dx * q, dy * q); } c.globalAlpha = 1;
};
E.snap = () => { const s = E.snap.c || (E.snap.c = mk()); const g = s.getContext('2d'); g.setTransform(1,0,0,1,0,0); g.clearRect(0, 0, W, H); g.drawImage(cv, 0, 0); return s; };
E.paper = (c, color, grainA = 0.06) => { c.fillStyle = color; c.fillRect(0, 0, W, H); const v = c.createRadialGradient(W / 2, H * 0.45, H * 0.2, W / 2, H * 0.5, H * 0.75);
  v.addColorStop(0, 'rgba(0,0,0,0)'); v.addColorStop(1, `rgba(0,0,0,${grainA * 2.2})`); c.fillStyle = v; c.fillRect(0, 0, W, H); };
// ORBIT round the head (Barsol / eightsenses ring): a tilted ring in perspective. Front half (lower, bigger) in V.front,
// back half (higher, smaller) in V.back so the head hides it. Letters advance by their real width (no pile-ups).
E.orbit = (c, txt, t, t0, o) => {
  if (t < t0) return; const font = o.font, size = o.size, rx = o.rx, ry = o.ry, n = Math.min(txt.length, Math.floor((t - t0) * FPS * (o.fill ?? 2.5)) + 1);
  const ws = [...txt].map(ch => E.width(ch, font) + (o.ls ?? 0)), circ = 2 * Math.PI * rx; let acc = 0;
  c.save(); c.font = font; c.textAlign = 'center'; c.textBaseline = 'middle'; c.fillStyle = o.color || E.INK;
  const spin = (o.speed ?? 0.35) * (t - t0) * 2 * Math.PI / (circ / rx), a0 = o.phase ?? Math.PI * 0.62;
  for (let i = 0; i < n; i++) {
    const th = a0 - spin - (acc + ws[i] / 2) / rx; acc += ws[i]; const sn = Math.sin(th), front = sn > 0;
    if ((o.side === 'front') !== front) continue;
    const depth = 0.80 + 0.20 * sn, x = o.cx + rx * Math.cos(th), y = o.cy + ry * sn, k = (t - t0) * FPS - i / (o.fill ?? 2.5);
    const side = Math.abs(Math.cos(th)), sx = Math.max(0.12, Math.sqrt(1 - side * side));      // a letter on a cylinder narrows at the sides
    c.save(); c.translate(x, y); c.rotate((o.tilt ?? 0) * Math.PI / 180); c.scale(depth * sx, depth);
    c.globalAlpha *= E.clamp(k / 5) * (front ? 1 : 0.10 + 0.06 * (1 + sn)) * E.clamp((sx - 0.3) * 2.6); c.fillText(txt[i], 0, 0); c.restore();   // back half a ghost, edge-on letters gone
  }
  c.restore();
};
// text on an arc over the head (Barsol "You never asked"): letters stand on the arc, one in per frame with a small rise
E.arcText = (c, txt, cx, cy, r, aMid, t, t0, o = {}) => {
  if (t < t0) return; const font = o.font, ls = o.ls ?? 0; c.save(); c.font = font; c.fillStyle = o.color || E.INK; c.textAlign = 'center'; c.textBaseline = 'alphabetic';
  const tw = E.width(txt, font, ls), span = tw / r, xs = E.glyphs(txt, font, ls); let a0 = aMid - span / 2;
  for (let i = 0; i < txt.length; i++) { const k = (t - t0) * FPS - i * (o.fpc ?? 1); if (k < 0) break; const p = E.EZ.out(E.clamp(k / 6));
    const gw = E.width(txt[i], font), a = a0 + (xs[i] + gw / 2) / r, rr = r + (o.rise ?? 40) * (1 - p);
    c.save(); c.globalAlpha *= E.clamp(p * 2); c.translate(cx + rr * Math.cos(a), cy + rr * Math.sin(a)); c.rotate(a + Math.PI / 2); c.fillText(txt[i], 0, 0); c.restore(); }
  c.restore();
};
// KNOCKOUT lockup (Awid): the sans is carved around the serif's strokes (gap px), then the serif sits in the gap.
const KO = mk(), kg = KO.getContext('2d');
E.knock = (c, drawSans, drawSerif, gap = 14) => {
  const m = c.getTransform(); kg.setTransform(1, 0, 0, 1, 0, 0); kg.globalCompositeOperation = 'source-over'; kg.globalAlpha = 1; kg.clearRect(0, 0, W, H);
  kg.setTransform(m); drawSans(kg); kg.globalCompositeOperation = 'destination-out'; kg.lineWidth = gap; kg.lineJoin = 'round'; kg.strokeStyle = '#000'; kg.fillStyle = '#000';
  drawSerif(kg, true); kg.globalCompositeOperation = 'source-over';
  c.save(); c.setTransform(1, 0, 0, 1, 0, 0); c.drawImage(KO, 0, 0); c.restore(); drawSerif(c, false);
};
// draw world-space content clipped to the person+chair mask (for colour switches over the body)
E.overBody = (c, t, draw) => {
  const { occ } = E.imgs(t); if (!occ) return; const m = c.getTransform(); kg.setTransform(1, 0, 0, 1, 0, 0); kg.globalCompositeOperation = 'source-over'; kg.clearRect(0, 0, W, H);
  kg.setTransform(m); draw(kg); kg.globalCompositeOperation = 'destination-in'; kg.drawImage(occ, 0, 0, W, H); kg.globalCompositeOperation = 'source-over';
  c.save(); c.setTransform(1, 0, 0, 1, 0, 0); c.drawImage(KO, 0, 0); c.restore();
};
// hand-drawn scribble ellipse (2 loops, slightly off), drawn on over dur
E.scribble = (c, cx, cy, rx, ry, p, o = {}) => {
  if (p <= 0) return; const turns = 1.15, N = 90, rot = (o.rot ?? -8) * Math.PI / 180; c.save(); c.translate(cx, cy); c.rotate(rot);
  c.beginPath(); for (let i = 0; i <= N * p; i++) { const u = i / N, a = -Math.PI * 0.6 + u * turns * Math.PI * 2, w = 1 + 0.06 * Math.sin(u * 9) + 0.05 * u;
    const x = Math.cos(a) * rx * w, y = Math.sin(a) * ry * w; i ? c.lineTo(x, y) : c.moveTo(x, y); }
  c.lineCap = 'round'; c.lineJoin = 'round'; c.lineWidth = o.lw ?? 7; c.strokeStyle = o.color || E.INK; c.stroke(); c.restore();
};
E.arrow = (c, x0, y0, x1, y1, p, o = {}) => {             // hand arrow with a slight bow, head at the end
  if (p <= 0) return; const mx = (x0 + x1) / 2 + (o.bow ?? 40), my = (y0 + y1) / 2 - (o.bow ?? 40) * 0.4, N = 30;
  const pt = u => [(1 - u) * (1 - u) * x0 + 2 * (1 - u) * u * mx + u * u * x1, (1 - u) * (1 - u) * y0 + 2 * (1 - u) * u * my + u * u * y1];
  c.save(); c.lineCap = 'round'; c.lineJoin = 'round'; c.lineWidth = o.lw ?? 6; c.strokeStyle = o.color || E.INK; c.beginPath();
  for (let i = 0; i <= N * Math.min(1, p / 0.8); i++) { const [x, y] = pt(i / N); i ? c.lineTo(x, y) : c.moveTo(x, y); } c.stroke();
  if (p > 0.8) { const q = (p - 0.8) / 0.2, [ex, ey] = pt(1), [bx, by] = pt(0.92), a = Math.atan2(ey - by, ex - bx), L = 30 * q;
    c.beginPath(); c.moveTo(ex - L * Math.cos(a - 0.5), ey - L * Math.sin(a - 0.5)); c.lineTo(ex, ey); c.lineTo(ex - L * Math.cos(a + 0.5), ey - L * Math.sin(a + 0.5)); c.stroke(); }
  c.restore();
};
E.handText = (c, txt, x, y, t, t0, o = {}) => {           // handwritten label, one letter per frame
  if (t < t0) return; const n = Math.min(txt.length, Math.floor((t - t0) * FPS / (o.fpc ?? 1)) + 1);
  c.save(); c.font = `400 ${o.size ?? 54}px GOCHI`; c.fillStyle = o.color || E.INK; c.textAlign = o.align || 'left'; c.translate(x, y); c.rotate((o.rot ?? -4) * Math.PI / 180);
  c.fillText(txt.slice(0, n), 0, 0); c.restore();
};
// ---------- render ----------
let V = null;                    // the version: { cam(t), fx(t), back(c,t,cam), front(c,t,cam), screen(c,t), duration }
const ROOM_K = 0.85;
function xform(c, cam, k) {
  const z = Math.pow(cam.z, k); c.setTransform(1, 0, 0, 1, 0, 0);
  c.translate(E.ax + cam.x * k * (k === 1 ? 1 : 0.65), E.ay + cam.y * k); c.rotate((cam.r || 0) * k * Math.PI / 180); c.scale(z, z); c.translate(-E.ax, -E.ay);
}
function world(c, t) {
  const cam = V.cam(t), fx = V.fx ? V.fx(t) : {}, fi = E.frameIdx(t), plate = READY.get(fsrc(fi)), occ = READY.get(asrc(fi));
  c.setTransform(1, 0, 0, 1, 0, 0); c.globalAlpha = 1; c.globalCompositeOperation = 'source-over'; c.filter = 'none';
  c.fillStyle = '#EAE5DB'; c.fillRect(0, 0, W, H);
  const lens = Math.max(fx.bgBlur || 0, fx.personBlur || 0);         // a rack is a real lens defocus: the whole plate
  xform(c, cam, 1); if (lens) c.filter = `blur(${lens}px)`; if (plate) c.drawImage(plate, 0, 0, W, H); c.filter = 'none';
  if (V.back) { xform(c, cam, 1); c.save(); if (fx.backBlur) c.filter = `blur(${fx.backBlur}px)`; V.back(c, t, cam, fx); c.restore();
    // same plate pixels, cut to person + chair, on top of the back layer: type sits BEHIND him and the chair
    md.setTransform(1, 0, 0, 1, 0, 0); md.globalCompositeOperation = 'source-over'; md.clearRect(0, 0, W, H);
    if (plate && occ) { md.drawImage(plate, 0, 0, W, H); md.globalCompositeOperation = 'destination-in'; md.drawImage(occ, 0, 0, W, H); }
    if (fx.flashPerson) { md.globalCompositeOperation = 'source-atop'; md.globalAlpha = fx.flashPerson; md.fillStyle = E.IVORY; md.fillRect(0, 0, W, H); md.globalAlpha = 1; }
    xform(c, cam, 1); if (lens) c.filter = `blur(${lens}px)`; c.drawImage(MID, 0, 0); c.filter = 'none'; }
  if (V.front) { xform(c, cam, 1); c.save(); if (fx.frontBlur) c.filter = `blur(${fx.frontBlur}px)`; V.front(c, t, cam, fx); c.restore(); }
  c.setTransform(1, 0, 0, 1, 0, 0);
}
function camSpeed(t) {                                            // % per frame (zoom + pan + roll), for motion blur
  const a = V.cam(t), b = V.cam(t + 1 / FPS);
  return Math.abs(Math.log(b.z / a.z)) * 100 + Math.hypot(b.x - a.x, b.y - a.y) / W * 100 + Math.abs((b.r || 0) - (a.r || 0)) * 0.8;
}
let GRAIN = null;
function grain(c, t) {
  if (!GRAIN) { GRAIN = document.createElement('canvas'); GRAIN.width = GRAIN.height = 256; const gg = GRAIN.getContext('2d'), d = gg.createImageData(256, 256);
    for (let i = 0; i < d.data.length; i += 4) { const v = Math.random() * 255; d.data[i] = d.data[i + 1] = d.data[i + 2] = v; d.data[i + 3] = 255; } gg.putImageData(d, 0, 0); }
  const f = Math.floor(t * 60); c.save(); c.globalCompositeOperation = 'overlay'; c.globalAlpha = 0.045;
  c.translate(-((f * 97) % 256), -((f * 61) % 256)); c.fillStyle = c.createPattern(GRAIN, 'repeat'); c.fillRect(0, 0, W + 256, H + 256); c.restore();
}
async function prepare(ts) { await Promise.all(ts.flatMap(t => { const i = E.frameIdx(t); return [need(fsrc(i)), need(asrc(i))]; })); }
window.renderFrame = async t => {
  const sp = camSpeed(t), fx0 = V.fx ? V.fx(t) : {}, N = fx0.mb ?? (sp > 4 ? 24 : sp > 1.5 ? 10 : sp > 0.6 ? 4 : 1);
  const ts = Array.from({ length: N }, (_, k) => t + (k / N) * 0.5 / FPS);   // 180-degree shutter
  await prepare(ts);
  if (N === 1) { world(wg, t); G.drawImage(WORLD, 0, 0); }
  else { ag.setTransform(1, 0, 0, 1, 0, 0); ag.globalCompositeOperation = 'source-over';
    ts.forEach((s, k) => { world(wg, s); ag.globalAlpha = 1 / (k + 1); ag.drawImage(WORLD, 0, 0); }); ag.globalAlpha = 1; G.drawImage(ACC, 0, 0); }
  const fx = fx0; G.setTransform(1, 0, 0, 1, 0, 0);
  if (V.screen) { G.save(); V.screen(G, t, fx); G.restore(); }
  if (fx.exposure) { G.save(); G.globalAlpha = E.clamp(1 - Math.pow(2, -fx.exposure)); G.globalCompositeOperation = 'screen'; G.fillStyle = '#FFFDF7'; G.fillRect(0, 0, W, H); G.restore(); }
  if (fx.invert) { G.save(); G.globalCompositeOperation = 'difference'; G.fillStyle = '#fff'; G.fillRect(0, 0, W, H); G.restore(); }
  grain(G, t);
  if (fx.black) { G.save(); G.globalAlpha = fx.black; G.fillStyle = '#000'; G.fillRect(0, 0, W, H); G.restore(); }
};

// ---------- boot ----------
E.start = async version => {
  E.WD = await (await fetch('words.json')).json();
  const meta = await (await fetch('assets/v/meta.json')).json(); MAP = meta.map; JUMPS = meta.jumps;
  NF = (await (await fetch('assets/v60/count.json')).json()).n;
  const ld = s => new Promise(r => { const i = new Image(); i.onload = () => r(i); i.src = s; });
  
  const fonts = ['400 60px GOCHI', E.F.serif(80), E.F.serifUp(80), E.F.clash(80), E.F.clash6(80), E.F.giant(80), E.F.tight(80), E.F.ui(40)];
  await Promise.all(fonts.map(f => document.fonts.load(f))); window.fontsOK = fonts.every(f => document.fonts.check(f));
  E.T = i => E.WD[i].s; E.TE = i => E.WD[i].e;
  V = version(E); window.TIMELINE = { duration: V.duration }; window.sfxCues = () => (V.sfx ? V.sfx() : []).sort((a, b) => a.t - b.t);
  await window.renderFrame(0);
};
