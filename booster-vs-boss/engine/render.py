#!/usr/bin/env python3
"""Booster vs. Boss: gera o vídeo 1080x1920 a partir da gravação e do arquivo de dados.

Uso:
    python3 engine/render.py videos/01/dados.json            # gera videos/01/saida.mp4
    python3 engine/render.py videos/01/dados.json --frames 6.5,12,27.4   # só PNGs de conferência
"""
import argparse
import json
import math
import os
import random
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

sys.path.insert(0, str(Path(__file__).parent))
import audio  # noqa: E402
from logic import calcular, descricao  # noqa: E402
from cena_boss import BossImagem  # noqa: E402

W, H, FPS = 1080, 1920, 30
# área livre para textos (entre a barra e as cartas) e centro das cartas na gravação
Y_TXT, Y_CARTA = 600, 1300
FONTE = "/usr/share/fonts/opentype/inter/Inter-Black.otf"
FONTE_B = "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"

# tempos das animações (segundos, no tempo do vídeo final)
POP, VOO, IMPACTO = 0.25, 0.30, 0.6
ANIM_BARRA, ATRASO_FANTASMA = 0.35, 0.45
SLOW_DUR_SRC, SLOW_FATOR = 0.8, 0.4  # golpe fatal: 0.8 s da gravação tocados a 40%

BAR_X0, BAR_X1, BAR_Y0, BAR_Y1 = 230, 1040, 112, 192
ICONE_C = (122, 128)

VERDE, AMARELO, VERMELHO = (60, 220, 90), (250, 200, 40), (235, 50, 45)
OURO = (255, 196, 40)
BRANCO = (255, 255, 255)
PRETO = (0, 0, 0)


# ---------------------------------------------------------------- utilidades
@lru_cache(maxsize=64)
def fonte(tam, peso="black"):
    return ImageFont.truetype(FONTE if peso == "black" else FONTE_B, int(tam))


def _ease_io(x):
    x = min(max(x, 0.0), 1.0)
    return 3 * x * x - 2 * x * x * x


def ease_out(x):
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 3


def ease_in_out(x):
    x = min(max(x, 0.0), 1.0)
    return 3 * x * x - 2 * x * x * x


def back_out(x):
    x = min(max(x, 0.0), 1.0)
    c = 1.9
    return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2


def reais(v):
    s = f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {s}"


def lerp(a, b, x):
    return a + (b - a) * x


def cor_vida(frac):
    if frac < 0.25:
        return VERMELHO
    if frac < 0.5:
        return AMARELO
    return VERDE


def texto(img, xy, s, tam, cor=BRANCO, anchor="mm", alpha=1.0, escala=1.0, contorno=None, peso="black"):
    """Texto com contorno preto grosso. Desenha numa camada própria para permitir alpha/escala."""
    if alpha <= 0.01 or escala <= 0.01:
        return
    tam_r = max(8, tam * escala)
    f = fonte(round(tam_r), peso)
    sw = contorno if contorno is not None else max(3, round(tam_r / 9))
    d = ImageDraw.Draw(img)
    if alpha >= 0.99:
        d.text(xy, s, font=f, fill=cor + (255,), anchor=anchor, stroke_width=sw, stroke_fill=PRETO + (255,))
        return
    bbox = d.textbbox(xy, s, font=f, anchor=anchor, stroke_width=sw)
    pad = 4
    box = (int(bbox[0]) - pad, int(bbox[1]) - pad, int(bbox[2]) + pad, int(bbox[3]) + pad)
    camada = Image.new("RGBA", (box[2] - box[0], box[3] - box[1]), (0, 0, 0, 0))
    ImageDraw.Draw(camada).text((xy[0] - box[0], xy[1] - box[1]), s, font=f, fill=cor + (255,), anchor=anchor,
                                stroke_width=sw, stroke_fill=PRETO + (255,))
    a = camada.getchannel("A").point(lambda v: int(v * alpha))
    camada.putalpha(a)
    img.alpha_composite(camada, (box[0], box[1]))


def quebrar(s, tam, largura):
    f = fonte(tam)
    linhas, atual = [], ""
    for palavra in s.split():
        teste = (atual + " " + palavra).strip()
        if f.getlength(teste) + tam * 0.3 > largura and atual:
            linhas.append(atual)
            atual = palavra
        else:
            atual = teste
    if atual:
        linhas.append(atual)
    return linhas


def bloco_texto(img, cx, cy, s, tam, cor=BRANCO, alpha=1.0, escala=1.0, largura=960):
    linhas = quebrar(s, tam, largura)
    passo = tam * 1.12 * escala
    y0 = cy - passo * (len(linhas) - 1) / 2
    for i, ln in enumerate(linhas):
        texto(img, (cx, y0 + i * passo), ln, tam, cor, alpha=alpha, escala=escala)


# ---------------------------------------------------------------- boss (personagem original)
def desenhar_boss(tam, rindo=False):
    s = 4
    n = tam * s
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = n / 2
    # chifres
    for lado in (-1, 1):
        d.polygon([(c + lado * n * 0.22, n * 0.30), (c + lado * n * 0.46, n * 0.02), (c + lado * n * 0.34, n * 0.36)],
                  fill=(230, 220, 200), outline=PRETO, width=s * 4)
    # corpo
    d.ellipse([n * 0.08, n * 0.18, n * 0.92, n * 0.98], fill=(95, 30, 140), outline=PRETO, width=s * 5)
    d.ellipse([n * 0.20, n * 0.26, n * 0.80, n * 0.56], fill=(125, 50, 175))
    # olhos
    for lado in (-1, 1):
        ex = c + lado * n * 0.17
        d.polygon([(ex - n * 0.11, n * 0.42), (ex + n * 0.11, n * 0.42 - lado * n * 0.05 * -1 - n * 0.03),
                   (ex + n * 0.06, n * 0.52), (ex - n * 0.08, n * 0.51)], fill=(255, 230, 60), outline=PRETO, width=s * 3)
        d.ellipse([ex - n * 0.03, n * 0.44, ex + n * 0.03, n * 0.50], fill=(180, 20, 20))
    # boca: um envelope de booster sendo mastigado
    by0 = n * (0.62 if not rindo else 0.58)
    by1 = n * (0.82 if not rindo else 0.90)
    d.rounded_rectangle([n * 0.26, by0, n * 0.74, by1], radius=s * 10, fill=(30, 5, 20), outline=PRETO, width=s * 4)
    dentes = 6
    for i in range(dentes):
        x0 = n * 0.26 + i * (n * 0.48 / dentes)
        x1 = x0 + n * 0.48 / dentes
        d.polygon([(x0, by0), (x1, by0), ((x0 + x1) / 2, by0 + n * 0.07)], fill=BRANCO, outline=PRETO, width=s * 2)
        d.polygon([(x0, by1), (x1, by1), ((x0 + x1) / 2, by1 - n * 0.06)], fill=BRANCO, outline=PRETO, width=s * 2)
    return im.resize((tam, tam), Image.LANCZOS)


# ---------------------------------------------------------------- linha do tempo
class Linha:
    def __init__(self, dados, eventos, resumo, dur_src):
        self.dados = dados
        self.ev = eventos
        self.res = resumo
        self.vmax = resumo["vida_max"]
        fatal = next((e for e in eventos if e["fatal"]), None)
        self.slow_src = fatal["t"] if fatal else None
        self.segs = montar_segmentos(dados.get("cortes"), dur_src, self.slow_src)
        self.dur_base = sum((b - a) / v for a, b, v in self.segs)

        for e in eventos:
            e["T"] = self.out(e["t"])
            e["Ti"] = e["T"] + IMPACTO
        cartas_T = [e["T"] for e in eventos]
        for i, e in enumerate(eventos):
            prox = cartas_T[i + 1] if i + 1 < len(eventos) else e["T"] + 2.0
            e["rotulo_fim"] = max(e["T"] + 0.9, min(e["T"] + 1.6, prox - 0.05))

        # mudanças da barra de vida: (inicio, de, para)
        self.mud = [(e["Ti"], e["vida_antes"], e["vida_depois"]) for e in eventos
                    if not e["sem_efeito"] and e["vida_antes"] != e["vida_depois"]]

        morte = next((e for e in eventos if e["vida_depois"] == 0 and not e["sem_efeito"]), None)
        self.morte = morte
        ultimo = eventos[-1]
        if morte:
            extra = 1.6 if morte["fatal"] else 0.5
            self.t_resultado = morte["Ti"] + extra
        else:
            self.t_resultado = ultimo["Ti"] + 0.9
        self.t_placar = max(self.t_resultado + 2.6, ultimo["Ti"] + 1.2)
        self.t_fim = self.t_placar + 4.2
        # narração: [(inicio, duracao, arquivo, legenda)]
        self.narr = []
        for n in dados.get("narracao", []):
            base = self.t_placar if n.get("ancora") == "placar" else 0.0
            self.narr.append((base + float(n.get("t", 0)), float(n["_dur"]), n["arquivo"], n.get("legenda")))
        if self.narr:
            self.t_fim = max(self.t_fim, max(a + d for a, d, _, _ in self.narr) + 0.7)
        # cena final: o boss toma a tela e fala (fala_final)
        self.vil = None
        ff = dados["boss"].get("fala_final")
        if ff:
            ult = max([a + d for a, d, _, _ in self.narr] + [self.t_placar + 3.0])
            t0 = ult - float(ff.get("sobrepor", 0.3))
            ta = t0 + 0.8
            self.vil = (t0, ta, float(ff["_dur"]))
            self.narr.append((ta, float(ff["_dur"]), ff["arquivo"], None))
            self.t_fim = ta + float(ff["_dur"]) + 0.5

        # suspense antes da última carta (só se o boss ainda estiver vivo)
        self.suspense = None
        if len(eventos) >= 2 and not ultimo["sem_efeito"]:
            ant = eventos[-2]
            ini = max(ant["Ti"] + 0.7, ultimo["T"] - 3.6, ant["rotulo_fim"] + 0.2)
            if ultimo["T"] - ini >= 1.2:
                self.suspense = (ini, ultimo["T"], ultimo["vida_antes"])

        # texto de abertura e regras
        primeiro = eventos[0]["T"] if eventos else 6
        tx = dados.get("textos", {})
        g = tx.get("tempo_gancho")
        self.gancho = tuple(g) if g else (0.0, min(2.0, primeiro - 0.2))
        tr = tx.get("tempo_regras")
        self.regras_ini = tr
        self.regras = (tr[0] if tr else self.gancho[1], primeiro - 0.15 if tr else min(6.0, primeiro - 0.15))

        self.dur_src = dur_src

    # ---- tempo da gravação -> tempo do vídeo final (câmera lenta no golpe fatal)
    def out(self, s):
        return tempo_editado(self.segs, s)

    def src(self, t):
        acc = 0.0
        for a, b, v in self.segs:
            d = (b - a) / v
            if t <= acc + d:
                return a + (t - acc) * v
            acc += d
        return self.segs[-1][1]

    def vida_em(self, t, atraso=0.0):
        v = self.vmax
        for ti, de, para in self.mud:
            ti += atraso
            if t < ti:
                break
            x = ease_out((t - ti) / ANIM_BARRA)
            v = lerp(de, para, x)
        return v

    def dobro_ativo(self, t):
        ativo = False
        inicio = None
        for e in self.ev:
            if e["sem_efeito"]:
                continue
            if e["Ti"] > t:
                break
            if e["tipo"] == "bonus":
                if not ativo:
                    inicio = e["Ti"]
                ativo = True
            if e["dobrado"]:
                ativo = False
        return inicio if ativo else None

    def tremida(self, t):
        amp = 0.0
        for e in self.ev:
            if e["sem_efeito"] or (e["dano"] <= 0 and not e["fatal"]):
                continue
            dt = t - e["Ti"]
            dur = 0.5 if e["fatal"] else 0.28
            if 0 <= dt < dur:
                base = 30 if e["fatal"] else (22 if e["dano"] >= 5 else 12)
                amp = max(amp, base * (1 - dt / dur))
        if self.morte is not None:
            dt = t - self.t_resultado
            if 0 <= dt < 0.6:
                amp = max(amp, 26 * (1 - dt / 0.6))
        if amp < 0.5:
            return 0, 0
        r = random.Random(int(t * 1000))
        return int(r.uniform(-amp, amp)), int(r.uniform(-amp, amp))

    def flash(self, t):
        a = 0.0
        for e in self.ev:
            if e["fatal"]:
                dt = t - e["T"]
                if 0 <= dt < 0.7:
                    a = max(a, 0.9 * (1 - dt / 0.7))
        if self.morte is not None:
            dt = t - self.t_resultado
            if 0 <= dt < 0.4:
                a = max(a, 0.6 * (1 - dt / 0.4))
        return a

    def sons(self):
        s = []
        if self.regras[1] > self.regras[0]:
            s.append((self.regras[0], "whoosh", 0.6))
        for e in self.ev:
            if e["sem_efeito"]:
                s.append((e["T"], "whoosh", 0.3))
                continue
            s.append((e["T"], "whoosh", 0.35))
            if e["fatal"]:
                s.append((e["T"], "fatal", 1.0))
            elif e["errou"]:
                s.append((e["T"] + 0.1, "miss", 0.8))
            elif e["dano"] >= 5:
                s.append((e["Ti"], "crit", 0.9))
            elif e["dano"] > 0:
                s.append((e["Ti"], "hit", 0.85))
            elif e["tipo"] == "land":
                s.append((e["Ti"] - 0.1, "heal", 0.8))
            elif e["tipo"] == "bonus":
                s.append((e["T"], "buff", 0.8))
        if self.suspense:
            s.append((self.suspense[0], "suspense", 0.9))
        s.append((self.t_resultado, "victory" if self.res["venceu"] else "defeat", 0.9))
        s.append((self.t_placar, "whoosh", 0.5))
        return s


# ---------------------------------------------------------------- desenho de um quadro
class Quadro:
    def __init__(self, linha):
        self.L = linha
        self.bimg = None
        cfg = linha.dados["boss"]
        if cfg.get("imagem"):
            self.bimg = BossImagem(Path(linha.dados["_pasta"]) / cfg["imagem"], cfg.get("imagem_cfg", {}))
            self.boss = self.boss_ri = self.bimg.icone(180)
        else:
            self.boss = desenhar_boss(180)
            self.boss_ri = desenhar_boss(180, rindo=True)
        self.nome_boss = linha.dados["boss"]["nome"]
        faixa = Image.new("RGBA", (W, 300), (0, 0, 0, 0))
        arr = np.zeros((300, W, 4), dtype=np.uint8)
        arr[..., 3] = np.linspace(200, 0, 300)[:, None].astype(np.uint8)
        self.faixa = Image.fromarray(arr, "RGBA")
        del faixa
        self.particulas = [(random.uniform(0, 2 * math.pi), random.uniform(300, 1300), random.uniform(10, 26),
                            random.choice([OURO, VERMELHO, (180, 80, 230), BRANCO])) for _ in range(90)]

    def desenhar(self, t):
        L = self.L
        img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)

        # vinheta de suspense
        if L.suspense and L.suspense[0] <= t < L.suspense[1] + 0.3:
            x = ease_in_out((t - L.suspense[0]) / 0.8)
            if t > L.suspense[1]:
                x *= 1 - (t - L.suspense[1]) / 0.3
            self._vinheta(img, x)

        img.alpha_composite(self.faixa, (0, 0))
        self._barra(img, d, t)
        self._abertura(img, t)
        for e in L.ev:
            self._evento(img, e, t)
        if L.suspense and L.suspense[0] <= t < L.suspense[1]:
            ini, fim, vida = L.suspense
            a = ease_out((t - ini) / 0.4) * (1 - ease_out((t - (fim - 0.25)) / 0.25))
            pulso = 1 + 0.05 * math.sin((t - ini) * 2 * math.pi * 1.2)
            bloco_texto(img, W / 2, Y_TXT, f"Faltam {vida} de vida...", 84, BRANCO, alpha=a, escala=pulso)
        self._resultado(img, t)
        self._placar(img, t)
        if L.vil and t >= L.vil[0] and self.bimg is not None:
            self._cena_final(img, t)
        return img

    def _cena_final(self, img, t):
        t0, ta, dur = self.L.vil
        B = self.bimg
        k = _ease_io((t - t0) / 1.1)
        # escurece a gravação (a mão sai de cena) e cobre o placar
        escuro = Image.new("RGBA", (W, H), (5, 3, 10, int(245 * k)))
        img.alpha_composite(escuro)
        ta_rel = t - ta
        abre = B.abertura(ta_rel)
        rindo = ta_rel > float(self.L.dados["boss"]["fala_final"].get("inicio_risada", 1.6))
        dy = math.sin(t * 2 * math.pi * 6.5) * 10 * abre if rindo else 0
        dx = math.sin(t * 2 * math.pi * 3.1) * 4 * abre if rindo else 0
        zoom = 1.0 + 0.32 * _ease_io((t - t0) / (ta - t0 + dur + 0.5))
        quadro = B.quadro_vertical(B.pose(abre, 0.35 + 0.65 * abre), zoom, dx, dy).convert("RGBA")
        # sai do ícone da barra e cresce até a tela cheia
        w = int(lerp(180, W, k))
        h = int(lerp(180, H, k))
        cx = lerp(ICONE_C[0], W / 2, k)
        cy = lerp(ICONE_C[1], H / 2, k)
        fy = 600  # altura aproximada do rosto no quadro vertical
        x0 = int(min(max(W / 2 - w / 2, 0), W - w))
        y0 = int(min(max(fy - h / 2, 0), H - h))
        peca = quadro.crop((x0, y0, x0 + w, y0 + h))
        m = Image.new("L", (w, h), 0)
        ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=int(lerp(90, 0, k)), fill=255)
        peca.putalpha(m)
        img.alpha_composite(peca, (int(cx - w / 2), int(cy - h / 2)))
        # legendas sincronizadas com a fala
        for ini, fim, txt in self.L.dados["boss"]["fala_final"].get("legendas", []):
            if ini <= ta_rel < fim + 0.15:
                a = ease_out((ta_rel - ini) / 0.12) * (1 - ease_out((ta_rel - fim) / 0.15))
                esc = back_out((ta_rel - ini) / 0.3) * (1 + 0.06 * abre)
                bloco_texto(img, W / 2, 1600, txt, 112, OURO if "HA" in txt else BRANCO, alpha=a, escala=esc,
                            largura=980)

    def _vinheta(self, img, forca):
        if not hasattr(self, "_vin"):
            yy, xx = np.mgrid[0:H, 0:W]
            r = np.sqrt(((xx - W / 2) / (W * 0.62)) ** 2 + ((yy - H / 2) / (H * 0.6)) ** 2)
            a = np.clip((r - 0.55) / 0.6, 0, 1) ** 1.5
            arr = np.zeros((H, W, 4), dtype=np.uint8)
            arr[..., 0] = 60
            arr[..., 3] = (a * 230).astype(np.uint8)
            self._vin = Image.fromarray(arr, "RGBA")
        v = self._vin.copy()
        v.putalpha(v.getchannel("A").point(lambda p: int(p * forca)))
        img.alpha_composite(v)

    # ---- barra de vida
    def _barra(self, img, d, t):
        L = self.L
        vmax = L.vmax
        vida = L.vida_em(t)
        fantasma = L.vida_em(t, ATRASO_FANTASMA)
        morto_vis = L.morte is not None and t >= L.t_resultado

        # ícone do boss: pisca vermelho ao levar dano, ri na derrota, some na vitória
        if not morto_vis:
            rindo = (not L.res["venceu"]) and t >= L.t_resultado
            icone = self.boss_ri if rindo else self.boss
            dx = dy = 0
            if rindo:
                dx = int(6 * math.sin(t * 40))
                dy = int(4 * math.sin(t * 33))
            ferido = any(0 <= t - e["Ti"] < 0.25 for e in L.ev if e["dano"] > 0 or e["fatal"])
            if ferido:
                icone = icone.copy()
                verm = Image.new("RGBA", icone.size, VERMELHO + (0,))
                verm.putalpha(icone.getchannel("A").point(lambda p: int(p * 0.55)))
                icone.alpha_composite(verm)
            img.alpha_composite(icone, (ICONE_C[0] - 90 + dx, ICONE_C[1] - 90 + dy))
            if rindo:
                a = ease_out((t - L.t_resultado) / 0.3)
                texto(img, (ICONE_C[0] + 60, ICONE_C[1] + 120), "HA HA HA", 40, (200, 120, 255), anchor="lm", alpha=a)

        texto(img, (BAR_X0, 64), self.nome_boss.upper(), 44, BRANCO, anchor="lm")
        r = 22
        d.rounded_rectangle([BAR_X0 - 6, BAR_Y0 - 6, BAR_X1 + 6, BAR_Y1 + 6], radius=r + 4, fill=(0, 0, 0, 255))
        d.rounded_rectangle([BAR_X0, BAR_Y0, BAR_X1, BAR_Y1], radius=r, fill=(55, 12, 12, 255))
        larg = BAR_X1 - BAR_X0

        def preencher(v, cor):
            if v <= 0.01:
                return
            x1 = BAR_X0 + larg * min(1.0, v / vmax)
            d.rounded_rectangle([BAR_X0, BAR_Y0, max(x1, BAR_X0 + 2 * r), BAR_Y1], radius=r, fill=cor)

        if fantasma > vida:
            preencher(fantasma, (255, 245, 210, 235))
        # cura: barra verde clara crescendo
        cor = cor_vida(vida / vmax)
        cura_ativa = any(0 <= t - e["Ti"] < 0.6 and e["tipo"] == "land" and e["cura"] > 0 and not e["sem_efeito"]
                         for e in L.ev)
        if cura_ativa:
            cor = (140, 255, 150)
        preencher(vida, cor + (255,))
        # brilho
        d.rounded_rectangle([BAR_X0 + 10, BAR_Y0 + 8, BAR_X1 - 10, BAR_Y0 + 22], radius=7, fill=(255, 255, 255, 55))
        num = max(0, round(vida))
        texto(img, ((BAR_X0 + BAR_X1) / 2, (BAR_Y0 + BAR_Y1) / 2 + 2), f"{num} / {vmax}", 52, BRANCO)

        # ícone x2 pulsando até a próxima criatura
        ini = L.dobro_ativo(t)
        if ini is not None:
            esc = back_out((t - ini) / 0.35) * (1 + 0.08 * math.sin((t - ini) * 2 * math.pi * 1.6))
            cx, cy, rr = 985, 250, 46 * esc
            d.ellipse([cx - rr - 5, cy - rr - 5, cx + rr + 5, cy + rr + 5], fill=(0, 0, 0, 255))
            d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=OURO + (255,))
            texto(img, (cx, cy + 2), "x2", 52, BRANCO, escala=esc)

    def _pos_barra(self, vida):
        return BAR_X0 + (BAR_X1 - BAR_X0) * max(0.05, min(1, vida / self.L.vmax)), (BAR_Y0 + BAR_Y1) / 2

    # ---- abertura
    def _abertura(self, img, t):
        L = self.L
        vida = L.vmax
        g0, g1 = L.gancho
        if g0 <= t < g1 + 0.2:
            a = ease_out((t - g0) / 0.25) * (1 - ease_out((t - g1) / 0.2))
            esc = back_out((t - g0) / 0.35)
            gancho = L.dados.get("textos", {}).get("gancho",
                                                    f"Se esse booster não causar {vida} de dano, eu perco.")
            bloco_texto(img, W / 2, Y_TXT, gancho, 70, BRANCO, alpha=a, escala=esc, largura=940)
        r0, r1 = L.regras
        if r0 <= t < r1 + 0.2 and r1 > r0:
            linhas = L.dados.get("textos", {}).get("regras", [
                ("O poder da criatura é o dano.", BRANCO),
                ("Land cura o boss.", (140, 255, 150)),
                ("Artefato dobra o próximo ataque.", OURO),
            ])
            linhas = [(x, BRANCO) if isinstance(x, str) else x for x in linhas]
            for i, (s, cor) in enumerate(linhas):
                ini = L.regras_ini[i] if L.regras_ini and i < len(L.regras_ini) else r0 + i * 0.45
                a = ease_out((t - ini) / 0.25) * (1 - ease_out((t - r1) / 0.2))
                dx = (1 - ease_out((t - ini) / 0.3)) * 120
                texto(img, (W / 2 + dx, Y_TXT - 95 + i * 95), s, 58, cor, alpha=a)

    # ---- cada carta
    def _evento(self, img, e, t):
        T, Ti = e["T"], e["Ti"]
        if t < T or t > T + 3.2:
            return
        # rótulo: nome e efeito, no terço de baixo
        fim_rot = e["rotulo_fim"]
        if T < self.L.t_resultado:
            fim_rot = min(fim_rot, self.L.t_resultado - 0.15)
        if t < fim_rot + 0.15:
            a = ease_out((t - T) / 0.15) * (1 - ease_out((t - fim_rot) / 0.15))
            cinza = (170, 170, 170)
            texto(img, (W / 2, Y_TXT - 70), e["nome"].upper(), 50, cinza if e["sem_efeito"] else BRANCO, alpha=a)
            texto(img, (W / 2, Y_TXT - 8), descricao(e), 38, cinza if e["sem_efeito"] else (230, 230, 230), alpha=a,
                  peso="bold")
        if e["sem_efeito"]:
            self._preco_pequeno(img, e, t, Ti)
            return

        centro = (W / 2, Y_CARTA)
        if e["fatal"]:
            self._fatal(img, e, t)
            num, cor = f"-{e['vida_antes']}", OURO
        elif e["errou"]:
            dt = t - T
            if dt < 1.1:
                a = ease_out(dt / 0.12) * (1 - ease_out((dt - 0.8) / 0.3))
                wob = math.sin(dt * 30) * 18 * (1 - min(1, dt / 0.6))
                texto(img, (centro[0] + wob, centro[1]), "ERROU!", 120, (190, 190, 190), alpha=a,
                      escala=back_out(dt / 0.3))
                texto(img, (centro[0], centro[1] + 105), "0 de dano", 44, (200, 200, 200), alpha=a, peso="bold")
            return
        elif e["dano"] > 0:
            num, cor = f"-{e['dano']}", VERMELHO
        elif e["tipo"] == "land":
            num, cor = f"+{e['cura']}", (90, 235, 110)
        elif e["tipo"] == "bonus":
            num, cor = "x2", OURO
        else:
            return

        crit = e["dano"] >= 5 or e["fatal"]
        tam = 190 if crit else 150
        dt = t - T
        if e["tipo"] == "bonus":
            alvo = (985, 250)
        else:
            alvo = self._pos_barra(e["vida_antes"] if e["tipo"] != "land" else e["vida_depois"])
        if dt < POP:
            pos, esc, a = centro, back_out(dt / POP), 1.0
        elif dt < IMPACTO - VOO:
            pos, esc, a = centro, 1.0, 1.0
        elif dt < IMPACTO:
            x = ease_in_out((dt - (IMPACTO - VOO)) / VOO)
            pos = (lerp(centro[0], alvo[0], x), lerp(centro[1], alvo[1] + 70, x))
            esc, a = lerp(1.0, 0.45, x), 1.0
        else:
            # depois do impacto: número pequeno ao lado da barra, sumindo
            x = (dt - IMPACTO) / 0.7
            if x > 1:
                num = None
            pos = (alvo[0], alvo[1] + 70 + 30 * x)
            esc, a = 0.45, 1 - x
        if num:
            texto(img, pos, num, tam, cor, alpha=a, escala=esc)
        if crit and not e["fatal"] and IMPACTO <= dt < IMPACTO + 0.9:
            x = (dt - IMPACTO) / 0.9
            texto(img, (W / 2, 330), "CRÍTICO!", 64, OURO, alpha=1 - x ** 2, escala=back_out(x * 3))
        if e["golpe_duplo"] and POP <= dt < IMPACTO:
            texto(img, (centro[0], centro[1] + 125), "GOLPE DUPLO", 46, BRANCO)
        if e["dobrado"] and dt < IMPACTO:
            texto(img, (centro[0] + 170, centro[1] - 90), "x2", 70, OURO, escala=back_out(dt / 0.25))
        if not e["fatal"]:
            self._preco_pequeno(img, e, t, Ti)

    def _preco_pequeno(self, img, e, t, Ti):
        """Preço pequeno logo acima do nome, aparece junto com o rótulo da carta."""
        if e.get("preco") is None:
            return
        if not self.L.dados.get("preco_todas", True) and not self._mostra_preco(e):
            return
        T = e["T"]
        fim = e["rotulo_fim"]
        if T < self.L.t_resultado:
            fim = min(fim, self.L.t_resultado - 0.15)
        if T <= t < fim + 0.15:
            a = ease_out((t - T) / 0.15) * (1 - ease_out((t - fim) / 0.15))
            destaque = self._mostra_preco(e)
            texto(img, (W / 2, Y_TXT - 128), reais(float(e["preco"])), 46 if destaque else 38, OURO, alpha=a)

    def _mostra_preco(self, e):
        if e.get("preco") is None:
            return False
        minimo = float(self.L.dados.get("preco_minimo_exibir", 3.0))
        return (e["raridade"] in {"rara", "rare", "mitica", "mítica", "mythic"} or e.get("surpresa")
                or float(e["preco"]) >= minimo)

    def _fatal(self, img, e, t):
        dt = t - e["T"]
        if 0.25 <= dt < 3.2:
            x = (dt - 0.25)
            a = min(1.0, x / 0.15) * (1 - ease_out((dt - 2.8) / 0.4))
            texto(img, (W / 2, Y_TXT - 110), "GOLPE FATAL", 128, OURO, alpha=a, escala=back_out(x / 0.35))
            if dt >= 0.6:
                y = (dt - 0.6)
                a2 = min(1.0, y / 0.2) * (1 - ease_out((dt - 2.8) / 0.4))
                texto(img, (W / 2, Y_TXT + 30), reais(float(e["preco"])), 120, BRANCO, alpha=a2, escala=back_out(y / 0.35))
                texto(img, (W / 2, Y_TXT + 125), f"vale mais que o booster ({reais(self.L.res['preco_booster'])})", 40,
                      (240, 240, 240), alpha=a2, peso="bold")

    # ---- resultado
    def _resultado(self, img, t):
        L = self.L
        t0 = L.t_resultado
        fim = min(L.t_placar, t0 + 2.8)
        if t < t0 or t >= fim + 0.3:
            return
        dt = t - t0
        a = 1 - ease_out((t - fim) / 0.3)
        if L.res["venceu"]:
            # explosão do boss
            if dt < 1.4:
                for ang, vel, tam, cor in self.particulas:
                    rr = vel * ease_out(dt / 1.4)
                    x = ICONE_C[0] + math.cos(ang) * rr
                    y = ICONE_C[1] + math.sin(ang) * rr * 0.9 + 300 * dt * dt
                    s = tam * (1 - dt / 1.4)
                    ImageDraw.Draw(img).ellipse([x - s, y - s, x + s, y + s], fill=cor + (255,))
            texto(img, (W / 2, Y_TXT + 10), "DERROTADO", 150, OURO, alpha=a, escala=back_out(dt / 0.4))
        else:
            texto(img, (W / 2, Y_TXT - 30), "SOBREVIVEU", 140, (200, 120, 255), alpha=a, escala=back_out(dt / 0.4))
            texto(img, (W / 2, Y_TXT + 90), f"com {L.res['vida_final']} de vida", 70, BRANCO, alpha=a * ease_out((dt - 0.3) / 0.3))

    def _placar(self, img, t):
        L = self.L
        t0 = L.t_placar
        if t < t0:
            return
        dt = t - t0
        a = ease_out(dt / 0.3)
        d = ImageDraw.Draw(img)
        d.rounded_rectangle([60, 300, W - 60, 1010], radius=40, fill=(10, 8, 20, int(215 * a)),
                            outline=(255, 196, 40, int(255 * a)), width=5)
        pb, pc = L.res["preco_booster"], L.res["preco_cartas"]
        res = "VENCEU" if L.res["venceu"] else "PERDEU"
        texto(img, (W / 2, 375), f"LUTA: {res}", 60, OURO if L.res["venceu"] else (200, 120, 255), alpha=a)
        a1 = ease_out((dt - 0.3) / 0.3)
        texto(img, (W / 2, 480), f"Booster: {reais(pb)}", 64, BRANCO, alpha=a1)
        a2 = ease_out((dt - 0.7) / 0.3)
        texto(img, (W / 2, 570), f"Cartas: {reais(pc)}", 64, VERDE if pc >= pb else VERMELHO, alpha=a2)
        a3 = ease_out((dt - 1.1) / 0.3)
        dif = pc - pb
        lucro = f"Lucro de {reais(dif)}" if dif >= 0 else f"Prejuízo de {reais(-dif)}"
        texto(img, (W / 2, 655), lucro, 44, VERDE if dif >= 0 else VERMELHO, alpha=a3, peso="bold")
        a4 = ease_out((dt - 1.6) / 0.3)
        # a vida do próximo boss só aumenta (+5) quando o booster vence
        if L.res["venceu"]:
            prox = L.dados.get("proximo_boss_vida", L.vmax + 5)
            padrao = f"O próximo boss vai ter {prox} de vida."
        else:
            prox = L.dados.get("proximo_boss_vida", L.vmax)
            padrao = f"O próximo boss continua com {prox} de vida."
        cta = L.dados.get("textos", {}).get("chamada", padrao)
        bloco_texto(img, W / 2, 830, cta, 50, BRANCO, alpha=a4, largura=900)
        for ini, dur_n, _, leg in L.narr:
            if leg and ini <= t < ini + dur_n + 0.6:
                a5 = ease_out((t - ini) / 0.25)
                pulso = 1 + 0.04 * math.sin((t - ini) * 2 * math.pi * 1.5)
                texto(img, (W / 2, 945), leg, 54, OURO, alpha=a5, escala=back_out((t - ini) / 0.35) * pulso)


# ---------------------------------------------------------------- ffmpeg
def sonda(video):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type,width,height",
                          "-of", "json", str(video)], capture_output=True, text=True, check=True).stdout
    info = json.loads(out)
    dur = float(info["format"]["duration"])
    tem_audio = any(s.get("codec_type") == "audio" for s in info["streams"])
    return dur, tem_audio


def tempo_editado(segs, s):
    """Tempo da gravação -> tempo do vídeo editado. Os trechos podem estar fora de ordem."""
    acc = 0.0
    inicios = []
    for a, b, v in segs:
        if a <= s <= b:
            return acc + (s - a) / v
        inicios.append((a, acc))
        acc += (b - a) / v
    # fora de qualquer trecho: vai para o início do próximo trecho da gravação
    depois = [x for x in inicios if x[0] > s]
    return min(depois)[1] if depois else acc


def montar_segmentos(cortes, dur_src, slow_src):
    segs = [(float(c["de"]), float(c["ate"]), float(c.get("vel", 1.0))) for c in cortes] if cortes \
        else [(0.0, dur_src, 1.0)]
    segs = [(a, min(b, dur_src), v) for a, b, v in segs if a < dur_src]
    if slow_src is not None:
        novo = []
        for a, b, v in segs:
            if a <= slow_src < b:
                m = min(b, slow_src + SLOW_DUR_SRC)
                if slow_src > a:
                    novo.append((a, slow_src, v))
                novo.append((slow_src, m, SLOW_FATOR))
                if m < b:
                    novo.append((m, b, v))
            else:
                novo.append((a, b, v))
        segs = novo
    return segs


def atempo(v):
    partes = []
    while v > 2.0:
        partes.append("atempo=2.0")
        v /= 2.0
    while v < 0.5:
        partes.append("atempo=0.5")
        v /= 0.5
    partes.append(f"atempo={v:.5f}")
    return ",".join(partes)


def filtro_fundo(L, dur_out):
    base = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1"
    n = len(L.segs)
    f = [f"[0:v]{base},split={n}" + "".join(f"[p{i}]" for i in range(n))]
    for i, (a, b, v) in enumerate(L.segs):
        f.append(f"[p{i}]trim={a:.3f}:{b:.3f},setpts=(PTS-STARTPTS)/{v:.5f}[s{i}]")
    f.append("".join(f"[s{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=0,fps={FPS},"
             f"tpad=stop_mode=clone:stop_duration={dur_out:.3f},trim=0:{dur_out:.3f},setpts=PTS-STARTPTS[v]")
    return ";".join(f)


def filtro_audio_original(L, dur_out, volume):
    n = len(L.segs)
    f = [f"[0:a]aresample=44100,asplit={n}" + "".join(f"[q{i}]" for i in range(n))]
    for i, (a, b, v) in enumerate(L.segs):
        f.append(f"[q{i}]atrim={a:.3f}:{b:.3f},asetpts=PTS-STARTPTS,{atempo(v)}[r{i}]")
    f.append("".join(f"[r{i}]" for i in range(n)) + f"concat=n={n}:v=0:a=1,volume={volume},apad,"
             f"atrim=0:{dur_out:.3f}[orig]")
    return ";".join(f)


def gerar(dados_path, saida=None, frames=None, preview=False):
    dados_path = Path(dados_path).resolve()
    pasta = dados_path.parent
    dados = json.loads(dados_path.read_text(encoding="utf-8"))
    segs0 = montar_segmentos(dados.get("cortes"), 1e9, None)
    for c in dados["cartas"]:
        c["_ordem"] = tempo_editado(segs0, float(c["t"]))
    eventos, resumo = calcular(dados)
    video = pasta / dados["video"] if dados.get("video") else None
    if video is not None and not video.exists():
        print(f"AVISO: gravação {video} não encontrada, usando fundo escuro de teste.")
        video = None
    if video:
        dur_src, tem_audio = sonda(video)
    else:
        dur_src, tem_audio = 60.0, False

    for n in dados.get("narracao", []):
        n["_dur"] = sonda(pasta / n["arquivo"])[0]
    ff = dados["boss"].get("fala_final")
    if ff:
        ff["_dur"] = sonda(pasta / ff["arquivo"])[0]
    dados["_pasta"] = str(pasta)
    L = Linha(dados, eventos, resumo, dur_src)
    Q = Quadro(L)
    if ff and Q.bimg is not None:
        Q.bimg.carregar_audio(pasta / ff["arquivo"])
    dur = L.t_fim
    relatorio(pasta, eventos, resumo, L)

    if frames:
        for tf in frames:
            fundo = quadro_fundo(video, L, tf)
            fr = compor(fundo, Q, L, tf)
            p = pasta / f"conferencia_{tf:05.1f}s.png"
            fr.save(p)
            print("salvo", p)
        return

    saida = Path(saida) if saida else pasta / "saida.mp4"
    tmp_video = pasta / ".video_sem_audio.mp4"
    tmp_sfx = pasta / ".efeitos.wav"
    tmp_mus = pasta / ".musica.wav"

    # 1) fundo decodificado -> Python compõe overlay -> encoder
    if video:
        dec = ["ffmpeg", "-v", "error", "-i", str(video), "-filter_complex", filtro_fundo(L, dur),
               "-map", "[v]", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    else:
        dec = ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"color=c=0x16121c:s={W}x{H}:r={FPS}:d={dur:.3f}",
               "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    enc = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
           "-i", "-", "-c:v", "libx264", "-preset", "ultrafast" if preview else "medium", "-crf", "20",
           "-pix_fmt", "yuv420p", str(tmp_video)]
    pd = subprocess.Popen(dec, stdout=subprocess.PIPE)
    pe = subprocess.Popen(enc, stdin=subprocess.PIPE)
    n = int(round(dur * FPS))
    tam = W * H * 3
    for i in range(n):
        t = i / FPS
        buf = pd.stdout.read(tam)
        if len(buf) < tam:
            fundo = ultimo if i else Image.new("RGB", (W, H), (22, 18, 28))
        else:
            fundo = Image.frombuffer("RGB", (W, H), buf, "raw", "RGB", 0, 1)
        ultimo = fundo
        fr = compor(fundo, Q, L, t)
        pe.stdin.write(fr.tobytes())
        if i % 90 == 0:
            print(f"  quadro {i}/{n}", flush=True)
    pe.stdin.close()
    pe.wait()
    pd.stdout.close()
    pd.wait()

    # 2) áudio: gravação (com câmera lenta) + música abaixada quando há fala + efeitos
    audio.salvar_wav(tmp_sfx, audio.mixar(dur, L.sons()))
    audio.salvar_wav(tmp_mus, audio.musica(dur) * 0.9)
    vol_mus = float(dados.get("volume_musica", 0.22))
    tmp_narr = pasta / ".narracao.wav"
    narr = np.zeros(int(audio.SR * dur) + 1)
    for ini, _, arq, _ in L.narr:
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(pasta / arq), "-ac", "1", "-ar", str(audio.SR),
                              "-f", "f32le", "-"], capture_output=True, check=True).stdout
        x = np.frombuffer(raw, np.float32) * float(dados.get("volume_narracao", 1.0))
        i0 = int(ini * audio.SR)
        x = x[: max(0, len(narr) - i0)]
        narr[i0:i0 + len(x)] += x
    audio.salvar_wav(tmp_narr, narr)
    if video and tem_audio:
        fc = (filtro_audio_original(L, dur, float(dados.get("volume_gravacao", 0.7))) + ";"
              "[4:a]asplit=2[nar][nsc];"
              f"[2:a]volume={vol_mus}[mus];"
              "[mus][nsc]sidechaincompress=threshold=0.02:ratio=10:attack=15:release=350[musd];"
              "[orig][nar][musd][3:a]amix=inputs=4:normalize=0:duration=first,alimiter=limit=0.95[a]")
        inputs = ["-i", str(video), "-i", str(tmp_video), "-i", str(tmp_mus), "-i", str(tmp_sfx), "-i", str(tmp_narr)]
    else:
        fc = ("[4:a]asplit=2[nar][nsc];"
              f"[2:a]volume={vol_mus}[mus];"
              "[mus][nsc]sidechaincompress=threshold=0.02:ratio=10:attack=15:release=350[musd];"
              "[nar][musd][3:a]amix=inputs=3:normalize=0:duration=first,alimiter=limit=0.95[a]")
        inputs = ["-f", "lavfi", "-i", "anullsrc", "-i", str(tmp_video), "-i", str(tmp_mus), "-i", str(tmp_sfx),
                  "-i", str(tmp_narr)]
    subprocess.run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", fc, "-map", "1:v", "-map", "[a]",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", f"{dur:.3f}", "-movflags", "+faststart",
                    str(saida)], check=True)
    for p in (tmp_video, tmp_sfx, tmp_mus, tmp_narr):
        p.unlink(missing_ok=True)
    print(f"pronto: {saida} ({dur:.1f} s)")
    if not 30 <= dur <= 45:
        print(f"AVISO: duração {dur:.1f} s fora da faixa de 30 a 45 s.")


def quadro_fundo(video, L, t):
    if not video:
        return Image.new("RGB", (W, H), (22, 18, 28))
    s = L.src(min(t, L.dur_base))
    s = min(s, L.dur_src - 0.05)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{s:.3f}", "-i", str(video), "-frames:v", "1",
                          "-vf", f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    return Image.frombuffer("RGB", (W, H), raw, "raw", "RGB", 0, 1)


def compor(fundo, Q, L, t):
    over = Q.desenhar(t)
    fr = fundo.convert("RGBA")
    fr.alpha_composite(over)
    dx, dy = L.tremida(t)
    if dx or dy:
        fr = fr.transform(fr.size, Image.AFFINE, (1, 0, -dx, 0, 1, -dy), fillcolor=(0, 0, 0, 255))
    fl = L.flash(t)
    fr = fr.convert("RGB")
    if fl > 0:
        fr = Image.blend(fr, Image.new("RGB", (W, H), BRANCO), fl)
    return fr


def relatorio(pasta, eventos, resumo, L):
    linhas = [f"Boss: {L.dados['boss']['nome']} ({resumo['vida_max']} de vida)", ""]
    for e in eventos:
        efeito = ("FATAL" if e["fatal"] else "errou" if e["errou"] else f"-{e['dano']}" if e["dano"]
                  else f"+{e['cura']}" if e["tipo"] == "land" else "x2" if e["tipo"] == "bonus" else "-")
        if e["sem_efeito"]:
            efeito = "sem efeito (boss já caiu)"
        preco = f"  {reais(float(e['preco']))}" if e.get("preco") is not None else ""
        linhas.append(f"{e['t']:6.1f}s -> {e['T']:6.1f}s  {e['nome']:<32} {efeito:<10} vida {e['vida_antes']:>2} -> "
                      f"{e['vida_depois']:>2}{preco}")
    linhas += ["", f"Resultado: {'VENCEU' if resumo['venceu'] else 'PERDEU (boss ficou com ' + str(resumo['vida_final']) + ')'}",
               f"Booster: {reais(resumo['preco_booster'])}   Cartas: {reais(resumo['preco_cartas'])}",
               f"Duração do vídeo: {L.t_fim:.1f} s"]
    linhas += [f"AVISO: {a}" for a in resumo["avisos"]]
    txt = "\n".join(linhas)
    (pasta / "relatorio.txt").write_text(txt + "\n", encoding="utf-8")
    print(txt)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("dados")
    ap.add_argument("--saida")
    ap.add_argument("--frames", help="tempos (s) separados por vírgula para salvar PNGs de conferência")
    ap.add_argument("--preview", action="store_true", help="encode rápido, qualidade menor")
    args = ap.parse_args()
    fr = [float(x) for x in args.frames.split(",")] if args.frames else None
    gerar(args.dados, args.saida, fr, args.preview)
