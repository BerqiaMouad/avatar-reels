// node src/capture.mjs [--stills 0.3,5,12] [--from s --to s] [--out renders/video.mp4]
// Serves the piece over http, steps window.renderFrame on the 12 fps grid, pipes JPEGs straight into ffmpeg (no frame dump),
// output 24 fps (each 12 fps image doubled). Also writes renders/sfx-cues.json from window.sfxCues().
import { createRequire } from 'node:module'; import { spawn, execSync } from 'node:child_process'; import fs from 'node:fs'; import path from 'node:path';
const require = createRequire(import.meta.url);
const { chromium } = require(path.join(execSync('npm root -g').toString().trim(), 'playwright'));
const arg = (k, d) => { const i = process.argv.indexOf(k); return i > 0 ? process.argv[i + 1] : d; };
const dir = process.cwd();   // run from the piece folder (sample/ or quantum/)
const PORT = process.env.PORT || '8765', ORIGIN = `http://127.0.0.1:${PORT}/`;
const srv = spawn('python3', ['-m', 'http.server', PORT, '--bind', '127.0.0.1'], { stdio: 'ignore' });
for (let i = 0; i < 100; i++) { try { await fetch(ORIGIN); break; } catch { await new Promise(r => setTimeout(r, 200)); } }   // wait for the server, not a fixed delay
const browser = await chromium.launch(); const page = await browser.newPage({ viewport: { width: 1080, height: 1920 } });
page.on('console', m => console.log('page:', m.text())); page.on('pageerror', e => console.log('pageerror:', e.message));
const PAGE = arg('--page', 'index.html'); await page.goto(ORIGIN + PAGE); await page.waitForFunction(() => window.TIMELINE, null, { timeout: 120000 });
console.log('fonts ok:', await page.evaluate(() => window.fontsOK));
fs.mkdirSync('renders', { recursive: true });
fs.writeFileSync('renders/sfx-cues.json', JSON.stringify(await page.evaluate(() => window.sfxCues()), null, 0)); fs.writeFileSync('renders/meta.json', JSON.stringify({ duration: await page.evaluate(() => window.TIMELINE.duration), payoff: await page.evaluate(() => window.PAYOFF ?? null) }));
const grab = t => page.evaluate(async t => { await window.renderFrame(t); return document.getElementById('c').toDataURL('image/jpeg', 0.93).split(',')[1]; }, t);
const stills = arg('--stills');
if (stills) {
  for (const t of stills.split(',').map(Number)) fs.writeFileSync(`renders/still_${t.toFixed(2)}.jpg`, Buffer.from(await grab(t), 'base64'));
} else {
  const dur = await page.evaluate(() => window.TIMELINE.duration), from = +arg('--from', 0), to = +arg('--to', dur), out = arg('--out', 'renders/video.mp4');
  const ff = spawn('ffmpeg', ['-y', '-v', 'error', '-f', 'image2pipe', '-framerate', '60', '-c:v', 'mjpeg', '-i', '-', '-c:v', 'libx264', '-preset', 'medium', '-crf', '16', '-pix_fmt', 'yuv420p', out], { stdio: ['pipe', 'inherit', 'inherit'] });
  const n0 = Math.round(from * 60), n1 = Math.round(to * 60); const t0 = Date.now();
  for (let i = n0; i < n1; i++) {
    const b = Buffer.from(await grab(i / 60), 'base64');
    if (!ff.stdin.write(b)) await new Promise(r => ff.stdin.once('drain', r));
    if (i % 60 === 0) console.log(`${i}/${n1}  ${((Date.now() - t0) / (i - n0 + 1)).toFixed(0)} ms/frame`);
  }
  ff.stdin.end(); await new Promise(r => ff.on('close', r)); console.log('wrote', out);
}
await browser.close(); srv.kill();
