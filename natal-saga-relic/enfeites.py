"""Gera img/enfeites.png (1080x1920, transparente): dois raminhos de pinheiro e um filete fino."""
import math, random
from playwright.sync_api import sync_playwright
random.seed(7)
def ramo(x, y, ang, L, esc=1.0):
    a = math.radians(ang); o = []
    px = lambda t: (x + math.cos(a)*L*t - math.sin(a)*18*esc*math.sin(t*2.4), y + math.sin(a)*L*t + math.cos(a)*18*esc*math.sin(t*2.4))
    for i in range(int(L/3.2)):
        t = i/(L/3.2); X, Y = px(t); n = (46*(1-t*0.62))*esc
        for lado in (-1, 1):
            b = a + lado*math.radians(random.uniform(32, 52)); k = n*random.uniform(.8, 1.1)
            c = random.choice(['#1f5a3a', '#2c7048', '#18482f', '#3b8558'])
            o.append(f'<line x1="{X:.1f}" y1="{Y:.1f}" x2="{X+math.cos(b)*k:.1f}" y2="{Y+math.sin(b)*k:.1f}" stroke="{c}" stroke-width="{3.1*esc:.1f}" stroke-linecap="round"/>')
    (x0, y0), (x1, y1), (x2, y2) = px(0), px(.5), px(1)
    o.append(f'<path d="M{x0} {y0} Q{x1} {y1} {x2} {y2}" stroke="#5b4028" stroke-width="{4*esc}" fill="none" stroke-linecap="round"/>')
    return ''.join(o)
def baga(x, y, r): return f'<circle cx="{x}" cy="{y}" r="{r}" fill="url(#v)"/><circle cx="{x-r*.3}" cy="{y-r*.35}" r="{r*.22}" fill="#fff" opacity=".75"/>'
def bola(x, y0, y, r): return (f'<line x1="{x}" y1="{y0}" x2="{x}" y2="{y-r-8}" stroke="#d9b45b" stroke-width="2.5"/><rect x="{x-7}" y="{y-r-9}" width="14" height="11" rx="3" fill="#c79a3c"/>'
    f'<circle cx="{x}" cy="{y}" r="{r}" fill="url(#o)"/><ellipse cx="{x-r*.35}" cy="{y-r*.4}" rx="{r*.2}" ry="{r*.3}" fill="#fff" opacity=".6" transform="rotate(35 {x-r*.35} {y-r*.4})"/>')
svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="1920"><defs>
<radialGradient id="v" cx=".35" cy=".3"><stop offset="0" stop-color="#f0564f"/><stop offset="1" stop-color="#9c1420"/></radialGradient>
<radialGradient id="o" cx=".35" cy=".3"><stop offset="0" stop-color="#ffe9a8"/><stop offset=".55" stop-color="#e0b04a"/><stop offset="1" stop-color="#9a6d1f"/></radialGradient>
<filter id="s" x="-20%" y="-20%" width="140%" height="140%"><feDropShadow dx="2" dy="5" stdDeviation="5" flood-opacity=".35"/></filter></defs>
<rect x="26" y="26" width="1028" height="1868" rx="26" fill="none" stroke="#fff6df" stroke-width="3" opacity=".55"/>
<g filter="url(#s)">{ramo(14,30,12,215)}{ramo(28,14,78,215)}{ramo(14,14,45,130,.9)}{bola(118,60,176,24)}{baga(44,48,13)}{baga(70,40,11)}{baga(52,74,11)}</g>
<g filter="url(#s)">{ramo(1066,1890,192,190)}{ramo(1052,1906,258,190)}{ramo(1066,1906,225,115,.9)}{baga(1036,1872,13)}{baga(1010,1880,11)}{baga(1028,1846,11)}</g></svg>'''
with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/opt/pw-browsers/chromium'); g = b.new_page(viewport={'width':1080,'height':1920})
    g.set_content(f'<body style="margin:0;background:transparent">{svg}</body>'); g.screenshot(path='img/enfeites.png', omit_background=True); b.close()
