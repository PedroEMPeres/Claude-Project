// Exporta cada .slide como PNG 1080x1350: node export.js
const { chromium } = require('playwright'); const path = require('path');
(async () => {
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1200, height: 1500 } });
  await p.goto('file://' + path.resolve('slides.html')); await p.evaluate(() => document.fonts.ready);
  const els = await p.$$('.slide');
  for (let i = 0; i < els.length; i++) await els[i].screenshot({ path: `slide-${String(i + 1).padStart(2, '0')}.png` });
  await b.close(); console.log(els.length, 'slides');
})();
