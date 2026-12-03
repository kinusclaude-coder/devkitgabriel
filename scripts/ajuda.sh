#!/usr/bin/env bash
# Lista os atalhos do kit (skills), os arquivos importantes e os comandos do terminal.
# Rode da raiz do projeto. Usado pela skill ajudadevkit.
ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
echo "ATALHOS (skills). No Claude Code: /nome. Em outras IAs: peça pelo nome."
for f in "$ROOT"/.agents/skills/*/SKILL.md; do
  [ -f "$f" ] || continue
  nome="$(basename "$(dirname "$f")")"
  desc="$(sed -n 's/^description: *"\{0,1\}\(.*\)"\{0,1\} *$/\1/p' "$f" | head -1 | sed 's/"$//')"
  echo "- /$nome: $desc"
done
cat <<'TXT'

COMEÇAR UM PROJETO NOVO (pasta vazia)
- devkit [pasta]: cria a estrutura do kit na pasta (padrão: a pasta atual) e faz git init se faltar.
- devkit atualizar [pasta]: baixa a versão nova do kit do GitHub e atualiza a pasta.
- Sem o atalho devkit: bash <pasta-do-kit>/scripts/instalar-kit.sh <pasta>.
- O atalho devkit vem do ~/.zshrc (veja "Atalho no terminal" no README do kit).

ARQUIVOS
- AGORA.md: próximo passo de até 2 minutos, onde parei e o que já foi feito (modo TDAH).
- AGENTS.md: regras do projeto para qualquer IA (o CLAUDE.md só aponta para ele).
- handoff/: estado do projeto e bilhete para outra IA continuar.
- docs/DECISIONS.md: decisões tomadas e por quê.
- tasks/: tarefas e pareceres do juiz.

COMANDOS DO TERMINAL
- bash scripts/trocar-modelo.sh [<papel> <modelo>]: mostra ou troca o modelo de cada papel do modo kit (Claude, Codex ou OpenCode). No Claude: /trocarmodelo juiz codex.
- python3 scripts/relatorio.py [--desde AAAA-MM-DD] [--salvar]: tokens e custo por modelo e papel (Claude, OpenCode, Codex, Jev). No Claude: /relatorio.
- bash scripts/chamar-papel.sh <papel> <pacote>: chama executor, corretor, juiz ou auditor com o modelo configurado.
- bash scripts/modo-trabalho.sh [direto|kit]: mostra ou troca o modo de trabalho (direto = a IA da sessão faz tudo sozinha; kit = orquestrador, juiz e executores). No Claude: /devkitgabriel direto ou /devkitgabriel kit.
- bash scripts/instalar-kit.sh --atualizar <pasta>: atualiza um projeto com a versão nova do kit.
- bash scripts/instalar-skill.sh <pasta-da-skill>: instala uma skill nova para todas as IAs.
- bash scripts/checkpoint.sh "<nome>": foto do estado do Git (usada por /salvar).
- OPENCODE_MODEL=<modelo> bash scripts/run_opencode_task.sh tasks/<TAREFA>.md: manda uma tarefa para o DeepSeek ou o Qwen.
- node scripts/jev-decidir.mjs <arquivo.json>: pede uma decisão ao Jev.
TXT
