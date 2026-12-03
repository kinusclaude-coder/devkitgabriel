#!/usr/bin/env python3
"""Gancho passivo para o Claude Code.

O Claude Code entrega o evento em JSON pela entrada padrão. Este script só
acrescenta esse JSON (com o horário de recebimento) ao arquivo indicado em
SUPERVISOR_EVENTOS. Ele:
- não escreve nada na saída padrão (não injeta texto no agente);
- sempre termina com código 0 (nunca bloqueia nem nega uma ação);
- não faz nada se SUPERVISOR_EVENTOS não estiver definido.
"""

import json
import os
import sys
from datetime import datetime, timezone


def principal() -> int:
    destino = os.environ.get("SUPERVISOR_EVENTOS")
    try:
        bruto = sys.stdin.read()
        if not destino or not bruto.strip():
            return 0
        evento = json.loads(bruto)
        if isinstance(evento, dict):
            evento["supervisor_recebido_em"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with open(destino, "a", encoding="utf-8") as arquivo:
            arquivo.write(json.dumps(evento, ensure_ascii=False) + "\n")
    except Exception:  # noqa: BLE001 - o gancho nunca pode atrapalhar o agente
        pass
    return 0


if __name__ == "__main__":
    sys.exit(principal())
