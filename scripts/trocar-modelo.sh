#!/usr/bin/env bash
# Mostra ou troca o modelo de cada papel do modo kit (config/models.yaml).
# Uso: scripts/trocar-modelo.sh                    (mostra papéis, modelos atuais e opções)
#      scripts/trocar-modelo.sh --curto            (só a tabela papel → modelo)
#      scripts/trocar-modelo.sh <papel> <modelo>   (troca; basta um pedaço único do nome)
# Papéis: orquestrador (só Claude) · juiz, auditor, executor, corretor (Claude, Codex ou OpenCode)
# Orquestrador: grava também o "model" em .claude/settings.json (próximas sessões do Claude Code).
# Rode da raiz do projeto.
set -euo pipefail
ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
OPCOES_OC=""
case "${1:-}" in --curto) ;; *) OPCOES_OC="$(opencode models 2>/dev/null || true)" ;; esac
python3 - "$ROOT" "$OPCOES_OC" "$@" <<'PY'
import json, re, sys
from pathlib import Path
raiz, opcoes_oc, args = Path(sys.argv[1]), [l.strip() for l in sys.argv[2].splitlines() if l.strip()], sys.argv[3:]
arq = raiz / "config" / "models.yaml"
CLAUDE = ["claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-4-5", "claude-fable-5-1"]
CODEX = ["codex"]  # modelo padrão do Codex; para outro: codex:<modelo>
PAPEIS = {  # papel: (chave no yaml, campo do modelo)
    "orquestrador": ("orchestrator", "model"),
    "juiz": ("judge", "model"),
    "auditor": ("security_auditor", "model"),
    "executor": ("executor", "model"),
    "corretor": ("bug_fixer", "default_model"),
}
texto = arq.read_text(encoding="utf-8")

def onde(modelo):
    if modelo.startswith("claude-"): return "Claude"
    if modelo == "codex" or modelo.startswith("codex:"): return "Codex"
    return "OpenCode"

def bloco(chave):
    return re.search(rf"^  {chave}:\n((?:    .*\n?)*)", texto, re.M)

def valor(chave, campo):
    m = bloco(chave)
    v = m and re.search(rf"^    {campo}: *(.*)$", m.group(1), re.M)
    return v.group(1).strip() if v else "(não configurado)"

def tabela():
    print("QUEM FAZ CADA PAPEL NO MODO KIT (config/models.yaml)")
    for papel, (chave, campo) in PAPEIS.items():
        m = valor(chave, campo)
        print(f"- {papel:<12} {m:<34} ({onde(m)})")

if not args or args[0] == "--curto":
    tabela()
    if not args:
        print("\nOPÇÕES")
        print("  Claude (qualquer papel):  " + ", ".join(CLAUDE))
        print("  Codex (menos orquestrador): codex  (ou codex:<modelo>)")
        print("  OpenCode (menos orquestrador):\n    " + ("\n    ".join(opcoes_oc) if opcoes_oc else "(OpenCode não encontrado)"))
        print("\nTrocar: scripts/trocar-modelo.sh <papel> <modelo>   (basta um pedaço único do nome, ex.: juiz sonnet, executor v4-pro, juiz codex)")
    sys.exit(0)

if len(args) != 2 or args[0].lower() not in PAPEIS:
    sys.exit(f"Use: trocar-modelo.sh <papel> <modelo>. Papéis: {', '.join(PAPEIS)}.")
papel, pedido = args[0].lower(), args[1]
chave, campo = PAPEIS[papel]
if pedido.startswith("codex:"):
    novo = pedido
else:
    lista = CLAUDE if papel == "orquestrador" else CLAUDE + CODEX + opcoes_oc
    achados = [m for m in lista if m == pedido] or [m for m in lista if pedido.lower() in m.lower()]
    if len(achados) != 1:
        sys.exit(f"'{pedido}' não identifica um modelo só para {papel}. Opções: " + ", ".join(achados or lista))
    novo = achados[0]

m = bloco(chave)
if not m:
    sys.exit(f"O papel {papel} não existe em {arq}.")
corpo, antigo = m.group(1), valor(chave, campo)
provedor = {"Claude": "anthropic", "Codex": "codex", "OpenCode": "opencode"}[onde(novo)]
corpo = re.sub(rf"^(    {campo}: *).*$", lambda x: x.group(1) + novo, corpo, count=1, flags=re.M)
corpo = re.sub(r"^(    provider: *).*$", lambda x: x.group(1) + provedor, corpo, count=1, flags=re.M)
corpo = re.sub(r"^    (requires|how_to_call):.*\n?", "", corpo, flags=re.M)
extra = ""
if papel != "orquestrador":
    extra += f"    how_to_call: bash scripts/chamar-papel.sh {papel} tasks/<TASK-ID>.md\n"
if novo.startswith("lmstudio/"):
    extra += f"    requires: modelo carregado no LM Studio (lms load {novo.split('/', 1)[1]})\n"
corpo = corpo.replace("    purpose:", extra + "    purpose:", 1) if "    purpose:" in corpo else corpo + extra
texto = texto[:m.start(1)] + corpo + texto[m.end(1):]
arq.write_text(texto, encoding="utf-8")
print(f"{papel}: {antigo} → {novo} ({onde(novo)})")

if papel == "orquestrador":
    cfg = raiz / ".claude" / "settings.json"
    dados = json.loads(cfg.read_text(encoding="utf-8")) if cfg.exists() else {}
    dados["model"] = novo
    cfg.parent.mkdir(parents=True, exist_ok=True)
    cfg.write_text(json.dumps(dados, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Gravado em .claude/settings.json: as próximas sessões do Claude Code neste projeto já abrem com {novo}.")
    print("Nesta conversa que já está aberta, o Claude Code só troca de modelo pelo /model (ele não deixa trocar por dentro).")
elif papel == "juiz":
    print("O orquestrador passa a chamar o juiz com: bash scripts/chamar-papel.sh juiz <arquivo>.")
if "qwen3.8" in novo:
    print("Atenção: o Qwen 3.8 pensa muito e pode parar sem escrever nada. No ~/.config/opencode/opencode.jsonc use \"options\": {\"reasoningEffort\": \"none\"} ou limite de saída 32768.")
PY
