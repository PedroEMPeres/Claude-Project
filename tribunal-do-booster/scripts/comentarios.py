"""Gera o comentário fixado e uma resposta por carta, a partir do resultado.json."""
import json, sys
sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from renderizar import TRIBO_PT
from pontuar import publico as publico_cores
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
CFG = json.loads((RAIZ / "config.json").read_text())
NOME_SET = {"fra": "Reality Fracture"}
COR_PT = {"W": "brancos", "U": "azuis", "B": "pretos", "R": "vermelhos", "G": "verdes"}

def brl(v): return f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
def pc(v): return f"{v * 100:.2f}%".replace(".", ",")
def milhar(n): return f"{n:,}".replace(",", ".")

def main(pasta):
    pasta = Path(pasta)
    ent = json.loads((pasta / "entrada.json").read_text())
    res = json.loads((pasta / "resultado.json").read_text())
    set_ins = json.loads((RAIZ / "cache" / f"set_{ent['set']}_insercao.json").read_text())
    scry = {}
    for p in (RAIZ / "cache" / "scryfall").glob(f"{ent['set']}_*.json"):
        d = json.loads(p.read_text()); scry[d["name"]] = d; scry[d["name"].split(" // ")[0]] = d
    rot = {k: v["rotulo"] for k, v in CFG["carimbos"].items()}
    cont = {k: sum(r["carimbo"] == k for r in res) for k in ("BULK", "FILLER", "DECK", "GAME_CHANGER")}
    pac = ent["booster"].get("preco")
    if pac and ent["booster"].get("obs_preco"):
        info_preco = f", pacote a {brl(pac)} na Liga"
    elif pac:
        info_preco = f", paguei {brl(pac)}"
    else:
        info_preco = ""
    vid = json.loads((pasta / "video.json").read_text()) if (pasta / "video.json").exists() else {}
    extra_fixado = vid.get("fixado_extra", [])
    placar = " · ".join(f"{v} {rot[k]}" for k, v in cont.items() if v or k in ("DECK",))
    soma = sum(r["preco"] for r in res if r["preco"] is not None)
    L = ["# Comentários: " + pasta.name, "",
         "## Comentário fixado", "", "```",
         f"⚖️ TRIBUNAL DO BOOSTER: {NOME_SET.get(ent['set'], ent['set'].upper())} ({ent['booster']['tipo']}{info_preco})",
         f"Placar: {placar}",
         f"As {len(res)} cartas somam {brl(soma)} no LigaMagic." + (f" Lucro de {brl(soma - pac)} sobre o pacote." if pac and soma > pac else ""),
         *([""] + extra_fixado if extra_fixado else []),
         "",
         "Como sai a nota (0 a 100), só pensando em Commander:",
         "• 40% inserção: em quantos decks a carta entra no EDHREC, comparada com o set e com os últimos 6 sets",
         "• 30% sinergia: presença nos top 100 comandantes + combos no Commander Spellbook",
         "• 30% função: o que ela faz no deck e se faz bem, comparada com a carta referência",
         "• tribo popular dá até +5; preço só desempata quando a nota fica perto do corte",
         "BULK abaixo de 40 · FILLER de 40 a 70 · DECK acima de 70 · GAME CHANGER tem carimbo próprio",
         "",
         "👇 Avaliação de cada carta nas respostas. Discorda de alguma? Responde lá.",
         "```", "", "## Respostas (uma por carta, na ordem do vídeo)", ""]
    for r in res:
        sf = scry[r["nome"]]
        pares = sorted([x for x in set_ins if x["raridade"] == sf["rarity"] and x["insercao"]], key=lambda x: -x["insercao"])
        pos = next((j + 1 for j, x in enumerate(pares) if x["nome"] == r["nome"]), None)
        ci = sf["color_identity"]
        publico = "de todos os decks" if not ci else "dos " + publico_cores(ci)
        linhas = [f"#{r['n']:02d} {r['nome']}{' (foil)' if r['foil'] else ''}: {r['nota']}/100 · {rot[r['carimbo']]}",
                  f"Função: {', '.join(r['funcoes'])}. {r['comparacao']}",
                  f"Dados: {milhar(r['num_decks'])} decks no EDHREC ({pc(r['insercao'])} {publico} possíveis)"
                  + (f", {pos}ª {r['raridade']} mais jogada do set (de {len(pares)})." if pos else ".")]
        extra = []
        tops = r["top100"] + r["top100_via_carta"]
        if tops: extra.append(f"aparece em {len(tops)} dos top 100 comandantes ({', '.join(tops)})")
        if r["melhor_combo"]:
            mc = " + ".join(r["melhor_combo"]["pecas"])
            extra.append(f"combo: {mc}" if r["n_combos"] == 1 else
                         f"{r['n_combos']} combos no Spellbook, quase todos pouco jogados; o mais jogado: {mc}"
                         if r["n_combos"] > 5 else f"{r['n_combos']} combos; o principal: {mc}")
        if r["bonus_tribo"]: extra.append(f"+{r['bonus_tribo']} por tribo ({TRIBO_PT.get(r['tribo'], r['tribo']).lower()})")
        if r["obs_carimbo"]: extra.append(r["obs_carimbo"].replace("desce", "fez cair para " + rot[r["carimbo"]]).replace("sobe", "fez subir para " + rot[r["carimbo"]]))
        if extra: linhas.append("Extra: " + "; ".join(extra) + ".")
        linhas.append(f"Preço: {brl(r['preco'])}.")
        L += [f"**{r['n']}. {r['nome']}**", "", "```", *linhas, "```", ""]
    (pasta / "comentarios.md").write_text("\n".join(L))
    print("\n".join(L))

if __name__ == "__main__":
    main(sys.argv[1])
