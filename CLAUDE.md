# Projeto: conteúdo para @reagentes_educa e @sagarelictcg

## Regras fixas
- **Fontes sempre visíveis:** todo post precisa citar as fontes na legenda. Todo vídeo termina com um card "📚 Fontes", com a frase "links completos na legenda".
- Não usar números, citações ou datas que não foram confirmados em fonte. Se não der para confirmar, corte o trecho e avise o Pedro.
- Idioma: português (BR).
- Divisão dos perfis:
  - @reagentes_educa: ciência (química, energia, espaço).
  - @sagarelictcg: TCG, com foco em Magic/Commander. Preços BR de referência: LigaMagic.

## Estrutura
- `roteiros/`: roteiros de áudio (ElevenLabs) + legenda + cenas, um arquivo por dia.
- `videos/`: animações em HTML 1080x1920.
  - `engine.js`: timeline das cenas, com peso por cena (`data-w`) ou `?cues=`.
  - `base.css` (temas `theme-reagentes` / `theme-saga`) e `mtg.css` (cartas).
  - `cards/<nome-da-carta>.jpg`: imagens das cartas. Se a imagem não existir, aparece uma moldura com o nome.
  - Prévia no navegador: `arquivo.html?play`.
  - Folha de contato: `node preview.js arquivo.html saida.png`.
  - Render final com áudio: `node render.js arquivo.html audio.mp3 saida.mp4 [cues]`.
