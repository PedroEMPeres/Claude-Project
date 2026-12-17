"""Percentil no set (mesma raridade) e presença nos top 100 comandantes do EDHREC."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from coletar_edhrec_spellbook import edhrec_carta, get_json, slug
from base_referencia import cartas_do_set

RAIZ = Path(__file__).resolve().parent.parent

def insercao_do_set(code):
    arq = RAIZ / "cache" / f"set_{code}_insercao.json"
    if arq.exists():
        return json.loads(arq.read_text())
    out = []
    for i, c in enumerate(cartas_do_set(code), 1):
        e = edhrec_carta(c["nome"])
        out.append({**c, "insercao": e.get("insercao"), "potential_decks": e.get("potential_decks")})
        if i % 50 == 0: print(f"  {code} {i}", flush=True)
    arq.write_text(json.dumps(out, ensure_ascii=False, indent=0))
    return out

def top100():
    arq = RAIZ / "cache" / "top100_commanders.json"
    if arq.exists():
        return json.loads(arq.read_text())
    d = get_json("https://json.edhrec.com/pages/commanders/year.json", RAIZ / "cache/edhrec/commanders_year.json")
    lista = d["container"]["json_dict"]["cardlists"][0]["cardviews"][:100]
    out = []
    for x in lista:
        s = x["url"].rsplit("/", 1)[-1]
        p = get_json(f"https://json.edhrec.com/pages/commanders/{s}.json", RAIZ / "cache/edhrec/commanders" / f"{s}.json")
        cartas = {}
        for cl in p.get("container", {}).get("json_dict", {}).get("cardlists", []):
            for cv in cl.get("cardviews", []):
                cartas[cv["name"]] = {"lista": cl.get("header"), "synergy": cv.get("synergy"),
                                      "inclusion": cv.get("inclusion"), "potential": cv.get("potential_decks")}
        out.append({"nome": x["name"], "decks": x.get("num_decks"), "cartas": cartas})
    arq.write_text(json.dumps(out, ensure_ascii=False))
    return out

if __name__ == "__main__":
    s = insercao_do_set(sys.argv[1] if len(sys.argv) > 1 else "fra")
    print("set:", len(s), "cartas")
    t = top100()
    print("top100:", len(t), "comandantes,", sum(len(c["cartas"]) for c in t), "entradas")
