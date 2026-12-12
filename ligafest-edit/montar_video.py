#!/usr/bin/env python3
"""Rough cut LigaFest x Sagarelic TCG (9:16, 1080x1920, 30fps)."""
import subprocess, os, sys

U = "/root/.claude/uploads/1fd6b972-c817-57eb-b2e1-f406a998e404"
S = "/tmp/claude-0/s/851000774547/scratchpad"
OUT = sys.argv[1]
W, H, FPS = 1080, 1920, 30
T = 0.35  # duracao das transicoes
FONT = "/usr/share/fonts/opentype/inter/InterDisplay-BlackItalic.otf"
FONT2 = "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"
RED, PURPLE = "0xE5262B", "0x5B2A9E"
os.makedirs(f"{S}/seg", exist_ok=True)

PASTA = f"{U}/ccc96322-1000142328.mp4"
EVENTO = f"{U}/05fb6555-1000142232.mp4"
IMG = {
    "selfie": f"{U}/268e044b-image.jpg",
    "kit": f"{U}/de1b902f-image.jpg",
    "epic": f"{U}/626254a3-image.jpg",
    "gem": f"{U}/9d3520d8-image.jpg",
    "monteiro": f"{U}/5626f389-image.jpg",
    "storm": f"{U}/1d3afa9e-image.jpg",
    "leo": f"{U}/b1220c1a-image.jpg",
    "pika": f"{U}/9fd06c4d-image.jpg",
}

def esc(t):
    return t.replace("\\", "\\\\").replace(":", "\\:").replace("'", "’").replace("%", "\\%")

def caption(lines, y=260, color=RED, start=0.15, size=78):
    """Faixa(s) de texto que entram deslizando da esquerda."""
    out = []
    for i, line in enumerate(lines):
        st = start + i * 0.18
        c = color if i == 0 else PURPLE
        x = f"if(lt(t,{st}),-tw-80,if(lt(t,{st}+0.22),-tw-80+((W-tw)/2+tw+80)*(1-pow(1-(t-{st})/0.22,3)),(W-tw)/2))"
        out.append(
            f"drawtext=fontfile={FONT}:text='{esc(line)}':fontsize={size}:fontcolor=white:"
            f"box=1:boxcolor={c}@0.95:boxborderw=22:x='{x}':y={y + i * (size + 58)}"
        )
    return out

def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        print(r.stderr[-3000:]); sys.exit(1)

def photo(name, src, dur, texts, zoom=(1.0, 1.12), rot=None):
    n = int(dur * FPS)
    pre = "transpose=2," if rot == "ccw" else ""
    z0, z1 = zoom
    fg = (f"[0:v]{pre}scale={W*2}:-2,zoompan=z='{z0}+({z1}-{z0})*on/{n}':"
          f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={n}:s={W}x{int(W*4/3)}:fps={FPS}[fg]")
    bg = (f"[0:v]{pre}scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
          f"boxblur=30:3,eq=brightness=-0.18,loop={n}:1:0,fps={FPS},trim=duration={dur}[bg]")
    chain = ",".join([f"[bg][fg]overlay=0:(H-h)/2:shortest=1"] + texts + [f"format=yuv420p,trim=duration={dur}"])
    run(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-i", src, "-filter_complex",
         f"{fg};{bg};{chain}[v]", "-map", "[v]", "-r", str(FPS), "-t", str(dur),
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", f"{S}/seg/{name}.mp4"])

def clip(name, src, ss, length, speed, texts, extra=""):
    dur = length / speed
    vf = ",".join([f"setpts=(PTS-STARTPTS)/{speed}", f"scale={W}:{H}:force_original_aspect_ratio=increase",
                   f"crop={W}:{H}", f"fps={FPS}"] + ([extra] if extra else []) + texts +
                  [f"format=yuv420p,trim=duration={dur}"])
    run(["ffmpeg", "-v", "error", "-y", "-ss", str(ss), "-t", str(length), "-i", src, "-an",
         "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", f"{S}/seg/{name}.mp4"])
    return dur

def endcard(name, dur):
    # congela o ultimo frame da pasta e escurece
    run(["ffmpeg", "-v", "error", "-y", "-sseof", "-0.6", "-i", PASTA, "-frames:v", "1", f"{S}/seg/last.png"])
    txt = [
        f"drawtext=fontfile={FONT}:text='SAGARELIC TCG':fontsize=120:fontcolor=white:borderw=6:bordercolor={PURPLE}:"
        f"x=(W-tw)/2:y=(H/2-160):alpha='min(1,t/0.4)'",
        f"drawtext=fontfile={FONT2}:text='Uma pasta. Uma coleção.':fontsize=56:fontcolor=white:"
        f"x=(W-tw)/2:y=(H/2+10):alpha='min(1,max(0,(t-0.5)/0.4))'",
        f"drawtext=fontfile={FONT2}:text='Segue pra ver ela crescer':fontsize=56:fontcolor=white:box=1:"
        f"boxcolor={RED}@0.95:boxborderw=20:x=(W-tw)/2:y=(H/2+130):alpha='min(1,max(0,(t-0.9)/0.4))'",
    ]
    vf = ",".join([f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}",
                   "boxblur=12:2,eq=brightness=-0.35"] + txt + ["format=yuv420p"])
    run(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-i", f"{S}/seg/last.png", "-vf", vf,
         "-r", str(FPS), "-t", str(dur), "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
         f"{S}/seg/{name}.mp4"])

# ---------------- ROTEIRO (nome, duracao, transicao de ENTRADA no proximo, sfx no inicio) ----------------
segs = []
def add(name, dur, trans, sfx):
    segs.append((name, dur, trans, sfx))

# 1 HOOK - pasta abrindo, ja com o tapete da LigaFest
add("01_hook", clip("01_hook", PASTA, 0.5, 4.0, 1.6, caption(["O QUE EU TROUXE", "DA LIGA FEST?"], y=1300)), "fadewhite", "boom")
# 2 selfie no painel
photo("02_selfie", IMG["selfie"], 2.6, caption(["LIGA FEST 2026"], y=230), zoom=(1.0, 1.15)); add("02_selfie", 2.6, "slideleft", "whoosh")
# 3 cartas novas na mao (pasta)
add("03_mao", clip("03_mao", PASTA, 4.0, 5.0, 1.4, caption(["SINGLES DE AVATAR"], y=1500)), "circleopen", "whoosh")
# 4 compras / trocas no evento
photo("04_epic", IMG["epic"], 2.8, caption(["TROCAS & COMPRAS"], y=230)); add("04_epic", 2.8, "slideup", "whoosh")
# 5 colocando carta na pasta
add("05_pasta", clip("05_pasta", PASTA, 54.0, 6.0, 1.6, []), "wipeleft", "whoosh")
# 6-8 cartas assinadas (sequencia rapida, "flash" de camera)
photo("06_monteiro", IMG["monteiro"], 2.6, caption(["ASSINADAS NA HORA", "CAIO MONTEIRO"], y=200), zoom=(1.05, 1.18)); add("06_monteiro", 2.6, "fadewhite", "shutter")
photo("07_storm", IMG["storm"], 2.2, caption(["FILIPE PAGLIUSO"], y=200), zoom=(1.25, 1.45)); add("07_storm", 2.2, "fadewhite", "shutter")
photo("08_leo", IMG["leo"], 2.2, caption(["LEONARDO SANTANNA"], y=200), zoom=(1.0, 1.12), rot="ccw"); add("08_leo", 2.2, "fadewhite", "shutter")
# 9 pasta de novo
add("09_pasta", clip("09_pasta", PASTA, 64.0, 6.0, 1.6, []), "slideright", "whoosh")
# 10-11 brindes
photo("10_kit", IMG["kit"], 2.6, caption(["BRINDES"], y=1560)); add("10_kit", 2.6, "zoomin", "pop")
photo("11_gem", IMG["gem"], 2.2, caption(["+ KIT DA GEM"], y=1560)); add("11_gem", 2.2, "slideleft", "pop")
# 12-13 Pikachus 30 anos
add("12_evento", clip("12_evento", EVENTO, 2.0, 8.0, 1.6, caption(["MISSÃO PIKACHU 30 ANOS"], y=230, size=66)), "radial", "whoosh")
photo("13_pika", IMG["pika"], 3.0, caption(["COMPLETA!"], y=860, size=120), zoom=(1.0, 1.1)); add("13_pika", 3.0, "fadewhite", "ding")
# 14-15 fechamento na pasta de Avatar
add("14_pasta", clip("14_pasta", PASTA, 110.0, 8.0, 1.6, caption(["MAS O PRINCIPAL..."], y=230)), "smoothup", "whoosh")
add("15_pasta", clip("15_pasta", PASTA, 128.0, 16.0, 2.0, []), "fade", "riser")
endcard("16_end", 3.0); add("16_end", 3.0, None, "boom")

# ---------------- MONTAGEM COM XFADE ----------------
inputs, fc, t_acc, starts = [], [], 0.0, []
for i, (name, dur, trans, sfx) in enumerate(segs):
    inputs += ["-i", f"{S}/seg/{name}.mp4"]
    starts.append(0.0 if i == 0 else t_acc - T)
    t_acc = (dur if i == 0 else t_acc + dur - T)
prev = "[0:v]"
acc = segs[0][1]
for i in range(1, len(segs)):
    trans = segs[i - 1][2]
    off = acc - T
    lab = f"[x{i}]"
    fc.append(f"{prev}[{i}:v]xfade=transition={trans}:duration={T}:offset={off:.3f}{lab}")
    prev, acc = lab, acc + segs[i][1] - T
total = acc
# marca d'agua discreta
fc.append(f"{prev}drawtext=fontfile={FONT2}:text='SAGARELIC TCG':fontsize=34:fontcolor=white@0.55:x=(W-tw)/2:y=H-110[v]")

# ---------------- EFEITOS SONOROS (sinteticos) ----------------
SFX = {
    "whoosh": "anoisesrc=color=pink:d=0.45:a=0.9,highpass=f=400,lowpass=f=5000,afade=t=in:d=0.25:curve=exp,afade=t=out:st=0.25:d=0.2,volume=0.7",
    "boom": "aevalsrc='0.9*sin(2*PI*(70-30*t)*t)*exp(-4*t)':d=1.2:s=48000,lowpass=f=300,volume=1.4",
    "shutter": "anoisesrc=color=white:d=0.09:a=0.8,highpass=f=1500,afade=t=out:st=0.02:d=0.07,volume=0.9",
    "pop": "aevalsrc='0.6*sin(2*PI*(500+1500*t)*t)*exp(-28*t)':d=0.2:s=48000",
    "ding": "aevalsrc='0.35*(sin(2*PI*1318*t)+sin(2*PI*1760*t)+0.5*sin(2*PI*2637*t))*exp(-3.5*t)':d=1.4:s=48000",
    "riser": "anoisesrc=color=pink:d=2.2:a=0.6,highpass=f=800,afade=t=in:d=2.1:curve=exp,afade=t=out:st=2.1:d=0.1,volume=0.6",
}
a_parts, a_labels = [], []
for i, (name, dur, trans, sfx) in enumerate(segs):
    if not sfx:
        continue
    st = starts[i]
    if sfx == "riser":  # sobe ate o corte do end card
        st = starts[i + 1] - 2.1
    if sfx in ("whoosh",):
        st = max(0, st - 0.2)  # whoosh centrado na transicao
    ms = int(st * 1000)
    a_parts.append(f"{SFX[sfx]},aformat=sample_rates=48000:channel_layouts=stereo,adelay={ms}|{ms}[a{i}]")
    a_labels.append(f"[a{i}]")
fc += a_parts
fc.append(f"{''.join(a_labels)}amix=inputs={len(a_labels)}:normalize=0,apad,atrim=duration={total:.3f},alimiter=limit=0.9[a]")

run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", ";".join(fc), "-map", "[v]", "-map", "[a]",
     "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p", "-profile:v", "high", "-level", "4.2", "-c:a", "aac", "-b:a", "192k",
     "-movflags", "+faststart", OUT])

with open(f"{S}/timeline.txt", "w") as f:
    for (name, dur, trans, sfx), st in zip(segs, starts):
        f.write(f"{st:6.2f}s  {name:12s} {dur:4.1f}s  sfx={sfx}  -> {trans}\n")
    f.write(f"TOTAL {total:.2f}s\n")
print(open(f"{S}/timeline.txt").read())
