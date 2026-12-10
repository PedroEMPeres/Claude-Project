"""Regras do Booster vs. Boss: transforma a lista de cartas em eventos da luta."""
import re

CRIATURA = {"criatura", "veiculo", "veículo", "criatura-artefato", "creature", "vehicle"}
MAGIA = {"instant", "instantaneo", "instantânea", "instantanea", "sorcery", "feitico", "feitiço"}
PLANESWALKER = {"planeswalker"}
BONUS = {"artefato", "encantamento", "artifact", "enchantment"}
LAND = {"land", "terreno"}
IGNORAR = {"token", "propaganda", "regra", "regras", "ficha", "anuncio", "anúncio"}

CURA_LAND = 3
RARAS = {"rara", "rare", "mitica", "mítica", "mythic"}


def custo_total(custo):
    """Custo de mana total. Aceita número ou texto tipo '2RR', 'XUU' (X conta 0)."""
    if custo is None:
        return 0
    if isinstance(custo, (int, float)):
        return int(custo)
    s = str(custo).upper().replace("{", "").replace("}", "")
    total = 0
    for num in re.findall(r"\d+", s):
        total += int(num)
    total += len(re.findall(r"[WUBRGCS]", s))
    return total


def tipo_de(carta):
    t = str(carta.get("tipo", "")).strip().lower()
    if t in IGNORAR:
        return "ignorar"
    if t in CRIATURA:
        return "criatura"
    if t in MAGIA:
        return "magia"
    if t in PLANESWALKER:
        return "planeswalker"
    if t in BONUS:
        return "bonus"
    if t in LAND:
        return "land"
    raise ValueError(f"Tipo desconhecido na carta {carta.get('nome')!r}: {t!r}")


def calcular(dados):
    """Devolve (eventos, resumo). Cada evento descreve o efeito de uma carta."""
    vida_max = int(dados["boss"]["vida"])
    preco_booster = float(dados["booster"]["preco"])
    vida = vida_max
    dobro = False
    criaturas = 0
    morto = False
    eventos = []
    avisos = []

    cartas = [c for c in dados["cartas"] if tipo_de(c) != "ignorar"]
    cartas.sort(key=lambda c: c.get("_ordem", c["t"]))  # _ordem: posição no vídeo editado
    for i, c in enumerate(cartas):
        raridade = str(c.get("raridade", "")).lower()
        if raridade in RARAS and i != len(cartas) - 1:
            avisos.append(f"A carta rara/mítica {c['nome']!r} não é a última revelada.")

    for c in cartas:
        tipo = tipo_de(c)
        preco = c.get("preco")
        ev = {
            "t": float(c["t"]), "nome": c["nome"], "tipo": tipo, "raridade": str(c.get("raridade", "")).lower(),
            "preco": preco, "surpresa": bool(c.get("surpresa")), "dano": 0, "cura": 0, "dobrado": False, "golpe_duplo": False, "errou": False,
            "ativou_dobro": False, "fatal": False, "sem_efeito": False, "vida_antes": vida,
        }
        if morto:
            ev["sem_efeito"] = True
            ev["vida_depois"] = 0
            eventos.append(ev)
            if tipo == "criatura":
                criaturas += 1
            continue

        if tipo == "criatura":
            poder = c.get("poder", 0)
            if str(poder).strip() == "*":
                poder = criaturas  # criaturas já reveladas antes desta
                ev["poder_estrela"] = True
            poder = int(poder)
            criaturas += 1
            dano = poder
            if c.get("golpe_duplo"):
                dano *= 2
                ev["golpe_duplo"] = True
            if dobro:
                dano *= 2
                ev["dobrado"] = True
                dobro = False  # o bônus é consumido pela próxima criatura
            ev["poder"] = poder
            if dano <= 0:
                ev["errou"] = True
            ev["dano"] = dano
        elif tipo == "magia":
            ev["dano"] = custo_total(c.get("custo_mana"))
            ev["custo"] = ev["dano"]
            if ev["dano"] <= 0:
                ev["errou"] = True
        elif tipo == "planeswalker":
            ev["dano"] = int(c.get("lealdade", 0))
            if ev["dano"] <= 0:
                ev["errou"] = True
        elif tipo == "bonus":
            if not dobro:
                ev["ativou_dobro"] = True
            dobro = True  # dois seguidos não acumulam
        elif tipo == "land":
            ev["cura"] = min(CURA_LAND, vida_max - vida)
            ev["cura_nominal"] = CURA_LAND

        vida = max(0, vida - ev["dano"])
        vida = min(vida_max, vida + ev["cura"])

        if preco is not None and float(preco) > preco_booster:
            ev["fatal"] = True
            vida = 0
        ev["vida_depois"] = vida
        ev["dobro_pendente"] = dobro
        if vida == 0:
            morto = True
        eventos.append(ev)

    total_cartas = sum(float(c.get("preco") or 0) for c in cartas)
    resumo = {
        "vida_max": vida_max,
        "vida_final": vida,
        "venceu": vida == 0,
        "preco_booster": preco_booster,
        "preco_cartas": total_cartas,
        "fatal": any(e["fatal"] for e in eventos),
        "avisos": avisos,
    }
    return eventos, resumo


def descricao(ev):
    """Texto curto do efeito, para o rótulo da carta."""
    if ev["sem_efeito"]:
        return "o boss já caiu"
    t = ev["tipo"]
    if t == "criatura":
        if ev.get("poder_estrela"):
            base = f"poder * = {ev['poder']}"
        else:
            base = f"{ev['poder']} de poder"
        if ev["golpe_duplo"]:
            base += " · golpe duplo"
        if ev["dobrado"]:
            base += " · x2"
        return base
    if t == "magia":
        return f"custo {ev['custo']}"
    if t == "planeswalker":
        return f"lealdade {ev['dano']}"
    if t == "bonus":
        return "próximo ataque x2" if ev["ativou_dobro"] else "x2 já ativo"
    if t == "land":
        return "boss recupera vida"
    return ""
