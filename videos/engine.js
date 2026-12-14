// Motor de timeline para vídeos curtos (1080x1920).
// Cada .scene tem data-w (peso relativo de duração) ou recebe cues exatos via ?cues=0,3.2,8.1,...
// As animações são CSS normais; o motor as posiciona no tempo com a Web Animations API,
// então o render quadro a quadro (render.js) é determinístico.
(function () {
  const params = new URLSearchParams(location.search);
  const root = document.getElementById('stage');
  const scenes = [...document.querySelectorAll('.scene')];
  const FADE = 0.35; // crossfade entre cenas (s)

  let total = parseFloat(params.get('dur') || root.dataset.dur || '40');
  let starts = [];

  function layout() {
    const cues = params.get('cues');
    if (cues) {
      starts = cues.split(',').map(Number);
    } else {
      const w = scenes.map(s => parseFloat(s.dataset.w || '1'));
      const sum = w.reduce((a, b) => a + b, 0);
      let acc = 0;
      starts = w.map(x => { const s = acc; acc += (x / sum) * total; return s; });
    }
  }

  function seek(t) {
    scenes.forEach((s, i) => {
      const a = starts[i];
      const b = i + 1 < scenes.length ? starts[i + 1] : total + 1;
      let op = 0;
      if (t >= a - FADE && t < b) {
        op = Math.min(1, (t - a + FADE) / FADE);
        if (i === 0) op = 1;
      }
      s.style.opacity = op;
      s.style.visibility = op > 0 ? 'visible' : 'hidden';
      const local = Math.max(0, t - a) * 1000;
      s.getAnimations({ subtree: true }).forEach(an => { an.pause(); an.currentTime = local; });
    });
    // animações globais (fora das cenas), ex.: barra de progresso
    document.querySelectorAll('.global').forEach(g =>
      g.getAnimations({ subtree: true }).forEach(an => { an.pause(); an.currentTime = t * 1000; }));
    // ganchos para animações em JS (recebem o tempo global e o início de cada cena)
    (window.SEEK_HOOKS || []).forEach(h => h(t, starts, scenes.map(x => x.id)));
    const bar = document.getElementById('progress');
    if (bar) bar.style.transform = `scaleX(${Math.min(1, t / total)})`;
  }

  layout();
  window.VIDEO = {
    get total() { return total; },
    setTotal(d) { total = d; layout(); },
    seek,
    scenes: () => starts.map((s, i) => [scenes[i].id, +s.toFixed(2)]),
  };

  seek(parseFloat(params.get('t') || '0'));

  // modo prévia: ?play toca em loop no navegador
  if (params.has('play')) {
    let t0 = performance.now();
    const tick = now => {
      const t = ((now - t0) / 1000) % total;
      seek(t);
      requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  }
})();
