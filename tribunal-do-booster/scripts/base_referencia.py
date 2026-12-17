"""Passo 3: base de referência (últimos N sets principais lançados há ≥ X meses) e pisos por raridade."""
import json, sys, time, datetime, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from coletar_edhrec_spellbook import edhrec_carta

RAIZ = Path(__file__).resolve().parent.parent
CFG = json.loads((RAIZ / "config.json").read_text())["base_referencia"]
UA = {"User-Agent": "TribunalDoBooster/0.1", "Accept": "application/json"}

def sj(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA)) as r:
        d = json.load(r)
    time.sleep(0.1)
    return d

def sets_base(hoje):
    limite = hoje - datetime.timedelta(days=30 * CFG["idade_minima_meses"])
    sets = [s for s in sj("https://api.scryfall.com/sets")["data"]
            if s["set_type"] in ("expansion", "core") and not s.get("digital")
            and s.get("released_at") and datetime.date.fromisoformat(s["released_at"]) <= limite]
    sets.sort(key=lambda s: s["released_at"], reverse=True)
    return sets[:CFG["sets_principais"]]

def cartas_do_set(code):
    url = f"https://api.scryfall.com/cards/search?q=set:{code}+game:paper+-type:basic+legal:commander&unique=cards"
    out = []
    while url:
        d = sj(url)
        out += [{"nome": c["name"], "raridade": c["rarity"]} for c in d["data"]]
        url = d.get("next_page")
    return out

def percentil(v, p):
    v = sorted(v)
    if not v: return None
    k = (len(v) - 1) * p / 100
    f = int(k); c = min(f + 1, len(v) - 1)
    return v[f] + (v[c] - v[f]) * (k - f)

if __name__ == "__main__":
    hoje = datetime.date.today()
    sets = sets_base(hoje)
    print("Sets da base:", [(s["code"], s["name"], s["released_at"]) for s in sets], flush=True)
    por_rar = {}
    for s in sets:
        cartas = cartas_do_set(s["code"])
        print(s["code"], len(cartas), "cartas", flush=True)
        for i, c in enumerate(cartas, 1):
            e = edhrec_carta(c["nome"])
            if e.get("insercao") is not None:
                por_rar.setdefault(c["raridade"], []).append(e["insercao"])
            if i % 50 == 0: print(f"  {s['code']} {i}/{len(cartas)}", flush=True)
    pisos = {r: {"n": len(v), "piso_filler": percentil(v, CFG["piso_filler_percentil"]),
                 "piso_deck": percentil(v, CFG["piso_deck_percentil"]), "insercoes": sorted(v)}
             for r, v in por_rar.items()}
    base = {"gerado_em": hoje.isoformat(), "sets": [s["code"] for s in sets], "pisos": pisos}
    (RAIZ / "cache" / "base_referencia.json").write_text(json.dumps(base, indent=1))
    for r, p in pisos.items():
        print(r, p["n"], f'filler {p["piso_filler"]*100:.3f}%  deck {p["piso_deck"]*100:.3f}%')
