# Calcula os cues (início de cada cena) a partir das palavras transcritas.
# Uso: python3 align.py ID  -> imprime "0,3.21,..."
import json, sys, unicodedata, re, difflib
ANCHORS = {
 "C1": ["", "a sigla", "presentes em", "o apelido", "o resultado eles", "alguns pfas", "agora pesquisadores", "resultado mais", "ainda e caro", "as fontes"],
 "C5": ["", "o telescopio", "nos sete a", "ela se explica", "ou seja a", "os cientistas", "e ai voce acha", "as fontes"],
 "T1": ["", "e pode vir", "a carta no", "o gavin", "e tem quem", "e voce", "as fontes"],
 "T2": ["", "a play booster", "segundo o", "e a collector", "pra quem joga", "e ai hora", "as fontes"],
 "T4": ["", "esse 210", "antes do lancamento", "e as cartas", "e o mark", "agora a proxima", "tres motivos", "2 nao e", "tres star", "mas calma", "e voce qual", "as fontes"],
 "C6": ["", "a denuncia saiu", "168 desses", "quem levantou", "num artigo da", "e tudo comecou", "mas atencao", "e existe outra", "em muitos dados", "mas benford", "ciencia se corrige"],
 "T5": ["", "a wizards disbaniu", "e o proprio anuncio", "o argumento", "e aristic", "na lista de", "e sairam quatro", "os game changers tambem", "e os brackets mudaram", "no bracket 3", "o bracket 4", "e ai o"],
 "T6": ["", "ele custa oito", "e um 7x7", "e tem a", "no commander a", "por isso ele", "agora as interacoes", "com sneak attack", "e se tentarem", "hoje ele e", "a propria wizards"],
 "T7": ["", "ela custa 7", "quando entra para", "em uma mesa", "ela foi banida", "e as interacoes", "e um detalhe", "ela tambem e", "e ai ela"],
 "C7": ["", "set e a", "os cachalotes conversam", "para gravar", "e muitas vezes", "em 2024", "depois os", "e os drones", "mas atencao", "as fontes"],
 "T8": ["", "no mercado americano", "e no brasil", "mas ele nao", "nos brackets 1", "e voce"],
 "T3": ["", "no modern", "o motivo foi", "no pioneer", "com o meta", "qual deck", "as fontes"],
}
norm = lambda s: re.sub(r"[^a-z0-9 ]", "", unicodedata.normalize("NFKD", s.lower()).encode("ascii", "ignore").decode())
vid = sys.argv[1]
words = [w for w in json.load(open(f"audio/{vid}.words.json")) if norm(w["w"])]
toks = [norm(w["w"]) for w in words]
cues, cur = [0.0], 0
for a in ANCHORS[vid][1:]:
    at = a.split(); best = None
    for i in range(cur, len(toks) - len(at) + 1):
        sc = sum(difflib.SequenceMatcher(None, x, y).ratio() for x, y in zip(at, toks[i:i+len(at)])) / len(at)
        if sc >= 0.8: best = i; break
    if best is None: sys.exit(f"âncora não encontrada: {a}")
    cues.append(round(max(0, words[best]["s"] - 0.12), 2)); cur = best + 1
print(",".join(map(str, cues)))
