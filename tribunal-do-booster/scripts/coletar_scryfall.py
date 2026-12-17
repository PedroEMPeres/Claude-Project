"""Passo 2 (parte Scryfall): baixa e guarda em cache os dados de cada carta do booster."""
import json, sys, time, re, urllib.request, urllib.parse
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
CACHE = RAIZ / "cache" / "scryfall"
UA = {"User-Agent": "TribunalDoBooster/0.1", "Accept": "application/json"}

def slug(nome):
    return re.sub(r"[^a-z0-9]+", "-", nome.lower()).strip("-")

def carta(nome, set_code):
    arq = CACHE / f"{set_code}_{slug(nome)}.json"
    if arq.exists():
        return json.loads(arq.read_text())
    q = urllib.parse.urlencode({"exact": nome, "set": set_code})
    req = urllib.request.Request(f"https://api.scryfall.com/cards/named?{q}", headers=UA)
    with urllib.request.urlopen(req) as r:
        dados = json.load(r)
    arq.write_text(json.dumps(dados, ensure_ascii=False, indent=1))
    time.sleep(0.1)
    return dados

if __name__ == "__main__":
    entrada = json.loads(Path(sys.argv[1]).read_text())
    CACHE.mkdir(parents=True, exist_ok=True)
    for i, c in enumerate(entrada["cartas"], 1):
        d = carta(c["nome"], entrada["set"])
        print(i, d["name"], d["collector_number"], d["rarity"], "foil" if c.get("foil") else "",
              "| GC" if d.get("game_changer") else "", "| edhrec_rank", d.get("edhrec_rank"))
