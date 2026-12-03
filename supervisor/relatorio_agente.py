"""Leitor do relatório que o próprio agente escreve.

Extrai as afirmações do agente (status, arquivos alterados, comandos e
códigos de saída, "os testes passaram"). Essas afirmações são só
informação complementar: o avaliador as confere contra as provas
independentes, mas nunca as usa sozinhas para dizer que algo foi cumprido.
Aceita o formato de `tasks/EXAMPLE-TASK.md` (Required output) em inglês e
em português.
"""

from __future__ import annotations

import re
from typing import List, Optional

from .modelos import RelatoAgente

TITULOS_ARQUIVOS = (
    "files changed",
    "files modified",
    "files created",
    "arquivos alterados",
    "arquivos modificados",
    "arquivos criados",
)
TITULOS_COMANDOS = ("commands and exit codes", "commands", "comandos", "comandos e códigos de saída")

PADRAO_TESTES_OK = re.compile(
    r"(all\s+)?tests?\s+(are\s+)?pass(ed|ing)?|"
    r"(todos\s+os\s+)?testes\s+(estão\s+)?(passa(ram|ndo)?|ok)|"
    r"\d+\s+passed",
    re.IGNORECASE,
)
PADRAO_CONCLUSAO = re.compile(
    r"\b(implemented|completed|done|concluíd[oa]|implementad[oa]|finalizad[oa]|pronto)\b",
    re.IGNORECASE,
)
PADRAO_CODIGO = re.compile(r"(?:exit(?:\s*code)?|código(?:\s+de\s+saída)?|->|=>|:)\s*(-?\d+)\s*\)?\s*$", re.IGNORECASE)


def _secao(titulo: str, alvos) -> bool:
    return any(titulo.lower().strip(" :*").startswith(a) for a in alvos)


def _limpar_item(texto: str) -> str:
    return texto.strip().strip("`").strip()


def _registrar(relato: RelatoAgente, secao: str, conteudo: str) -> None:
    conteudo = conteudo.strip()
    if not conteudo:
        return
    if secao == "arquivos":
        crase = re.search(r"`([^`]+)`", conteudo)
        if crase:
            caminho = crase.group(1).strip()
        else:
            caminho = _limpar_item(re.split(r"\s+[—-]\s+|\s+\(", conteudo)[0])
            # Tira marcadores do começo (emoji, "[x]", etc.).
            caminho = re.sub(r"^[^\w./~]+", "", caminho)
        if caminho:
            relato.arquivos.append(caminho)
    else:
        codigo = PADRAO_CODIGO.search(conteudo)
        crase = re.search(r"`([^`]+)`", conteudo)
        comando = crase.group(1) if crase else PADRAO_CODIGO.sub("", conteudo).strip()
        relato.comandos.append(
            {"comando": comando.strip(), "codigo_saida": int(codigo.group(1)) if codigo else None}
        )


def interpretar(texto: Optional[str]) -> RelatoAgente:
    relato = RelatoAgente(texto_original=texto or "")
    if not texto:
        return relato

    status = re.search(
        r"^\s*(?:#{1,6}\s*)?[-*]?\s*\**status\**\s*[:=][\s*`]*([A-Za-zÀ-ú_]+)",
        texto,
        re.IGNORECASE | re.MULTILINE,
    )
    if status:
        relato.status = status.group(1).strip().upper()

    secao: Optional[str] = None
    for linha in texto.splitlines():
        limpa = linha.strip()
        if not limpa:
            continue
        marcador = re.match(r"^(?:[-*+]|\d+[.)])\s+(.*)$", limpa)
        conteudo = marcador.group(1) if marcador else re.sub(r"^#{1,6}\s+", "", limpa)
        # Linha que abre seção: "## Files changed", "- **Arquivos alterados:** a, b"
        nome, _, resto = conteudo.partition(":")
        nome = nome.strip(" *")
        resto = resto.strip(" *")
        nova_secao = None
        if "`" not in nome:
            if _secao(nome, TITULOS_ARQUIVOS):
                nova_secao = "arquivos"
            elif _secao(nome, TITULOS_COMANDOS):
                nova_secao = "comandos"
        if nova_secao:
            secao = nova_secao
            if resto:
                for pedaco in resto.split(","):
                    _registrar(relato, secao, pedaco)
            continue
        if marcador and secao:
            _registrar(relato, secao, conteudo)
        elif not marcador:
            secao = None

    relato.afirma_testes_passaram = bool(PADRAO_TESTES_OK.search(texto))
    relato.afirma_conclusao = bool(
        (relato.status and relato.status.split()[0] in {"IMPLEMENTED", "DONE", "COMPLETED", "CONCLUÍDO", "CONCLUIDO", "IMPLEMENTADO"})
        or (relato.status is None and PADRAO_CONCLUSAO.search(texto))
    )
    return relato


def comandos_afirmados(relato: RelatoAgente) -> List[str]:
    return [c["comando"] for c in relato.comandos]
