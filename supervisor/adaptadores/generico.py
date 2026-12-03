"""Adaptador genérico: para agentes que não expõem eventos estruturados.

Serve para o Qwen local chamado direto pela API, scripts próprios ou qualquer
ferramenta nova ainda sem adaptador. Guarda só a saída do terminal.
Comandos e arquivos escritos NÃO são deduzidos do texto do terminal, porque
isso seria tratar a fala do agente como prova. Sobram como provas
independentes: sistema de arquivos, Git e código de saída do processo.
"""

from __future__ import annotations

from typing import Iterable, List

from ..modelos import Evento, agora
from .base import AdaptadorProvedor


class AdaptadorGenerico(AdaptadorProvedor):
    nome = "generico"
    descricao = "Qualquer agente sem eventos estruturados (só terminal, arquivos e Git)"
    capacidades = {
        "comandos": False,
        "resultado_comandos": False,
        "codigo_saida_comandos": False,
        "arquivos_escritos": False,
        "skills_e_leituras": False,
        "ciclo_de_vida": False,
        "tempo_real": False,
        "texto_final": True,
    }
    como_obter_eventos = ""

    def interpretar_linhas(self, linhas: Iterable[str], fonte: str) -> List[Evento]:
        texto = "\n".join(linhas).strip()
        return [Evento("texto", fonte, agora(), {"texto": texto})] if texto else []


class AdaptadorQwenLocal(AdaptadorGenerico):
    nome = "qwen_local"
    descricao = (
        "Qwen local chamado direto (LM Studio/Ollama). Se for chamado pelo "
        "OpenCode, use o adaptador 'opencode'."
    )
