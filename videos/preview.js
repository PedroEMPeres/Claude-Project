// Uso: node preview.js arquivo.html saida.png  -> folha de contato com 1 quadro por cena (fim de cada cena)
const { chromium } = require('playwright');
const path = require('path');
const { execSync } = require('child_process');
(async () => {
  const [file, out] = process.argv.slice(2);
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
  const errs = []; p.on('pageerror', e => errs.push(e.message)); p.on('console', m => m.type()==='error' && errs.push(m.text()));
  await p.goto('file://' + path.resolve(file));
  await p.evaluate(() => document.fonts.ready);
  const sc = await p.evaluate(() => VIDEO.scenes());
  const total = await p.evaluate(() => VIDEO.total);
  const tmp = '/tmp/claude-0/s/100817568201/scratchpad/prev'; execSync(`rm -rf ${tmp} && mkdir -p ${tmp}`);
  for (let i = 0; i < sc.length; i++) {
    const end = i + 1 < sc.length ? sc[i + 1][1] : total;
    const t = Math.max(sc[i][1] + 0.5, end - 0.6);
    await p.evaluate(t => VIDEO.seek(t), t);
    await p.screenshot({ path: `${tmp}/${String(i).padStart(2,'0')}.png` });
  }
  await b.close();
  execSync(`ffmpeg -y -loglevel error -pattern_type glob -i '${tmp}/*.png' -vf "scale=360:-1,tile=${Math.min(5, sc.length)}x${Math.ceil(sc.length/5)}:padding=8:color=white" -frames:v 1 ${out}`);
  console.log(JSON.stringify(sc), errs.length ? 'ERROS: ' + errs.join(' | ') : 'sem erros');
})();
