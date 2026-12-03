#!/usr/bin/env bash
# Modo TDAH: mostra o AGORA.md do projeto. Se não existir, cria a partir do modelo do kit.
# Rode da raiz do projeto.
set -euo pipefail
ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
ARQ="$ROOT/AGORA.md"
MODELO="$ROOT/templates/projeto/AGORA.md"
if [ ! -f "$ARQ" ]; then
  if [ -f "$MODELO" ]; then
    sed -e "s|NOME_DO_PROJETO|$(basename "$ROOT")|" -e "s|DATA_DE_HOJE|$(date +%d/%m/%Y)|" "$MODELO" > "$ARQ"
    echo "(AGORA.md não existia; criei a partir do modelo do kit.)"
  else
    echo "AGORA.md não existe e o modelo do kit não foi encontrado."
    exit 0
  fi
fi
cat "$ARQ"
