#!/usr/bin/env python3
"""Edição do vídeo do precon Limit Break (Cloud, Ex-SOLDIER).

Uso: python3 precon-cloud/editar.py precon-cloud/roteiro.json [--frames 3,20] [--sem-audio]
"""
import argparse
import json
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ.parent / "engine"))
import audio  # noqa: E402
from render import texto, bloco_texto, quebrar, ease_out, back_out, reais, OURO, BRANCO, VERMELHO, VERDE  # noqa: E402

W, H, FPS = 1080, 1920, 30


def _num(x):
    return f"{x:.4f}"


class Edicao:
    def __init__(self, cfg):
        self.cfg = cfg
        self.segs = cfg["segmentos"]
        t = 0.0
        for i, s in enumerate(self.segs):
            s["dur"] = (s["ate"] - s["de"]) / s.get("vel", 1.0)
            tr = s.get("transicao_dur", 0.0) if i > 0 else 0.0
            s["tr"] = tr
            s["ini"] = t - tr  # início no vídeo final
            t = s["ini"] + s["dur"]
        self.dur_base = t
        self.dur = t + float(cfg.get("congelar_fim", 0.0))
        # rótulos de cartas pelo tempo da gravação
        rot = sorted(cfg.get("rotulos", []), key=lambda r: r["t"])
        tempos = [self.out(r["t"]) for r in rot]
        for i, r in enumerate(rot):
            if tempos[i] is None:
                continue
            prox = next((x for x in tempos[i + 1:] if x is not None), tempos[i] + 2.0)
            fim = min(tempos[i] + r.get("max", 1.8), prox - 0.08)
            cfg.setdefault("textos", []).append({"ini": tempos[i], "fim": max(fim, tempos[i] + 0.5), "texto": r["nome"],
                                                 "tam": r.get("tam", 60), "y": cfg.get("y_rotulo", 1600),
                                                 "faixa": True, "pop": False, **({"sub": r["sub"]} if r.get("sub") else {})})
        # textos ancorados em trechos: "seg": k ou [k1, k2]
        for tx in cfg.get("textos", []) + ([cfg["placar"]] if cfg.get("placar") else []):
            if "seg" in tx:
                a, b = (tx["seg"], tx["seg"]) if isinstance(tx["seg"], int) else tx["seg"]
                tx["ini"] = self.segs[a]["ini"] + self.segs[a]["tr"] + tx.get("offset", 0.1)
                fim_b = self.segs[b]["ini"] + self.segs[b]["dur"]
                if b + 1 < len(self.segs):
                    fim_b -= self.segs[b + 1]["tr"]
                tx["fim"] = tx["ini"] + tx["dur"] if "dur" in tx else fim_b - 0.12

    def out(self, t):
        for s in self.segs:
            if s["de"] <= t <= s["ate"]:
                return s["ini"] + (t - s["de"]) / s.get("vel", 1.0)
        return None

    def filtro_audio(self, volume=1.0):
        f = []
        n = len(self.segs)
        f.append("[0:a]aresample=44100,asplit=%d" % n + "".join(f"[q{i}]" for i in range(n)))
        for i, s in enumerate(self.segs):
            v = s.get("vel", 1.0)
            tempo = []
            while v > 2.0:
                tempo.append("atempo=2.0")
                v /= 2.0
            while v < 0.5:
                tempo.append("atempo=0.5")
                v /= 0.5
            tempo.append(f"atempo={_num(v)}")
            vol = volume * s.get("vol_audio", 1.0)
            f.append(f"[q{i}]atrim={_num(s['de'])}:{_num(s['ate'])},asetpts=PTS-STARTPTS,{','.join(tempo)},"
                     f"volume={_num(vol)},aformat=sample_rates=44100:channel_layouts=mono[b{i}]")
        atual = "b0"
        for i in range(1, n):
            tr = self.segs[i]["tr"]
            if tr > 0:
                f.append(f"[{atual}][b{i}]acrossfade=d={_num(tr)}[y{i}]")
            else:
                f.append(f"[{atual}][b{i}]concat=n=2:v=0:a=1[y{i}]")
            atual = f"y{i}"
        f.append(f"[{atual}]apad,atrim=0:{_num(self.dur)}[a]")
        return ";".join(f)

    # ---- ffmpeg: cada trecho com zoom, depois as transições (xfade)
    def filtro(self):
        f = []
        n = len(self.segs)
        f.append("[0:v]split=%d" % n + "".join(f"[r{i}]" for i in range(n)))
        for i, s in enumerate(self.segs):
            vel = s.get("vel", 1.0)
            z0, z1 = s.get("zoom", [1.0, 1.0]) if isinstance(s.get("zoom"), list) else [s.get("zoom", 1.0)] * 2
            cx, cy = s.get("centro", [W / 2, H / 2])
            d = s["dur"]
            cad = [f"[r{i}]trim={_num(s['de'])}:{_num(s['ate'])},setpts=(PTS-STARTPTS)/{_num(vel)},fps={FPS}"]
            if abs(z0 - z1) < 1e-3:
                z = z0
                if z > 1.001:
                    cw, ch = W / z, H / z
                    x = min(max(cx - cw / 2, 0), W - cw)
                    y = min(max(cy - ch / 2, 0), H - ch)
                    cad.append(f"crop={int(cw)}:{int(ch)}:{int(x)}:{int(y)},scale={W}:{H}:flags=lanczos")
            else:
                zexp = f"({_num(z0)}+({_num(z1 - z0)})*min(t/{_num(d)}\\,1))"
                cad.append(f"scale=w='trunc({W}*{zexp}/2)*2':h='trunc({H}*{zexp}/2)*2':eval=frame:flags=bicubic")
                cad.append(f"crop={W}:{H}:x='min(max({_num(cx)}*iw/{W}-{W / 2}\\,0)\\,iw-{W})'"
                           f":y='min(max({_num(cy)}*ih/{H}-{H / 2}\\,0)\\,ih-{H})'")
            cad.append(f"setsar=1,format=yuv420p,settb=1/{FPS}")
            f.append(",".join(cad) + f"[s{i}]")
        atual = "s0"
        for i in range(1, n):
            s = self.segs[i]
            if s["tr"] > 0:
                f.append(f"[{atual}][s{i}]xfade=transition={s.get('transicao', 'fade')}:duration={_num(s['tr'])}"
                         f":offset={_num(s['ini'])}[x{i}]")
            else:
                f.append(f"[{atual}][s{i}]concat=n=2:v=1:a=0,settb=1/{FPS},fps={FPS}[x{i}]")
            atual = f"x{i}"
        congela = float(self.cfg.get("congelar_fim", 0.0))
        f.append(f"[{atual}]tpad=stop_mode=clone:stop_duration={_num(congela + 0.1)},trim=0:{_num(self.dur)}[v]")
        return ";".join(f)

    # ---- textos por cima
    def desenhar(self, t):
        img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        for tx in self.cfg.get("textos", []):
            ini, fim = tx["ini"], tx["fim"]
            if not (ini <= t < fim + 0.2):
                continue
            a = ease_out((t - ini) / 0.18) * (1 - ease_out((t - fim) / 0.2))
            esc = back_out((t - ini) / 0.3) if tx.get("pop", True) else 1.0
            cor = tuple(tx.get("cor", BRANCO))
            if tx.get("faixa"):
                d = ImageDraw.Draw(img)
                y = tx["y"]
                d.rectangle([0, y - tx["tam"] * 0.9, W, y + tx["tam"] * 0.9 + (tx["tam"] * 1.1 if tx.get("sub") else 0)],
                            fill=(0, 0, 0, int(150 * a)))
            bloco_texto(img, W / 2, tx["y"], tx["texto"], tx["tam"], cor, alpha=a, escala=esc, largura=tx.get("largura", 980))
            nl = len(quebrar(tx["texto"], tx["tam"], tx.get("largura", 980)))
            if tx.get("sub"):
                a2 = ease_out((t - ini - 0.12) / 0.2) * (1 - ease_out((t - fim) / 0.2))
                y_sub = tx["y"] + tx["tam"] * 1.12 * (nl - 1) / 2 + tx["tam"] * 1.0
                bloco_texto(img, W / 2, y_sub, tx["sub"], int(tx["tam"] * 0.62),
                            tuple(tx.get("cor_sub", OURO)), alpha=a2, largura=980)
        pl = self.cfg.get("placar")
        if pl and t >= pl["ini"]:
            self._placar(img, t - pl["ini"], pl)
        return img

    def _placar(self, img, dt, pl):
        a = ease_out(dt / 0.3)
        d = ImageDraw.Draw(img)
        y0, y1 = pl.get("y", [330, 1000])
        d.rounded_rectangle([60, y0, W - 60, y1], radius=40, fill=(10, 8, 20, int(220 * a)),
                            outline=(255, 196, 40, int(255 * a)), width=5)
        linhas = [
            (0.0, pl["titulo"], 58, OURO),
            (0.35, f"Paguei: {reais(pl['pago'])}", 66, BRANCO),
            (0.75, f"Hoje na Liga: {reais(pl['hoje'])}", 66, VERDE),
            (1.15, f"Economizei {reais(pl['hoje'] - pl['pago'])}", 50, VERDE),
        ]
        y = y0 + 85
        for atraso, s, tam, cor in linhas:
            texto(img, (W / 2, y), s, tam, cor, alpha=ease_out((dt - atraso) / 0.3))
            y += tam * 1.55
        if pl.get("rodape"):
            bloco_texto(img, W / 2, y1 - 95, pl["rodape"], 46, BRANCO, alpha=ease_out((dt - 1.6) / 0.3), largura=900)


def gerar(roteiro, frames=None, sem_audio=False):
    roteiro = Path(roteiro).resolve()
    pasta = roteiro.parent
    cfg = json.loads(roteiro.read_text(encoding="utf-8"))
    E = Edicao(cfg)
    video = pasta / cfg["video"]
    print(f"duração: {E.dur:.1f} s ({len(E.segs)} trechos)")
    for s in E.segs:
        print(f"  {s['ini']:6.2f}s  {s['de']:6.1f}-{s['ate']:6.1f} x{s.get('vel', 1)}  {s.get('obs', '')}")

    if frames:
        for tf in frames:
            raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-filter_complex", E.filtro(), "-map", "[v]",
                                  "-ss", _num(tf), "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                                 capture_output=True, check=True).stdout
            fr = Image.frombuffer("RGB", (W, H), raw, "raw", "RGB", 0, 1).convert("RGBA")
            fr.alpha_composite(E.desenhar(tf))
            fr.convert("RGB").save(pasta / f"conferencia_{tf:05.1f}s.png")
        return

    tmp_v = pasta / ".video.mp4"
    dec = ["ffmpeg", "-v", "error", "-i", str(video), "-filter_complex", E.filtro(), "-map", "[v]",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    enc = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
           "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "22", "-pix_fmt", "yuv420p", str(tmp_v)]
    pd = subprocess.Popen(dec, stdout=subprocess.PIPE)
    pe = subprocess.Popen(enc, stdin=subprocess.PIPE)
    n = int(round(E.dur * FPS))
    tam = W * H * 3
    ultimo = None
    for i in range(n):
        t = i / FPS
        buf = pd.stdout.read(tam)
        fr = Image.frombuffer("RGB", (W, H), buf, "raw", "RGB", 0, 1) if len(buf) == tam else ultimo
        ultimo = fr
        base = fr.convert("RGBA")
        base.alpha_composite(E.desenhar(t))
        pe.stdin.write(base.convert("RGB").tobytes())
        if i % 150 == 0:
            print(f"  quadro {i}/{n}", flush=True)
    pe.stdin.close()
    pe.wait()
    pd.stdout.close()
    pd.wait()

    saida = pasta / cfg.get("saida", "saida.mp4")
    if sem_audio and not cfg.get("volume_original"):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(tmp_v), "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono",
                        "-shortest", "-c:v", "copy", "-c:a", "aac", "-movflags", "+faststart", str(saida)], check=True)
    else:
        mixar_audio(cfg, E, pasta, tmp_v, saida)
    tmp_v.unlink(missing_ok=True)
    print("pronto:", saida)


def carregar(arquivo, sr=audio.SR):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(arquivo), "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).copy()


def mixar_audio(cfg, E, pasta, tmp_v, saida):
    n = int(audio.SR * E.dur) + 1
    voz = np.zeros(n)
    efeitos = np.zeros(n)
    for item, alvo in [(x, voz) for x in cfg.get("narracao", [])] + [(x, efeitos) for x in cfg.get("efeitos", [])]:
        x = carregar(pasta / item["arquivo"]) * float(item.get("volume", 1.0))
        i0 = int(item["t"] * audio.SR)
        x = x[: max(0, n - i0)]
        alvo[i0:i0 + len(x)] += x
    orig = np.zeros(n)
    if cfg.get("volume_original", 0) > 0:
        tmp_o = pasta / ".original.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(pasta / cfg["video"]), "-filter_complex",
                        E.filtro_audio(float(cfg["volume_original"])), "-map", "[a]", "-ac", "1", "-ar", str(audio.SR),
                        str(tmp_o)], check=True)
        o = carregar(tmp_o)[:n]
        orig[:len(o)] = o
        tmp_o.unlink(missing_ok=True)
    mus = np.zeros(n)
    if cfg.get("musica"):
        m = carregar(pasta / cfg["musica"]["arquivo"]) * float(cfg["musica"].get("volume", 0.25))
        reps = int(np.ceil(n / len(m)))
        mus = np.tile(m, reps)[:n]
        fade = int(audio.SR * 2)
        mus[-fade:] *= np.linspace(1, 0, fade)
    elif cfg.get("musica_sintetizada"):
        mus = audio.musica(E.dur, bpm=int(cfg.get("bpm", 100)))[:n] * float(cfg["musica_sintetizada"])
        mus = np.pad(mus, (0, n - len(mus)))
    # abaixa a música quando há voz
    env = np.abs(voz)
    k = int(audio.SR * 0.15)
    env = np.convolve(env, np.ones(k) / k, mode="same")
    duck = np.clip(1 - env * 12, float(cfg.get("musica", {}).get("duck_min", 0.35)), 1)
    k2 = int(audio.SR * 0.3)
    duck = np.convolve(duck, np.ones(k2) / k2, mode="same")
    mix = voz + efeitos + mus * duck + orig * np.clip(duck + 0.25, 0, 1)
    tmp_a = pasta / ".audio.wav"
    audio.salvar_wav(tmp_a, np.tanh(mix * 1.1) * 0.95)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(tmp_v), "-i", str(tmp_a), "-c:v", "copy",
                    "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "44100", "-c:a", "aac",
                    "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(saida)], check=True)
    tmp_a.unlink(missing_ok=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("roteiro")
    ap.add_argument("--frames")
    ap.add_argument("--sem-audio", action="store_true")
    a = ap.parse_args()
    gerar(a.roteiro, [float(x) for x in a.frames.split(",")] if a.frames else None, a.sem_audio)
