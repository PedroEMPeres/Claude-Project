// Kit "carta em destaque":
// 1) .zframe[data-w,data-h] .in[data-from="x,y,w,h"][data-to="x,y,w,h"]: calcula o zoom que enquadra cada região da imagem
// 2) [data-count="de,para,inicio,duracao"]: contador animado (segundos relativos ao início da cena)
(function () {
  document.querySelectorAll('.zframe').forEach(fr => {
    const W = +fr.dataset.w, H = +fr.dataset.h;
    fr.style.width = W + 'px'; fr.style.height = H + 'px';
    fr.querySelectorAll('.in').forEach(inn => {
      const fit = (r) => {
        const [x, y, w, h] = r.split(',').map(Number);
        const s = Math.min(W / w, H / h);
        return { s, tx: -x * s + (W - w * s) / 2, ty: -y * s + (H - h * s) / 2 };
      };
      const a = fit(inn.dataset.from), b = fit(inn.dataset.to || inn.dataset.from);
      Object.entries({ '--s0': a.s, '--x0': a.tx + 'px', '--y0': a.ty + 'px', '--s1': b.s, '--x1': b.tx + 'px', '--y1': b.ty + 'px' })
        .forEach(([k, v]) => inn.style.setProperty(k, v));
    });
  });
  const ease = x => x < 0 ? 0 : x > 1 ? 1 : 1 - Math.pow(1 - x, 3);
  (window.SEEK_HOOKS = window.SEEK_HOOKS || []).push((t, starts, ids) => {
    document.querySelectorAll('[data-count]').forEach(el => {
      const sc = el.closest('.scene'); const i = ids.indexOf(sc.id); const local = t - starts[i];
      // várias fases separadas por ';' : de,para,inicio,duracao
      const ph = el.dataset.count.split(';').map(p => p.split(',').map(Number));
      let v = ph[0][0];
      for (const [from, to, st, du] of ph) if (local >= st) v = from + (to - from) * ease((local - st) / du);
      el.textContent = Math.round(v);
    });
  });
})();
