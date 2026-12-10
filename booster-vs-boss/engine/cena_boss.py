"""Boss a partir de uma imagem: ícone da barra e cena final falando (boca recortada, sincronizada com o áudio)."""
import math
import subprocess

import numpy as np
from PIL import Image, ImageDraw

W, H, FPS = 1080, 1920, 30


def _ease(x):
    x = min(max(x, 0.0), 1.0)
    return 3 * x * x - 2 * x * x * x


class BossImagem:
    def __init__(self, caminho, cfg):
        self.img = Image.open(caminho).convert("RGB")
        self.cfg = cfg
        # rosto (centro e raio) para o ícone e o zoom; mandíbula (polígono) e olho para animar
        self.rosto = tuple(cfg.get("rosto", (790, 300, 230)))
        self.mandibula = [tuple(p) for p in cfg.get("mandibula", [(712, 344), (850, 344), (872, 470), (852, 600),
                                                                  (722, 600), (692, 470)])]
        self.olho = tuple(cfg.get("olho", (862, 238, 16)))
        self.abertura_max = float(cfg.get("abertura_max", 38))
        x0 = min(p[0] for p in self.mandibula)
        y0 = min(p[1] for p in self.mandibula)
        x1 = max(p[0] for p in self.mandibula)
        y1 = max(p[1] for p in self.mandibula)
        self.jbox = (x0, y0, x1, y1)
        mask = Image.new("L", self.img.size, 0)
        ImageDraw.Draw(mask).polygon(self.mandibula, fill=255)
        self.jmask = mask.crop(self.jbox)
        self.jaw = self.img.crop(self.jbox)
        self.env = None

    # ---- ícone redondo para a barra de vida
    def icone(self, tam=180):
        cx, cy, r = self.rosto
        rosto = self.img.crop((cx - r, cy - r, cx + r, cy + r)).resize((tam, tam), Image.LANCZOS).convert("RGBA")
        s = 4
        m = Image.new("L", (tam * s, tam * s), 0)
        ImageDraw.Draw(m).ellipse([s * 4, s * 4, tam * s - s * 4, tam * s - s * 4], fill=255)
        rosto.putalpha(m.resize((tam, tam), Image.LANCZOS))
        borda = Image.new("RGBA", (tam, tam), (0, 0, 0, 0))
        ImageDraw.Draw(borda).ellipse([2, 2, tam - 3, tam - 3], outline=(0, 0, 0, 255), width=7)
        ImageDraw.Draw(borda).ellipse([6, 6, tam - 7, tam - 7], outline=(200, 30, 40, 255), width=3)
        rosto.alpha_composite(borda)
        return rosto

    # ---- envelope do áudio (abertura da boca por quadro)
    def carregar_audio(self, arquivo):
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(arquivo), "-ac", "1", "-ar", "16000", "-f", "f32le",
                              "-"], capture_output=True, check=True).stdout
        a = np.frombuffer(raw, np.float32)
        passo = 16000 // FPS
        n = len(a) // passo
        rms = np.array([np.sqrt(np.mean(a[i * passo:(i + 1) * passo] ** 2)) for i in range(n)])
        db = 20 * np.log10(rms + 1e-9)
        env = np.clip((db + 42) / 26, 0, 1)
        # suaviza: abre rápido, fecha um pouco mais devagar
        out = np.zeros_like(env)
        v = 0.0
        for i, x in enumerate(env):
            v = x if x > v else v * 0.55 + x * 0.45
            out[i] = v
        self.env = out

    def abertura(self, t_audio):
        if self.env is None or t_audio < 0:
            return 0.0
        i = int(t_audio * FPS)
        return float(self.env[i]) if i < len(self.env) else 0.0

    # ---- imagem do boss com a boca aberta
    def pose(self, abre, brilho_olho):
        im = self.img.copy()
        d = int(round(abre * self.abertura_max))
        if d > 0:
            x0, y0, x1, y1 = self.jbox
            dr = ImageDraw.Draw(im)
            # interior da boca e fileira de dentes de cima
            mx0, mx1 = self.mandibula[0][0], self.mandibula[1][0]
            boca = [(mx0 + 2, y0 - 3), (mx1 - 2, y0 - 3), (mx1 - 8, y0 + d + 4), (mx0 + 8, y0 + d + 4)]
            dr.polygon(boca, fill=(26, 4, 8))
            # dentes de cima e presas de baixo
            dr.rectangle([mx0 + 14, y0 - 2, mx1 - 14, y0 + min(6, d // 3)], fill=(214, 200, 170))
            im.paste(self.jaw, (x0, y0 + d), self.jmask)
            for px in (mx0 + 22, mx1 - 22):
                dr.polygon([(px - 6, y0 + d + 2), (px + 6, y0 + d + 2), (px, y0 + d - min(12, d // 2))],
                           fill=(214, 200, 170))
        if brilho_olho > 0:
            ox, oy, r = self.olho
            glow = Image.new("RGBA", (r * 8, r * 8), (0, 0, 0, 0))
            g = ImageDraw.Draw(glow)
            for k in range(6, 0, -1):
                rr = r * k * 0.66
                g.ellipse([r * 4 - rr, r * 4 - rr, r * 4 + rr, r * 4 + rr],
                          fill=(255, 40, 50, int(brilho_olho * 34 * (7 - k) / 6)))
            base = im.convert("RGBA")
            base.alpha_composite(glow, (ox - r * 4, oy - r * 4))
            im = base.convert("RGB")
        return im

    def quadro_vertical(self, pose, zoom, dx=0, dy=0):
        """Recorte vertical 9:16 centrado no rosto, com zoom. Pixel art: ampliação sem suavizar."""
        cx, cy, _ = self.rosto
        ih = self.img.size[1]
        ch = ih / zoom
        cw = ch * W / H
        # no zoom 1 o recorte usa a altura toda; aproximando, o centro vai para o rosto
        k = min(1.0, (zoom - 1) / 0.4)
        cyc = (ih / 2) * (1 - k) + (cy + 40) * k
        x0 = min(max(cx - cw / 2 + dx, 0), self.img.size[0] - cw)
        y0 = min(max(cyc - ch / 2 + dy, 0), ih - ch)
        return pose.crop((int(x0), int(y0), int(x0 + cw), int(y0 + ch))).resize((W, H), Image.NEAREST)
