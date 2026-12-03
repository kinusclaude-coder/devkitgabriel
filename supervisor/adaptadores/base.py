"""Contrato dos adaptadores de provedor.

Cada ferramenta de IA expõe eventos diferentes (ou nenhum). O adaptador
traduz o que a ferramenta mostra para `Evento`s comuns e declara, com
honestidade, o que consegue e o que não consegue observar.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from ..modelos import Evento

# Capacidades que um adaptador pode declarar.
CAPACIDADES = {
    "comandos": "vê os comandos que o agente executou",
    "resultado_comandos": "vê se cada comando deu certo ou errado",
    "codigo_saida_comandos": "vê o código de saída numérico de cada comando",
    "arquivos_escritos": "vê quais arquivos o agente mandou escrever",
    "skills_e_leituras": "vê quais Skills o agente usou e quais arquivos leu",
    "ciclo_de_vida": "vê o início e o fim da sessão do agente",
    "tempo_real": "recebe os eventos enquanto o agente trabalha",
    "texto_final": "vê a resposta final do agente",
}


class AdaptadorProvedor:
    nome = "base"
    descricao = ""
    capacidades: Dict[str, bool] = {}
    # Como obter eventos estruturados desta ferramenta (para a documentação e avisos).
    como_obter_eventos = ""

    def interpretar_linhas(self, linhas: Iterable[str], fonte: str) -> List[Evento]:
        """Traduz a saída do terminal do agente em eventos."""
        return []

    def ler_registro(self, caminho: Path) -> List[Evento]:
        """Traduz um arquivo de registro (ex.: ganchos) em eventos."""
        texto = Path(caminho).read_text(encoding="utf-8", errors="replace")
        return self.interpretar_linhas(texto.splitlines(), fonte=f"registro:{Path(caminho).name}")

    def limitacoes(self, eventos: List[Evento]) -> List[str]:
        avisos = [
            f"{self.nome}: não {texto}."
            for chave, texto in CAPACIDADES.items()
            if not self.capacidades.get(chave)
        ]
        if not eventos and any(self.capacidades.values()):
            avisos.append(
                f"{self.nome}: nenhum evento estruturado foi recebido. {self.como_obter_eventos}".strip()
            )
        return avisos

    def texto_final(self, eventos: List[Evento]) -> Optional[str]:
        textos = [e.dados.get("texto", "") for e in eventos if e.tipo in ("texto", "fim") and e.dados.get("texto")]
        return textos[-1] if textos else None


def nome_da_skill_pelo_caminho(caminho: Optional[str]) -> Optional[str]:
    """Ler .../skills/<nome>/SKILL.md também conta como consultar a Skill."""
    if not caminho:
        return None
    partes = Path(caminho).parts
    if len(partes) >= 3 and partes[-1] == "SKILL.md" and partes[-3] == "skills":
        return partes[-2]
    return None


def json_ou_nada(linha: str) -> Optional[Dict[str, Any]]:
    linha = linha.strip()
    if not linha.startswith("{"):
        return None
    try:
        valor = json.loads(linha)
    except ValueError:
        return None
    return valor if isinstance(valor, dict) else None
