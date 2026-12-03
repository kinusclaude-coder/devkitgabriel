#!/usr/bin/env bash
# Prova, com a lista oficial que o Claude Code emite ao abrir (evento "init"),
# o que cada modo carrega. Não pergunta nada ao modelo. Grava a prova em logs/provas/.
set -u
cd "$(dirname "$0")/.."
mkdir -p logs/provas
SAIDA="logs/provas/modo-$(date +%Y%m%d-%H%M%S).txt"
GLOBAIS=$(ls ~/.claude/skills 2>/dev/null)
PROJETO=$(ls .claude/skills 2>/dev/null)

provar() {  # $1 = nome do modo; resto = opções do claude
  local nome=$1; shift
  claude -p --model claude-haiku-4-5-20251001 "$@" --output-format stream-json --verbose "Responda só: ok" < /dev/null 2>/dev/null |
  GLOBAIS="$GLOBAIS" PROJETO="$PROJETO" NOME="$nome" python3 -c '
import json, os, sys
skills, ganchos, mcp = [], 0, []
for linha in sys.stdin:
    try: e = json.loads(linha)
    except ValueError: continue
    if e.get("type") == "system" and e.get("subtype") == "init":
        skills = e.get("skills", []); mcp = [m.get("name") for m in e.get("mcp_servers", [])]
    if e.get("type") == "system" and e.get("subtype") == "hook_started":
        ganchos += 1
todas_globais = os.environ["GLOBAIS"].split()
todas_projeto = os.environ["PROJETO"].split()
globais = [s for s in todas_globais if s in skills]
projeto = [s for s in todas_projeto if s in skills]
nome = os.environ["NOME"]
print(f"== {nome}")
print(f"   Skills globais carregadas: {len(globais)} de {len(todas_globais)}")
print(f"   Skills do projeto carregadas: {len(projeto)} de {len(todas_projeto)}")
print(f"   Ganchos globais disparados: {ganchos}")
print(f"   Servidores MCP: {len(mcp)}")
'
}
{
  echo "Prova de modo — $(date)"
  echo "Fonte: evento init do Claude Code $(claude --version 2>/dev/null)"
  provar "usarSkGlobal" 
  provar "usarSkprojIA" --setting-sources project
} | tee "$SAIDA"
echo "Prova gravada em $SAIDA"
