# Tribunal do Booster: carimbo de avaliação para cartas de Magic (Commander)

> Documento de referência para os próximos boosters. Atualizado em 18/12/2026, depois do primeiro vídeo (Reality Fracture, FRA #1).
> Antes se chamava "Veredito do Booster". Só o nome mudou: regras, carimbos e textos continuam os mesmos.
> O projeto fica em `tribunal-do-booster/` no repositório `PedroEMPeres/Claude-Project`.

## Resumo

Reel vertical de abertura de booster. Cada carta revelada recebe:

1. uma etiqueta com a **função** dela no deck (ramp, remoção, compra etc.);
2. uma **nota de 0 a 100**;
3. um **carimbo animado** com o veredito: **BULK**, **FILLER**, **DECK** ou, raramente, **GAME CHANGER**.

A nota vem de dados reais de Commander (EDHREC, Scryfall, Commander Spellbook), não de opinião. O vídeo termina com o placar do booster, a pergunta "Concorda com o veredito?", a chamada para o comentário fixado e o CTA para seguir o canal.

Foco: **só Commander**.

---

## Os carimbos

| Carimbo | Cor | Quando |
|---|---|---|
| **BULK** | Cinza `#8a8a8a` | Nota abaixo de 40 |
| **FILLER** | Amarelo `#f2c230` | Nota de 40 a 70 |
| **DECK** | Verde `#2fbf5b` | Nota acima de 70 |
| **GAME CHANGER** | Dourado holográfico | Carta da lista oficial de Game Changers, seja qual for a nota |

Nomes, cores, cortes e pesos ficam em `config.json`, não no código.

---

## Critérios e nota

| Critério | Peso | Fonte |
|---|---|---|
| Inserção em decks | 40% | EDHREC |
| Sinergia com top 100 comandantes e combos | 30% | EDHREC + Commander Spellbook |
| Função e eficiência contra a carta de referência | 30% | Scryfall (texto) + análise |
| Tribo popular | bônus de até +5 | Scryfall (tipo da criatura) |
| Preço | só desempate | LigaMagic (o Pedro informa) |

Carta com menos de 60 dias de lançada ou com menos de 1.000 decks possíveis vira **dado preliminar**: pesos 20/40/40 e aviso no relatório.

### 1. Inserção (40%)

- Inserção = `num_decks ÷ potential_decks` da página da carta no EDHREC.
- Metade da nota vem do **percentil no set** (mesma raridade); a outra metade, do **piso absoluto**: vale 100 no piso DECK ou acima, 50 no piso FILLER e é linear entre esses pontos.
- **Base de referência:** os últimos 6 sets do tipo `expansion`/`core` lançados há pelo menos 3 meses (inclui Universes Beyond). Piso DECK = p75, piso FILLER = p40, por raridade. Fica salva em `cache/base_referencia.json`; refazer a cada set novo (cerca de 25 min, a 1 requisição por segundo).
- Base atual (gerada em 17/12/2026 com HOB, MSH, SOS, TMT, ECL e TLA, 1.455 cartas):

| Raridade | Piso FILLER | Piso DECK |
|---|---|---|
| Comum | 0,154% | 0,439% |
| Incomum | 0,223% | 0,616% |
| Rara | 0,590% | 1,500% |
| Mítica | 0,689% | 1,568% |

### 2. Sinergia (30%): 60% top 100 comandantes + 40% combos

- **Top 100 comandantes:** lista "Past 2 Years" do EDHREC. Um comandante conta se:
  - a carta aparece numa lista de recomendação da página dele, **sem contar a seção "New Cards"** (ela não é recomendação e só gerava ruído); ou
  - a página da carta mostra que ela está em **pelo menos 1% dos decks daquele comandante**. Sem esse corte, qualquer carta aparecia em Edgar Markov com 10 decks.
  - 10 comandantes = nota 100.
- **Combos (Spellbook):** cada combo pesa pelo número de peças (2 peças = 1,0; 3 = 0,6; 4 ou mais = 0,25) multiplicado pela **popularidade** (combo com popularidade 0 vale 0,05). Se outra peça for comandante do top 100, soma +0,5. Contam só os 10 melhores combos, com saturação. Motivo da regra: o Ruric Thar tinha mais de 100 combos, quase todos com popularidade 0.
- Na prática, cartas de set novo ficam com sinergia perto de zero, porque os top 100 acumulam decks de 2 anos.

### 3. Função e eficiência (30%)

- Nota da função = 50% do valor da função + 50% da eficiência contra a carta de referência.
- Valores das funções: ramp, compra e remoção = 80; board wipe e tutor = 85; counter = 65; recursão e proteção = 60; tokens, finalizador e land utilitária = 55; outra = 20.
- A análise (funções, eficiência de 0 a 100, carta de referência e comparação) fica em `boosters/<booster>/analise_funcao.json`. A Claude escreve, o Pedro revisa.
- A comparação com a referência vai para o relatório e para os comentários, nunca para a tela do vídeo.

### 4. Tribo (bônus)

Tiers na config: +5 (Dragon, Elf, Zombie, Vampire, Goblin, Angel, Merfolk, Sliver, Dinosaur), +3 (Wizard, Cat, Knight, Spirit, Faerie, Rat, Squirrel, Dog, Elemental, Pirate), +1 (Human, Soldier, Warrior, Cleric, Rogue). No vídeo aparece só uma etiqueta discreta em português (ELFO, MAGO, HUMANO...).

### 5. Preço (desempate)

Só decide quando a nota fica a até 3 pontos de um corte (37–43 ou 67–73): preço de R$ 15 ou mais sobe um carimbo, R$ 1 ou menos desce. Na prática, quase toda comum e incomum fica abaixo de R$ 1, então desce.

### Regras gerais

- Game Changer: campo `game_changer` do Scryfall (ele existe e funciona).
- Lands básicas, tokens, cards de marcador/propaganda e cartas de regras não são julgados.
- Raridade é a do Scryfall. Exemplo: a land do FRA vem impressa com "L" (espaço de land), mas é comum no Scryfall.
- Foil: confirmar pela estrela (★) no rodapé, ao lado do código do set, e pelo brilho holográfico.

---

## Fontes de dados (campos confirmados em dez/2026)

**Rede:** a sessão precisa liberar `json.edhrec.com` e `backend.commanderspellbook.com`. O Scryfall já está liberado. Tudo vai para cache local.

### Scryfall
- `GET https://api.scryfall.com/cards/named?exact=<nome>&set=<codigo>`
- Busca do set: `q=set:<codigo>+game:paper+-type:basic+legal:commander&unique=cards`
- Campos usados: `name`, `collector_number`, `rarity`, `type_line`, `oracle_text`, `color_identity`, `released_at`, `game_changer`, `edhrec_rank`.
- Pausa de 100 ms entre chamadas e `User-Agent: TribunalDoBooster/0.1`.

### EDHREC (não oficial, 1 requisição por segundo)
- Carta: `https://json.edhrec.com/pages/cards/<slug>.json`. Slug: minúsculo, sem apóstrofo e vírgula, espaço vira hífen (ex.: `sphinxs-approach`).
  - `container.json_dict.card.num_decks` e `.potential_decks` → inserção
  - `container.json_dict.cardlists[]` com `header` e `cardviews[]` (`name`, `num_decks`); a lista "Top Commanders" mostra onde a carta mais aparece
- Top 100 comandantes: `https://json.edhrec.com/pages/commanders/year.json` → `cardlists[0]` ("Past 2 Years"), com `name`, `num_decks` e `url`.
- Página de comandante: `https://json.edhrec.com/pages/commanders/<slug>.json`.

### Commander Spellbook
- `GET https://backend.commanderspellbook.com/variants/?q=card:"<nome>"&limit=100`
- `count` vem nulo: contar `len(results)`. Cada resultado tem `uses[].card.name`, `requires`, `popularity` e `produces[].feature.name`.

### LigaMagic
- **Nunca fazer scraping.** O Pedro pesquisa e responde no chat.

---

## Fluxo de trabalho

Comandos rodados de dentro de `tribunal-do-booster/`. Cada booster tem sua pasta em `boosters/<set>-<nn>/`.

1. **Entrada.** O Pedro manda o vídeo (às vezes só o vídeo). A Claude identifica as cartas e os tempos olhando quadros a 4 por segundo, confirma no Scryfall e grava `entrada.json` (set, booster com preço, caminho do vídeo, cartas com `t` e `foil`). O card de marcadores fica de fora.
2. **Coleta.** `python3 scripts/coletar_scryfall.py boosters/X/entrada.json`, depois `python3 scripts/coletar_edhrec_spellbook.py boosters/X/entrada.json` (gera `dados.json`).
3. **Base e set.** Se a base estiver velha: `python3 scripts/base_referencia.py`. Depois `python3 scripts/coletar_set_e_top100.py <set>`. Os dois rodam em segundo plano.
4. **Lista para preço (PARAR AQUI).** Mandar no chat a lista numerada com nome, número de coleção, raridade e foil, e pedir também o preço pago no booster. Esperar a resposta, que vai para `precos.json`.
5. **Notas.** Escrever `analise_funcao.json` e `motivos.json`, depois rodar `python3 scripts/pontuar.py boosters/X`. Isso gera `resultado.json`, `relatorio.md` e `relatorio.csv`.
6. **Relatório.** Mandar para o Pedro e esperar aprovação. Ele pode ajustar notas ou motivos.
7. **Vídeo.** Depois de aprovar: `python3 scripts/renderizar.py boosters/X` (use `--preview t1,t2,...` para tirar quadros soltos). Também rodar `python3 scripts/comentarios.py boosters/X` para gerar `comentarios.md`.
8. **Validação.** Conferir 2 ou 3 cartas no EDHREC ao vivo; confirmar que nenhuma básica ou token foi julgado; ver o vídeo inteiro a 1 quadro por segundo em tamanho de celular; checar o volume (cerca de -15 LUFS) e se vídeo e áudio têm a mesma duração.

Motivo na tela (até 6 palavras, só para FILLER, DECK e GC): preferir dado concreto. Exemplos que funcionaram: "5ª mítica mais jogada do set", "1.919 decks de Aerid Konstrari", "compra 2 instantânea, 6 mil decks". Evitar porcentagem bruta: "0,5% dos decks" passa uma ideia ruim.

---

## Vídeo (como ficou aprovado)

### Formato e layout
- 1080x1920, 30 fps, H.264 + AAC, cerca de 43 s para 14 cartas.
- Na gravação a carta fica na metade de baixo (y ≈ 980–1780); a metade de cima fica livre.
- Todos os textos ficam na faixa de cima, com um gradiente escuro atrás: cabeçalho "TRIBUNAL DO BOOSTER" + "05/14", nota grande, carimbo ao lado da nota, motivo, nome da carta com etiquetas (tribo/foil) e etiquetas de função **logo acima da carta**. Não embaixo dela, porque a faixa de baixo é coberta pela interface dos reels.
- O carimbo nunca cobre a carta.
- Fontes: Anton (nota, carimbos, títulos) e Inter ExtraBold (textos), com contorno preto.

### Edição: gravação contínua, sem cortes ⚠️
- **Nada de jump cut nem quadro congelado.** Na versão 1 isso deu sensação de "internet lenta". Agora a gravação roda do início ao fim e **só a velocidade muda**, com rampas suaves de 0,25 s:
  - booster na mão (0–2,4 s) a 1x, abertura do pacote a 4x;
  - carta na mão: velocidade escolhida (entre 0,6x e 4x) para a cena caber no ritmo do carimbo;
  - troca de carta: 2,5x;
  - final: a gravação continua desfocada atrás do placar.
- **Janelas calmas:** para cada carta, o fim do trecho sem movimento é medido pela diferença entre quadros e salvo em `entrada.json` → `janelas`. A troca acelerada começa depois dele.
- Zoom leve de 3% em forma de seno dentro de cada cena (começa e termina em 1,0, então não salta) e tremida curta quando o carimbo bate.

### Sequência de cada carta
Nome, etiquetas e função entram → a nota sobe de 0 até o valor → o carimbo bate (som + tremida) → o motivo aparece (FILLER/DECK). Ritmo-alvo: BULK 1,7 s; FILLER 3,3 s; DECK 4,3 s (pausa de 1 s antes da nota); GAME CHANGER 5,5 s. Quando a gravação não dá esse tempo, as marcações se comprimem.

### Abertura
- **Malhete animado** (desenho vetorial próprio, madeira com faixas douradas) ao lado do título "TRIBUNAL / DO BOOSTER": levanta, bate no bloco em 0,52 s, junto com o som, quica, solta linhas de impacto e faz o título tremer.
- Narração em 0,75 s: "Cada carta vai ser julgada. Quantas vão pro deck?", com o mesmo texto na tela.

### Final
- "VEREDITO" + o malhete batendo de novo, placar com número e carimbo de cada tipo, "Concorda com o veredito?", "Avaliação carta por carta 📌 no comentário fixado" e o **botão de CTA "+ SEGUE PRO PRÓXIMO JULGAMENTO"** pulsando.
- Tudo sincronizado com os tempos das palavras da narração (`audio.json` → `marcas_final`).
- Narração final: "Dez bulk, quatro filler. Concorda com o veredito? A avaliação de cada carta tá no comentário fixado. Segue aí pro próximo julgamento." Os números mudam a cada booster, então essa narração precisa ser gerada de novo.

### Áudio (o Pedro aprovou: "efeito sonoro ótimo, música perfeita")
- Tudo do ElevenLabs, salvo em `assets/audio/` e **reaproveitável** (não gastar créditos de novo):
  - música de fundo: `musica_a.mp3` (lo-fi com pizzicato, clima de tribunal; entra a partir de 2 s, abaixa sob a narração e faz fade no fim);
  - carimbo BULK: `bulk_a.mp3`; carimbo FILLER: `filler_b.mp3` (cortar 0,24 s de silêncio no início); malhete: `gavel_a.mp3`.
- Narração: voz **Pedro II** (`voice_id Pa40KjZXyAZdQ3WswktB`), modelo `eleven_v4`, com as marcações `[casually] [matter of fact]` no início do texto. Pedir 2 takes e usar o retorno `words` (tempo de cada palavra) para sincronizar a tela.
- Mixagem normalizada em -14 LUFS (pico -1,5 dB). Completar o fim com silêncio (`apad`) se a música for mais curta que o vídeo.
- Escolhas por booster ficam em `boosters/X/audio.json`.
- Custo de referência: música ~2.700 créditos (4 versões; não precisa repetir), SFX ~150, narração ~60 a 120 por take.

### Recursos opcionais por booster (`boosters/X/video.json`, criados no FRA #2)
Sem esse arquivo, o vídeo sai igual ao FRA #1. Com ele:
- **`layout`**: `escala` (ex.: 0.78) encolhe a gravação e a coloca sobre um **fundo desfocado dela mesma**. Use quando a carta fica alta no quadro (câmera inclinada, mesa): assim a faixa de cima fica livre. `topo_carta` define onde ficam nome e função.
- **`intro_trechos`** ([início, fim, velocidade]): acelera a parte antes da primeira carta. **`trechos_rapidos`**: passa rápido o que não é julgado (ex.: Mountain full art a 5x).
- **`teaser`** (gancho do hit): ~3,8 s antes do título, com a carta-hit escura e desfocada, um "?", "TEM UM HIT NESSE PACOTE" e "uma dessas cartas vale R$ X". Leva narração, riser e termina com efeito de **rebobinar** (separação RGB, linhas tremidas, clarão) + som de fita.
- **`hit`**: cena especial da carta-hit (~6,8 s, câmera lenta até 0,45x): flash → selo "HIT!" → preço contando até o valor, com **ka-ching** → nota → carimbo → **arranhão de disco** → texto de polêmica → narração curta → selo vermelho "O TRIBUNAL ERROU? COMENTA".
- **`valor_pacote`**: contador "VALOR DO PACOTE" no topo, somando o preço de cada carta na batida do carimbo (no hit, no ka-ching).
- **`final`**: `pergunta`/`sub` trocam o "Concorda com o veredito?" (ex.: "Errou o tribunal?" + "Defende a Emrakul nos comentários"); `mostrar_valor` exibe "Pacote na Liga: R$ X / Cartas: R$ Y (+lucro)". O placar comporta 3 linhas.
- **`fixado_extra`**: linhas extras no topo do comentário fixado (polêmica).
- Se o pacote não foi comprado (filmando um amigo), usar `booster.preco` = menor preço na Liga e `booster.obs_preco` explicando. O comentário fixado diz "pacote a R$ X na Liga" em vez de "paguei".
- Sons extras reaproveitáveis em `assets/audio/`: `riser_a`, `rewind_d`, `caixa_c`, `scratch_a` (cortar 0,1 s).

### Polêmica (quando o hit leva carimbo baixo)
A carta mais cara do pacote levar FILLER/BULK é conteúdo. Puxe a polêmica em três lugares: texto na hora do carimbo ("R$ X… e só FILLER?"), fala curta ("Quase trezentos reais… e é só filler.") e convite no final e no fixado ("Errou o tribunal? Defende a Emrakul nos comentários").

### O que não fazer
- Nenhum logo, arte ou personagem oficial além das cartas filmadas. A ideia do "Jace de peruca" foi descartada.
- Não cobrir a carta.

---

## Comentários

`scripts/comentarios.py` gera `comentarios.md` com:
- **Comentário fixado:** set, tipo e preço do booster, placar, soma dos preços das cartas, explicação curta de como sai a nota e chamada para as respostas.
- **Uma resposta por carta, na ordem do vídeo:** nota e carimbo, função + comparação com a referência, decks no EDHREC (% do público da cor/guilda), posição no set, top 100 e combos, bônus de tribo, desempate por preço e preço.

---

## Lições técnicas

- `ffmpeg` com muitos `trim` da mesma entrada estoura a memória. Ler a gravação uma vez, em fluxo, e escolher os quadros em Python (é o que o renderizador faz).
- Dentro de `while read`, usar `ffmpeg -nostdin`.
- A gravação do celular vem com rotação nos metadados: o ffmpeg já gira sozinho, e o quadro fica 720x1280, que escalamos para 1080x1920.
- Para checar se a música gerada tem voz: Whisper local (`faster-whisper`, modelo small) com o áudio decodificado pelo ffmpeg. O PyAV instalado não é compatível com o `decode_audio`. Sem nenhum segmento transcrito = instrumental.
- A Claude não ouve áudio: os takes são escolhidos por análise (ataque, pico, energia ao longo do tempo). O Pedro deve ouvir antes de postar.
- **Collector Booster:** confirmar a versão de cada carta especial (showcase, borderless, full art, extended) comparando o quadro do vídeo com as imagens das versões no Scryfall (`/cards/<set>/<número>`). Salvar o número impresso em `entrada.json` → `numero` (e `versao`); é ele que vai para a lista de preço.
- Quadros nítidos para ler nomes: escolher, a cada segundo, o quadro com maior variância do Laplaciano na região da carta.
- Cartas de duas faces: o Scryfall chama de "A // B", e os scripts comparam pela primeira face.
- Reimpressões (ex.: Haunted Ridge): o EDHREC soma todas as edições. Isso está certo para avaliar Commander.
- O zoom e a tremida precisam ficar dentro do quadro (`caixa_zoom`), senão o PIL dá "box offset can't be negative".
- A música (45 s) entra em laço (`-stream_loop 1`) quando o vídeo é mais longo.
- O desempate por preço só aparece no relatório quando realmente muda o carimbo.
- O vídeo final (`*.mp4`), o `audio_mix.wav`, os previews e o cache bruto das APIs ficam fora do git (`.gitignore`). `cache/base_referencia.json` fica no git.

---

## Histórico

| Booster | Data | Placar | Observações |
|---|---|---|---|
| FRA #1 (Reality Fracture, Play Booster, R$ 40) | 17–18/12/2026 | 10 BULK · 4 FILLER | Cartas somam R$ 22,15. FILLER: Sphinx's Approach 56, Konstrari Charm 57, Return to the Light Realms 58, Meticulous Commons 54 (foil). Versão 2 do vídeo aprovada. |
| FRA #2 (Reality Fracture, Collector Booster de um amigo; R$ 134 na Liga) | 18/12/2026 | 8 BULK · 5 FILLER · 1 DECK | Cartas somam R$ 299,49. Hit: Emrakul, the Exigent Doom #403 (R$ 274,95) levou FILLER 64; o único DECK foi Haunted Ridge #398 (75). Primeiro vídeo com teaser, contador de valor, cena do hit e polêmica. Gravação inclinada → layout com escala 0.78. |

## Pontos em aberto

- Nome final do carimbo **DECK** (alternativa: **ENTRA**).
- Calibrar os cortes (40/70) e os valores de desempate com mais boosters. No FRA, nenhuma carta passou de 58, e a sinergia de set novo fica perto de zero.
- Ainda não existe som próprio para DECK nem para GAME CHANGER (hoje usam o som do FILLER), nem animação especial de GC (câmera lenta, flash, holográfico). Criar quando aparecer a primeira carta desses tipos.
- Se julgar todas as cartas ficar cansativo, julgar só incomuns, raras e destaques.
- Análise de outros formatos (Standard, Pioneer, Modern) como conteúdo extra no futuro.
