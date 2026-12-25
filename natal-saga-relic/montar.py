"""Monta o vídeo de Natal da Saga Relic.
Uso: python3 -I montar.py ORIGINAL.mp4 saida/video.mp4 [--quadros 1.0,5.2,...  -> só salva quadros de checagem]
Preços: precos.json, ex.: {"Donatello, Mutant Mechanic": "R$ 12,90"}. Carta sem preço não mostra nada."""
import json, subprocess, sys, os
from multiprocessing import Pool
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from scipy import ndimage as nd
D = os.path.dirname(os.path.abspath(__file__)); W, H, FPS = 1080, 1920, 30
VOZ = 0.40            # segundo do vídeo em que a narração começa
FIM = 35.0
INTER = '/usr/share/fonts/opentype/inter/Inter-%s.otf'
# carta, momento (no original) em que ela aparece
TROCAS = [16.5, 20.87, 23.53, 27.43, 29.9, 32.23, 35.8, 39.7, 42.23, 45.3, 50.23, 53.53, 56.67, 59.0]
CARTAS = [("East Wind Avatar", 12.9), ("Mouser Foundry", 16.5), ("Sewer-veillance Cam", 20.87), ("Frog Butler", 23.53),
  ("Rock Soldiers", 27.43), ("EPF Point Squad", 29.9), ("Ice Cream Kitty", 32.23), ("Lord Dregg, Insect Invader", 35.8),
  ("Spicy Oatmeal Pizza", 39.7), ("Lessons from Life", 42.23), ("Donatello, Mutant Mechanic", 45.3), ("Does Machines", 50.23),
  ("East Wind Avatar (foil)", 53.53), ("Forest (foil)", 56.67), (None, 59.0)]
# ---- linha do tempo: (início no original, velocidade)
def velocidades():
    v = [(0.2, 1.0), (1.6, 4.0), (8.0, 6.0), (12.9, 2.4)]
    for t in TROCAS[:10]: v += [(t-.3, 1.3), (t+.4, 3.0)]
    v[-1] = (45.7, 1.0)                                  # Donatello em velocidade normal
    v += [(49.93, 1.3), (50.63, 1.0), (53.23, 1.3), (53.93, 1.2), (56.37, 1.3), (57.07, 1.2), (58.7, 1.3), (59.4, 1.6), (61.25, .2), (62.1, 0)]
    return v
V = velocidades(); X = [0.0]; Y = [V[0][0]]
for (a, s), (b, _) in zip(V, V[1:]): X.append(X[-1]+(b-a)/s); Y.append(b)
X.append(FIM+1); Y.append(62.1)
orig = lambda t: float(np.interp(t, X, Y)); saida = lambda s: float(np.interp(s, Y[:-1], X[:-1]))
# ---- aproximação: tempo original -> zoom, centro x, centro y
Z = np.array([(0,1.12,360,760),(1.6,1.22,330,660),(8,1.22,330,560),(12.4,1.25,340,600),(14,1.4,370,650),(16.5,1.42,370,665),(33,1.42,380,685),
  (45.3,1.42,400,700),(46.6,1.62,400,715),(49.8,1.68,400,715),(51,1.68,435,725),(53.1,1.68,435,725),(53.9,1.19,366,640),(57.2,1.19,366,640),(58.5,1.22,366,640),(60.5,1.16,360,640),(61.6,1.08,360,640),(62.1,1.05,360,640)])
suave = lambda u: u*u*(3-2*u)
def camera(s):
    i = min(max(int(np.searchsorted(Z[:,0], s, 'right'))-1, 0), len(Z)-2); u = suave(min(1, max(0, (s-Z[i,0])/(Z[i+1,0]-Z[i,0]))))
    z, cx, cy = Z[i,1:]*(1-u)+Z[i+1,1:]*u; w, h = 720/z, 1280/z
    x = min(max(cx-w/2, 0), 720-w); y = min(max(cy-h/2, 0), 1280-h); return x, y, w, h
# ---- tubarão atrás da árvore
PAL = [(w, a+VOZ, b+VOZ) for w, a, b, _ in json.load(open(f'{D}/audio/palavras.json'))]
TPRE = next(a for w, a, b in PAL if w.startswith('pré'))
TUB = (TPRE-.55, TPRE+.45, TPRE+1.75, TPRE+2.75)       # começa a subir, no alto, começa a descer, sumiu
def parede(rgb):
    f = rgb.astype('f4'); mx, mn = f.max(2), f.min(2)
    ok = (mx > 125) & (mx-mn < 38) & (f[...,0]-f[...,1] < 17)
    ok &= nd.gaussian_gradient_magnitude(nd.gaussian_filter(f.mean(2), 1), 1.2) < 5
    ok = nd.binary_opening(ok, iterations=2); l, n = nd.label(ok); t = np.bincount(l.ravel())
    b = np.unique(np.r_[l[0], l[:,0], l[:900,-1]]); b = [i for i in b if i and t[i] > 800]
    m = nd.binary_dilation(np.isin(l, b), iterations=3)
    m = nd.gaussian_filter(m.astype('f4'), 1.4); m *= np.clip((900-np.arange(1280))/45, 0, 1)[:, None]; return m
def tubarao(rgb, t):
    a, b, c, d = TUB
    if not a < t < d: return rgb
    k = suave((t-a)/(b-a)) if t < b else 1 if t < c else suave((d-t)/(d-c))
    im = Image.open(f'{D}/img/goramou.png'); im = im.resize((int(im.width*.62), int(im.height*.62)), 3).rotate(2.2*np.sin((t-a)*2.2), 3, expand=False)
    y = 905+(285-905)*k+5*np.sin(t*3.1); lay = Image.new('RGBA', (720, 1280)); lay.paste(im, (int(round(76+5*np.sin(t*1.7))), int(round(y))))
    s = np.asarray(lay.filter(ImageFilter.GaussianBlur(.8)), 'f4'); m = parede(rgb)
    lum = np.clip(rgb.astype('f4').mean(2)/200, .75, 1.05)[..., None]
    # sombra leve do tubarão na parede + tubarão
    sh = nd.gaussian_filter(np.roll(s[...,3], (10, 12), (0, 1)), 12)/255*.22*m
    o = rgb*(1-sh[..., None]); al = (s[...,3]/255*m*.95)[..., None]
    return np.clip(o*(1-al)+(s[..., :3]*.92+12)*lum*al, 0, 255).astype('u1')
# ---- legendas: a palavra só aparece quando é falada
QUEBRAS = ["A Saga Relic", "deseja um feliz Natal", "para todos vocês,", "jogadores de Magic,", "Pokémon", "e todos os TCGs!", "Que seus presentes", "venham acompanhados",
 "de um booster,", "ou aquela cartinha", "que você procurava.", "Que na sua mão", "não falte terreno", "ou energia.", "Que seu adversário", "não combe no turno 2,", "e que ele nunca", "tenha dois terrenos",
 "azuis abertos", "para te counterar.", "Que sua lojinha", "preferida prospere,", "e você possa", "participar de todos", "os pré-releases", "ano que vem.", "Que o jogo", "deixe de ser", "sobre o dinheiro,",
 "e a comunidade", "continue crescendo.", "Feliz Natal!"]
def blocos():
    o, i = [], 0
    for q in QUEBRAS:
        n = len(q.split()); ws = PAL[i:i+n]; assert [w[0] for w in ws] == q.split(), (q, ws); o.append(ws); i += n
    assert i == len(PAL)
    return [(ws, ws[0][1], (o[j+1][0][1] if j+1 < len(o) else FIM)) for j, ws in enumerate(o)]
BL = blocos()
def legenda(im, t):
    b = next((b for b in BL if b[1] <= t+1/60 < b[2]), None)
    if not b: return
    ws = b[0]; final = ws[0][0] == 'Feliz'; tam = 124 if final else 84
    f = ImageFont.truetype(INTER % 'Black', tam); esp = f.getlength(' ')
    while sum(f.getlength(w[0]) for w in ws)+esp*(len(ws)-1) > 900: tam -= 2; f = ImageFont.truetype(INTER % 'Black', tam); esp = f.getlength(' ')
    x = (W-sum(f.getlength(w[0]) for w in ws)-esp*(len(ws)-1))/2; y = 1470
    lay = Image.new('RGBA', (W, 260)); d = ImageDraw.Draw(lay); so = Image.new('RGBA', (W, 260)); ds = ImageDraw.Draw(so)
    for j, (w, a, _) in enumerate(ws):
        if t+1/60 >= a:
            prox = ws[j+1][1] if j+1 < len(ws) else 1e9
            u = min(1, (t+1/60-a)/.10); dy = 10*(1-suave(u))
            cor = (255, 211, 92) if t+1/60 < prox and not (final and j == 1 and t > a+.8) else (255, 255, 255)
            if final and t > ws[1][1]+.8: cor = (255, 211, 92)
            ds.text((x, 130+dy+5), w, font=f, fill=(0, 0, 0, 190), anchor='lm', stroke_width=8, stroke_fill=(0, 0, 0, 190))
            d.text((x, 130+dy), w, font=f, fill=cor+(255,), anchor='lm', stroke_width=6, stroke_fill=(24, 20, 18, 255))
        x += f.getlength(w)+esp
    im.alpha_composite(so.filter(ImageFilter.GaussianBlur(7)), (0, y-130)); im.alpha_composite(lay, (0, y-130))
# ---- preço no topo
def preco(im, t):
    P = json.load(open(os.environ.get('PRECOS', f'{D}/precos.json')))
    for (n, a), (_, b) in zip(CARTAS, CARTAS[1:]):
        ta, tb = saida(a)+.12, saida(b)-.05
        if n and P.get(n) and ta <= t < tb:
            u = min(1, (t-ta)/.18, (tb-t)/.12); f1 = ImageFont.truetype(INTER % 'SemiBold', 36); f2 = ImageFont.truetype(INTER % 'Black', 78)
            w = int(max(f1.getlength(n), f2.getlength(P[n])))+96; h = 178
            c = Image.new('RGBA', (w+40, h+40)); s = Image.new('RGBA', c.size); ImageDraw.Draw(s).rounded_rectangle((20, 26, w+20, h+26), 34, fill=(0, 0, 0, 120)); c.alpha_composite(s.filter(ImageFilter.GaussianBlur(9)))
            d = ImageDraw.Draw(c); d.rounded_rectangle((20, 20, w+20, h+20), 34, fill=(18, 62, 42, 238), outline=(217, 180, 91, 255), width=3)
            d.text((20+w/2, 62), n, font=f1, fill=(255, 246, 223), anchor='mm'); d.text((20+w/2, 134), P[n], font=f2, fill=(255, 211, 92), anchor='mm')
            c.putalpha(c.getchannel('A').point(lambda v: int(v*u))); im.alpha_composite(c, ((W-c.width)//2, int(120-24*(1-suave(u)))))
ENF = None
def quadro(rgb, t):
    global ENF
    if ENF is None: ENF = Image.open(f'{D}/img/enfeites.png').convert('RGBA')
    s = orig(t); rgb = tubarao(rgb, t); x, y, w, h = camera(s)
    if t > X[-3]: k = 1+.03*(t-X[-3])/(FIM-X[-3]); x += w*(1-1/k)/2; y += h*(1-1/k)/2; w /= k; h /= k
    im = Image.fromarray(rgb).resize((W, H), Image.LANCZOS, box=(x, y, x+w, y+h)).filter(ImageFilter.UnsharpMask(2.2, 55, 2)).convert('RGBA')
    im.alpha_composite(ENF); preco(im, t); legenda(im, t); return im.convert('RGB')
def ler(src, s0, s1):
    """quadros do original a 30 fps entre s0 e s1"""
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-ss', f'{s0:.4f}', '-i', src, '-t', f'{s1-s0+.4:.4f}', '-vf', 'fps=30', '-pix_fmt', 'rgb24', '-f', 'rawvideo', '-'], stdout=subprocess.PIPE)
    while True:
        b = p.stdout.read(720*1280*3)
        if len(b) < 720*1280*3: break
        yield np.frombuffer(b, np.uint8).reshape(1280, 720, 3)
def parte(a):
    src, i, f0, f1, out = a; s0 = orig(f0/FPS); g = ler(src, s0, orig((f1-1)/FPS)); at = next(g); k = 0
    e = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-threads', '1', '-crf', '17', '-preset', 'veryfast', '-pix_fmt', 'yuv420p', f'{out}.p{i}.mp4'], stdin=subprocess.PIPE)
    for n in range(f0, f1):
        alvo = round((orig(n/FPS)-s0)*30)
        while k < alvo:
            q = next(g, None)
            if q is None: break
            at = q; k += 1
        e.stdin.write(quadro(at, n/FPS).tobytes())
    e.stdin.close(); assert e.wait() == 0; return f'{out}.p{i}.mp4'
def audio(out):
    ins, fl, mix = ['-i', f'{D}/audio/narracao.mp3'], [f'[0]aresample=48000,adelay={int(VOZ*1000)}:all=1,apad=whole_dur={FIM}[v]'], '[v]'
    for i, s in enumerate(TROCAS+[60.57]):
        nome, pico = (('swoosh_a', .05), ('swoosh_b', .27))[i % 2]; tom = [1, .94, 1.06, .9][i % 4]; ini = max(0, saida(s)-pico/tom)
        ins += ['-i', f'{D}/audio/{nome}.mp3']; g = {'swoosh_a': 6, 'swoosh_b': 3}[nome]
        fl.append(f'[{i+1}]aresample=48000,asetrate={int(48000*tom)},aresample=48000,volume={g}dB,adelay={int(ini*1000)}:all=1[s{i}]'); mix += f'[s{i}]'
    fl.append(f'{mix}amix=inputs={len(TROCAS)+2}:normalize=0:duration=first,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[o]')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', *ins, '-filter_complex', ';'.join(fl), '-map', '[o]', '-t', str(FIM), out], check=True)
if __name__ == '__main__':
    src, out = sys.argv[1:3]; os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    if '--quadros' in sys.argv:
        for i, t in enumerate(map(float, sys.argv[sys.argv.index('--quadros')+1].split(','))): quadro(next(ler(src, orig(t), orig(t))), t).save(f'{out}.{i:02d}.jpg', quality=90)
        sys.exit()
    N = int(FIM*FPS); c = [round(N*i/12) for i in range(13)]
    with Pool(4) as p: ps = p.map(parte, [(src, i, c[i], c[i+1], out) for i in range(12)], chunksize=1)
    open(out+'.txt', 'w').write(''.join(f"file '{os.path.abspath(x)}'\n" for x in ps)); audio(out+'.wav')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', out+'.txt', '-i', out+'.wav', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-shortest', '-movflags', '+faststart', out], check=True)
    for x in ps+[out+'.txt', out+'.wav']: os.remove(x)
