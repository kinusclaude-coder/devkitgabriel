#!/usr/bin/env bash
# Modo de trabalho do projeto:
#   kit    → a IA da sessão é orquestrador e juiz; executores pelo OpenCode; dúvidas ao Jev
#   direto → o controle volta para a IA da sessão (Claude, Codex, OpenCode...): ela faz tudo sozinha
# Uso: scripts/modo-trabalho.sh            (mostra)
#      scripts/modo-trabalho.sh direto|kit (troca e mostra)
# Rode da raiz do projeto. Sem o arquivo config/modo-trabalho, vale "kit".
set -euo pipefail
ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
ARQ="$ROOT/config/modo-trabalho"
case "${1:-}" in
  direto|kit) mkdir -p "$ROOT/config"; echo "$1" > "$ARQ" ;;
  "") ;;
  *) echo "Use: $0 [direto|kit]" >&2; exit 2 ;;
esac
modo=""; [ -f "$ARQ" ] && modo="$(tr -d "[:space:]" < "$ARQ")"
if [ "$modo" = "direto" ]; then
  echo "MODO DE TRABALHO: direto (a IA desta sessão faz o trabalho sozinha; sem orquestrador, juiz, executores nem Jev)"
else
  echo "MODO DE TRABALHO: kit (orquestrador e juiz; executores pelo OpenCode; dúvidas ao Jev)"
fi
