# Jev — árbitro de decisões (API TypeSafe)

O Jev é a API TypeSafe (`https://api.typesafe.ai/v1/systemone`, modelo `jev-latest`). Ele recebe contexto e perguntas e devolve uma **decisão tipada** (escolha entre opções ou nota de 0 a 1) com confiança. Ele não devolve texto livre.

Uso:

    node scripts/jev-decidir.mjs handoff/jev/<arquivo>.json

O arquivo tem `contexto` (texto) e `perguntas` (`{"id": {"type": "choice", "criteria": ["A", "B"], "instructions": "..."}}`). A resposta é gravada em `<arquivo>.resposta.json`.

A chave fica fora do projeto: `TYPESAFE_API_KEY`, `JEV_API_KEY` ou `~/.config/luxor/jev.key`. Nunca mandar segredos nem dados de clientes no contexto.

Registrar cada decisão em `docs/DECISIONS.md` (data, decisão, confiança, escopo).
