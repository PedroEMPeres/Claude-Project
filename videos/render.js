// Render final: node render.js c1-pfas.html audio/C1.mp3 saida.mp4 [cues]
// - duração = duração do áudio
// - cues opcional: "0,2.1,6.0,..." (início de cada cena, em segundos), vindo do alinhamento com a narração
const { chromium } = require('playwright');
const { spawn, execSync } = require('child_process');
const path = require('path');

(async () => {
  const [html, audio, out, cues] = process.argv.slice(2);
  const FPS = 30;
  const dur = parseFloat(execSync(`ffprobe -v error -show_entries format=duration -of csv=p=0 "${audio}"`).toString());
  const qs = `?dur=${dur.toFixed(3)}` + (cues ? `&cues=${cues}` : '');

  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 } });
  await page.goto('file://' + path.resolve(html) + qs);
  await page.evaluate(() => document.fonts.ready);
  await page.waitForTimeout(300);

  const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error',
    '-f', 'image2pipe', '-framerate', String(FPS), '-i', '-',
    '-i', audio,
    '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-preset', 'medium', '-crf', '18',
    '-c:a', 'aac', '-b:a', '192k', '-shortest', '-movflags', '+faststart', out], { stdio: ['pipe', 'inherit', 'inherit'] });

  const frames = Math.ceil(dur * FPS);
  for (let i = 0; i < frames; i++) {
    await page.evaluate(t => VIDEO.seek(t), i / FPS);
    const buf = await page.screenshot({ type: 'jpeg', quality: 92 });
    if (!ff.stdin.write(buf)) await new Promise(r => ff.stdin.once('drain', r));
    if (i % (FPS * 5) === 0) process.stdout.write(`\r${Math.round((i / frames) * 100)}%`);
  }
  ff.stdin.end();
  await new Promise(r => ff.on('close', r));
  await browser.close();
  console.log(`\npronto: ${out} (${dur.toFixed(1)} s)`);
})();
