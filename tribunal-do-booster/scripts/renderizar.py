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

# ---------- linha do tempo ----------
def montar_timeline(entrada, res):
    R = V["ritmo"]
    tempos = [c["t"] for c in entrada["cartas"]]
    fim_fonte = entrada.get("fim_ultima_carta", tempos[-1] + 3.2)
    segs, cenas, t = [], [], 0.0
    # abertura: booster na mão (0-2 s) + abertura do pacote acelerada 4x
    segs.append(dict(a=0.0, b=2.0, k=1.0, fz=0.0)); segs.append(dict(a=2.0, b=tempos[0] - 0.3, k=0.25, fz=0.0))
    dur_intro = 2.0 + (tempos[0] - 0.3 - 2.0) * 0.25
    cenas.append(dict(tipo="intro", ini=0.0, dur=dur_intro)); t = dur_intro
    janelas = entrada.get("janelas", {})
    for i, r in enumerate(res):
        D = R[r["carimbo"]]
        lim_padrao = (tempos[i + 1] - 0.2) if i + 1 < len(tempos) else fim_fonte
        a, lim = janelas.get(r["nome"], [tempos[i] + 0.25, lim_padrao])
        disp = max(0.4, lim - a)
        if disp >= D:
            segs.append(dict(a=lim - D, b=lim, k=1.0, fz=0.0))      # termina no último quadro calmo
        else:
            k = min(1.6, D / disp)
            segs.append(dict(a=a, b=lim, k=k, fz=D - disp * k))     # câmera lenta + congela no quadro calmo
        cenas.append(dict(tipo="carta", ini=t, dur=D, r=r, i=i)); t += D
    dur_outro = V.get("dur_final", 7.0)
    segs[-1]["fz"] += dur_outro
    cenas.append(dict(tipo="outro", ini=t, dur=dur_outro)); t += dur_outro
    return segs, cenas, t

def tempos_carta(carimbo):
    # (início do contador, duração do contador, batida do carimbo, entrada do motivo)
    if carimbo == "BULK": return 0.30, 0.35, 0.70, None
    if carimbo == "FILLER": return 0.45, 0.65, 1.15, 1.45
    if carimbo == "DECK": return 1.35, 0.75, 2.20, 2.55          # pausa de 1 s antes da nota
    return 1.0, 1.2, 2.6, 3.0                                       # GAME CHANGER (câmera lenta/flash)

# ---------- camadas por cena ----------
class Camadas:
    def __init__(self, res, total_cartas):
        self.stamp = {k: carimbo_img(k) for k in CFG["carimbos"]}
        self.stamp_peq = {k: carimbo_img(k, escala=0.62, seed=11) for k in CFG["carimbos"]}
        g = np.zeros((H, W, 4), np.uint8)
        alt = 1000
        g[:alt, :, 3] = (np.linspace(215, 0, alt) ** 1.0).astype(np.uint8)[:, None]
        self.gradiente = Image.fromarray(g, "RGBA")
        self.cabecalho = texto_img("TRIBUNAL DO BOOSTER", fonte(INTER_XB, 40), fill=(240, 200, 90), stroke=5)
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
    t0, tdur, thit, tmot = tempos_carta(r["carimbo"])
    fr.alpha_composite(cam.cabecalho, (X0 - 12, 205))
    fr.alpha_composite(L["num"], (W - X0 - L["num"].size[0] + 12, 205))
    # nome + etiquetas de tribo/foil e função, logo acima da carta
    e = ease_out((tl - 0.05) / 0.25)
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
        ej = ease_out((tl - 0.12 - 0.08 * j) / 0.25)
        fr.alpha_composite(com_alpha(fimg, ej), (xf, y_func + int((1 - ej) * 40)))
        xf += fimg.size[0] + 10
    # nota: contador rápido
    if tl >= t0:
        p = ease_out((tl - t0) / tdur)
        valor = int(round(r["nota"] * p))
        cor = L["cor"] if tl >= thit else (255, 255, 255)
        nimg = cam.nota_img(valor, cor)
        fr.alpha_composite(nimg, (X0 - 6, 300))
        sub = texto_img("/100", fonte(ANTON, 70), fill=(170, 170, 170), stroke=6)
        fr.alpha_composite(sub, (X0 + nimg.size[0] - 14, 300 + nimg.size[1] - sub.size[1] - 18))
    # carimbo batendo ao lado da nota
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
    thit = tempos_carta(cena["r"]["carimbo"])[2]
    d = tl - thit
    if 0 <= d < 0.18:
        amp = (14 if cena["r"]["carimbo"] != "BULK" else 8) * (1 - d / 0.18)
        return int(amp * math.sin(d * 140)), int(amp * math.cos(d * 110))
    return 0, 0

def desenhar_intro(fr, cam, tl):
    fr.alpha_composite(cam.gradiente)
    e = ease_out_back(tl / 0.35)
    tit = cam._tit if hasattr(cam, "_tit") else None
    if tit is None:
        cam._tit = texto_img("TRIBUNAL", fonte(ANTON, 170), fill=(240, 200, 90), stroke=10)
        cam._tit2 = texto_img("DO BOOSTER", fonte(ANTON, 110), fill=(255, 255, 255), stroke=9)
        cam._l1 = texto_img("Cada carta vai ser julgada.", fonte(INTER_XB, 56), stroke=7)
        cam._l2 = texto_img("Quantas vão pro deck?", fonte(INTER_XB, 56), fill=(120, 230, 140), stroke=7)
    for img, y, t0 in ((cam._tit, 230, 0.0), (cam._tit2, 420, 0.12)):
        ee = ease_out_back((tl - t0) / 0.35)
        if ee > 0:
            s = max(0.01, ee)
            im = img.resize((max(1, int(img.size[0] * s)), max(1, int(img.size[1] * s))), Image.BILINEAR)
            fr.alpha_composite(im, ((W - im.size[0]) // 2, y + (img.size[1] - im.size[1]) // 2))
    for img, y, t0 in ((cam._l1, 610, 0.35), (cam._l2, 700, 2.2)):
        ee = ease_out((tl - t0) / 0.3)
        if ee > 0:
            fr.alpha_composite(com_alpha(img, ee), ((W - img.size[0]) // 2, y + int((1 - ee) * 30)))

def desenhar_outro(fr, cam, tl, contagem):
    escuro = Image.new("RGBA", (W, H), (8, 8, 12, int(170 * ease_out(tl / 0.4))))
    fr.alpha_composite(escuro)
    if not hasattr(cam, "_ver"):
        cam._ver = texto_img("VEREDITO", fonte(ANTON, 150), fill=(240, 200, 90), stroke=10)
        cam._q = texto_img(V["final"], fonte(INTER_XB, 64), stroke=8)
        cta = V["cta_final"].split(" no ")
        cam._c1 = texto_img(cta[0], fonte(INTER_XB, 50), fill=(230, 230, 230), stroke=7)
        cam._c2 = texto_img("no " + cta[1] if len(cta) > 1 else "", fonte(INTER_XB, 50), fill=(255, 235, 140), stroke=7)
        cam._pin = alfinete()
        cam._nums = {k: texto_img(str(v), fonte(ANTON, 190), fill=(255, 255, 255), stroke=10) for k, v in contagem.items()}
    ee = ease_out_back(tl / 0.35)
    if ee > 0:
        im = cam._ver.resize((max(1, int(cam._ver.size[0] * ee)), max(1, int(cam._ver.size[1] * ee))), Image.BILINEAR)
        fr.alpha_composite(im, ((W - im.size[0]) // 2, 250 + (cam._ver.size[1] - im.size[1]) // 2))
    # placar: uma linha por carimbo presente, no ritmo da narração
    y = 520
    marcas = [0.35, 1.25, 1.9, 2.3]
    larg_num = max(n.size[0] for n in cam._nums.values())
    larg_st = max(cam.stamp_peq[k].size[0] for k in contagem)
    x_num = (W - (larg_num + 20 + larg_st)) // 2
    for j, (k, v) in enumerate(contagem.items()):
        t0 = marcas[min(j, len(marcas) - 1)]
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
    for img, yy, t0 in ((cam._q, y + 60, 2.1),):
        e2 = ease_out((tl - t0) / 0.3)
        if e2 > 0: fr.alpha_composite(com_alpha(img, e2), ((W - img.size[0]) // 2, yy + int((1 - e2) * 30)))
    e3 = ease_out((tl - 3.45) / 0.35)
    if e3 > 0:
        yb = y + 230
        fr.alpha_composite(com_alpha(cam._c1, e3), ((W - cam._c1.size[0]) // 2, yb + int((1 - e3) * 30)))
        larg = cam._c2.size[0] + cam._pin.size[0] + 6
        x2 = (W - larg) // 2
        fr.alpha_composite(com_alpha(cam._pin, e3), (x2, yb + 66 + int((1 - e3) * 30)))
        fr.alpha_composite(com_alpha(cam._c2, e3), (x2 + cam._pin.size[0] + 6, yb + 78 + int((1 - e3) * 30)))

# ---------- áudio ----------
def montar_audio(cenas, total, saida, escolhas):
    nar_i, nar_f = AUDIO / escolhas["narracao_abertura"], AUDIO / escolhas["narracao_final"]
    ent, filtros, mix = [], [], []
    def add(arq, t, vol, corte=0.0):
        ent.append(str(arq)); k = len(ent) - 1
        filtros.append(f"[{k}:a]atrim=start={corte},asetpts=PTS-STARTPTS,volume={vol},adelay={int(t * 1000)}:all=1[a{k}]")
        mix.append(f"[a{k}]")
    intro, outro = cenas[0], cenas[-1]
    add(AUDIO / escolhas["martelo"], 0.0, 0.9)
    add(nar_i, intro["ini"] + 0.25, 1.0)
    add(AUDIO / escolhas["martelo"], outro["ini"], 0.8)
    add(nar_f, outro["ini"] + 0.3, 1.0)
    for c in cenas:
        if c["tipo"] != "carta": continue
        carimbo = c["r"]["carimbo"]
        thit = c["ini"] + tempos_carta(carimbo)[2]
        arq, corte = escolhas["som"].get(carimbo, escolhas["som"]["FILLER"])
        add(AUDIO / arq, thit, 0.9 if carimbo == "BULK" else 1.0, corte)
    narr = [(intro["ini"] + 0.25, intro["ini"] + 3.6), (outro["ini"] + 0.3, outro["ini"] + 6.7)]
    musica = AUDIO / escolhas["musica"] if escolhas.get("musica") else None
    if musica and musica.exists():
        ent.append(str(musica)); k = len(ent) - 1
        duck = "+".join(f"between(t,{a:.2f},{b:.2f})" for a, b in narr)
        filtros.append(f"[{k}:a]atrim=start={escolhas.get('musica_inicio', 0)},asetpts=PTS-STARTPTS,"
                       f"volume=0.30,volume=0.45:enable='{duck}',afade=t=out:st={total - 1.8:.2f}:d=1.8[a{k}]")
        mix.append(f"[a{k}]")
    fc = ";".join(filtros) + ";" + "".join(mix) + f"amix=inputs={len(mix)}:normalize=0:duration=longest,atrim=0:{total:.3f},loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[out]"
    cmd = ["ffmpeg", "-v", "error", "-y"] + sum([["-i", e] for e in ent], []) + ["-filter_complex", fc, "-map", "[out]", "-ar", "48000", "-ac", "2", str(saida)]
    subprocess.run(cmd, check=True)

# ---------- principal ----------
def main(pasta, preview=None):
    pasta = Path(pasta)
    entrada = json.loads((pasta / "entrada.json").read_text())
    res = json.loads((pasta / "resultado.json").read_text())
    escolhas = json.loads((pasta / "audio.json").read_text())
    segs, cenas, total = montar_timeline(entrada, res)
    contagem = {}
    for k in ("GAME_CHANGER", "DECK", "FILLER", "BULK"):
        n = sum(r["carimbo"] == k for r in res)
        if n: contagem[k] = n
    # ordem do placar como na spec: BULK · FILLER · DECK · GAME CHANGER
    contagem = {k: contagem[k] for k in ("BULK", "FILLER", "DECK", "GAME_CHANGER") if k in contagem}
    cam = Camadas(res, len(res))
    nf = int(round(total * FPS))
    print(f"duração {total:.2f}s, {nf} quadros, {len(segs)} trechos")

    partes, entradas_v = [], []
    for j, s in enumerate(segs):
        d = (s["b"] - s["a"]) * s["k"] + s["fz"]
        entradas_v += ["-ss", f"{s['a']:.3f}", "-t", f"{s['b'] - s['a']:.3f}", "-i", entrada["video"]]
        partes.append(f"[{j}:v]setpts=(PTS-STARTPTS)*{s['k']:.4f},fps={FPS},"
                      f"scale={W}:{H}:flags=bicubic,tpad=stop_mode=clone:stop_duration={s['fz'] + 0.5:.3f},"
                      f"trim=duration={d:.4f},setpts=PTS-STARTPTS[v{j}]")
    fc = ";".join(partes) + ";" + "".join(f"[v{j}]" for j in range(len(segs))) + f"concat=n={len(segs)}:v=1:a=0[v]"
    dec = subprocess.Popen(["ffmpeg", "-v", "error", "-threads", "2"] + entradas_v + ["-filter_complex", fc, "-map", "[v]",
                            "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    alvos = None
    if preview:
        alvos = {int(round(t * FPS)): t for t in preview}
        enc = None
    else:
        audio = pasta / "audio_mix.wav"
        montar_audio(cenas, total, audio, escolhas)
        saida = pasta / f"tribunal-{entrada['set']}-{pasta.name.split('-')[-1]}.mp4"
        enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                                "-r", str(FPS), "-i", "-", "-i", str(audio), "-c:v", "libx264", "-preset", "medium",
                                "-crf", "19", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest",
                                "-movflags", "+faststart", str(saida)], stdin=subprocess.PIPE)
    tam = W * H * 3
    fundo_outro = None
    for f in range(nf):
        buf = dec.stdout.read(tam)
        if len(buf) < tam:
            buf = ultimo if f > 0 else b"\0" * tam
        ultimo = buf
        if alvos is not None and f not in alvos and f > max(alvos):
            break
        if alvos is not None and f not in alvos:
            continue
        t = f / FPS
        cena = next(c for c in cenas if c["ini"] <= t < c["ini"] + c["dur"] + 1e-6) if t < total else cenas[-1]
        tl = t - cena["ini"]
        img = Image.frombuffer("RGB", (W, H), buf, "raw", "RGB", 0, 1)
        if cena["tipo"] == "outro":
            if fundo_outro is None:
                fundo_outro = img.filter(ImageFilter.GaussianBlur(18))
            img = fundo_outro
        dx, dy = tremida(cena, tl)
        z = 1.0 + (0.045 * ease_out(tl / cena["dur"]) if cena["tipo"] == "carta" else 0.0)
        if z != 1.0 or dx or dy:
            ax, ay = ANCORA
            l, tp = ax - ax / z - dx / z, ay - ay / z - dy / z
            img = img.resize((W, H), Image.BILINEAR, box=(l, tp, l + W / z, tp + H / z))
        fr = img.convert("RGBA")
        if cena["tipo"] == "intro":
            desenhar_intro(fr, cam, tl)
        elif cena["tipo"] == "carta":
            fr.alpha_composite(cam.gradiente)
            desenhar_carta(fr, cam, cena, tl)
        else:
            desenhar_outro(fr, cam, tl, contagem)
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
