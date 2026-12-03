#!/usr/bin/env bash
# Mostra ou troca o modelo de cada papel do modo kit (config/models.yaml).
# Uso: scripts/trocar-modelo.sh                    (mostra papéis, modelos atuais e opções)
#      scripts/trocar-modelo.sh <papel> <modelo>   (troca; basta um pedaço único do nome)
# Papéis: orquestrador, juiz, auditor (Claude) · executor, corretor (OpenCode)
# Rode da raiz do projeto.
set -euo pipefail
ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
OPCOES_OC="$(opencode models 2>/dev/null || true)"
python3 - "$ROOT/config/models.yaml" "$OPCOES_OC" "$@" <<'PY'
import re, sys
arq, opcoes_oc, args = sys.argv[1], [l.strip() for l in sys.argv[2].splitlines() if l.strip()], sys.argv[3:]
CLAUDE = ["claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-4-5", "claude-fable-5-1"]
PAPEIS = {  # papel em português: (chave no yaml, campo do modelo, onde roda)
    "orquestrador": ("orchestrator", "model", "claude"),
    "juiz": ("judge", "model", "claude"),
    "auditor": ("security_auditor", "model", "claude"),
    "executor": ("executor", "model", "opencode"),
    "corretor": ("bug_fixer", "default_model", "opencode"),
}
texto = open(arq, encoding="utf-8").read()

def bloco(chave):
    m = re.search(rf"^  {chave}:\n((?:    .*\n?)*)", texto, re.M)
    return m

def valor(chave, campo):
    m = bloco(chave)
    if not m: return "(não configurado)"
    v = re.search(rf"^    {campo}: *(.*)$", m.group(1), re.M)
    return v.group(1).strip() if v else "(não configurado)"

if not args:
    print("MODELOS DO MODO KIT (config/models.yaml)")
    for papel, (chave, campo, onde) in PAPEIS.items():
        print(f"- {papel:<12} {valor(chave, campo):<34} ({'Claude' if onde == 'claude' else 'OpenCode'})")
    print("\nOPÇÕES PARA executor e corretor (OpenCode):")
    print("  " + ("\n  ".join(opcoes_oc) if opcoes_oc else "(OpenCode não encontrado)"))
    print("\nOPÇÕES PARA orquestrador, juiz e auditor (Claude):\n  " + "\n  ".join(CLAUDE))
    print("\nTrocar: scripts/trocar-modelo.sh <papel> <modelo>   (basta um pedaço único do nome, ex.: executor v4-pro)")
    sys.exit(0)

if len(args) != 2 or args[0].lower() not in PAPEIS:
    sys.exit(f"Use: trocar-modelo.sh <papel> <modelo>. Papéis: {', '.join(PAPEIS)}.")
papel, pedido = args[0].lower(), args[1]
chave, campo, onde = PAPEIS[papel]
lista = opcoes_oc if onde == "opencode" else CLAUDE
if onde == "opencode" and not lista:
    lista = [pedido]  # sem OpenCode instalado não dá para conferir
achados = [m for m in lista if m == pedido] or [m for m in lista if pedido.lower() in m.lower()]
if len(achados) != 1:
    sys.exit(f"'{pedido}' não identifica um modelo só. Opções: " + (", ".join(achados) if achados else ", ".join(lista)))
novo = achados[0]
m = bloco(chave)
if not m:
    sys.exit(f"O papel {papel} não existe em {arq}.")
corpo = m.group(1)
antigo = valor(chave, campo)
corpo = re.sub(rf"^(    {campo}: *).*$", lambda x: x.group(1) + novo, corpo, count=1, flags=re.M)
if onde == "opencode":
    chamada = f"OPENCODE_MODEL={novo} scripts/run_opencode_task.sh tasks/<TASK-ID>.md"
    if re.search(r"^    how_to_call:", corpo, re.M):
        corpo = re.sub(r"^(    how_to_call: *).*$", lambda x: x.group(1) + chamada, corpo, count=1, flags=re.M)
    corpo = re.sub(r"^    requires:.*\n?", "", corpo, flags=re.M)
    if novo.startswith("lmstudio/"):
        corpo = corpo.replace("    purpose:", f"    requires: modelo carregado no LM Studio (lms load {novo.split('/', 1)[1]})\n    purpose:", 1)
texto = texto[:m.start(1)] + corpo + texto[m.end(1):]
open(arq, "w", encoding="utf-8").write(texto)
print(f"{papel}: {antigo} → {novo}")
if onde == "claude" and papel in ("orquestrador", "juiz"):
    print("Atenção: no Claude Code, quem orquestra e julga é o modelo desta conversa. Para trocar agora, digite /model e escolha o mesmo modelo.")
if "qwen3.8" in novo:
    print("Atenção: o Qwen 3.8 pensa muito e pode parar sem escrever nada. No ~/.config/opencode/opencode.jsonc use \"options\": {\"reasoningEffort\": \"none\"} ou limite de saída 32768.")
PY
