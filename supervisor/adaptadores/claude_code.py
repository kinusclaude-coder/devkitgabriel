"""Adaptador do Claude Code.

Fontes aceitas:
1. Saída de `claude -p --output-format stream-json --verbose` (uma linha JSON
   por evento). Formato conferido numa execução real do Claude Code 2.1.284.
2. Registro de ganchos (hooks) gravado por `supervisor/ganchos/registrar_evento.py`:
   cada linha é o JSON que o Claude Code envia ao gancho
   (PreToolUse, PostToolUse, SessionStart, Stop...).

Limitação: o Claude Code não informa o código de saída numérico dos comandos
Bash; informa só se a ferramenta deu erro (`is_error`).
"""

from __future__ import annotations

from typing import Any, Dict, Iterable, List

from ..modelos import Evento, agora
from .base import AdaptadorProvedor, json_ou_nada, nome_da_skill_pelo_caminho

FERRAMENTAS_DE_ESCRITA = {"Write", "Edit", "MultiEdit", "NotebookEdit"}
FERRAMENTAS_DE_LEITURA = {"Read", "NotebookRead"}


def _texto_resultado(conteudo: Any) -> str:
    if isinstance(conteudo, str):
        return conteudo
    if isinstance(conteudo, list):
        return "\n".join(str(p.get("text", "")) for p in conteudo if isinstance(p, dict))
    return ""


class AdaptadorClaudeCode(AdaptadorProvedor):
    nome = "claude_code"
    descricao = "Claude Code (saída stream-json e/ou ganchos)"
    capacidades = {
        "comandos": True,
        "resultado_comandos": True,
        "codigo_saida_comandos": False,  # só sabe se deu erro, não o número
        "arquivos_escritos": True,
        "skills_e_leituras": True,
        "ciclo_de_vida": True,
        "tempo_real": True,
        "texto_final": True,
    }
    como_obter_eventos = (
        "Rode o agente com `claude -p --output-format stream-json --verbose` "
        "ou configure os ganchos de config/supervisor/claude-ganchos.exemplo.json."
    )

    def interpretar_linhas(self, linhas: Iterable[str], fonte: str) -> List[Evento]:
        eventos: List[Evento] = []
        pendentes: Dict[str, Dict[str, Any]] = {}
        for linha in linhas:
            dado = json_ou_nada(linha)
            if dado is None:
                continue
            if "hook_event_name" in dado:
                eventos.extend(self._de_gancho(dado, fonte))
            else:
                eventos.extend(self._de_stream(dado, fonte, pendentes))
        # Ferramentas pedidas sem resultado (ex.: execução interrompida).
        for chamada in pendentes.values():
            eventos.append(self._evento_ferramenta(chamada, fonte, agora(), resultado=None))
        return eventos

    # --- saída stream-json -------------------------------------------------
    def _de_stream(self, dado: Dict[str, Any], fonte: str, pendentes: Dict[str, Dict[str, Any]]) -> List[Evento]:
        tipo = dado.get("type")
        momento = dado.get("timestamp") or agora()
        if tipo == "system" and dado.get("subtype") == "init":
            return [Evento("inicio", fonte, momento, {"sessao": dado.get("session_id"), "pasta": dado.get("cwd")})]
        if tipo == "assistant":
            saida: List[Evento] = []
            for parte in dado.get("message", {}).get("content", []) or []:
                if parte.get("type") == "tool_use":
                    pendentes[parte.get("id")] = parte
                elif parte.get("type") == "text" and parte.get("text"):
                    saida.append(Evento("texto", fonte, momento, {"texto": parte["text"]}))
            return saida
        if tipo == "user":
            saida = []
            for parte in dado.get("message", {}).get("content", []) or []:
                if isinstance(parte, dict) and parte.get("type") == "tool_result":
                    chamada = pendentes.pop(parte.get("tool_use_id"), None)
                    if chamada:
                        saida.append(self._evento_ferramenta(chamada, fonte, momento, resultado=parte))
            return saida
        if tipo == "result":
            return [
                Evento(
                    "fim",
                    fonte,
                    momento,
                    {
                        "motivo": dado.get("subtype"),
                        "erro": bool(dado.get("is_error")),
                        "texto": dado.get("result"),
                    },
                )
            ]
        return []

    def _evento_ferramenta(self, chamada: Dict[str, Any], fonte: str, momento: str, resultado) -> Evento:
        nome = chamada.get("name")
        entrada = chamada.get("input", {}) or {}
        if resultado is None:
            sucesso = None
        else:
            sucesso = not bool(resultado.get("is_error"))
        if nome == "Bash":
            return Evento(
                "comando",
                fonte,
                momento,
                {
                    "comando": entrada.get("command", ""),
                    "codigo_saida": None,
                    "sucesso": sucesso,
                    "saida": _texto_resultado(resultado.get("content")) if resultado else "",
                    "sem_resultado": resultado is None,
                },
            )
        if nome in FERRAMENTAS_DE_ESCRITA:
            return Evento(
                "arquivo_escrito",
                fonte,
                momento,
                {"caminho": entrada.get("file_path") or entrada.get("notebook_path"), "ferramenta": nome, "sucesso": sucesso},
            )
        if nome == "Skill":
            return Evento("skill_usada", fonte, momento, {"nome": entrada.get("skill") or entrada.get("name"), "sucesso": sucesso, "como": "ferramenta Skill"})
        if nome in FERRAMENTAS_DE_LEITURA:
            caminho = entrada.get("file_path") or entrada.get("notebook_path")
            skill = nome_da_skill_pelo_caminho(caminho)
            if skill:
                return Evento("skill_usada", fonte, momento, {"nome": skill, "sucesso": sucesso, "como": "leu o SKILL.md", "caminho": caminho})
            return Evento("arquivo_lido", fonte, momento, {"caminho": caminho, "sucesso": sucesso})
        return Evento("ferramenta", fonte, momento, {"nome": nome, "entrada": entrada, "sucesso": sucesso})

    # --- registro de ganchos ----------------------------------------------
    def _de_gancho(self, dado: Dict[str, Any], fonte: str) -> List[Evento]:
        nome_evento = dado.get("hook_event_name")
        momento = dado.get("supervisor_recebido_em") or agora()
        if nome_evento == "SessionStart":
            return [Evento("inicio", fonte, momento, {"sessao": dado.get("session_id"), "pasta": dado.get("cwd")})]
        if nome_evento in ("Stop", "SessionEnd"):
            return [Evento("fim", fonte, momento, {"motivo": dado.get("reason") or nome_evento})]
        if nome_evento in ("PostToolUse", "PostToolUseFailure"):
            resposta = dado.get("tool_response")
            falhou = nome_evento == "PostToolUseFailure" or (
                isinstance(resposta, dict) and bool(resposta.get("is_error") or resposta.get("interrupted"))
            )
            chamada = {"name": dado.get("tool_name"), "input": dado.get("tool_input", {})}
            conteudo = ""
            if isinstance(resposta, dict):
                conteudo = (resposta.get("stdout") or "") + (resposta.get("stderr") or "")
            return [
                self._evento_ferramenta(
                    chamada, fonte, momento, resultado={"is_error": falhou, "content": conteudo}
                )
            ]
        return []

