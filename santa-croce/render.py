"""Renderiza o vídeo vertical (1080x1920, 30fps, sem áudio) do túmulo de Galileu.

Uso: python3 render.py <pasta_uploads> <pasta_frames_do_clipe> <saida.mp4>
A pasta de frames do clipe vem de:
  ffmpeg -i video.mp4 -an -vf "scale=1080:1920,fps=30" -q:v 3 clip/%04d.jpg
"""
import math, os, subprocess, sys
from functools import lru_cache
from multiprocessing import Pool

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

W, H, FPS = 1080, 1920, 30
UP, CLIPDIR, OUT = sys.argv[1], sys.argv[2], sys.argv[3]

CREAM = (243, 233, 210)
GOLD = (217, 178, 106)
SERIF = "/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf"
SERIF_I = "/usr/share/fonts/truetype/liberation/LiberationSerif-Italic.ttf"
SANS = "/usr/share/fonts/opentype/inter/Inter-Medium.otf"
SANS_B = "/usr/share/fonts/opentype/inter/Inter-SemiBold.otf"


def load(name):
    return ImageOps.exif_transpose(Image.open(os.path.join(UP, name))).convert("RGB")


IMG = {
    "cartouche": load("9121d5dc-image.jpg"),   # 1080x1440
    "monument": load("6a771257-image.jpg"),    # 1659x2212
    "facade": load("5ae72c80-image.jpg"),
    "nave": load("b80ac9f5-image.jpg"),
}
NCLIP = len([f for f in os.listdir(CLIPDIR) if f.endswith(".jpg")])


# ---------------------------------------------------------------- helpers
def ease(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def lerp(a, b, s):
    return a + (b - a) * s


def ramp(t, t0, dur=0.6):
    return ease((t - t0) / dur)


def fade_win(t, t_in, t_out=None, d=0.5):
    a = ramp(t, t_in, d)
    if t_out is not None:
        a *= 1 - ramp(t, t_out, d)
    return a


def kb(img, t, dur, b0, b1, e=True):
    """Ken Burns: interpola caixa (x,y,w) 9:16 no espaço da imagem."""
    s = ease(t / dur) if e else min(max(t / dur, 0), 1)
    x, y, w = (lerp(b0[i], b1[i], s) for i in range(3))
    h = w * H / W
    return img.transform((W, H), Image.EXTENT, (x, y, x + w, y + h), Image.BICUBIC)


def box_map(box, px, py):
    x, y, w = box
    sc = W / w
    return (px - x) * sc, (py - y) * sc


@lru_cache(maxsize=64)
def font(path, size):
    return ImageFont.truetype(path, size)


@lru_cache(maxsize=256)
def text_layer(txt, path, size, color, spacing=0, shadow=True, maxw=None):
    f = font(path, size)
    lines = txt.split("\n")
    d0 = ImageDraw.Draw(Image.new("L", (1, 1)))
    ws = [d0.textlength(l, font=f) + spacing * max(len(l) - 1, 0) for l in lines]
    lh = int(size * 1.25)
    tw, th = int(max(ws)) + 40, lh * len(lines) + 40
    lay = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    for i, l in enumerate(lines):
        x = (tw - ws[i]) / 2
        y = 20 + i * lh
        if spacing:
            for ch in l:
                d.text((x, y), ch, font=f, fill=color)
                x += d.textlength(ch, font=f) + spacing
        else:
            d.text((x, y), l, font=f, fill=color)
    if shadow:
        a = lay.split()[3].filter(ImageFilter.GaussianBlur(8))
        sh = Image.new("RGBA", lay.size, (0, 0, 0, 0))
        sh.putalpha(a.point(lambda v: min(255, int(v * 1.6))))
        sh = Image.alpha_composite(sh, Image.new("RGBA", lay.size, (0, 0, 0, 0)))
        out = Image.new("RGBA", lay.size, (0, 0, 0, 0))
        out = Image.alpha_composite(out, sh)
        out = Image.alpha_composite(out, lay)
        return out
    return lay


def put(frame, layer, cx, cy, alpha=1.0, dy=0):
    if alpha <= 0.01:
        return
    if alpha < 0.999:
        layer = layer.copy()
        layer.putalpha(layer.split()[3].point(lambda v: int(v * alpha)))
    frame.alpha_composite(layer, (int(cx - layer.width / 2), int(cy - layer.height / 2 + dy)))


def txt(frame, s, cx, cy, size=60, path=SERIF, color=CREAM, alpha=1.0, spacing=0, rise=True):
    put(frame, text_layer(s, path, size, color, spacing), cx, cy, alpha, dy=(1 - alpha) * 25 if rise else 0)


def vignette_layer():
    y, x = np.mgrid[0:H, 0:W]
    r = np.sqrt(((x - W / 2) / (W * 0.75)) ** 2 + ((y - H / 2) / (H * 0.7)) ** 2)
    a = np.clip((r - 0.55) * 1.4, 0, 0.7) * 255
    lay = np.zeros((H, W, 4), np.uint8)
    lay[..., 3] = a.astype(np.uint8)
    return Image.fromarray(lay, "RGBA")


def grad_layer(top, bottom, strength=170):
    """Escurece topo/rodapé para legibilidade do texto."""
    y = np.linspace(0, 1, H)[:, None]
    a = np.zeros((H, 1))
    if top:
        a = np.maximum(a, np.clip((0.28 - y) / 0.28, 0, 1))
    if bottom:
        a = np.maximum(a, np.clip((y - 0.68) / 0.32, 0, 1))
    lay = np.zeros((H, W, 4), np.uint8)
    lay[..., 3] = (np.repeat(a, W, 1) * strength).astype(np.uint8)
    return Image.fromarray(lay, "RGBA")


VIG = vignette_layer()
G_TOP, G_BOT, G_BOTH = grad_layer(1, 0), grad_layer(0, 1), grad_layer(1, 1)


def clip_frame(fi):
    """Frame do clipe em índice fracionário (blend entre vizinhos = câmera lenta suave)."""
    fi = min(max(fi, 0), NCLIP - 1)
    a = int(math.floor(fi))
    b = min(a + 1, NCLIP - 1)
    s = fi - a
    A = Image.open(os.path.join(CLIPDIR, f"{a + 1:04d}.jpg")).convert("RGB")
    if s < 0.05 or a == b:
        return A
    B = Image.open(os.path.join(CLIPDIR, f"{b + 1:04d}.jpg")).convert("RGB")
    return Image.blend(A, B, s)


def lower_third(f, t, t0, t1, title, sub):
    a = fade_win(t, t0, t1)
    if a <= 0:
        return
    bar = Image.new("RGBA", (6, 150), GOLD + (255,))
    put(f, bar, 120, 1600, a, dy=0)
    tl = text_layer(title, SERIF, 66, CREAM)
    sl = text_layer(sub, SANS, 36, GOLD)
    put(f, tl, 140 + tl.width / 2, 1560, a, dy=(1 - a) * 20)
    put(f, sl, 140 + sl.width / 2, 1640, a, dy=(1 - a) * 20)


# ---------------------------------------------------------------- star field
RNG = np.random.default_rng(7)
STARS = [(RNG.uniform(0, W), RNG.uniform(0, H), RNG.uniform(0.6, 2.6), RNG.uniform(0, 6.28), RNG.uniform(0.5, 2))
         for _ in range(420)]


def space_bg(t):
    bg = Image.new("RGB", (W, H), (6, 8, 20))
    # leve nebulosa
    y, x = np.mgrid[0:H:8, 0:W:8]
    n = np.exp(-(((x - 300) / 500) ** 2 + ((y - 600) / 700) ** 2)) * 28 + \
        np.exp(-(((x - 850) / 450) ** 2 + ((y - 1500) / 600) ** 2)) * 22
    neb = np.stack([n * 0.6, n * 0.5, n * 1.2], -1).clip(0, 255).astype(np.uint8)
    neb = Image.fromarray(neb).resize((W, H), Image.BILINEAR)
    bg = Image.fromarray(np.clip(np.asarray(bg, np.int16) + np.asarray(neb, np.int16), 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(bg)
    for sx, sy, r, ph, sp in STARS:
        b = 0.55 + 0.45 * math.sin(t * sp + ph)
        c = int(150 + 105 * b)
        d.ellipse((sx - r / 2, sy - r / 2, sx + r / 2, sy + r / 2), fill=(c, c, min(255, c + 15)))
    return bg.convert("RGBA")


@lru_cache(maxsize=8)
def jupiter_sprite(R):
    S = R * 2 + 4
    y, x = np.mgrid[0:S, 0:S].astype(float)
    cx = cy = S / 2
    dx, dy = (x - cx) / R, (y - cy) / R
    rr = dx ** 2 + dy ** 2
    inside = rr <= 1
    lat = dy
    bands = 0.5 + 0.5 * np.sin(lat * 13 + 0.6 * np.sin(dx * 3))
    base = np.stack([
        200 + 40 * bands, 160 + 45 * bands, 120 + 40 * bands], -1)
    # grande mancha vermelha
    spot = np.exp(-(((dx - 0.35) / 0.18) ** 2 + ((dy - 0.33) / 0.09) ** 2))
    base[..., 0] += spot * 20
    base[..., 1] -= spot * 50
    base[..., 2] -= spot * 60
    shade = np.clip(1 - 0.55 * np.clip(dx * 0.7 + dy * 0.3 + 0.2, 0, 2) ** 1.4, 0.2, 1)
    limb = np.sqrt(np.clip(1 - rr, 0, 1)) ** 0.35
    col = base * (shade * limb)[..., None]
    a = np.clip((1 - np.sqrt(rr)) * R * 1.5, 0, 1) * 255
    arr = np.dstack([col.clip(0, 255), a]).astype(np.uint8)
    arr[~inside, 3] = np.minimum(arr[~inside, 3], 0)
    return Image.fromarray(arr, "RGBA")


@lru_cache(maxsize=16)
def glow_sprite(R, color):
    S = int(R * 6)
    y, x = np.mgrid[0:S, 0:S].astype(float)
    r = np.sqrt((x - S / 2) ** 2 + (y - S / 2) ** 2) / R
    a = np.clip(np.exp(-(r ** 2) * 0.9) * 255 + (r < 1) * 255, 0, 255)
    arr = np.zeros((S, S, 4), np.uint8)
    arr[..., :3] = color
    arr[..., 3] = a.astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


@lru_cache(maxsize=4)
def sun_sprite(R):
    S = int(R * 5)
    y, x = np.mgrid[0:S, 0:S].astype(float)
    r = np.sqrt((x - S / 2) ** 2 + (y - S / 2) ** 2) / R
    core = r < 1
    a = np.where(core, 255, np.clip(np.exp(-((r - 1) * 2.2)) * 200 * np.clip((2.45 - r) / 0.6, 0, 1), 0, 255))
    arr = np.zeros((S, S, 4), np.uint8)
    arr[..., 0] = 255
    arr[..., 1] = np.where(core, 225 - 40 * r, 170).astype(np.uint8)
    arr[..., 2] = np.where(core, 120 - 60 * r, 60).clip(0, 255).astype(np.uint8)
    arr[..., 3] = a.astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


@lru_cache(maxsize=4)
def earth_sprite(R):
    S = R * 2 + 4
    y, x = np.mgrid[0:S, 0:S].astype(float)
    dx, dy = (x - S / 2) / R, (y - S / 2) / R
    rr = dx ** 2 + dy ** 2
    land = (np.sin(dx * 5 + 1) * np.cos(dy * 4) + np.sin(dx * 9 - dy * 3) * 0.4) > 0.45
    col = np.where(land[..., None], [70, 150, 80], [40, 100, 200]).astype(float)
    shade = np.clip(1 - 0.6 * np.clip(dx * 0.7 + 0.2, 0, 2), 0.25, 1)
    col *= shade[..., None]
    a = np.clip((1 - np.sqrt(rr)) * R * 1.5, 0, 1) * 255
    return Image.fromarray(np.dstack([col.clip(0, 255), a]).astype(np.uint8), "RGBA")


def paste_c(f, spr, cx, cy, alpha=1.0):
    put(f, spr, cx, cy, alpha)


MOONS = [  # nome, raio da órbita (px), período (dias), cor, fase inicial
    ("Io", 175, 1.769, (240, 220, 120), 0.3),
    ("Europa", 255, 3.551, (225, 215, 200), 2.1),
    ("Ganimedes", 345, 7.155, (200, 190, 175), 4.0),
    ("Calisto", 440, 16.69, (170, 160, 150), 5.3),
]
TILT = 0.55  # achatamento das órbitas (como no medalhão)


def moon_pos(m, days, cx, cy, scale=1.0):
    name, r, per, col, ph = m
    ang = ph + 2 * math.pi * days / per
    return cx + r * scale * math.cos(ang), cy + r * scale * TILT * math.sin(ang), math.sin(ang)


# ---------------------------------------------------------------- segmentos
def seg_facade(t, d):
    f = kb(IMG["facade"], t, d, (200, 0, 1244), (330, 160, 1000)).convert("RGBA")
    f.alpha_composite(G_TOP)
    txt(f, "F L O R E N Ç A", W / 2, 250, 40, SANS_B, GOLD, fade_win(t, 0.3))
    txt(f, "Basílica de Santa Croce", W / 2, 340, 84, SERIF, CREAM, fade_win(t, 0.6))
    return f


def seg_nave(t, d):
    f = kb(IMG["nave"], t, d, (210, 0, 1240), (430, 480, 800)).convert("RGBA")
    f.alpha_composite(G_BOT)
    txt(f, "o lugar de descanso de", W / 2, 1600, 44, SERIF_I, CREAM, fade_win(t, 0.5))
    txt(f, "Galileu Galilei", W / 2, 1690, 96, SERIF, CREAM, fade_win(t, 1.2))
    return f


def seg_clip_wide(t, d):
    f = clip_frame(t * FPS * (165 / (d * FPS))).convert("RGBA")
    f.alpha_composite(G_TOP)
    txt(f, "O TÚMULO DE GALILEU", W / 2, 230, 44, SANS_B, GOLD, fade_win(t, 0.6), spacing=4)
    return f


@lru_cache(maxsize=1)
def blurred_monument():
    return IMG["monument"].filter(ImageFilter.GaussianBlur(14))


def seg_timeline(t, d):
    bg = kb(blurred_monument(), t, d, (250, 100, 1150), (330, 300, 990))
    bg = Image.blend(bg, Image.new("RGB", (W, H), (10, 8, 6)), 0.62).convert("RGBA")
    x0 = 230
    ys = [560, 960, 1460]
    events = [  # tempo de entrada, ano, texto
        (0.2, "1633", "Condenado pela\nInquisição"),
        (1.9, "1642", "Morre e é enterrado sem honras,\nnuma salinha ao lado de uma capela"),
        (6.5, "1737", "Enfim transferido para\neste monumento"),
    ]
    d_ = ImageDraw.Draw(bg)
    # linha que "cresce"
    grow = ease((t - 0.2) / 6.3)
    yend = lerp(ys[0], ys[-1], min(1, grow * 1.02))
    d_.line([(x0, ys[0]), (x0, yend)], fill=GOLD + (200,), width=4)
    for i, (te, year, label) in enumerate(events):
        a = fade_win(t, te)
        if a <= 0:
            continue
        r = 16 * a + 4
        d_.ellipse((x0 - r, ys[i] - r, x0 + r, ys[i] + r), fill=GOLD + (int(255 * a),))
        yl = text_layer(year, SERIF, 92, GOLD)
        put(bg, yl, x0 + 60 + yl.width / 2, ys[i] - 30, a, dy=(1 - a) * 20)
        ll = text_layer(label, SANS, 38, CREAM)
        put(bg, ll, x0 + 60 + ll.width / 2, ys[i] + 70, a, dy=(1 - a) * 20)
    # "quase um século"
    a = fade_win(t, 8.8)
    if a > 0:
        ym = (ys[1] + ys[2]) / 2 + 40
        ll = text_layer("≈ 95 anos depois…", SERIF_I, 50, CREAM)
        put(bg, ll, x0 + 60 + ll.width / 2, ym, a * 0.85)
    txt(bg, "SEPULTADO EM SEGREDO", W / 2, 250, 42, SANS_B, GOLD, fade_win(t, 0.2), spacing=4)
    return bg


MON_END = (250, 0, 1244)


def seg_statues(t, d):
    b0 = (520, 330, 700)
    f = kb(IMG["monument"], t, 4.0, b0, MON_END).convert("RGBA")
    f.alpha_composite(G_BOT)
    a = fade_win(t, 4.2)
    if a > 0:
        for (px, py, name, sub) in [(465, 1430, "Astronomia", "manchas solares"),
                                    (1294, 1430, "Geometria", "queda dos corpos")]:
            sx, sy = box_map(MON_END, px, py)
            sx = min(max(sx, 200), W - 200)
            txt(f, name, sx, sy + 70, 58, SERIF, CREAM, a)
            txt(f, sub, sx, sy + 135, 34, SANS, GOLD, a)
    a2 = fade_win(t, 1.2, 3.6)
    sx, sy = box_map(b0, 874, 1180)
    txt(f, "Galileu, olhando para o céu", W / 2, 1640, 50, SERIF_I, CREAM, a2)
    return f


def seg_viviani(t, d):
    # frames 165 -> 420 em câmera lenta
    f = clip_frame(lerp(165, 420, t / d)).convert("RGBA")
    f.alpha_composite(G_BOT)
    lower_third(f, t, 2.4, 8.0, "Vincenzo Viviani", "último discípulo · pagou o monumento")
    lower_third(f, t, 9.8, None, "Irmã Maria Celeste", "Virginia, filha de Galileu")
    return f


INSC_BOX = (545, 968, 700)


def seg_inscription(t, d):
    tc = 2.6  # parte do clipe
    if t < tc + 0.6:
        f1 = clip_frame(lerp(460, NCLIP - 1, min(t / tc, 1))).convert("RGBA")
    if t > tc - 0.4:
        tt = t - (tc - 0.4)
        f2 = kb(IMG["monument"], tt, 4.5, (440, 600, 900), INSC_BOX).convert("RGBA")
        f2.alpha_composite(G_TOP)
        f2.alpha_composite(G_BOT)
        # destaque da data
        a = fade_win(tt, 2.2)
        if a > 0:
            sz = ease(tt / 4.5)
            cur = tuple(lerp((440, 600, 900)[i], INSC_BOX[i], sz) for i in range(3))
            x1, y1 = box_map(cur, 918, 1606)
            x2, y2 = box_map(cur, 1095, 1654)
            ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            dd = ImageDraw.Draw(ov)
            dd.rounded_rectangle((x1, y1, x2, y2), 10, outline=GOLD + (int(255 * a),), width=5)
            f2.alpha_composite(ov)
            txt(f2, "OBIIT … = morreu em 1641?", W / 2, 300, 50, SERIF, CREAM, a)
        a = fade_win(tt, 5.3)
        txt(f2, "Na verdade: 8 de janeiro de 1642", W / 2, 390, 44, SANS, GOLD, a)
        a = fade_win(tt, 7.9)
        txt(f2, "Em Florença, o ano novo\ncomeçava em 25 de março", W / 2, 1650, 54, SERIF_I, CREAM, a)
        if t >= tc + 0.6:
            return f2
        s = ease((t - (tc - 0.4)) / 1.0)
        return Image.blend(f1, f2, s)
    f1.alpha_composite(G_TOP)
    txt(f1, "a inscrição…", W / 2, 260, 54, SERIF_I, CREAM, fade_win(t, 0.3, 1.9))
    return f1


CART_END = (423, 85, 400)


def seg_cartouche(t, d):
    f = kb(IMG["cartouche"], t, d, (135, 0, 810), CART_END).convert("RGBA")
    f.alpha_composite(G_TOP)
    txt(f, "o meu detalhe favorito", W / 2, 260, 56, SERIF_I, CREAM, fade_win(t, 0.5, d - 1.2))
    return f


JCX, JCY = W / 2, 900


def draw_jupiter_system(f, days, cx, cy, scale=1.0, labels_alpha=0.0, orbit_alpha=1.0, jr=70):
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for m in MOONS:
        r = m[1] * scale
        d.ellipse((cx - r, cy - r * TILT, cx + r, cy + r * TILT), outline=GOLD + (int(110 * orbit_alpha),), width=2)
    f.alpha_composite(ov)
    pos = [(moon_pos(m, days, cx, cy, scale), m) for m in MOONS]
    # lua atrás do planeta (sin<0 => "acima" = atrás)
    for (x, y, z), m in pos:
        if z < 0 and abs(x - cx) < jr:
            continue
        if z < 0:
            paste_c(f, glow_sprite(max(4, int(9 * scale)), m[3]), x, y)
    paste_c(f, jupiter_sprite(int(jr)), cx, cy)
    for (x, y, z), m in pos:
        if z >= 0:
            paste_c(f, glow_sprite(max(4, int(9 * scale)), m[3]), x, y)
    if labels_alpha > 0:
        for (x, y, z), m in pos:
            if z < 0 and abs(x - cx) < jr:
                continue
            txt(f, m[0], x, y - 42 * scale, int(30 * max(scale, 0.8)), SANS, CREAM, labels_alpha, rise=False)
    return pos


def seg_jupiter(t, d):
    f = space_bg(t)
    days = 0.9 * t + 1.2
    # zoom-in inicial: começa pequeno (como no medalhão) e cresce
    sc = lerp(0.55, 1.0, ease(t / 2.5))
    draw_jupiter_system(f, days, JCX, JCY, sc, labels_alpha=fade_win(t, 3.0), jr=int(70 * sc))
    txt(f, "As luas de Júpiter", W / 2, 230, 80, SERIF, CREAM, fade_win(t, 0.8))
    txt(f, "descobertas por Galileu · janeiro de 1610", W / 2, 320, 36, SANS, GOLD, fade_win(t, 4.6))
    # "Como Galileu viu": projeção em linha (como nos desenhos do Sidereus Nuncius)
    a = fade_win(t, 6.0)
    if a > 0:
        yb = 1450
        txt(f, "como Galileu as via pela luneta:", W / 2, yb - 90, 36, SERIF_I, CREAM, a)
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        dd = ImageDraw.Draw(ov)
        dd.ellipse((W / 2 - 16, yb - 16, W / 2 + 16, yb + 16), outline=CREAM + (int(255 * a),), width=3)
        for m in MOONS:
            x, y, z = moon_pos(m, days, 0, 0, 1.0)
            px = W / 2 + x * 1.05
            if abs(x) < 16 and z < 0:
                continue
            dd.text((px - 9, yb - 20), "*", font=font(SERIF, 44), fill=CREAM + (int(255 * a),))
        f.alpha_composite(ov)
    a = fade_win(t, 9.1)
    txt(f, "“Estrelas Mediceias”", W / 2, 1700, 66, SERIF_I, GOLD, a)
    txt(f, "em homenagem aos Médici, de Florença", W / 2, 1785, 34, SANS, CREAM, a)
    return f


def seg_helio(t, d):
    f = space_bg(t + 20)
    # morph geocêntrico -> heliocêntrico
    s = ease((t - 3.4) / 2.0)
    cx, cy = W / 2, 980
    yrs = 0.18 * t
    ang_e = 2 * math.pi * yrs + 1.0
    ang_j = 2 * math.pi * yrs / 11.86 + 3.6
    re, rj = 230, 420
    helio = {
        "sun": (cx, cy),
        "earth": (cx + re * math.cos(ang_e), cy + re * math.sin(ang_e)),
        "jup": (cx + rj * math.cos(ang_j), cy + rj * math.sin(ang_j)),
    }
    geo = {
        "earth": (cx, cy),
        "sun": (cx + re * math.cos(ang_e * 1.3 + 2), cy + re * math.sin(ang_e * 1.3 + 2)),
        "jup": (cx + rj * math.cos(ang_j * 3 + 1), cy + rj * math.sin(ang_j * 3 + 1)),
    }
    P = {k: (lerp(geo[k][0], helio[k][0], s), lerp(geo[k][1], helio[k][1], s)) for k in helio}
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dd = ImageDraw.Draw(ov)
    oc = P["earth"] if s < 0.5 else P["sun"]
    oa = abs(1 - 2 * s)  # órbitas somem durante a transição
    for r in (re, rj):
        dd.ellipse((oc[0] - r, oc[1] - r, oc[0] + r, oc[1] + r), outline=GOLD + (int(120 * oa),), width=2)
    f.alpha_composite(ov)
    paste_c(f, sun_sprite(70), *P["sun"])
    paste_c(f, earth_sprite(28), *P["earth"])
    jx, jy = P["jup"]
    paste_c(f, jupiter_sprite(26), jx, jy)
    for m in MOONS:
        x, y, z = moon_pos(m, t * 1.3, jx, jy, 0.2)
        paste_c(f, glow_sprite(3, m[3]), x, y)
    la = 0.0
    txt(f, "Antes: tudo girava", W / 2, 250, 62, SERIF, CREAM, la)
    txt(f, "em torno da Terra", W / 2, 330, 62, SERIF, CREAM, la)
    lb = fade_win(t, 0.8)
    txt(f, "Nem tudo gira em", W / 2, 250, 62, SERIF, CREAM, lb)
    txt(f, "torno da Terra", W / 2, 330, 62, SERIF, CREAM, lb)
    txt(f, "Terra", P["earth"][0], P["earth"][1] + 60, 30, SANS, CREAM, 0.9, rise=False)
    txt(f, "Sol", P["sun"][0], P["sun"][1] + 105, 30, SANS, CREAM, 0.9, rise=False)
    txt(f, "Júpiter", jx, jy + 75, 30, SANS, CREAM, 0.9, rise=False)
    lc = fade_win(t, 5.3)
    txt(f, "a Terra é que gira em torno do Sol", W / 2, 1620, 44, SERIF_I, GOLD, lc)
    return f


def seg_closing(t, d):
    f = kb(IMG["monument"], t, d, (450, 250, 850), MON_END).convert("RGBA")
    dark = Image.new("RGBA", (W, H), (0, 0, 0, int(110 * ease((t - 1.5) / 2))))
    f.alpha_composite(dark)
    f.alpha_composite(G_BOTH)
    a = fade_win(t, 2.0)
    txt(f, "GALILEU GALILEI", W / 2, 820, 92, SERIF, CREAM, a, spacing=3)
    txt(f, "1564 – 1642", W / 2, 925, 50, SERIF_I, GOLD, fade_win(t, 2.6))
    txt(f, "Basílica de Santa Croce · Florença", W / 2, 1010, 36, SANS, CREAM, fade_win(t, 3.2))
    fade = ease((t - (d - 1.6)) / 1.6)
    if fade > 0:
        f.alpha_composite(Image.new("RGBA", (W, H), (0, 0, 0, int(255 * fade))))
    return f


# (nome, função, início, fim) — tempos em segundos, casam com o roteiro
TIMELINE = [
    # tempos casados com a narração final (Teste_Pedro_eleven_v4.mp3, 90,4 s)
    ("facade", seg_facade, 0.0, 3.2),
    ("nave", seg_nave, 3.2, 6.5),
    ("clip_wide", seg_clip_wide, 6.5, 11.2),
    ("timeline", seg_timeline, 11.2, 25.0),
    ("statues", seg_statues, 25.0, 33.0),
    ("viviani", seg_viviani, 33.0, 45.5),
    ("inscription", seg_inscription, 45.5, 59.2),
    ("cartouche", seg_cartouche, 59.2, 64.0),
    ("jupiter", seg_jupiter, 64.0, 76.9),
    ("helio", seg_helio, 76.9, 84.4),
    ("closing", seg_closing, 84.4, 93.0),
]
XF = 0.5   # crossfade padrão
XF_SPECIAL = {"jupiter": 1.2}  # medalhão -> animação: dissolve mais longo
TOTAL = TIMELINE[-1][3]


def render_seg(i, t):
    name, fn, s, e = TIMELINE[i]
    lt = min(max(t - s, 0), e - s + 0.7)
    fr = fn(lt, e - s)
    fr = fr.convert("RGBA")
    return fr


def frame_at(n):
    t = n / FPS
    i = max(k for k, seg in enumerate(TIMELINE) if seg[2] <= t + 1e-9)
    fr = render_seg(i, t)
    # crossfade com o próximo
    if i + 1 < len(TIMELINE):
        nxt = TIMELINE[i + 1]
        xf = XF_SPECIAL.get(nxt[0], XF)
        if t > nxt[2] - xf:
            s = ease((t - (nxt[2] - xf)) / xf)
            fr = Image.blend(fr, render_seg(i + 1, t), s)
    fr.alpha_composite(VIG)
    if t < 0.6:
        fr.alpha_composite(Image.new("RGBA", (W, H), (0, 0, 0, int(255 * (1 - t / 0.6)))))
    return fr.convert("RGB").tobytes()


if __name__ == "__main__":
    nframes = int(TOTAL * FPS)
    only = os.environ.get("ONLY")  # ex.: ONLY=2400,2500 para testar
    if only:
        for n in map(int, only.split(",")):
            Image.frombytes("RGB", (W, H), frame_at(n)).save(f"test_{n}.jpg", quality=85)
        sys.exit()
    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
                           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-an",
                           "-c:v", "libx264", "-preset", "medium", "-crf", "19",
                           "-pix_fmt", "yuv420p", "-movflags", "+faststart", OUT], stdin=subprocess.PIPE)
    with Pool(os.cpu_count()) as p:
        for k, buf in enumerate(p.imap(frame_at, range(nframes), chunksize=8)):
            ff.stdin.write(buf)
            if k % 300 == 0:
                print(f"{k}/{nframes}", flush=True)
    ff.stdin.close()
    ff.wait()
    print("ok", OUT)
