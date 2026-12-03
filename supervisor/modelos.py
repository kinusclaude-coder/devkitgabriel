"""Estruturas de dados do Supervisor."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional


def agora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Situacao(str, Enum):
    """Situação de cada instrução avaliada."""

    CUMPRIU = "CUMPRIU"  # há provas suficientes de que a instrução foi seguida
    NAO_CUMPRIU = "NAO_CUMPRIU"  # há provas de que a instrução foi violada
    SEM_PROVA = "SEM_PROVA"  # as provas disponíveis não bastam para decidir
    NAO_SE_APLICA = "NAO_SE_APLICA"  # a instrução não vale para esta execução


ROTULOS_SITUACAO = {
    Situacao.CUMPRIU: "Cumpriu",
    Situacao.NAO_CUMPRIU: "Não cumpriu",
    Situacao.SEM_PROVA: "Sem prova suficiente",
    Situacao.NAO_SE_APLICA: "Não se aplica",
}


class Natureza(str, Enum):
    """De onde vem o conhecimento por trás de uma prova."""

    OBSERVADO = "OBSERVADO"  # visto diretamente pelo Supervisor
    DEDUZIDO = "DEDUZIDO"  # concluído a partir do que foi visto
    RELATADO_PELO_AGENTE = "RELATADO_PELO_AGENTE"  # dito pelo agente; não é prova


ROTULOS_NATUREZA = {
    Natureza.OBSERVADO: "observado",
    Natureza.DEDUZIDO: "deduzido",
    Natureza.RELATADO_PELO_AGENTE: "relatado pelo agente",
}


class SituacaoExecucao(str, Enum):
    CONCLUIDA = "CONCLUIDA"
    FALHOU = "FALHOU"
    INTERROMPIDA = "INTERROMPIDA"
    FIM_NAO_OBSERVADO = "FIM_NAO_OBSERVADO"


@dataclass
class Evento:
    """Algo que aconteceu durante a execução, já traduzido pelo adaptador.

    Tipos usados: inicio, fim, comando, arquivo_escrito, ferramenta, texto,
    saida_terminal.
    """

    tipo: str
    fonte: str
    momento: str
    dados: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Evidencia:
    descricao: str
    fonte: str
    natureza: Natureza
    momento: str = field(default_factory=agora)
    detalhes: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Instrucao:
    id: str
    texto: str
    origem: str  # tarefa, skill, regra_do_projeto, outra
    verificacao: Optional[Dict[str, Any]] = None
    aplica_quando: Optional[Dict[str, Any]] = None
    entrega: bool = False


@dataclass
class Avaliacao:
    instrucao_id: str
    instrucao: str
    origem: str
    agente: str
    situacao: Situacao
    evidencias: List[Evidencia]
    explicacao: str
    momento: str = field(default_factory=agora)

    @property
    def fontes(self) -> List[str]:
        return sorted({e.fonte for e in self.evidencias})


@dataclass
class RelatoAgente:
    """O que o agente afirmou sobre o próprio trabalho. Nunca é prova."""

    texto_original: str = ""
    status: Optional[str] = None
    arquivos: List[str] = field(default_factory=list)
    comandos: List[Dict[str, Any]] = field(default_factory=list)
    afirma_testes_passaram: bool = False
    afirma_conclusao: bool = False


@dataclass
class Execucao:
    """Tudo o que foi coletado sobre uma execução de um agente."""

    id: str
    agente: str
    provedor: str
    tarefa: Dict[str, Any]
    pasta: str
    modelo: Optional[str] = None
    inicio: Optional[str] = None
    fim: Optional[str] = None
    situacao: SituacaoExecucao = SituacaoExecucao.FIM_NAO_OBSERVADO
    codigo_saida: Optional[int] = None
    comando_observado: Optional[List[str]] = None
    eventos: List[Evento] = field(default_factory=list)
    fontes_de_eventos: List[str] = field(default_factory=list)
    capacidades: Dict[str, bool] = field(default_factory=dict)
    alteracoes: Optional[Dict[str, List[str]]] = None  # criados, modificados, apagados
    git_inicio: Optional[Dict[str, Any]] = None
    git_fim: Optional[Dict[str, Any]] = None
    relato: Optional[RelatoAgente] = None
    limitacoes: List[str] = field(default_factory=list)
    alertas: List[str] = field(default_factory=list)
    escritas_fora_da_pasta: List[str] = field(default_factory=list)

    def comandos(self) -> List[Evento]:
        return [e for e in self.eventos if e.tipo == "comando"]

    def arquivos_alterados(self) -> List[str]:
        if not self.alteracoes:
            return []
        return sorted(
            set(self.alteracoes.get("criados", []))
            | set(self.alteracoes.get("modificados", []))
            | set(self.alteracoes.get("apagados", []))
        )


def para_dict(obj: Any) -> Any:
    """Converte dataclasses e enums para tipos simples de JSON."""
    if isinstance(obj, Enum):
        return obj.value
    if hasattr(obj, "__dataclass_fields__"):
        dados = {k: para_dict(v) for k, v in asdict(obj).items()}
        if isinstance(obj, Avaliacao):
            dados["fontes"] = obj.fontes
            dados["situacao_rotulo"] = ROTULOS_SITUACAO[obj.situacao]
        return dados
    if isinstance(obj, dict):
        return {k: para_dict(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [para_dict(v) for v in obj]
    return obj
