"""Passo 2 (EDHREC + Commander Spellbook): cache local, 1 requisição por segundo."""
import json, sys, time, re, unicodedata, urllib.request, urllib.parse
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
UA = {"User-Agent": "TribunalDoBooster/0.1", "Accept": "application/json"}

def slug(nome):
    nome = unicodedata.normalize("NFKD", nome.split(" // ")[0]).encode("ascii", "ignore").decode()
    nome = nome.lower().replace("'", "").replace(",", "")
    return re.sub(r"[^a-z0-9]+", "-", nome).strip("-")

def get_json(url, arq):
    if arq.exists():
        return json.loads(arq.read_text())
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            dados = json.load(r)
    except Exception as e:
        dados = {"_erro": str(e)}
    arq.parent.mkdir(parents=True, exist_ok=True)
    arq.write_text(json.dumps(dados, ensure_ascii=False))
    time.sleep(1.0)
    return dados

def edhrec_carta(nome):
    s = slug(nome)
    d = get_json(f"https://json.edhrec.com/pages/cards/{s}.json", RAIZ / "cache/edhrec/cards" / f"{s}.json")
    if "_erro" in d:
        return {"erro": d["_erro"]}
    jd = d.get("container", {}).get("json_dict", {})
    c = jd.get("card", {})
    listas = {cl.get("header"): cl.get("cardviews", []) for cl in jd.get("cardlists", [])}
    return {
        "num_decks": c.get("num_decks"),
        "potential_decks": c.get("potential_decks"),
        "insercao": (c["num_decks"] / c["potential_decks"]) if c.get("potential_decks") else None,
        "top_commanders": [{"nome": x.get("name"), "decks": x.get("num_decks")} for x in listas.get("Top Commanders", [])],
    }

def spellbook(nome):
    q = urllib.parse.urlencode({"q": f'card:"{nome}"', "limit": 100})
    d = get_json(f"https://backend.commanderspellbook.com/variants/?{q}", RAIZ / "cache/spellbook" / f"{slug(nome)}.json")
    if "_erro" in d:
        return {"erro": d["_erro"]}
    combos = []
    for v in d.get("results", []):
        pecas = [u["card"]["name"] for u in v.get("uses", [])]
        combos.append({"id": v.get("id"), "pecas": pecas, "n_pecas": len(pecas) + len(v.get("requires", [])),
                       "popularidade": v.get("popularity"), "produz": [p["feature"]["name"] for p in v.get("produces", [])][:4]})
    return {"total": d.get("count") or len(combos), "combos": combos}

if __name__ == "__main__":
    entrada = json.loads(Path(sys.argv[1]).read_text())
    saida = {}
    for c in entrada["cartas"]:
        e, s = edhrec_carta(c["nome"]), spellbook(c["nome"])
        saida[c["nome"]] = {"edhrec": e, "spellbook": s}
        ins = e.get("insercao")
        print(f'{c["nome"]:32} decks {e.get("num_decks")}/{e.get("potential_decks")} '
              f'ins {ins*100 if ins else 0:.2f}% | top cmd: {[t["nome"] for t in e.get("top_commanders", [])[:2]]} | combos {s.get("total")}')
    Path(sys.argv[1]).with_name("dados.json").write_text(json.dumps(saida, ensure_ascii=False, indent=1))
