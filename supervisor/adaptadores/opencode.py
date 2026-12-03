"""Adaptador do OpenCode (inclui DeepSeek e Qwen local chamados pelo OpenCode).

Fonte: saída de `opencode run --format json ...` (uma linha JSON por evento).
Formato conferido numa execução real do OpenCode 1.19.3 com
deepseek/deepseek-flash. Tipos usados: step_start, tool_use, text,
step_finish, error.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Iterable, List

from ..modelos import Evento, agora
from .base import AdaptadorProvedor, json_ou_nada, nome_da_skill_pelo_caminho

FERRAMENTAS_DE_ESCRITA = {"write", "edit", "patch", "multiedit"}


def _momento(ms: Any) -> str:
    try:
        return datetime.fromtimestamp(int(ms) / 1000, timezone.utc).isoformat(timespec="seconds")
    except (TypeError, ValueError):
        return agora()


class AdaptadorOpenCode(AdaptadorProvedor):
    nome = "opencode"
    descricao = "OpenCode (saída --format json); serve para DeepSeek e Qwen via OpenCode"
    capacidades = {
        "comandos": True,
        "resultado_comandos": True,
        "codigo_saida_comandos": True,
        "arquivos_escritos": True,
        "skills_e_leituras": True,
        "ciclo_de_vida": True,
        "tempo_real": True,
        "texto_final": True,
    }
    como_obter_eventos = "Rode o agente com `opencode run --format json ...`."

    def interpretar_linhas(self, linhas: Iterable[str], fonte: str) -> List[Evento]:
        eventos: List[Evento] = []
        iniciou = False
        for linha in linhas:
            dado = json_ou_nada(linha)
            if dado is None:
                continue
            tipo = dado.get("type")
            momento = _momento(dado.get("timestamp"))
            parte = dado.get("part", {}) or {}
            if tipo == "step_start" and not iniciou:
                iniciou = True
                eventos.append(Evento("inicio", fonte, momento, {"sessao": dado.get("sessionID")}))
            elif tipo == "tool_use":
                eventos.append(self._ferramenta(parte, fonte, momento))
            elif tipo == "text" and parte.get("text"):
                eventos.append(Evento("texto", fonte, momento, {"texto": parte["text"]}))
            elif tipo == "step_finish" and parte.get("reason") == "stop":
                eventos.append(Evento("fim", fonte, momento, {"motivo": "stop"}))
            elif tipo == "error":
                eventos.append(Evento("fim", fonte, momento, {"motivo": "erro", "erro": True, "detalhe": dado.get("error")}))
        return eventos

    def _ferramenta(self, parte: dict, fonte: str, momento: str) -> Evento:
        nome = parte.get("tool", "")
        estado = parte.get("state", {}) or {}
        entrada = estado.get("input", {}) or {}
        metadados = estado.get("metadata", {}) or {}
        situacao = estado.get("status")
        sucesso = None if situacao not in ("completed", "error") else situacao == "completed"
        if nome == "bash":
            codigo = metadados.get("exit")
            if isinstance(codigo, int):
                sucesso = codigo == 0
            return Evento(
                "comando",
                fonte,
                momento,
                {
                    "comando": entrada.get("command", ""),
                    "codigo_saida": codigo,
                    "sucesso": sucesso,
                    "saida": str(estado.get("output", ""))[:4000],
                    "sem_resultado": situacao not in ("completed", "error"),
                },
            )
        if nome in FERRAMENTAS_DE_ESCRITA:
            return Evento(
                "arquivo_escrito",
                fonte,
                momento,
                {"caminho": entrada.get("filePath") or metadados.get("filepath"), "ferramenta": nome, "sucesso": sucesso},
            )
        if nome == "skill":
            return Evento("skill_usada", fonte, momento, {"nome": entrada.get("name") or entrada.get("skill"), "sucesso": sucesso, "como": "ferramenta skill"})
        if nome == "read":
            caminho = entrada.get("filePath")
            skill = nome_da_skill_pelo_caminho(caminho)
            if skill:
                return Evento("skill_usada", fonte, momento, {"nome": skill, "sucesso": sucesso, "como": "leu o SKILL.md", "caminho": caminho})
            return Evento("arquivo_lido", fonte, momento, {"caminho": caminho, "sucesso": sucesso})
        return Evento("ferramenta", fonte, momento, {"nome": nome, "entrada": entrada, "sucesso": sucesso})
