"""Efeitos sonoros e música de luta sintetizados (sem direitos autorais)."""
import wave
import numpy as np

SR = 44100
rng = np.random.default_rng(7)


def _t(d):
    return np.arange(int(SR * d)) / SR


def _env(n, a=0.005, r=None):
    e = np.ones(n)
    na = max(1, int(SR * a))
    e[:na] = np.linspace(0, 1, na)
    if r is not None:
        e *= np.exp(-np.arange(n) / (SR * r))
    return e


def _noise(d):
    return rng.uniform(-1, 1, int(SR * d))


def _lp(x, k=8):
    return np.convolve(x, np.ones(k) / k, mode="same")


def hit():
    d = 0.35
    t = _t(d)
    body = np.sin(2 * np.pi * (180 * np.exp(-t * 18) + 50) * t) * _env(len(t), r=0.09)
    crack = _lp(_noise(d), 3) * _env(len(t), r=0.03)
    return 0.9 * body + 0.5 * crack


def crit():
    d = 0.9
    t = _t(d)
    body = np.sin(2 * np.pi * (240 * np.exp(-t * 10) + 40) * t) * _env(len(t), r=0.25)
    crack = _noise(d) * _env(len(t), r=0.08)
    ring = np.sin(2 * np.pi * 1320 * t) * _env(len(t), r=0.2) * 0.2
    return np.tanh(1.6 * (body + 0.6 * crack + ring))


def heal():
    d = 0.7
    out = np.zeros(int(SR * d))
    for i, f in enumerate([523, 659, 784, 1046]):
        s = int(i * 0.08 * SR)
        tt = _t(d - i * 0.08)
        tone = np.sin(2 * np.pi * f * tt) * _env(len(tt), r=0.18) * 0.35
        tone = tone[: len(out) - s]
        out[s:s + len(tone)] += tone
    return out


def miss():
    d = 0.45
    t = _t(d)
    sweep = _lp(_noise(d), 20) * np.sin(np.pi * t / d) * 1.5
    tone = np.sin(2 * np.pi * (500 - 700 * t) * t) * _env(len(t), r=0.2) * 0.3
    return sweep + tone


def buff():
    d = 0.8
    t = _t(d)
    f = 300 + 900 * (t / d) ** 1.5
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * t / d) * 0.45


def whoosh():
    d = 0.35
    t = _t(d)
    return _lp(_noise(d), 30) * np.sin(np.pi * t / d) ** 2 * 1.8


def suspense(d=4.0):
    t = _t(d)
    out = np.zeros(len(t))
    beat = 0.85
    k = 0
    while k * beat < d - 0.3:
        for off, amp in ((0, 1.0), (0.18, 0.7)):
            s = int((k * beat + off) * SR)
            tt = _t(0.25)
            thump = np.sin(2 * np.pi * 55 * tt) * _env(len(tt), r=0.06) * amp
            out[s:s + len(thump)] += thump[: len(out) - s]
        k += 1
    riser = np.sin(2 * np.pi * np.cumsum(150 + 500 * (t / d) ** 2) / SR) * (t / d) ** 2 * 0.25
    return out * 0.9 + riser


def fatal():
    d = 2.0
    t = _t(d)
    boom = np.sin(2 * np.pi * (120 * np.exp(-t * 4) + 30) * t) * _env(len(t), r=0.6)
    noise = _lp(_noise(d), 4) * _env(len(t), r=0.35)
    shimmer = sum(np.sin(2 * np.pi * f * t) for f in (880, 1108, 1318)) * _env(len(t), r=0.7) * 0.12
    return np.tanh(1.8 * (boom + 0.7 * noise)) * 0.9 + shimmer


def victory():
    notas = [(523, 0.14), (659, 0.14), (784, 0.14), (1046, 0.5), (784, 0.14), (1046, 0.9)]
    out = []
    for f, d in notas:
        t = _t(d)
        tone = (np.sign(np.sin(2 * np.pi * f * t)) * 0.25 + np.sin(2 * np.pi * f * t) * 0.4)
        out.append(tone * _env(len(t), r=d * 0.9))
    return np.concatenate(out) * 0.7


def defeat():
    # trombone triste + risada grave do boss ("ha ha ha")
    out = []
    for f, d in [(392, 0.35), (370, 0.35), (349, 0.35), (330, 1.0)]:
        t = _t(d)
        vib = np.sin(2 * np.pi * 5 * t) * (4 if d > 0.5 else 0)
        ph = np.cumsum(f + vib) / SR
        tone = sum(np.sin(2 * np.pi * h * ph) / h for h in range(1, 6))
        out.append(tone * _env(len(t), a=0.02, r=d) * 0.35)
    sad = np.concatenate(out)
    laugh = []
    for i in range(4):
        t = _t(0.16)
        f = 140 - i * 8
        ph = np.cumsum(f * (1 + 0.1 * np.sin(2 * np.pi * 30 * t))) / SR
        v = sum(np.sin(2 * np.pi * h * ph) * (1 / h) for h in range(1, 12))
        v *= np.sin(np.pi * np.arange(len(t)) / len(t))
        laugh.append(v * 0.4)
        laugh.append(np.zeros(int(0.07 * SR)))
    return np.concatenate([np.concatenate(laugh), sad])


SONS = {
    "hit": hit, "crit": crit, "heal": heal, "miss": miss, "buff": buff, "whoosh": whoosh,
    "suspense": suspense, "fatal": fatal, "victory": victory, "defeat": defeat,
}


def musica(dur, bpm=132):
    """Loop de luta simples: bumbo, caixa, baixo e arpejo menor."""
    n = int(SR * dur)
    out = np.zeros(n)
    beat = 60 / bpm
    baixo = [55, 55, 65.4, 49]  # A, A, C, G
    arp = [440, 523, 659, 523]
    step = beat / 2
    i = 0
    while i * step < dur:
        s = int(i * step * SR)
        bar = (i // 8) % 4
        if i % 2 == 0:
            tt = _t(0.2)
            k = np.sin(2 * np.pi * (110 * np.exp(-tt * 25) + 40) * tt) * _env(len(tt), r=0.07)
            out[s:s + len(k)] += k[: n - s] * 0.8
        if i % 4 == 2:
            sn = _lp(_noise(0.15), 2) * _env(int(0.15 * SR), r=0.04)
            out[s:s + len(sn)] += sn[: n - s] * 0.35
        tt = _t(step)
        f = baixo[bar]
        b = np.sign(np.sin(2 * np.pi * f * tt)) * _env(len(tt), r=0.12) * 0.18
        out[s:s + len(b)] += _lp(b, 12)[: n - s]
        a = np.sin(2 * np.pi * arp[i % 4] * (baixo[bar] / 55) * tt) * _env(len(tt), r=0.06) * 0.07
        out[s:s + len(a)] += a[: n - s]
        i += 1
    fade = int(SR * 1.5)
    out[-fade:] *= np.linspace(1, 0, fade)
    return out


def mixar(dur, sons):
    """sons: lista de (tempo, nome, ganho). Devolve o array mono."""
    n = int(SR * dur) + SR
    out = np.zeros(n)
    for t0, nome, ganho in sons:
        x = SONS[nome]() * ganho
        s = int(t0 * SR)
        if s >= n:
            continue
        x = x[: n - s]
        out[s:s + len(x)] += x
    return out[: int(SR * dur)]


def salvar_wav(path, x):
    x = np.clip(x, -1, 1)
    pcm = (x * 32000).astype(np.int16)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
