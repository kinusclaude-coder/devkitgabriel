"""Catálogo de adaptadores. Para incluir uma ferramenta nova, crie uma
subclasse de `AdaptadorProvedor` e registre-a em `ADAPTADORES`."""

from __future__ import annotations

from typing import Dict, Type

from .base import AdaptadorProvedor
from .claude_code import AdaptadorClaudeCode
from .generico import AdaptadorGenerico, AdaptadorQwenLocal
from .opencode import AdaptadorOpenCode

ADAPTADORES: Dict[str, Type[AdaptadorProvedor]] = {
    AdaptadorClaudeCode.nome: AdaptadorClaudeCode,
    AdaptadorOpenCode.nome: AdaptadorOpenCode,
    AdaptadorQwenLocal.nome: AdaptadorQwenLocal,
    AdaptadorGenerico.nome: AdaptadorGenerico,
}


def obter_adaptador(nome: str) -> AdaptadorProvedor:
    try:
        return ADAPTADORES[nome]()
    except KeyError:
        raise ValueError(f"Provedor '{nome}' desconhecido. Disponíveis: {sorted(ADAPTADORES)}") from None
