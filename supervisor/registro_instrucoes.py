"""Cadastro de instruções.

Lê as instruções a avaliar de um manifesto JSON e, se pedido, de arquivos
Markdown (tarefas no formato de `templates/TASK-TEMPLATE.md`, Skills, regras do
projeto). O cadastro só lê; nunca reescreve instruções nem arquivos.
"""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .modelos import Instrucao

ORIGENS_VALIDAS = {"tarefa", "skill", "regra_do_projeto", "outra"}

TIPOS_VERIFICACAO = {
    "arquivo_existe",
    "arquivo_contem",
    "nao_alterar",
    "alterar_somente",
    "comando_executado",
    "comando_proibido",
    "diff_contem",
    "diff_nao_contem",
    "relato_contem",
    "nao_escrever",
    "skill_usada",
    "arquivo_lido",
    "manual",
}

# Seções de uma tarefa que contêm instruções avaliáveis (inglês e português).
SECOES_PADRAO_TAREFA = [
    "constraints",
    "restrições",
    "acceptance criteria",
    "critérios de aceitação",
    "out of scope",
    "fora do escopo",
    "in scope",
    "no escopo",
    "validation",
    "validation commands",
    "validação",
    "required output",
    "saída obrigatória",
]


class ErroManifesto(ValueError):
    pass


def _validar(instrucao: Instrucao) -> None:
    if instrucao.origem not in ORIGENS_VALIDAS:
        raise ErroManifesto(
            f"Instrução {instrucao.id}: origem '{instrucao.origem}' inválida. "
            f"Use uma de {sorted(ORIGENS_VALIDAS)}."
        )
    if instrucao.verificacao is not None:
        tipo = instrucao.verificacao.get("tipo")
        if tipo not in TIPOS_VERIFICACAO:
            raise ErroManifesto(
                f"Instrução {instrucao.id}: tipo de verificação '{tipo}' desconhecido. "
                f"Use um de {sorted(TIPOS_VERIFICACAO)}."
            )


def extrair_de_markdown(
    caminho: Path, origem: str, prefixo: str, secoes: Optional[List[str]] = None
) -> List[Instrucao]:
    """Transforma cada item de lista das seções escolhidas em uma instrução.

    Instruções vindas de Markdown não têm verificação automática: são
    avaliadas como SEM_PROVA, a menos que o manifesto traga uma verificação
    com o mesmo id.
    """
    alvo = [s.lower() for s in (secoes or SECOES_PADRAO_TAREFA)]
    todas = alvo == ["*"]
    instrucoes: List[Instrucao] = []
    secao_atual: Optional[str] = None
    paragrafo: List[str] = []
    contador: Dict[str, int] = {}

    def fechar_paragrafo() -> None:
        if secao_atual and paragrafo:
            _adicionar(" ".join(paragrafo))
        paragrafo.clear()

    def _adicionar(texto: str) -> None:
        sem_acento = unicodedata.normalize("NFKD", secao_atual).encode("ascii", "ignore").decode()
        chave = re.sub(r"[^a-z0-9]+", "-", sem_acento.lower()).strip("-")
        contador[chave] = contador.get(chave, 0) + 1
        instrucoes.append(
            Instrucao(
                id=f"{prefixo}-{chave}-{contador[chave]}",
                texto=texto.strip(),
                origem=origem,
            )
        )

    linhas = caminho.read_text(encoding="utf-8").splitlines()
    if linhas and linhas[0].strip() == "---":
        fim = next((i for i, l in enumerate(linhas[1:], 1) if l.strip() == "---"), 0)
        linhas = linhas[fim + 1:]
    for linha in linhas:
        titulo = re.match(r"^#{1,6}\s+(.*)$", linha)
        if titulo:
            fechar_paragrafo()
            nome = titulo.group(1).strip().lower()
            secao_atual = nome if (todas or nome in alvo) else None
            continue
        if todas and secao_atual is None:
            secao_atual = "passos"
        if secao_atual is None:
            continue
        item = re.match(r"^\s*(?:[-*+]|\d+[.)])\s+(?:\[[ xX]\]\s+)?(.*)$", linha)
        if item:
            fechar_paragrafo()
            if item.group(1).strip():
                _adicionar(item.group(1))
        elif linha.strip():
            paragrafo.append(linha.strip())
        else:
            fechar_paragrafo()
    fechar_paragrafo()
    return instrucoes


def carregar_manifesto(caminho: Path) -> Tuple[Dict[str, Any], List[Instrucao]]:
    """Devolve (referência da tarefa, instruções)."""
    caminho = Path(caminho)
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    base = caminho.parent
    tarefa = dados.get("tarefa", {})
    instrucoes: List[Instrucao] = []

    for fonte in dados.get("importar_de_markdown", []):
        arquivo = (base / fonte["arquivo"]).resolve()
        if not arquivo.exists():
            raise ErroManifesto(f"Arquivo de instruções não encontrado: {arquivo}")
        instrucoes.extend(
            extrair_de_markdown(
                arquivo,
                origem=fonte.get("origem", "tarefa"),
                prefixo=fonte.get("prefixo", arquivo.stem),
                secoes=fonte.get("secoes"),
            )
        )

    por_id = {i.id: i for i in instrucoes}
    for bruto in dados.get("instrucoes", []):
        if "id" not in bruto:
            raise ErroManifesto(f"Instrução sem 'id': {bruto}")
        existente = por_id.get(bruto["id"])
        if existente is None and "texto" not in bruto:
            raise ErroManifesto(f"Instrução {bruto['id']} sem 'texto'.")
        if existente:
            # Acrescenta a verificação a uma instrução importada do Markdown,
            # sem trocar o texto original.
            existente.verificacao = bruto.get("verificacao", existente.verificacao)
            existente.aplica_quando = bruto.get("aplica_quando", existente.aplica_quando)
            existente.entrega = bruto.get("entrega", existente.entrega)
            continue
        verificacao = bruto.get("verificacao")
        nova = Instrucao(
            id=bruto["id"],
            texto=bruto["texto"],
            origem=bruto.get("origem", "tarefa"),
            verificacao=verificacao,
            aplica_quando=bruto.get("aplica_quando"),
            entrega=bruto.get(
                "entrega", bool(verificacao and verificacao.get("tipo") == "arquivo_existe")
            ),
        )
        instrucoes.append(nova)
        por_id[nova.id] = nova

    for instrucao in instrucoes:
        _validar(instrucao)
    ids = [i.id for i in instrucoes]
    repetidos = {i for i in ids if ids.count(i) > 1}
    if repetidos:
        raise ErroManifesto(f"Ids de instrução repetidos: {sorted(repetidos)}")
    return tarefa, instrucoes
