#!/usr/bin/env bash
# Instala uma skill para todas as IAs do projeto:
#   1. copia a pasta para .agents/skills/<nome>   (Codex e OpenCode leem sozinhos)
#   2. cria o atalho .claude/skills/<nome>         (Claude Code; atalho do terminal, ln -s)
#   3. refaz a lista de skills no AGENTS.md        (qualquer outra IA)
# Uso: scripts/instalar-skill.sh <pasta-da-skill> [nome]
#      scripts/instalar-skill.sh --indice           (só refaz atalhos e lista)
# Rode da raiz do projeto.
set -euo pipefail

ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
SK="$ROOT/.agents/skills"
CL="$ROOT/.claude/skills"
mkdir -p "$SK" "$CL"

if [ "${1:-}" != "--indice" ]; then
  if [ $# -lt 1 ]; then
    echo "Uso: $0 <pasta-da-skill> [nome]   ou   $0 --indice" >&2
    exit 2
  fi
  ORIG="$(cd "$1" && pwd)"
  NOME="${2:-$(basename "$ORIG")}"
  if [ ! -f "$ORIG/SKILL.md" ]; then
    echo "[skill] Falta o arquivo SKILL.md em $1" >&2
    exit 2
  fi
  if [ "$ORIG" != "$SK/$NOME" ]; then
    rm -rf "$SK/$NOME"
    cp -R "$ORIG" "$SK/$NOME"
  fi
  echo "[skill] $NOME instalada em .agents/skills/$NOME"
fi

# Atalhos para o Claude Code (uma pasta comum com o mesmo nome não é substituída)
for d in "$SK"/*/; do
  [ -d "$d" ] || continue
  n="$(basename "$d")"
  alvo="$CL/$n"
  if [ -L "$alvo" ] || [ ! -e "$alvo" ]; then
    ln -sfn "../../.agents/skills/$n" "$alvo"
  else
    echo "[skill] AVISO: .claude/skills/$n é uma pasta comum; não troquei pelo atalho." >&2
  fi
done
for l in "$CL"/*; do   # atalhos quebrados (skill removida)
  if [ -L "$l" ] && [ ! -e "$l" ]; then rm "$l"; fi
done

# Lista no AGENTS.md, entre as marcas
python3 - "$ROOT" <<'PY'
import re, sys
from pathlib import Path
raiz = Path(sys.argv[1])
agents = raiz / "AGENTS.md"
if not agents.exists():
    print("[skill] AGENTS.md não existe; lista não atualizada.")
    sys.exit(0)
linhas = []
for skill in sorted((raiz / ".agents" / "skills").glob("*/SKILL.md")):
    texto = skill.read_text(encoding="utf-8")
    m = re.search(r"^description:\s*\"?(.*?)\"?\s*$", texto, re.M)
    desc = m.group(1) if m else ""
    nome = skill.parent.name
    linhas.append(f"| `{nome}` | {desc} | `.agents/skills/{nome}/SKILL.md` |")
bloco = ("<!-- skills:inicio (lista gerada por scripts/instalar-skill.sh; não edite à mão) -->\n"
         "| Skill | Para quê | Arquivo |\n|---|---|---|\n" + "\n".join(linhas) + "\n<!-- skills:fim -->")
s = agents.read_text(encoding="utf-8")
if "<!-- skills:inicio" in s:
    s = re.sub(r"<!-- skills:inicio.*?<!-- skills:fim -->", lambda _: bloco, s, flags=re.S)
else:
    s = s.rstrip() + "\n\n## Skills (procedimentos para qualquer IA)\n\n" + bloco + "\n"
agents.write_text(s, encoding="utf-8")
print(f"[skill] Lista do AGENTS.md atualizada ({len(linhas)} skills).")
PY
