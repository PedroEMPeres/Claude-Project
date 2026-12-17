"""Passo 7: renderiza o vídeo vertical do Tribunal do Booster a partir da gravação + resultado.json.

Uso: python3 scripts/renderizar.py boosters/fra-01 [--preview t1,t2,...]
"""
import json, math, subprocess, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

RAIZ = Path(__file__).resolve().parent.parent
CFG = json.loads((RAIZ / "config.json").read_text())
V = CFG["video"]
W, H, FPS = V["largura"], V["altura"], V["fps"]
FONTES = RAIZ / "assets" / "fonts"
ANTON = str(FONTES / "Anton-Regular.ttf")
INTER_XB = "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"
INTER_B = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
AUDIO = RAIZ / "assets" / "audio"

# ponto da carta na gravação (centro), usado como âncora do zoom leve
ANCORA = (575, 1380)
TOPO_CARTA = 960          # a carta começa por volta daqui (y) no quadro 1080x1920
X0 = 80                   # margem esquerda dos textos

FUNCAO_PT = {"ramp": "RAMP", "compra": "COMPRA", "remoção": "REMOÇÃO", "board wipe": "BOARD WIPE", "tutor": "TUTOR",
             "counter": "COUNTER", "recursão": "RECURSÃO", "proteção": "PROTEÇÃO", "tokens": "TOKENS",
             "finalizador": "FINALIZADOR", "land utilitária": "LAND UTILITÁRIA", "outra": "OUTRA"}
TRIBO_PT = {"Elf": "ELFO", "Wizard": "MAGO", "Human": "HUMANO", "Cleric": "CLÉRIGO", "Dragon": "DRAGÃO", "Zombie": "ZUMBI",
            "Vampire": "VAMPIRO", "Goblin": "GOBLIN", "Angel": "ANJO", "Merfolk": "TRITÃO", "Rogue": "LADINO",
            "Soldier": "SOLDADO", "Warrior": "GUERREIRO", "Knight": "CAVALEIRO", "Spirit": "ESPÍRITO", "Cat": "GATO",
            "Dinosaur": "DINOSSAURO", "Sliver": "FRAGMENTADO", "Faerie": "FADA", "Rat": "RATO", "Squirrel": "ESQUILO",
            "Dog": "CÃO", "Elemental": "ELEMENTAL", "Pirate": "PIRATA"}

_fcache = {}
def fonte(path, size):
    k = (path, size)
    if k not in _fcache:
        _fcache[k] = ImageFont.truetype(path, size)
    return _fcache[k]

def hex2rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))

def ease_out(x):  # cúbica
    x = max(0.0, min(1.0, x)); return 1 - (1 - x) ** 3

def ease_out_back(x, s=1.7):
    x = max(0.0, min(1.0, x)); return 1 + (s + 1) * (x - 1) ** 3 + s * (x - 1) ** 2

def com_alpha(img, a):
    if a >= 0.999: return img
    out = img.copy()
    out.putalpha(img.getchannel("A").point(lambda v: int(v * max(0.0, a))))
    return out

def texto_img(txt, fnt, fill=(255, 255, 255), stroke=7, pad=12):
    d = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    l, t, r, b = d.textbbox((0, 0), txt, font=fnt, stroke_width=stroke)
    img = Image.new("RGBA", (r - l + 2 * pad, b - t + 2 * pad), (0, 0, 0, 0))
    ImageDraw.Draw(img).text((pad - l, pad - t), txt, font=fnt, fill=fill, stroke_width=stroke, stroke_fill=(0, 0, 0, 255))
    return img

def pilula(txt, fnt, bg, fg=(255, 255, 255), padx=26, pady=14, borda=None):
    d = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    l, t, r, b = d.textbbox((0, 0), txt, font=fnt)
    w, h = r - l + 2 * padx, b - t + 2 * pady
    img = Image.new("RGBA", (w + 8, h + 8), (0, 0, 0, 0))
    dr = ImageDraw.Draw(img)
    dr.rounded_rectangle([4, 4, w + 4, h + 4], radius=h // 2, fill=bg, outline=borda, width=4 if borda else 0)
    dr.text((4 + padx - l, 4 + pady - t), txt, font=fnt, fill=fg)
    return img

# ---------- carimbo com aparência de tinta ----------
def carimbo_img(chave, escala=1.0, seed=7):
    c = CFG["carimbos"][chave]
    rotulo, cor = c["rotulo"], c["cor"]
    holo = cor == "holo-dourado"
    rgb = (212, 175, 55) if holo else hex2rgb(cor)
    fnt = fonte(ANTON, int(132 * escala))
    d = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    l, t, r, b = d.textbbox((0, 0), rotulo, font=fnt)
    padx, pady = int(46 * escala), int(26 * escala)
    w, h = r - l + 2 * padx, b - t + 2 * pady
    m = int(16 * escala)
    img = Image.new("RGBA", (w + 2 * m, h + 2 * m), (0, 0, 0, 0))
    dr = ImageDraw.Draw(img)
    dr.rounded_rectangle([m, m, m + w, m + h], radius=int(22 * escala), outline=rgb + (255,), width=max(4, int(12 * escala)))
    dr.rounded_rectangle([m + int(20 * escala), m + int(20 * escala), m + w - int(20 * escala), m + h - int(20 * escala)],
                         radius=int(12 * escala), outline=rgb + (255,), width=max(2, int(4 * escala)))
    dr.text((m + padx - l, m + pady - t), rotulo, font=fnt, fill=rgb + (255,))
    # textura de tinta: falhas aleatórias e bordas irregulares
    rng = np.random.default_rng(seed)
    a = np.asarray(img.getchannel("A")).astype(np.float32) / 255
    ruido = Image.fromarray((rng.random(a.shape[::-1][::-1]) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(2.2))
    rn = np.asarray(ruido).astype(np.float32) / 255
    rn = (rn - rn.min()) / (rn.max() - rn.min() + 1e-6)
    mascara = np.clip((rn - 0.22) * 3.0, 0.15, 1.0)          # falhas
    grande = Image.fromarray((rng.random((a.shape[0] // 24 + 2, a.shape[1] // 24 + 2)) * 255).astype(np.uint8))
    grande = np.asarray(grande.resize(a.shape[::-1], Image.BICUBIC)).astype(np.float32) / 255
    mascara *= 0.72 + 0.28 * grande                         # pressão desigual
    alpha = (a * mascara * 255).clip(0, 255).astype(np.uint8)
    if holo:
        yy, xx = np.mgrid[0:a.shape[0], 0:a.shape[1]]
        fase = (xx + yy * 0.6) / 70.0
        cores = np.stack([200 + 55 * np.sin(fase), 170 + 60 * np.sin(fase + 2.1), 60 + 80 * np.sin(fase + 4.2)], -1)
        base = Image.fromarray(cores.clip(0, 255).astype(np.uint8), "RGB").convert("RGBA")
    else:
        base = Image.new("RGBA", img.size, rgb + (255,))
    base.putalpha(Image.fromarray(alpha))
    # sombra escura atrás para leitura no fundo escuro
    sombra = Image.new("RGBA", img.size, (0, 0, 0, 0))
    sombra.putalpha(Image.fromarray(alpha).filter(ImageFilter.GaussianBlur(10)).point(lambda v: int(v * 0.85)))
    final = Image.new("RGBA", (img.size[0] + 40, img.size[1] + 40), (0, 0, 0, 0))
    final.alpha_composite(sombra, (24, 26)); final.alpha_composite(base, (20, 20))
    return final.rotate(9, resample=Image.BICUBIC, expand=True)

def alfinete(tam=54, cor=(235, 60, 60)):
    img = Image.new("RGBA", (tam, int(tam * 1.5)), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse([4, 4, tam - 4, tam - 4], fill=cor + (255,), outline=(0, 0, 0, 255), width=4)
    d.ellipse([tam * 0.32, tam * 0.28, tam * 0.5, tam * 0.46], fill=(255, 255, 255, 200))
    d.line([tam / 2, tam - 6, tam / 2, tam * 1.45], fill=(220, 220, 220, 255), width=6)
    return img.rotate(-25, resample=Image.BICUBIC, expand=True)


# ---------- malhete (desenho vetorial próprio) ----------
PIVO = (420, 300)          # ponto de giro (fim do cabo) dentro do sprite 460x460

def malhete_sprite():
    S = 3
    img = Image.new("RGBA", (460 * S, 460 * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    px, py = PIVO[0] * S, PIVO[1] * S
    hx = (PIVO[0] - 250) * S
    madeira, escura, ouro, preto = (150, 92, 45, 255), (92, 52, 22, 255), (240, 200, 90, 255), (0, 0, 0, 255)
    # cabo
    d.rounded_rectangle([hx, py - 15 * S, px, py + 15 * S], radius=15 * S, fill=madeira, outline=preto, width=6 * S)
    d.line([hx + 30 * S, py - 6 * S, px - 25 * S, py - 6 * S], fill=(190, 130, 75, 255), width=4 * S)
    d.ellipse([px - 24 * S, py - 24 * S, px + 24 * S, py + 24 * S], fill=escura, outline=preto, width=6 * S)
    # cabeça (cilindro perpendicular ao cabo)
    d.rounded_rectangle([hx - 48 * S, py - 88 * S, hx + 48 * S, py + 88 * S], radius=26 * S, fill=escura, outline=preto, width=7 * S)
    for y0 in (py - 72 * S, py + 52 * S):
        d.rectangle([hx - 45 * S, y0, hx + 45 * S, y0 + 20 * S], fill=ouro)
    d.rounded_rectangle([hx - 48 * S, py - 88 * S, hx + 48 * S, py + 88 * S], radius=26 * S, outline=preto, width=7 * S)
    d.line([hx - 22 * S, py - 40 * S, hx - 22 * S, py + 40 * S], fill=(140, 90, 50, 255), width=6 * S)
    return img.resize((460, 460), Image.LANCZOS)

def bloco_sprite():
    S = 3
    img = Image.new("RGBA", (200 * S, 60 * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([6 * S, 10 * S, 194 * S, 54 * S], radius=12 * S, fill=(92, 52, 22, 255), outline=(0, 0, 0, 255), width=6 * S)
    d.rectangle([12 * S, 14 * S, 188 * S, 24 * S], fill=(240, 200, 90, 255))
    return img.resize((200, 60), Image.LANCZOS)

def angulo_malhete(dt):
    """dt = tempo relativo à batida (negativo antes). Devolve (ângulo, alpha)."""
    if dt < -0.52: return -25.0, 0.0
    if dt < -0.40: return -25.0, ease_out((dt + 0.52) / 0.12)
    if dt < -0.14: return -25.0 - 30.0 * ease_out((dt + 0.40) / 0.26), 1.0      # levanta
    if dt < 0.0:   return -55.0 * (1 - ((dt + 0.14) / 0.14) ** 2), 1.0          # desce acelerando
    if dt < 0.10:  return -12.0 * ease_out(dt / 0.10), 1.0                      # quica
    if dt < 0.26:  return -12.0 * (1 - ease_out((dt - 0.10) / 0.16)), 1.0
    return 0.0, 1.0

def desenhar_malhete(fr, cam, dt, pivo_tela, escala=1.0):
    ang, a = angulo_malhete(dt)
    if a <= 0: return
    if not hasattr(cam, "_mal"):
        cam._mal, cam._bloco = malhete_sprite(), bloco_sprite()
    spr = cam._mal.rotate(ang, center=PIVO, resample=Image.BICUBIC)
    bl = cam._bloco
    if escala != 1.0:
        spr = spr.resize((int(spr.size[0] * escala), int(spr.size[1] * escala)), Image.BILINEAR)
        bl = bl.resize((int(bl.size[0] * escala), int(bl.size[1] * escala)), Image.BILINEAR)
    px, py = pivo_tela
    x0, y0 = int(px - PIVO[0] * escala), int(py - PIVO[1] * escala)
    cx = int(px - 250 * escala)                       # x da cabeça em repouso
    yb = int(py + 88 * escala) - int(10 * escala)     # topo do bloco = base da cabeça
    fr.alpha_composite(com_alpha(bl, a), (cx - bl.size[0] // 2, yb))
    fr.alpha_composite(com_alpha(spr, a), (x0, y0))
    if 0 <= dt < 0.28:                                # linhas de impacto
        q = dt / 0.28
        camada = Image.new("RGBA", fr.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(camada)
        al = int(255 * (1 - q))
        for ang_l in (200, 235, 305, 340):
            r0, r1 = (70 + 40 * q) * escala, (110 + 70 * q) * escala
            c, s = math.cos(math.radians(ang_l)), math.sin(math.radians(ang_l))
            p0 = (cx + c * r0, yb + 6 * escala - s * r0 * 0.6)
            p1 = (cx + c * r1, yb + 6 * escala - s * r1 * 0.6)
            d.line([p0, p1], fill=(0, 0, 0, al), width=int(14 * escala))
            d.line([p0, p1], fill=(255, 235, 150, al), width=int(7 * escala))
        fr.alpha_composite(camada)

# ---------- linha do tempo: gravação contínua, só a velocidade muda ----------
def tempos_carta(carimbo, dur=None):
    # (início do contador, duração do contador, batida do carimbo, entrada do motivo)
    base = {"BULK": (0.30, 0.35, 0.70, None), "FILLER": (0.45, 0.65, 1.15, 1.45),
            "DECK": (1.35, 0.75, 2.20, 2.55), "GAME_CHANGER": (1.0, 1.2, 2.6, 3.0)}[carimbo]
    D = V["ritmo"][carimbo]
    if dur is None or dur >= D:
        return base
    f = max(0.55, dur / D)
    t0, td, th, tm = base
    return (t0 * f, td * f, th * f, None if tm is None else tm * f)

def montar_timeline(entrada, res, escolhas):
    R = V["ritmo"]
    ACEL, VMIN, VMAX = V.get("acel_troca", 2.5), V.get("vel_min", 0.6), V.get("vel_max", 4.0)
    tempos = [c["t"] for c in entrada["cartas"]]
    fim_fonte = entrada["fim_ultima_carta"]
    fim_video = entrada.get("fim_video", fim_fonte + 4.0)
    janelas = entrada.get("janelas", {})
    m = escolhas.get("marcas_final", {})
    dur_outro = escolhas.get("narracao_final_atraso", 0.3) + m.get("fim", 6.5) + 1.0
    trechos = [(0.0, 2.4, 1.0), (2.4, tempos[0], 4.0)]           # booster na mão + abertura acelerada
    for i, r in enumerate(res):
        a = tempos[i]
        prox = tempos[i + 1] if i + 1 < len(tempos) else fim_fonte
        c = min(janelas.get(r["nome"], [a, prox])[1], prox)       # fim do trecho calmo
        troca = prox - c
        alvo = max(0.3, R[r["carimbo"]] - troca / ACEL)
        trechos.append((a, c, min(VMAX, max(VMIN, (c - a) / alvo))))   # carta na mão: velocidade p/ caber no ritmo
        if troca > 1e-3:
            trechos.append((c, prox, ACEL))                             # troca de carta: acelera
    trechos.append((fim_fonte, fim_video, (fim_video - fim_fonte) / dur_outro))
    dt = 1 / 600
    src = np.arange(0.0, fim_video + dt, dt)
    v = np.ones_like(src)
    for a, b, s in trechos:
        v[(src >= a) & (src < b)] = s
    k = int(0.25 / dt)                                              # rampa suave de 0,25 s entre velocidades
    lv = np.convolve(np.pad(np.log(v), (k // 2, k - k // 2 - 1), mode="edge"), np.ones(k) / k, mode="valid")
    v = np.exp(lv)
    out = np.concatenate([[0.0], np.cumsum(dt / v[:-1])])
    T = lambda s: float(np.interp(s, src, out))
    cenas = [dict(tipo="intro", ini=0.0, dur=T(tempos[0]))]
    for i, r in enumerate(res):
        a = tempos[i]
        prox = tempos[i + 1] if i + 1 < len(tempos) else fim_fonte
        ini, dur = T(a), T(prox) - T(a)
        cenas.append(dict(tipo="carta", ini=ini, dur=dur, r=r, i=i, tc=tempos_carta(r["carimbo"], dur)))
    ini = T(fim_fonte)
    cenas.append(dict(tipo="outro", ini=ini, dur=T(fim_video) - ini))
    return (src, out), cenas, T(fim_video)

# ---------- camadas por cena ----------
class Camadas:
    def __init__(self, res, total_cartas):
        self.stamp = {k: carimbo_img(k) for k in CFG["carimbos"]}
        self.stamp_peq = {k: carimbo_img(k, escala=0.62, seed=11) for k in CFG["carimbos"]}
        g = np.zeros((H, W, 4), np.uint8)
        alt = 1000
        g[:alt, :, 3] = np.linspace(215, 0, alt).astype(np.uint8)[:, None]
        self.gradiente = Image.fromarray(g, "RGBA")
        self.cabecalho = texto_img("TRIBUNAL DO BOOSTER", fonte(INTER_XB, 40), fill=(240, 200, 90), stroke=5)
        self.sub100 = texto_img("/100", fonte(ANTON, 70), fill=(170, 170, 170), stroke=6)
        self.cartas = {}
        for r in res:
            nome = texto_img(r["nome"], fonte(INTER_XB, 52 if len(r["nome"]) < 24 else 44), stroke=7)
            tags = []
            if r.get("tribo") and r.get("bonus_tribo"):
                tags.append(pilula(TRIBO_PT.get(r["tribo"], r["tribo"].upper()), fonte(INTER_B, 26), (40, 40, 48, 235),
                                   fg=(210, 210, 220), padx=16, pady=8, borda=(120, 120, 130, 255)))
            if r.get("foil"):
                tags.append(pilula("FOIL", fonte(INTER_B, 26), (60, 50, 90, 235), fg=(230, 210, 255), padx=16, pady=8,
                                   borda=(170, 140, 230, 255)))
            funcs = [pilula(FUNCAO_PT[f], fonte(INTER_XB, 38), (18, 18, 22, 235), borda=(255, 255, 255, 255))
                     for f in r["funcoes"]]
            cor = CFG["carimbos"][r["carimbo"]]["cor"]
            cor_rgb = (230, 190, 70) if cor == "holo-dourado" else hex2rgb(cor)
            motivo = texto_img(r["motivo"], fonte(INTER_XB, 50), fill=cor_rgb, stroke=7) if r["carimbo"] != "BULK" else None
            num = texto_img(f"{r['n']:02d}/{total_cartas}", fonte(INTER_XB, 36), fill=(200, 200, 200), stroke=5)
            self.cartas[r["n"]] = dict(nome=nome, tags=tags, funcs=funcs, motivo=motivo, num=num, cor=cor_rgb)

    def nota_img(self, n, cor):
        return texto_img(str(n), fonte(ANTON, 250), fill=cor, stroke=10, pad=6)

def desenhar_carta(fr, cam, cena, tl):
    r = cena["r"]; L = cam.cartas[r["n"]]
    t0, tdur, thit, tmot = cena["tc"]
    fr.alpha_composite(cam.cabecalho, (X0 - 12, 205))
    fr.alpha_composite(L["num"], (W - X0 - L["num"].size[0] + 12, 205))
    e = ease_out((tl - 0.05) / 0.22)
    dy = int((1 - e) * 40)
    y_func = TOPO_CARTA - 100
    y_nome = y_func - L["nome"].size[1] + 4
    x = X0 - 12
    fr.alpha_composite(com_alpha(L["nome"], e), (x, y_nome + dy))
    xt = x + L["nome"].size[0] + 4
    for tg in L["tags"]:
        if xt + tg.size[0] > W - 20:
            break
        fr.alpha_composite(com_alpha(tg, e), (xt, y_nome + dy + (L["nome"].size[1] - tg.size[1]) // 2)); xt += tg.size[0] + 6
    xf = X0 - 4
    for j, fimg in enumerate(L["funcs"]):
        ej = ease_out((tl - 0.10 - 0.07 * j) / 0.22)
        fr.alpha_composite(com_alpha(fimg, ej), (xf, y_func + int((1 - ej) * 40)))
        xf += fimg.size[0] + 10
    if tl >= t0:
        p = ease_out((tl - t0) / tdur)
        valor = int(round(r["nota"] * p))
        cor = L["cor"] if tl >= thit else (255, 255, 255)
        nimg = cam.nota_img(valor, cor)
        fr.alpha_composite(nimg, (X0 - 6, 300))
        fr.alpha_composite(cam.sub100, (X0 + nimg.size[0] - 14, 300 + nimg.size[1] - cam.sub100.size[1] - 18))
    if tl >= thit:
        q = (tl - thit) / 0.14
        s = 2.3 - 1.3 * ease_out(q) if q < 1 else 1.0
        st = cam.stamp[r["carimbo"]]
        sw, sh = int(st.size[0] * s), int(st.size[1] * s)
        sti = st.resize((sw, sh), Image.BILINEAR) if s != 1.0 else st
        cx, cy = 770, 455
        fr.alpha_composite(com_alpha(sti, min(1.0, 0.3 + q)), (cx - sw // 2, cy - sh // 2))
    if tmot is not None and tl >= tmot and L["motivo"] is not None:
        em = ease_out((tl - tmot) / 0.3)
        fr.alpha_composite(com_alpha(L["motivo"], em), (X0 - 12 + int((1 - em) * -60), 620))

def tremida(cena, tl):
    if cena["tipo"] != "carta": return 0, 0
    d = tl - cena["tc"][2]
    if 0 <= d < 0.18:
        amp = (14 if cena["r"]["carimbo"] != "BULK" else 8) * (1 - d / 0.18)
        return int(amp * math.sin(d * 140)), int(amp * math.cos(d * 110))
    return 0, 0

def desenhar_intro(fr, cam, tl, esc):
    fr.alpha_composite(cam.gradiente)
    if not hasattr(cam, "_tit"):
        cam._tit = texto_img("TRIBUNAL", fonte(ANTON, 170), fill=(240, 200, 90), stroke=10)
        cam._tit2 = texto_img("DO BOOSTER", fonte(ANTON, 110), fill=(255, 255, 255), stroke=9)
        cam._l1 = texto_img("Cada carta vai ser julgada.", fonte(INTER_XB, 56), stroke=7)
        cam._l2 = texto_img("Quantas vão pro deck?", fonte(INTER_XB, 56), fill=(120, 230, 140), stroke=7)
    batida = esc.get("martelo_batida", 0.52)
    d = tl - batida
    sx = int(10 * (1 - d / 0.2) * math.sin(d * 120)) if 0 <= d < 0.2 else 0     # título treme na batida
    cx_tit = 350
    for img, y, t0 in ((cam._tit, 220, 0.0), (cam._tit2, 410, 0.12)):
        ee = ease_out_back((tl - t0) / 0.35)
        if ee > 0:
            s = max(0.01, ee)
            im = img.resize((max(1, int(img.size[0] * s)), max(1, int(img.size[1] * s))), Image.BILINEAR)
            fr.alpha_composite(im, (cx_tit - im.size[0] // 2 + sx, y + (img.size[1] - im.size[1]) // 2))
    desenhar_malhete(fr, cam, d, (1050, 300))
    nar = esc.get("narracao_abertura_atraso", 0.75)
    for img, y, t0 in ((cam._l1, 610, nar + 0.05), (cam._l2, 700, nar + 2.0)):
        ee = ease_out((tl - t0) / 0.3)
        if ee > 0:
            fr.alpha_composite(com_alpha(img, ee), ((W - img.size[0]) // 2, y + int((1 - ee) * 30)))

def botao_cta(txt):
    fnt = fonte(INTER_XB, 46)
    d = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    l, t, r, b = d.textbbox((0, 0), txt, font=fnt)
    padx, pady, ic = 40, 26, 56
    w, h = r - l + 2 * padx + ic + 18, b - t + 2 * pady
    img = Image.new("RGBA", (w + 16, h + 16), (0, 0, 0, 0))
    dr = ImageDraw.Draw(img)
    dr.rounded_rectangle([8, 12, w + 8, h + 12], radius=h // 2, fill=(0, 0, 0, 200))
    dr.rounded_rectangle([8, 6, w + 8, h + 6], radius=h // 2, fill=(240, 200, 90, 255), outline=(0, 0, 0, 255), width=5)
    cx, cy = 8 + padx + ic // 2, 6 + h // 2
    dr.ellipse([cx - ic // 2, cy - ic // 2, cx + ic // 2, cy + ic // 2], fill=(20, 20, 24, 255))
    dr.line([cx - 15, cy, cx + 15, cy], fill=(240, 200, 90, 255), width=7)
    dr.line([cx, cy - 15, cx, cy + 15], fill=(240, 200, 90, 255), width=7)
    dr.text((8 + padx + ic + 18 - l, 6 + pady - t), txt, font=fnt, fill=(20, 20, 24, 255))
    return img

def desenhar_outro(fr, cam, tl, contagem, esc):
    off = esc.get("narracao_final_atraso", 0.3)
    m = esc.get("marcas_final", {})
    escuro = Image.new("RGBA", (W, H), (8, 8, 12, int(170 * ease_out(tl / 0.4))))
    fr.alpha_composite(escuro)
    if not hasattr(cam, "_ver"):
        cam._ver = texto_img("VEREDITO", fonte(ANTON, 150), fill=(240, 200, 90), stroke=10)
        cam._q = texto_img(V["final"], fonte(INTER_XB, 64), stroke=8)
        cta = V["cta_final"].split(" no ")
        cam._c1 = texto_img(cta[0], fonte(INTER_XB, 50), fill=(230, 230, 230), stroke=7)
        cam._c2 = texto_img("no " + cta[1] if len(cta) > 1 else "", fonte(INTER_XB, 50), fill=(255, 235, 140), stroke=7)
        cam._pin = alfinete()
        cam._btn = botao_cta(V.get("cta_seguir", "SEGUE PRO PRÓXIMO JULGAMENTO"))
        cam._nums = {k: texto_img(str(v), fonte(ANTON, 190), fill=(255, 255, 255), stroke=10) for k, v in contagem.items()}
    ee = ease_out_back(tl / 0.35)
    if ee > 0:
        im = cam._ver.resize((max(1, int(cam._ver.size[0] * ee)), max(1, int(cam._ver.size[1] * ee))), Image.BILINEAR)
        fr.alpha_composite(im, (430 - im.size[0] // 2, 230 + (cam._ver.size[1] - im.size[1]) // 2))
    desenhar_malhete(fr, cam, tl - 0.25, (1040, 290), escala=0.78)
    y = 500
    marcas = [off + x for x in m.get("placar", [0.35, 1.25])]
    larg_num = max(n.size[0] for n in cam._nums.values())
    larg_st = max(cam.stamp_peq[k].size[0] for k in contagem)
    x_num = (W - (larg_num + 20 + larg_st)) // 2
    for j, (k, v) in enumerate(contagem.items()):
        t0 = marcas[min(j, len(marcas) - 1)] + 0.12 * max(0, j - len(marcas) + 1)
        q = (tl - t0) / 0.14
        st = cam.stamp_peq[k]
        if q > 0:
            s = 2.0 - 1.0 * ease_out(q) if q < 1 else 1.0
            sti = st.resize((int(st.size[0] * s), int(st.size[1] * s)), Image.BILINEAR)
            num = cam._nums[k]
            fr.alpha_composite(num, (x_num + larg_num - num.size[0], y + (st.size[1] - num.size[1]) // 2))
            cx, cy = x_num + larg_num + 20 + st.size[0] // 2, y + st.size[1] // 2
            fr.alpha_composite(com_alpha(sti, min(1.0, 0.3 + q)), (cx - sti.size[0] // 2, cy - sti.size[1] // 2))
        y += st.size[1] + 10
    e2 = ease_out((tl - off - m.get("pergunta", 2.0)) / 0.3)
    if e2 > 0:
        fr.alpha_composite(com_alpha(cam._q, e2), ((W - cam._q.size[0]) // 2, y + 40 + int((1 - e2) * 30)))
    e3 = ease_out((tl - off - m.get("fixado", 3.4)) / 0.35)
    if e3 > 0:
        yb = y + 170
        fr.alpha_composite(com_alpha(cam._c1, e3), ((W - cam._c1.size[0]) // 2, yb + int((1 - e3) * 30)))
        larg = cam._c2.size[0] + cam._pin.size[0] + 6
        x2 = (W - larg) // 2
        fr.alpha_composite(com_alpha(cam._pin, e3), (x2, yb + 66 + int((1 - e3) * 30)))
        fr.alpha_composite(com_alpha(cam._c2, e3), (x2 + cam._pin.size[0] + 6, yb + 78 + int((1 - e3) * 30)))
    tb = tl - off - m.get("cta", 6.4)
    if tb > 0:
        s = ease_out_back(tb / 0.35) * (1 + 0.035 * math.sin(max(0.0, tb - 0.35) * 2 * math.pi * 1.4))
        b = cam._btn
        bi = b.resize((max(1, int(b.size[0] * s)), max(1, int(b.size[1] * s))), Image.BILINEAR)
        fr.alpha_composite(bi, ((W - bi.size[0]) // 2, y + 370 + (b.size[1] - bi.size[1]) // 2))

# ---------- áudio ----------
def montar_audio(cenas, total, saida, esc):
    ent, filtros, mix = [], [], []
    def add(arq, t, vol, corte=0.0):
        ent.append(str(arq)); k = len(ent) - 1
        filtros.append(f"[{k}:a]atrim=start={corte},asetpts=PTS-STARTPTS,volume={vol},adelay={int(max(0, t) * 1000)}:all=1[a{k}]")
        mix.append(f"[a{k}]")
    intro, outro = cenas[0], cenas[-1]
    bat = esc.get("martelo_batida", 0.52)
    nar_i, nar_f = esc.get("narracao_abertura_atraso", 0.75), esc.get("narracao_final_atraso", 0.3)
    fim_f = esc.get("marcas_final", {}).get("fim", 6.5)
    add(AUDIO / esc["martelo"], bat - 0.02, 0.9)
    add(AUDIO / esc["narracao_abertura"], nar_i, 1.0)
    add(AUDIO / esc["martelo"], outro["ini"] + 0.25 - 0.02, 0.8)
    add(AUDIO / esc["narracao_final"], outro["ini"] + nar_f, 1.0)
    for c in cenas:
        if c["tipo"] != "carta": continue
        carimbo = c["r"]["carimbo"]
        arq, corte = esc["som"].get(carimbo, esc["som"]["FILLER"])
        add(AUDIO / arq, c["ini"] + c["tc"][2], 0.9 if carimbo == "BULK" else 1.0, corte)
    narr = [(nar_i, nar_i + 3.4), (outro["ini"] + nar_f, outro["ini"] + nar_f + fim_f + 0.2)]
    musica = AUDIO / esc["musica"] if esc.get("musica") else None
    if musica and musica.exists():
        ent.append(str(musica)); k = len(ent) - 1
        duck = "+".join(f"between(t,{a:.2f},{b:.2f})" for a, b in narr)
        filtros.append(f"[{k}:a]atrim=start={esc.get('musica_inicio', 0)},asetpts=PTS-STARTPTS,"
                       f"volume=0.30,volume=0.45:enable='{duck}',afade=t=out:st={total - 1.8:.2f}:d=1.8[a{k}]")
        mix.append(f"[a{k}]")
    fc = ";".join(filtros) + ";" + "".join(mix) + f"amix=inputs={len(mix)}:normalize=0:duration=longest,apad=whole_dur={total:.3f},atrim=0:{total:.3f},loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[out]"
    cmd = ["ffmpeg", "-v", "error", "-y"] + sum([["-i", e] for e in ent], []) + ["-filter_complex", fc, "-map", "[out]", "-ar", "48000", "-ac", "2", str(saida)]
    subprocess.run(cmd, check=True)

# ---------- principal ----------
def main(pasta, preview=None):
    pasta = Path(pasta)
    entrada = json.loads((pasta / "entrada.json").read_text())
    res = json.loads((pasta / "resultado.json").read_text())
    esc = json.loads((pasta / "audio.json").read_text())
    (src_arr, out_arr), cenas, total = montar_timeline(entrada, res, esc)
    contagem = {k: sum(r["carimbo"] == k for r in res) for k in ("BULK", "FILLER", "DECK", "GAME_CHANGER")}
    contagem = {k: v for k, v in contagem.items() if v}
    cam = Camadas(res, len(res))
    nf = int(round(total * FPS))
    print(f"duração {total:.2f}s, {nf} quadros")
    for c in cenas:
        if c["tipo"] == "carta":
            print(f"  {c['r']['n']:2} {c['r']['nome'][:26]:26} {c['ini']:6.2f}s +{c['dur']:.2f}s carimbo em {c['tc'][2]:.2f}s")
    sai = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=r_frame_rate",
                          "-of", "default=nw=1:nk=1", entrada["video"]], capture_output=True, text=True).stdout.split()[0]
    from fractions import Fraction
    fps_fonte = float(Fraction(sai))
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-threads", "2", "-i", entrada["video"], "-vf", f"scale={W}:{H}:flags=bicubic",
                            "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    alvos = {int(round(t * FPS)): t for t in preview} if preview else None
    enc = None
    if not preview:
        audio = pasta / "audio_mix.wav"
        montar_audio(cenas, total, audio, esc)
        saida = pasta / f"tribunal-{entrada['set']}-{pasta.name.split('-')[-1]}.mp4"
        enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                                "-r", str(FPS), "-i", "-", "-i", str(audio), "-c:v", "libx264", "-preset", "medium",
                                "-crf", "19", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest",
                                "-movflags", "+faststart", str(saida)], stdin=subprocess.PIPE)
    tam = W * H * 3
    idx, buf = -1, None
    for f in range(nf):
        t = f / FPS
        ts = float(np.interp(t, out_arr, src_arr))
        alvo = int(round(ts * fps_fonte))
        while idx < alvo:                                  # avança na gravação (sempre para frente, sem cortes)
            nb = dec.stdout.read(tam)
            if len(nb) < tam: break
            buf, idx = nb, idx + 1
        if alvos is not None:
            if f > max(alvos): break
            if f not in alvos: continue
        cena = next((c for c in cenas if c["ini"] <= t < c["ini"] + c["dur"]), cenas[-1])
        tl = t - cena["ini"]
        img = Image.frombuffer("RGB", (W, H), buf, "raw", "RGB", 0, 1)
        if cena["tipo"] == "outro":
            img = img.resize((W // 4, H // 4), Image.BILINEAR).filter(ImageFilter.GaussianBlur(4.5)).resize((W, H), Image.BILINEAR)
        dx, dy = tremida(cena, tl)
        z = 1.0 + (0.03 * math.sin(math.pi * min(1.0, tl / cena["dur"])) if cena["tipo"] == "carta" else 0.0)
        if z != 1.0 or dx or dy:
            ax, ay = ANCORA
            l, tp = ax - ax / z - dx / z, ay - ay / z - dy / z
            img = img.resize((W, H), Image.BILINEAR, box=(l, tp, l + W / z, tp + H / z))
        fr = img.convert("RGBA")
        if cena["tipo"] == "intro":
            desenhar_intro(fr, cam, tl, esc)
        elif cena["tipo"] == "carta":
            fr.alpha_composite(cam.gradiente)
            camada = Image.new("RGBA", (W, TOPO_CARTA + 40), (0, 0, 0, 0))
            desenhar_carta(camada, cam, cena, tl)
            fade = min(1.0, max(0.0, (cena["dur"] - tl) / 0.1)) if cena["i"] + 1 < len(res) else 1.0
            fr.alpha_composite(com_alpha(camada, fade))
        else:
            desenhar_outro(fr, cam, tl, contagem, esc)
        out = fr.convert("RGB")
        if alvos is not None:
            out.save(pasta / f"preview_{alvos[f]:05.2f}.jpg", quality=88)
        else:
            enc.stdin.write(out.tobytes())
        if f % 150 == 0:
            print(f"  {f}/{nf}", flush=True)
    dec.stdout.close(); dec.terminate()
    if enc:
        enc.stdin.close(); enc.wait()
        print("ok:", saida)
    return cenas

if __name__ == "__main__":
    prev = None
    if "--preview" in sys.argv:
        prev = [float(x) for x in sys.argv[sys.argv.index("--preview") + 1].split(",")]
    main(sys.argv[1], prev)
