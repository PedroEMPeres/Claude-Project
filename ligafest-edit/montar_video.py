#!/usr/bin/env python3
"""Rough cut LigaFest x Sagarelic TCG (9:16, 1080x1920, 30fps)."""
import subprocess, os, sys

U = "/root/.claude/uploads/1fd6b972-c817-57eb-b2e1-f406a998e404"
S = "/tmp/claude-0/s/851000774547/scratchpad"
OUT = sys.argv[1]
VO = f"{U}/8a9b4eb9-s_bado__14h24min.m4a"  # narracao gravada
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

# ---------------- ROTEIRO ----------------
# Cada segmento: nome, duracao, transicao de saida, sfx, falas [(offset_no_segmento, vo_inicio, vo_fim)], som_original
# Os tempos vo_* vem da transcricao da narracao (whisper, tempo por palavra).
segs = []
def add(name, dur, trans, sfx, vo=(), orig=None):
    segs.append(dict(name=name, dur=dur, trans=trans, sfx=sfx, vo=list(vo), orig=orig))

def clipd(name, src, ss, dur, speed, texts):
    clip(name, src, ss, dur * speed, speed, texts)
    return dur

# 1 HOOK: "O que eu trouxe da LigaFest?"
add("01_hook", clipd("01_hook", PASTA, 0.5, 2.5, 1.6, caption(["O QUE EU TROUXE", "DA LIGA FEST?"], y=1300)),
    "fadewhite", "boom", vo=[(0.3, 3.00, 4.90)])
# 2 selfie: "hoje foi o dia do evento."  (cortado o "Bom,")
photo("02_selfie", IMG["selfie"], 2.0, caption(["LIGA FEST 2026"], y=230), zoom=(1.0, 1.15))
add("02_selfie", 2.0, "slideleft", "whoosh", vo=[(0.25, 5.80, 6.90)])
# 3 cartas na mao: "Eu voltei com o motivo desse perfil existir, que sao as singles de Avatar."
add("03_mao", clipd("03_mao", PASTA, 4.0, 3.9, 1.4, caption(["SINGLES DE AVATAR"], y=1500, start=2.6)),
    "circleopen", "whoosh", vo=[(0.25, 7.25, 10.60)])
# 4 trocas/compras: "Eu rodei o evento inteiro, troquei e comprei."
photo("04_epic", IMG["epic"], 3.25, caption(["TROCAS & COMPRAS"], y=230, start=1.2))
add("04_epic", 3.25, "slideup", "whoosh", vo=[(0.25, 11.05, 13.75)])
# 5 respiro na pasta (som original do sleeve)
add("05_pasta", clipd("05_pasta", PASTA, 54.5, 2.4, 1.0, []), "wipeleft", "whoosh", orig=(54.5, 1.0))
# 6-8 assinadas, cada foto entra no nome do artista (cortado "E bom," e "Por exemplo,")
photo("06_monteiro", IMG["monteiro"], 3.6, caption(["ASSINADAS NA HORA"], y=200) +
      caption(["CAIO MONTEIRO"], y=336, color=PURPLE, start=2.5), zoom=(1.05, 1.18))
add("06_monteiro", 3.6, "fadewhite", "shutter", vo=[(0.25, 15.55, 17.75), (2.55, 18.78, 19.62)])
photo("07_storm", IMG["storm"], 1.9, caption(["FILIPE PAGLIUSO"], y=200), zoom=(1.25, 1.45))
add("07_storm", 1.9, "fadewhite", "shutter", vo=[(0.3, 19.62, 20.90)])
photo("08_leo", IMG["leo"], 2.1, caption(["LEONARDO SANTANNA"], y=200), zoom=(1.0, 1.12), rot="ccw")
add("08_leo", 2.1, "fadewhite", "shutter", vo=[(0.3, 20.95, 22.45)])
# 9 respiro na pasta
add("09_pasta", clipd("09_pasta", PASTA, 88.0, 2.4, 1.0, []), "slideright", "whoosh", orig=(88.0, 1.0))
# 10-11 brindes: "eu voltei carregado de brindes, tipo o kit da LigaFest" / "e o da GEM."
photo("10_kit", IMG["kit"], 3.6, caption(["BRINDES"], y=1560) + caption(["KIT LIGA FEST"], y=1696, color=PURPLE, start=2.2))
add("10_kit", 3.6, "zoomin", "pop", vo=[(0.25, 23.70, 25.40), (2.05, 26.00, 27.35)])
photo("11_gem", IMG["gem"], 1.6, caption(["+ KIT DA GEM"], y=1560))
add("11_gem", 1.6, "slideleft", "pop", vo=[(0.25, 27.35, 28.30)])
# 12-13 Pikachus: "E a missao do dia," / "completei os Pikachu de 30 anos tambem."
add("12_evento", clipd("12_evento", EVENTO, 2.0, 2.4, 1.6, caption(["MISSÃO PIKACHU 30 ANOS"], y=230, size=66)),
    "fadewhite", "whoosh", vo=[(0.25, 28.65, 30.45)])
photo("13_pika", IMG["pika"], 2.9, caption(["COMPLETA!"], y=860, size=120, start=0.3), zoom=(1.0, 1.1))
add("13_pika", 2.9, "smoothup", "ding", vo=[(0.2, 30.45, 32.60)])
# 14-15 fechamento: "Mas o principal mesmo e isso aqui." / "Cada carta de Avatar ... Sagarelic."
add("14_pasta", clipd("14_pasta", PASTA, 110.0, 2.3, 1.6, caption(["MAS O PRINCIPAL..."], y=230)),
    "fade", "whoosh", vo=[(0.25, 32.95, 34.65)])
add("15_pasta", clipd("15_pasta", PASTA, 128.0, 6.3, 2.0, []), "fade", "riser", vo=[(0.15, 34.75, 40.60)])
# 16 end card: "Segue ai pra ve-la crescer. Valeu."
endcard("16_end", 3.4)
add("16_end", 3.4, None, "boom", vo=[(0.2, 40.95, 43.90)])

# ---------------- MONTAGEM COM XFADE ----------------
inputs, fc, starts = [], [], []
acc = 0.0
for i, s in enumerate(segs):
    inputs += ["-i", f"{S}/seg/{s['name']}.mp4"]
    starts.append(0.0 if i == 0 else acc - T)
    acc = s["dur"] if i == 0 else acc + s["dur"] - T
total = acc
prev, acc = "[0:v]", segs[0]["dur"]
for i in range(1, len(segs)):
    lab = f"[x{i}]"
    fc.append(f"{prev}[{i}:v]xfade=transition={segs[i-1]['trans']}:duration={T}:offset={acc - T:.3f}{lab}")
    prev, acc = lab, acc + segs[i]["dur"] - T
fc.append(f"{prev}drawtext=fontfile={FONT2}:text='SAGARELIC TCG':fontsize=34:fontcolor=white@0.55:x=(W-tw)/2:y=H-110[v]")

# ---------------- AUDIO: narracao + SFX + som original ----------------
SFX = {
    "whoosh": "anoisesrc=color=pink:d=0.45:a=0.9,highpass=f=400,lowpass=f=5000,afade=t=in:d=0.25:curve=exp,afade=t=out:st=0.25:d=0.2,volume=0.7",
    "boom": "aevalsrc='0.9*sin(2*PI*(70-30*t)*t)*exp(-4*t)':d=1.2:s=48000,lowpass=f=300,volume=1.4",
    "shutter": "anoisesrc=color=white:d=0.09:a=0.8,highpass=f=1500,afade=t=out:st=0.02:d=0.07,volume=0.9",
    "pop": "aevalsrc='0.6*sin(2*PI*(500+1500*t)*t)*exp(-28*t)':d=0.2:s=48000",
    "ding": "aevalsrc='0.35*(sin(2*PI*1318*t)+sin(2*PI*1760*t)+0.5*sin(2*PI*2637*t))*exp(-3.5*t)':d=1.4:s=48000",
    "riser": "anoisesrc=color=pink:d=2.2:a=0.6,highpass=f=800,afade=t=in:d=2.1:curve=exp,afade=t=out:st=2.1:d=0.1,volume=0.6",
}
SFX_VOL = 0.45  # efeitos mais baixos pra nao brigar com a voz
STEREO = "aformat=sample_rates=48000:channel_layouts=stereo"
n_vid = len(segs)
inputs += ["-i", VO]
vo_idx = n_vid
a_labels = []
# narracao tratada uma vez e dividida em pedacos
pieces = [(i, off, a, b) for i, s in enumerate(segs) for (off, a, b) in s["vo"]]
fc.append(f"[{vo_idx}:a]highpass=f=80,acompressor=threshold=0.1:ratio=3:attack=5:release=120:makeup=2,{STEREO},"
          f"asplit={len(pieces)}" + "".join(f"[vos{k}]" for k in range(len(pieces))))
for k, (i, off, a, b) in enumerate(pieces):
    ms = int((starts[i] + off) * 1000)
    fc.append(f"[vos{k}]atrim={a}:{b},asetpts=PTS-STARTPTS,afade=t=in:d=0.03,afade=t=out:st={b - a - 0.06:.3f}:d=0.06,"
              f"adelay={ms}|{ms}[vo{k}]")
    a_labels.append(f"[vo{k}]")
# som original do sleeve nos respiros
for i, s in enumerate(segs):
    if not s["orig"]:
        continue
    ss, spd = s["orig"]
    inputs += ["-ss", str(ss), "-t", str(s["dur"] * spd), "-i", PASTA]
    idx = len([x for x in inputs if x == "-i"]) - 1
    ms = int(starts[i] * 1000)
    fc.append(f"[{idx}:a]atempo={spd},{STEREO},volume=1.6,afade=t=in:d=0.2,afade=t=out:st={s['dur'] - 0.3:.3f}:d=0.3,"
              f"adelay={ms}|{ms}[or{i}]")
    a_labels.append(f"[or{i}]")
for i, s in enumerate(segs):
    if not s["sfx"]:
        continue
    st = starts[i]
    if s["sfx"] == "riser":
        st = starts[i + 1] - 2.1
    if s["sfx"] == "whoosh":
        st = max(0, st - 0.2)
    ms = int(st * 1000)
    fc.append(f"{SFX[s['sfx']]},{STEREO},volume={SFX_VOL},adelay={ms}|{ms}[sf{i}]")
    a_labels.append(f"[sf{i}]")
fc.append(f"anullsrc=r=48000:cl=stereo:d={total:.3f}[base]")
fc.append(f"[base]{''.join(a_labels)}amix=inputs={len(a_labels) + 1}:duration=first:normalize=0,"
          f"alimiter=limit=0.9[a]")

# video e audio em passos separados (no mesmo grafo o ffmpeg acumula buffer e trava)
vid_in = inputs[: 2 * n_vid]
aud_in = inputs[2 * n_vid:]
vfc = [x for x in fc if x.endswith("[v]") or "xfade=" in x]
afc = [x for x in fc if x not in vfc]
def shift(chain):  # reindexa entradas de audio para comecar em 0
    import re
    return re.sub(r"\[(\d+):a\]", lambda m: f"[{int(m.group(1)) - n_vid}:a]", chain)
run(["ffmpeg", "-v", "error", "-y", *vid_in, "-filter_complex", ";".join(vfc), "-map", "[v]",
     "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p", "-profile:v", "high", "-level", "4.2",
     f"{S}/v_only.mp4"])
run(["ffmpeg", "-v", "error", "-y", *aud_in, "-filter_complex", ";".join(shift(x) for x in afc), "-map", "[a]", "-t", f"{total:.3f}",
     "-c:a", "pcm_s16le", f"{S}/a_only.wav"])
run(["ffmpeg", "-v", "error", "-y", "-i", f"{S}/v_only.mp4", "-i", f"{S}/a_only.wav", "-map", "0:v", "-map", "1:a",
     "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", OUT])

with open(f"{S}/timeline.txt", "w") as f:
    for s, st in zip(segs, starts):
        falas = " ".join(f"[{st + o:5.2f}s <- vo {a:.2f}-{b:.2f}]" for o, a, b in s["vo"])
        f.write(f"{st:6.2f}s  {s['name']:12s} {s['dur']:4.2f}s  sfx={s['sfx']}  {falas}\n")
    f.write(f"TOTAL {total:.2f}s\n")
print(open(f"{S}/timeline.txt").read())
