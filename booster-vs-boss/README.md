# Booster vs. Boss

Editor automático dos vídeos de abertura de booster (regras no `.md` do formato).

```
python3 engine/render.py videos/01/dados.json            # gera videos/01/saida.mp4 + relatorio.txt
python3 engine/render.py videos/01/dados.json --frames 6,28.5   # só PNGs de conferência
```

- `engine/logic.py`: regras (dano, cura, x2, poder *, golpe fatal, boss morto).
- `engine/render.py`: overlay (barra de vida, números, textos, placar), cortes/velocidade da gravação, câmera lenta no golpe fatal e mixagem.
- `engine/audio.py`: efeitos e música de luta sintetizados (sem direitos autorais).
- `videos/NN/dados.json`: cartas na ordem, com o segundo em que aparecem **na gravação original**; `cortes` define os trechos usados e a velocidade de cada um.
