// Renders the animation frame by frame with Playwright and pipes the frames to ffmpeg.
// Usage: node render.js out.mp4 [audio.wav]
const { chromium } = require('playwright');
const { spawn } = require('child_process');
const path = require('path'); const fs = require('fs');
(async () => {
  const out = process.argv[2] || 'out.mp4', wav = process.argv[3];
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  page.on('pageerror', e => console.log('[pageerror]', e.message));
  await page.goto('file://' + path.join(__dirname, 'index.html'));
  await page.waitForFunction('window.READY === true');
  const { total, fps, audio } = await page.evaluate('({total: TOTAL, fps: FPS, audio: AUDIO})');
  fs.writeFileSync(path.join(path.dirname(out), 'audio-events.json'), JSON.stringify({ total, audio }));
  if (process.env.EVENTS_ONLY) { console.log('events written', total); await browser.close(); return; }
  const n = Math.round(total * fps);
  const args = ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', String(fps), '-c:v', 'mjpeg', '-i', '-'];
  if (wav) args.push('-i', wav);
  args.push('-c:v', 'libx264', '-preset', 'slow', '-crf', '17', '-pix_fmt', 'yuv420p', '-r', String(fps), '-movflags', '+faststart');
  if (wav) args.push('-c:a', 'aac', '-b:a', '160k', '-shortest');
  args.push(out);
  const ff = spawn('ffmpeg', args, { stdio: ['pipe', 'ignore', 'inherit'] });
  const t0 = Date.now();
  for (let i = 0; i < n; i++) {
    await page.evaluate(t => renderAt(t), i / fps);
    const buf = await page.screenshot({ type: 'jpeg', quality: 96 });
    if (!ff.stdin.write(buf)) await new Promise(r => ff.stdin.once('drain', r));
    if (i % 300 === 0) console.log(`frame ${i}/${n} ${((Date.now() - t0) / 1000).toFixed(0)}s`);
  }
  ff.stdin.end(); await new Promise(r => ff.on('close', r));
  await browser.close(); console.log('done', out, total.toFixed(2) + 's');
})();
