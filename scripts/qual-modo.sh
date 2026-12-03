#!/usr/bin/env bash
# Mostra em qual modo o Claude desta sessão foi aberto, olhando o próprio processo do Claude.
# Prova independente: não depende do que o modelo "acha".
pid=$$
while [ "$pid" -gt 1 ]; do
  args=$(ps -o args= -p "$pid" 2>/dev/null)
  if printf '%s' "$args" | grep -qE '(^|/| )claude( |$)'; then
    if printf '%s' "$args" | grep -q -- '--setting-sources project'; then
      echo "MODO: usarSkprojIA (só o que está no projeto; nada global)"
    else
      echo "MODO: usarSkGlobal (tudo global carregado)"
    fi
    echo "Comando que abriu o Claude: $args"
    exit 0
  fi
  pid=$(ps -o ppid= -p "$pid" | tr -d ' ')
done
echo "MODO: desconhecido (processo do Claude não encontrado)"
