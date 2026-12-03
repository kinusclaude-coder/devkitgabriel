#!/usr/bin/env bash
# Instala o kit de orquestração (regras, Skills, Supervisor) numa pasta de projeto.
# Só copia o que estiver faltando: nunca apaga nem substitui arquivo existente.
# Uso: instalar-kit.sh [--atualizar] [pasta]   (padrão: pasta atual)
#   --atualizar: também substitui as peças do kit (papéis, roteiro, Skills, comandos, scripts,
#   Supervisor, modelos) pela versão nova. Nunca mexe em config/, handoff/, docs/, AGORA.md,
#   AGENTS.md, CLAUDE.md nem no código do projeto.
set -euo pipefail

ATUALIZAR=0
if [ "${1:-}" = "--atualizar" ]; then ATUALIZAR=1; shift; fi

KIT="$(cd "$(dirname "$0")/.." && pwd)"
DESTINO="$(cd "${1:-.}" && pwd)"
MODELO="$KIT/templates/projeto"

case "$DESTINO" in
  "$HOME"|"/"|"$KIT"|"$KIT"/*)
    echo "[kit] Não instalo em $DESTINO (pasta pessoal, raiz ou o próprio kit)." >&2
    exit 1 ;;
esac

copiados=()
existentes=()
atualizados=()

copiar() {  # origem destino-relativo
  local origem="$1" alvo="$DESTINO/$2"
  if [ -e "$alvo" ]; then
    existentes+=("$2")
    return
  fi
  mkdir -p "$(dirname "$alvo")"
  cp -R "$origem" "$alvo"
  copiados+=("$2")
}

kit() {  # peça do kit: copia se faltar; com --atualizar, substitui pela versão nova
  local origem="$1" alvo="$DESTINO/$2"
  if [ "$ATUALIZAR" = 1 ] && [ -e "$alvo" ]; then
    if [ -d "$origem" ]; then
      rsync -a --exclude __pycache__ "$origem/" "$alvo/"
    else
      cp "$origem" "$alvo"
    fi
    atualizados+=("$2")
  else
    copiar "$origem" "$2"
  fi
}

# Estrutura do kit (regras, papéis, fluxo, ferramentas)
for pasta in agents governance orchestrator templates supervisor integrations; do
  kit "$KIT/$pasta" "$pasta"
done
copiar "$KIT/config" "config"   # escolha de modelos é do projeto: nunca substituída
kit "$KIT/ARCHITECTURE.md" "orchestrator/ARCHITECTURE.md"
# Skills: uma cópia só, em .agents/skills/ (Codex e OpenCode leem); o Claude usa atalhos em .claude/skills/
if [ "$ATUALIZAR" = 1 ]; then   # projetos do kit antigo: skills eram pastas comuns em .claude/skills/
  if [ -d "$DESTINO/.agents/skills/modo" ]; then   # modo virou devkitgabriel
    rm -rf "$DESTINO/.agents/skills/modo"; atualizados+=(".agents/skills/modo (virou devkitgabriel)")
  fi
  for antigo in checkpoint end-of-day modo; do
    if [ -d "$DESTINO/.claude/skills/$antigo" ] && [ ! -L "$DESTINO/.claude/skills/$antigo" ]; then
      rm -rf "$DESTINO/.claude/skills/$antigo"; atualizados+=(".claude/skills/$antigo (renomeada)")
    fi
  done
  for skill in "$KIT"/.agents/skills/*/; do
    n="$(basename "$skill")"
    if [ -d "$DESTINO/.claude/skills/$n" ] && [ ! -L "$DESTINO/.claude/skills/$n" ]; then
      rm -rf "$DESTINO/.claude/skills/$n"; atualizados+=(".claude/skills/$n (virou atalho)")
    fi
  done
  if [ -f "$DESTINO/.claude/commands/modo.md" ]; then
    rm "$DESTINO/.claude/commands/modo.md"; rmdir "$DESTINO/.claude/commands" 2>/dev/null || true
    atualizados+=(".claude/commands/modo.md (virou skill)")
  fi
fi
for skill in "$KIT"/.agents/skills/*/; do
  kit "${skill%/}" ".agents/skills/$(basename "$skill")"
done
for script in checkpoint.sh qual-modo.sh provar-modo.sh run_opencode_task.sh jev-decidir.mjs instalar-kit.sh agora.sh instalar-skill.sh ajuda.sh modo-trabalho.sh trocar-modelo.sh chamar-papel.sh relatorio.py; do
  kit "$KIT/scripts/$script" "scripts/$script"
done

# Arquivos limpos (sem estado de outro projeto)
copiar "$MODELO/AGENTS.md" "AGENTS.md"     # regras para qualquer IA
copiar "$MODELO/CLAUDE.md" "CLAUDE.md"     # só "@AGENTS.md", para o Claude Code
copiar "$MODELO/.claude/settings.json" ".claude/settings.json"
copiar "$MODELO/handoff/CURRENT_STATE.md" "handoff/CURRENT_STATE.md"
copiar "$MODELO/handoff/NEXT_STEPS.md" "handoff/NEXT_STEPS.md"
copiar "$MODELO/handoff/QUESTIONS_FOR_JEV.md" "handoff/QUESTIONS_FOR_JEV.md"
copiar "$MODELO/docs/DECISIONS.md" "docs/DECISIONS.md"
copiar "$MODELO/gitignore" ".gitignore"
mkdir -p "$DESTINO/handoff/checkpoints" "$DESTINO/tasks" "$DESTINO/.supervisor"
touch "$DESTINO/handoff/checkpoints/.gitkeep"
if [ ! -e "$DESTINO/AGORA.md" ]; then     # modo TDAH
  sed -e "s|NOME_DO_PROJETO|$(basename "$DESTINO")|" -e "s|DATA_DE_HOJE|$(date +%d/%m/%Y)|" "$MODELO/AGORA.md" > "$DESTINO/AGORA.md"
  copiados+=("AGORA.md")
fi
find "$DESTINO/supervisor" -name __pycache__ -type d -prune -exec rm -rf {} + 2>/dev/null || true

# AGENTS.md: com --atualizar, troca só o bloco do kit (entre <!-- kit:inicio --> e <!-- kit:fim -->)
if [ "$ATUALIZAR" = 1 ] && [ -f "$DESTINO/AGENTS.md" ]; then
  python3 - "$MODELO/AGENTS.md" "$DESTINO/AGENTS.md" <<'PYKIT'
import re, sys
modelo, alvo = open(sys.argv[1], encoding="utf-8").read(), open(sys.argv[2], encoding="utf-8").read()
padrao = re.compile(r"<!-- kit:inicio.*?<!-- kit:fim -->", re.S)
novo = padrao.search(modelo).group(0)
if padrao.search(alvo):
    open(sys.argv[2], "w", encoding="utf-8").write(padrao.sub(lambda _: novo, alvo))
    print("[kit] AGENTS.md: bloco do kit atualizado; regras próprias do projeto mantidas.")
else:
    print("[kit] AVISO: AGENTS.md sem as marcas <!-- kit:inicio --> / <!-- kit:fim -->; não mexi. Compare com templates/projeto/AGENTS.md.", file=sys.stderr)
PYKIT
fi
(cd "$DESTINO" && bash scripts/instalar-skill.sh --indice) | sed 's/^/[kit] /'

echo "[kit] Pasta: $DESTINO"
if [ ${#copiados[@]} -gt 0 ]; then
  echo "[kit] Copiados agora (${#copiados[@]}): ${copiados[*]}"
else
  echo "[kit] Nada novo: a estrutura já estava completa."
fi
[ ${#atualizados[@]} -gt 0 ] && echo "[kit] Atualizados para a versão nova (${#atualizados[@]}): ${atualizados[*]}"
[ ${#existentes[@]} -gt 0 ] && echo "[kit] Já existiam, não mexi (${#existentes[@]})."
if [ -e "$DESTINO/CLAUDE.md" ] && ! grep -q '^@AGENTS.md' "$DESTINO/CLAUDE.md"; then
  echo "[kit] AVISO: CLAUDE.md não aponta para AGENTS.md. Enquanto houver um CLAUDE.md comum, o Claude ignora o AGENTS.md." >&2
  echo "[kit]        Passe as regras dele para AGENTS.md e deixe no CLAUDE.md só a linha: @AGENTS.md" >&2
fi
if [ -e "$DESTINO/.claude/settings.json" ] && ! grep -q registrar_evento "$DESTINO/.claude/settings.json"; then
  echo "[kit] AVISO: .claude/settings.json já existia sem os ganchos do Supervisor; o painel não verá eventos." >&2
fi
git -C "$DESTINO" rev-parse --is-inside-work-tree >/dev/null 2>&1 || \
  echo "[kit] AVISO: a pasta não é repositório Git; checkpoint e diff ficam limitados." >&2
exit 0
