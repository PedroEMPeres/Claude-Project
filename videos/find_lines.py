# Uso: python3 find_lines.py arquivo.tsv "frase1" "frase2" ...  -> bbox (x,y,w,h) das linhas do OCR que contêm cada frase
import csv, sys
rows = list(csv.DictReader(open(sys.argv[1], encoding='utf-8', errors='ignore'), delimiter='\t', quoting=csv.QUOTE_NONE))
lines = {}
for r in rows:
    if r['level'] != '5' or not r['text'].strip(): continue
    k = (r['page_num'], r['block_num'], r['par_num'], r['line_num'])
    L = lines.setdefault(k, {'t': [], 'x0': 10**9, 'y0': 10**9, 'x1': 0, 'y1': 0})
    x, y, w, h = int(r['left']), int(r['top']), int(r['width']), int(r['height'])
    L['t'].append(r['text']); L['x0'] = min(L['x0'], x); L['y0'] = min(L['y0'], y); L['x1'] = max(L['x1'], x + w); L['y1'] = max(L['y1'], y + h)
L = sorted(lines.values(), key=lambda l: l['y0'])
for ph in sys.argv[2:]:
    for l in L:
        txt = ' '.join(l['t'])
        if ph.lower() in txt.lower():
            print(f"{ph!r}: x={l['x0']} y={l['y0']} w={l['x1']-l['x0']} h={l['y1']-l['y0']} | {txt[:90]}")
