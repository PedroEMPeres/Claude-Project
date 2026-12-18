"""Passos 5 e 6: calcula nota, carimbo e motivo de cada carta e gera o relatório."""
import json, sys, math, csv, datetime, bisect
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
CFG = json.loads((RAIZ / "config.json").read_text())
RAR_PT = {"common": "comum", "uncommon": "incomum", "rare": "rara", "mythic": "mítica"}
COR_PT = {"W": "brancos", "U": "azuis", "B": "pretos", "R": "vermelhos", "G": "verdes"}
GUILDA = {"WU": "Azorius", "UB": "Dimir", "BR": "Rakdos", "RG": "Gruul", "GW": "Selesnya",
          "WB": "Orzhov", "UR": "Izzet", "BG": "Golgari", "RW": "Boros", "GU": "Simic"}

def ler(p): return json.loads(Path(p).read_text())

def pct_rank(valores, v):
    valores = sorted(x for x in valores if x is not None)
    if not valores: return None
    return 100 * bisect.bisect_left(valores, v) / len(valores) + 50 * (bisect.bisect_right(valores, v) - bisect.bisect_left(valores, v)) / len(valores)

def comp_absoluto(ins, piso):
    f, d = piso["piso_filler"], piso["piso_deck"]
    if ins >= d: return 100.0
    if ins >= f: return 50 + 50 * (ins - f) / (d - f)
    return 50 * ins / f if f else 0.0

def publico(ci):
    k = "".join(c for c in "WUBRG" if c in ci)
    if len(ci) == 1: return f"decks {COR_PT[ci[0]]}"
    if len(ci) == 0: return "decks"
    for g, nome in GUILDA.items():
        if sorted(g) == sorted(k): return f"decks {nome}"
    return "decks possíveis"

def bonus_tribo(type_line):
    if "Creature" not in type_line or "—" not in type_line: return 0, None
    subtipos = type_line.split("—", 1)[1].split()
    melhor = (0, None)
    for pts, tribos in CFG["tribos"].items():
        for t in subtipos:
            if t in tribos and int(pts) > melhor[0]: melhor = (int(pts), t)
    return min(melhor[0], CFG["bonus_tribo_max"]), melhor[1]

def sinergia(nome, dados, top100):
    S = CFG["sinergia"]
    nomes_top = {c["nome"] for c in top100}
    decks_cmd = {c["nome"]: c["decks"] for c in top100}
    em_pagina = [c["nome"] for c in top100 if nome in c["cartas"] and c["cartas"][nome]["lista"] != "New Cards"]
    # via página da carta: só conta se a carta está em ≥ taxa_min dos decks daquele comandante
    via_carta = [t["nome"] for t in dados["edhrec"].get("top_commanders", [])
                 if t["nome"] in nomes_top and t["nome"] not in em_pagina
                 and (t["decks"] or 0) / decks_cmd[t["nome"]] >= S["taxa_min_comandante"]]
    n = len(em_pagina) + len(via_carta)
    s_cmd = min(100.0, 100 * n / S["comandantes_para_100"])
    pts = []
    for c in dados["spellbook"].get("combos", []):
        w = S["peso_pecas"]["2" if c["n_pecas"] <= 2 else "3" if c["n_pecas"] == 3 else "4+"]
        pop = c.get("popularidade") or 0
        f = S["pop_minima"] if pop <= 0 else min(1.0, 0.3 + math.log10(pop + 1) / 4)
        if any(p in nomes_top for p in c["pecas"] if p != nome): f = min(1.0, f + 0.5)
        pts.append((w * f, c))
    pts.sort(key=lambda x: -x[0])
    soma = sum(p for p, _ in pts[:S["combos_contados"]])
    s_combo = 100 * (1 - math.exp(-soma / S["saturacao"]))
    melhor_combo = pts[0][1] if pts else None
    return {"nota": S["peso_top100"] * s_cmd + S["peso_combos"] * s_combo, "s_cmd": s_cmd, "s_combo": s_combo,
            "top100_pagina": em_pagina, "top100_via_carta": via_carta, "n_combos": len(pts), "melhor_combo": melhor_combo}

def carimbo_por_nota(n):
    if n < 40: return "BULK"
    if n <= 70: return "FILLER"
    return "DECK"

def desempate(nota, preco):
    D = CFG["desempate_preco"]
    for corte, abaixo, acima in ((40, "BULK", "FILLER"), (70, "FILLER", "DECK")):
        if abs(nota - corte) <= D["margem"] and preco is not None:
            base = carimbo_por_nota(nota)
            if preco >= D["alto_brl"] and base != acima: return acima, f"preço alto (R$ {preco:.2f}) sobe".replace(".", ",")
            if preco <= D["baixo_brl"] and base != abaixo: return abaixo, f"preço baixo (R$ {preco:.2f}) desce".replace(".", ",")
    return carimbo_por_nota(nota), None

def main(pasta):
    pasta = Path(pasta)
    entrada, dados = ler(pasta / "entrada.json"), ler(pasta / "dados.json")
    precos, analise = ler(pasta / "precos.json")["cartas"], ler(pasta / "analise_funcao.json")
    motivos_manuais = ler(pasta / "motivos.json") if (pasta / "motivos.json").exists() else {}
    base = ler(RAIZ / "cache" / "base_referencia.json")
    set_ins = ler(RAIZ / "cache" / f"set_{entrada['set']}_insercao.json")
    top100 = ler(RAIZ / "cache" / "top100_commanders.json")
    hoje = datetime.date.today()
    scry = [ler(p) for p in (RAIZ / "cache" / "scryfall").glob(f"{entrada['set']}_*.json")]
    res = []
    for c in entrada["cartas"]:
        nome = c["nome"]
        sf = next(d for d in scry if d["name"] == nome or d["name"].split(" // ")[0] == nome)
        if any(t in sf["type_line"] for t in ("Basic Land", "Token")): continue
        e, a = dados[nome]["edhrec"], analise[nome]
        rar = sf["rarity"]
        ins = e.get("insercao") or 0.0
        dias = (hoje - datetime.date.fromisoformat(sf["released_at"])).days
        prelim = dias < CFG["preliminar"]["dias_desde_lancamento"] or (e.get("potential_decks") or 0) < CFG["preliminar"]["decks_possiveis_min"]
        pares = [x["insercao"] for x in set_ins if x["raridade"] == rar]
        rel = pct_rank(pares, ins) or 0.0
        piso = base["pisos"][rar]
        ab = comp_absoluto(ins, piso)
        s_ins = 0.5 * rel + 0.5 * ab
        sin = sinergia(nome, dados[nome], top100)
        vf = max(CFG["valor_funcao"][f] for f in a["funcoes"])
        s_fun = 0.5 * vf + 0.5 * a["eficiencia"]
        W = CFG["pesos"]["preliminar" if prelim else "normal"]
        tb, tribo = bonus_tribo(sf["type_line"])
        nota = max(0.0, min(100.0, W["insercao"] * s_ins + W["sinergia"] * sin["nota"] + W["funcao"] * s_fun + tb))
        preco = precos.get(nome)
        if sf.get("game_changer"):
            carimbo, obs = "GAME_CHANGER", "lista oficial de Game Changers"
        else:
            carimbo, obs = desempate(nota, preco)
        # motivo automático (até 6 palavras); pode ser sobrescrito em motivos.json
        if sin["top100_pagina"] or sin["top100_via_carta"]:
            auto = f"em {len(sin['top100_pagina']) + len(sin['top100_via_carta'])} dos top 100 comandantes"
        elif e.get("top_commanders") and e["top_commanders"][0]["decks"] and ins and rel >= 80:
            auto = f"{e['top_commanders'][0]['decks']} decks de {e['top_commanders'][0]['nome'].split(',')[0]}"
        else:
            auto = f"em {ins*100:.1f}% dos {publico(sf['color_identity'])}".replace(".", ",")
        res.append({"n": len(res) + 1, "t": c["t"], "nome": nome, "foil": bool(c.get("foil")), "numero": c.get("numero", sf["collector_number"]), "versao": c.get("versao"),
                    "raridade": RAR_PT[rar], "funcoes": a["funcoes"], "tribo": tribo, "bonus_tribo": tb,
                    "insercao": ins, "num_decks": e.get("num_decks"), "potential_decks": e.get("potential_decks"),
                    "percentil_set": rel, "n_pares": len(pares), "piso_filler": piso["piso_filler"], "piso_deck": piso["piso_deck"],
                    "comp_absoluto": ab, "s_insercao": s_ins, "s_sinergia": sin["nota"], "s_cmd": sin["s_cmd"], "s_combo": sin["s_combo"],
                    "top100": sin["top100_pagina"], "top100_via_carta": sin["top100_via_carta"],
                    "top_commanders": [t["nome"] for t in e.get("top_commanders", [])[:3]],
                    "n_combos": sin["n_combos"], "melhor_combo": sin["melhor_combo"],
                    "s_funcao": s_fun, "eficiencia": a["eficiencia"], "referencia": a["referencia"], "comparacao": a["comparacao"],
                    "pesos": W, "preliminar": prelim, "nota": round(nota), "nota_exata": nota, "preco": preco,
                    "carimbo": carimbo, "obs_carimbo": obs, "motivo": motivos_manuais.get(nome, auto)})
    (pasta / "resultado.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
    gerar_relatorio(pasta, entrada, base, res)
    return res

def milhar(n): return f"{n:,}".replace(",", ".")

def pc(x, casas=2): return f"{x*100:.{casas}f}%".replace(".", ",")

def gerar_relatorio(pasta, entrada, base, res):
    rot = {k: v["rotulo"] for k, v in CFG["carimbos"].items()}
    cont = {k: sum(r["carimbo"] == k for r in res) for k in ("BULK", "FILLER", "DECK", "GAME_CHANGER")}
    placar = " · ".join(f"{v} {rot[k]}" for k, v in cont.items() if v)
    L = [f"# {CFG['formato']}: {entrada['set'].upper()} #{int(pasta.name.split('-')[-1])}, relatório", "",
         f"Placar: **{placar}**", "",
         f"Base de referência: sets {', '.join(s.upper() for s in base['sets'])} (gerada em {base['gerado_em']}).", "",
         "| # | t | Carta | Rar. | Função | Nota | Carimbo | Motivo na tela |", "|---|---|---|---|---|---|---|---|"]
    for r in res:
        cimbo = rot[r["carimbo"]] + (f" ({r['obs_carimbo']})" if r["obs_carimbo"] else "")
        L.append(f"| {r['n']} | {r['t']:.2f}s | {r['nome']}{' ✨' if r['foil'] else ''} | {r['raridade']} | {', '.join(r['funcoes'])} | "
                 f"**{r['nota']}** | {cimbo} | {r['motivo'] if r['carimbo'] in ('FILLER','DECK','GAME_CHANGER') else '—'} |")
    L += ["", "Pesos: inserção 40% · sinergia/combos 30% · função 30% (preliminar: 20/40/40) + tribo até +5.", ""]
    for r in res:
        L += [f"## {r['n']}. {r['nome']}: {r['nota']} → {rot[r['carimbo']]}", "",
              f"- **Notas por critério:** inserção {r['s_insercao']:.0f} · sinergia {r['s_sinergia']:.0f} · função {r['s_funcao']:.0f}"
              + (f" · tribo +{r['bonus_tribo']} ({r['tribo']})" if r['bonus_tribo'] else "") + f" → {r['nota_exata']:.1f}",
              f"- **Inserção:** {milhar(r['num_decks'])} de {milhar(r['potential_decks'])} decks possíveis = {pc(r['insercao'])}",
              f"  - percentil no set ({r['raridade']}, {r['n_pares']} cartas): {r['percentil_set']:.0f}",
              f"  - piso FILLER {pc(r['piso_filler'])} · piso DECK {pc(r['piso_deck'])} → componente absoluto {r['comp_absoluto']:.0f}",
              f"- **Top 100 comandantes:** {', '.join(r['top100']) or 'nenhum'}"
              f"{' (via página da carta: ' + ', '.join(r['top100_via_carta']) + ')' if r['top100_via_carta'] else ''}",
              f"  - comandantes onde mais aparece: {', '.join(r['top_commanders']) or '—'}",
              f"- **Combos (Commander Spellbook):** {r['n_combos']}"
              + (f"; melhor: {' + '.join(r['melhor_combo']['pecas'])} ({r['melhor_combo']['n_pecas']} peças, popularidade {r['melhor_combo']['popularidade'] or 0})" if r['melhor_combo'] else ""),
              f"- **Função:** {', '.join(r['funcoes'])} · eficiência {r['eficiencia']} contra **{r['referencia']}**",
              f"  - {r['comparacao']}",
              f"- **Preço:** R$ {r['preco']:.2f}".replace(".", ",") + (f" · {r['obs_carimbo']}" if r['obs_carimbo'] else ""),
              f"- **Motivo na tela:** {r['motivo']}" + ("" if r['carimbo'] in ('FILLER','DECK','GAME_CHANGER') else " (BULK não mostra motivo)"),
              ] + (["- ⚠️ **Dado preliminar**"] if r["preliminar"] else []) + [""]
    (pasta / "relatorio.md").write_text("\n".join(L))
    with open(pasta / "relatorio.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["n", "t", "carta", "foil", "raridade", "funcoes", "nota", "carimbo", "insercao_%", "percentil_set", "s_insercao",
                    "s_sinergia", "s_funcao", "bonus_tribo", "preco_brl", "referencia", "motivo", "preliminar"])
        for r in res:
            w.writerow([r["n"], r["t"], r["nome"], r["foil"], r["raridade"], "/".join(r["funcoes"]), r["nota"], r["carimbo"],
                        round(r["insercao"] * 100, 3), round(r["percentil_set"]), round(r["s_insercao"]), round(r["s_sinergia"]),
                        round(r["s_funcao"]), r["bonus_tribo"], r["preco"], r["referencia"], r["motivo"], r["preliminar"]])

if __name__ == "__main__":
    for r in main(sys.argv[1]):
        print(f"{r['n']:2} {r['nome']:30} {r['nota']:3} {r['carimbo']:7} ins {r['s_insercao']:5.1f} sin {r['s_sinergia']:5.1f} fun {r['s_funcao']:5.1f} tb {r['bonus_tribo']} | {r['motivo']}")
