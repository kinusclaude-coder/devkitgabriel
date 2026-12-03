"""Coletor de provas do Git.

Usa apenas comandos de leitura. GIT_OPTIONAL_LOCKS=0 impede que o
`git status` atualize o índice, para que o Supervisor não altere nada no
repositório observado.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..modelos import agora

LIMITE_DIFF = 200_000


def _git(pasta: Path, *args: str) -> Optional[subprocess.CompletedProcess]:
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0", LC_ALL="C")
    try:
        return subprocess.run(
            ["git", "-C", str(pasta), *args],
            capture_output=True,
            text=True,
            env=env,
            timeout=60,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None


def coletar(pasta: Path, base: Optional[str] = None) -> Dict[str, Any]:
    """Fotografa o estado do Git. Se não houver Git, diz isso claramente.

    `base` é o commit de antes da execução: se o agente fizer commits, o diff
    continua sendo calculado a partir dele, e não do HEAD novo.
    """
    pasta = Path(pasta).resolve()
    dentro = _git(pasta, "rev-parse", "--is-inside-work-tree")
    if dentro is None:
        return {"disponivel": False, "motivo": "programa git não encontrado", "momento": agora()}
    if dentro.returncode != 0 or dentro.stdout.strip() != "true":
        return {"disponivel": False, "motivo": "a pasta não é um repositório Git", "momento": agora()}

    head = _git(pasta, "rev-parse", "HEAD")
    tem_commit = head is not None and head.returncode == 0
    status = _git(pasta, "status", "--porcelain=v1", "-uall")
    linhas_status = status.stdout.splitlines() if status and status.returncode == 0 else []

    alterados: List[Dict[str, str]] = []
    for linha in linhas_status:
        codigo, caminho = linha[:2], linha[3:]
        if " -> " in caminho:
            caminho = caminho.split(" -> ", 1)[1]
        alterados.append({"codigo": codigo, "caminho": caminho.strip('"')})

    referencia = "HEAD"
    if base and tem_commit:
        existe = _git(pasta, "cat-file", "-e", f"{base}^{{commit}}")
        if existe is not None and existe.returncode == 0:
            referencia = base
    base_diff = [referencia] if tem_commit else []
    numstat = _git(pasta, "diff", "--numstat", *base_diff) if tem_commit else _git(pasta, "diff", "--numstat", "--cached")
    linhas_adicionadas: Dict[str, Dict[str, Any]] = {}
    if numstat and numstat.returncode == 0:
        for linha in numstat.stdout.splitlines():
            partes = linha.split("\t")
            if len(partes) == 3:
                linhas_adicionadas[partes[2]] = {"adicionadas": partes[0], "removidas": partes[1]}

    diff = _git(pasta, "diff", *base_diff) if tem_commit else _git(pasta, "diff", "--cached")
    texto_diff = diff.stdout if diff and diff.returncode == 0 else ""
    cortado = len(texto_diff) > LIMITE_DIFF

    return {
        "disponivel": True,
        "momento": agora(),
        "head": head.stdout.strip() if tem_commit else None,
        "diff_comparado_com": referencia if tem_commit else "índice (repositório sem commits)",
        "status": linhas_status,
        "alterados": alterados,
        "nao_rastreados": [a["caminho"] for a in alterados if a["codigo"] == "??"],
        "numstat": linhas_adicionadas,
        "diff": texto_diff[:LIMITE_DIFF],
        "diff_cortado": cortado,
    }


def linhas_adicionadas_no_diff(diff: str) -> List[str]:
    return [
        linha[1:]
        for linha in diff.splitlines()
        if linha.startswith("+") and not linha.startswith("+++")
    ]
