---
name: trocarmodelo
description: "Mostra quem faz cada papel do modo kit (orquestrador, juiz, executor, corretor, auditor) e troca o modelo de um papel. Ex.: /trocarmodelo executor v4-pro"
allowed-tools: Bash(bash scripts/trocar-modelo.sh), Bash(bash scripts/trocar-modelo.sh *)
---
Situação atual (gerada pelo sistema):

!`bash scripts/trocar-modelo.sh`

Pedido do usuário (pode estar vazio): $ARGUMENTS

1. Se o pedido tiver um papel e um modelo (ex.: `executor v4-pro`, `corretor deepseek-flash`, `juiz sonnet`), rode `bash scripts/trocar-modelo.sh <papel> <modelo>` e mostre a linha de resultado e os avisos.
2. Se o pedido estiver vazio, mostre ao usuário, curto: uma tabela papel → modelo atual, e as opções, agrupadas (OpenCode para executor e corretor; Claude para orquestrador, juiz e auditor). Termine com um exemplo de troca.
3. Se o pedido não for claro, mostre as opções e pergunte qual papel e qual modelo.

Se você não é o Claude Code e o comando acima aparece como texto, rode você mesmo `bash scripts/trocar-modelo.sh` e use a saída.
