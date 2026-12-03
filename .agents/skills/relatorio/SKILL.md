---
name: relatorio
description: "Relatório de gastos de IA neste projeto: tokens e custo por modelo e por papel (orquestrador, juiz, executor, corretor, auditor, subagentes, Jev), somando Claude, OpenCode e Codex. Ex.: /relatorio, /relatorio desde 2026-12-01, /relatorio salvar"
allowed-tools: Bash(python3 scripts/relatorio.py), Bash(python3 scripts/relatorio.py *)
---
Pedido do usuário (pode estar vazio): $ARGUMENTS

1. Monte o comando: `python3 scripts/relatorio.py`
   - se o pedido tiver uma data (ex.: `desde 2026-12-01`, `hoje`), acrescente `--desde AAAA-MM-DD` (para "hoje", use a data de `date +%F`);
   - se o pedido tiver `salvar`, acrescente `--salvar`.
2. Rode o comando e mostre ao usuário, em português:
   - o total em US$ primeiro, em uma linha;
   - a tabela por papel e modelo, como saiu;
   - em 2 ou 3 linhas, o que mais pesou e por quê (ex.: leitura de contexto da sessão principal);
   - as observações sobre assinatura (Claude e Codex).
3. Não invente números: use só a saída do comando.

Em outras IAs: rode o mesmo comando e siga os mesmos passos.
