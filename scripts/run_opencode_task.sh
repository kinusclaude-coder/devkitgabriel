#!/usr/bin/env bash
set -euo pipefail

if [[ $# -lt 1 ]]; then
  echo "Usage: OPENCODE_MODEL=provider/model $0 tasks/TASK-ID.md" >&2
  exit 2
fi

TASK_FILE="$1"
if [[ ! -f "$TASK_FILE" ]]; then
  echo "Task file not found: $TASK_FILE" >&2
  exit 2
fi

if ! command -v opencode >/dev/null 2>&1; then
  echo "OpenCode CLI not found. Install and configure OpenCode first." >&2
  exit 127
fi

MODEL="${OPENCODE_MODEL:-deepseek/deepseek-flash}"

# Isolamento: o OpenCode não lê ~/.claude (CLAUDE.md e Skills globais do Claude).
# Atenção: com esta opção o OpenCode também ignora o CLAUDE.md do projeto e lê só o AGENTS.md
# (testado em 03/12/2026). Por isso as regras do projeto ficam no AGENTS.md.
export OPENCODE_DISABLE_CLAUDE_CODE=1
PROMPT="$(cat "$TASK_FILE")"

echo "Invoking OpenCode model: $MODEL"
echo "Task packet: $TASK_FILE"
echo "Run from the target repository root. Review permissions before using on important code."

# OpenCode executes in the current working directory. The model identifier must
# match an installed/configured provider and model in `opencode models`.
# < /dev/null: sem isso o OpenCode espera dados na entrada e trava quando chamado por outro programa.
opencode run --model "$MODEL" "$PROMPT" < /dev/null
