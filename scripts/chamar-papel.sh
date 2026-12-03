#!/usr/bin/env bash
# Chama um papel do modo kit com o modelo que está em config/models.yaml.
# O chamado recebe um cabeçalho dizendo quem ele é e qual contrato seguir.
# Uso: scripts/chamar-papel.sh <papel> <arquivo-do-pacote>
# Papéis: executor, corretor, juiz, auditor   (o orquestrador é a sessão que você abriu)
# Modelos aceitos: claude-* (Claude Code), codex ou codex:<modelo> (Codex), provedor/modelo (OpenCode).
# Rode da raiz do projeto.
set -euo pipefail
ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$ROOT"
papel="${1:-}"; pacote="${2:-}"
if [ -z "$papel" ] || [ ! -f "$pacote" ]; then
  echo "Uso: $0 <executor|corretor|juiz|auditor> <arquivo-do-pacote>" >&2
  exit 2
fi
case "$papel" in
  executor) chave=executor; campo=model; contrato=agents/executor.md; escreve=1 ;;
  corretor) chave=bug_fixer; campo=default_model; contrato=agents/bug-fixer.md; escreve=1 ;;
  juiz) chave=judge; campo=model; contrato=agents/judge.md; escreve=0 ;;
  auditor) chave=security_auditor; campo=model; contrato=agents/security-auditor.md; escreve=0 ;;
  orquestrador) echo "O orquestrador é a sessão que você abriu; não é chamado por aqui." >&2; exit 2 ;;
  *) echo "Papel desconhecido: $papel" >&2; exit 2 ;;
esac
modelo="$(python3 - "$chave" "$campo" <<'PY'
import re, sys
t = open("config/models.yaml", encoding="utf-8").read()
m = re.search(rf"^  {sys.argv[1]}:\n((?:    .*\n?)*)", t, re.M)
v = m and re.search(rf"^    {sys.argv[2]}: *(.*)$", m.group(1), re.M)
print(v.group(1).strip() if v else "")
PY
)"
[ -n "$modelo" ] || { echo "Nenhum modelo configurado para $papel em config/models.yaml" >&2; exit 2; }

if [ "$escreve" = 1 ]; then limite="Pode alterar só os arquivos que o pacote permite."; else limite="Não altere nenhum arquivo: só leia, rode comandos de conferência e entregue o parecer."; fi
prompt="Você foi chamado como $(echo "$papel" | tr '[:lower:]' '[:upper:]') deste projeto pelo orquestrador (modelo configurado: $modelo).
Seu contrato: $contrato. Siga só esse contrato e o pacote abaixo; não mexa em AGORA.md, handoff/ nem docs/. $limite
Responda em português do Brasil.

----- PACOTE: $pacote -----
$(cat "$pacote")"

echo "[papel] $papel → $modelo" >&2
case "$modelo" in
  claude-*)
    if [ "$escreve" = 1 ]; then ferramentas="Read,Grep,Glob,Bash,Edit,Write"; else ferramentas="Read,Grep,Glob,Bash"; fi
    claude -p "$prompt" --model "$modelo" --setting-sources project --permission-mode acceptEdits --allowedTools "$ferramentas" < /dev/null ;;
  codex|codex:*)
    if [ "$escreve" = 1 ]; then caixa=workspace-write; else caixa=read-only; fi
    extra=(); [ "$modelo" != codex ] && extra=(-m "${modelo#codex:}")
    codex exec --skip-git-repo-check -s "$caixa" ${extra[@]+"${extra[@]}"} "$prompt" < /dev/null ;;
  *)
    tmp="$(mktemp "${TMPDIR:-/tmp}/pacote-$papel-XXXX.md")"
    printf '%s\n' "$prompt" > "$tmp"
    OPENCODE_MODEL="$modelo" bash scripts/run_opencode_task.sh "$tmp"
    rm -f "$tmp" ;;
esac
