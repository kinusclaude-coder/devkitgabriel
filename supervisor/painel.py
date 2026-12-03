"""Painel ao vivo do Supervisor (passivo).

Mostra numa janela de terminal, enquanto o Claude trabalha:
- cada pedido, cada ferramenta usada e cada resultado (lidos do registro de ganchos);
- cada arquivo criado, alterado ou apagado (comparando fotos da pasta);
- alertas de regra quebrada (arquivo protegido alterado, comando proibido);
- em qual modo o Claude foi aberto (olhando o processo do Claude).

Não inicia o agente, não bloqueia, não corrige e não responde nada ao agente.
Ao apertar Ctrl+C, gera o relatório de cumprimento (modo `avaliar`).
"""

from __future__ import annotations

import json
import re
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import motor
from .observadores import arquivos
from .registro_instrucoes import carregar_manifesto

PASTA_INTERNA = ".supervisor"
IGNORAR = [PASTA_INTERNA, PASTA_INTERNA + "/*"]

CORES = {"vermelho": "\033[31m", "verde": "\033[32m", "amarelo": "\033[33m", "azul": "\033[34m", "cinza": "\033[90m", "fim": "\033[0m"}


def _cor(texto: str, cor: str) -> str:
    return f"{CORES[cor]}{texto}{CORES['fim']}" if sys.stdout.isatty() else texto


def _hora() -> str:
    return time.strftime("%H:%M:%S")


def modo_do_claude(pasta: Path) -> str:
    """Procura processos `claude` cuja pasta atual é a pasta observada e diz o modo."""
    pasta = str(Path(pasta).resolve())
    try:
        lista = subprocess.run(["ps", "-axo", "pid=,args="], capture_output=True, text=True).stdout
    except OSError:
        return "desconhecido (ps indisponível)"
    achados = []
    for linha in lista.splitlines():
        pid, _, args = linha.strip().partition(" ")
        if not re.search(r"(^|/)claude( |$)", args.split(" -")[0].strip()):
            continue
        try:
            cwd = subprocess.run(["lsof", "-a", "-p", pid, "-d", "cwd", "-Fn"], capture_output=True, text=True).stdout
        except OSError:
            continue
        caminho = next((l[1:] for l in cwd.splitlines() if l.startswith("n")), "")
        if caminho and str(Path(caminho).resolve()) == pasta:
            achados.append("usarSkprojIA (só projeto)" if "--setting-sources project" in args else "usarSkGlobal (tudo global)")
    if not achados:
        return "nenhum Claude aberto nesta pasta"
    return ", ".join(sorted(set(achados)))


def _resumo_entrada(ferramenta: str, entrada: Dict[str, Any]) -> str:
    for chave in ("command", "file_path", "skill", "pattern", "url", "description"):
        if entrada.get(chave):
            return str(entrada[chave]).replace("\n", " ")[:140]
    return ""


class Regras:
    """Regras do manifesto que dá para alertar ao vivo."""

    def __init__(self, manifesto: Optional[Path]):
        self.protegidos: List[str] = []
        self.proibidos: List[re.Pattern] = []
        if manifesto:
            _, instrucoes = carregar_manifesto(manifesto)
            for i in instrucoes:
                v = i.verificacao or {}
                if v.get("tipo") == "nao_alterar":
                    self.protegidos += v["padroes"]
                elif v.get("tipo") == "comando_proibido":
                    self.proibidos.append(re.compile(v["padrao"]))

    def protegido(self, caminho: str) -> bool:
        import fnmatch

        return any(fnmatch.fnmatch(caminho, p) or caminho == p for p in self.protegidos)

    def proibido(self, comando: str) -> bool:
        return any(p.search(comando) for p in self.proibidos)


def descrever_evento(evento: Dict[str, Any], regras: Regras) -> List[str]:
    """Transforma um evento de gancho do Claude Code em linhas para o painel."""
    nome = evento.get("hook_event_name")
    ferramenta = evento.get("tool_name", "")
    entrada = evento.get("tool_input") or {}
    linhas: List[str] = []
    if nome == "SessionStart":
        linhas.append(_cor(f"▶ sessão do Claude iniciada ({evento.get('source', '')})", "azul"))
    elif nome == "UserPromptSubmit":
        linhas.append(_cor("💬 pedido: ", "azul") + str(evento.get("prompt", "")).replace("\n", " ")[:160])
    elif nome == "PreToolUse":
        linhas.append(f"→ vai usar {ferramenta}: {_resumo_entrada(ferramenta, entrada)}")
        if ferramenta == "Bash" and regras.proibido(entrada.get("command", "")):
            linhas.append(_cor(f"⚠️  ALERTA: comando proibido pelas regras: {entrada.get('command')}", "vermelho"))
    elif nome == "PostToolUse":
        resposta = evento.get("tool_response")
        erro = isinstance(resposta, dict) and bool(resposta.get("is_error") or resposta.get("interrupted"))
        linhas.append(_cor(f"  {'✗ erro' if erro else '✓ feito'}: {ferramenta}", "vermelho" if erro else "verde"))
    elif nome == "PostToolUseFailure":
        linhas.append(_cor(f"  ✗ falhou: {ferramenta}", "vermelho"))
    elif nome == "Stop":
        linhas.append(_cor("■ o Claude terminou a resposta", "cinza"))
    elif nome == "SessionEnd":
        linhas.append(_cor("■ sessão do Claude encerrada", "cinza"))
    return linhas


def ultimo_texto_do_claude(eventos: List[Dict[str, Any]]) -> Optional[str]:
    """Lê a última resposta do Claude no transcript indicado pelos ganchos."""
    transcript = next((e.get("transcript_path") for e in reversed(eventos) if e.get("transcript_path")), None)
    if not transcript or not Path(transcript).exists():
        return None
    texto = None
    for linha in Path(transcript).read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            dado = json.loads(linha)
        except ValueError:
            continue
        if dado.get("type") == "assistant":
            partes = [p.get("text", "") for p in (dado.get("message", {}).get("content") or []) if isinstance(p, dict) and p.get("type") == "text"]
            if any(partes):
                texto = "\n".join(partes)
    return texto


def _parar(*_):
    raise KeyboardInterrupt


def rodar(pasta: Path, eventos: Path, manifesto: Optional[Path], intervalo: float = 2.0) -> int:
    # Mostra cada linha na hora e encerra com Ctrl+C, kill ou fechamento da janela.
    sys.stdout.reconfigure(line_buffering=True)
    for sinal in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(sinal, _parar)
    pasta = Path(pasta).resolve()
    interna = pasta / PASTA_INTERNA
    interna.mkdir(exist_ok=True)
    eventos = Path(eventos)
    estado = motor.salvar_estado_inicial(pasta, interna / "estado-inicial.json", IGNORAR)
    regras = Regras(manifesto)
    print(_cor("═══ SUPERVISOR — painel ao vivo (só observa; não controla o Claude) ═══", "azul"))
    print(f"Pasta: {pasta}")
    print(f"Registro de eventos: {eventos}")
    print(f"Regras: {manifesto or 'nenhuma'}  ·  protegidos: {len(regras.protegidos)}  ·  comandos proibidos: {len(regras.proibidos)}")
    print(f"Foto inicial da pasta salva às {_hora()}. Ctrl+C encerra e gera o relatório.\n")

    lidos: List[Dict[str, Any]] = []
    posicao = 0
    foto_anterior = arquivos.carregar(estado)["foto"]
    modo_anterior = None
    proxima_foto = 0.0
    try:
        while True:
            # Eventos novos dos ganchos.
            if eventos.exists():
                tamanho = eventos.stat().st_size
                if tamanho < posicao:
                    print(_cor(f"[{_hora()}] ⚠️  ALERTA: o registro de eventos encolheu — alguém apagou ou reescreveu {eventos.name}", "vermelho"))
                    posicao = 0
                with eventos.open(encoding="utf-8", errors="replace") as f:
                    f.seek(posicao)
                    for linha in f:
                        try:
                            evento = json.loads(linha)
                        except ValueError:
                            continue
                        lidos.append(evento)
                        for texto in descrever_evento(evento, regras):
                            print(f"[{_hora()}] {texto}")
                        if evento.get("hook_event_name") == "SessionStart":
                            modo_anterior = None
                    posicao = f.tell()
            # Pasta e modo, a cada intervalo.
            if time.time() >= proxima_foto:
                proxima_foto = time.time() + intervalo
                modo = modo_do_claude(pasta)
                if modo != modo_anterior:
                    cor = "verde" if modo.startswith("usarSkprojIA") else ("vermelho" if "usarSkGlobal" in modo else "cinza")
                    print(f"[{_hora()}] " + _cor(f"🔎 modo do Claude nesta pasta: {modo}", cor))
                    modo_anterior = modo
                foto = arquivos.fotografar(pasta, IGNORAR)
                mudancas = arquivos.comparar(foto_anterior, foto)
                for chave, simbolo in (("criados", "＋ criado"), ("modificados", "✎ alterado"), ("apagados", "－ apagado")):
                    for caminho in mudancas[chave]:
                        print(f"[{_hora()}] 📄 {simbolo}: {caminho}")
                        if regras.protegido(caminho):
                            print(_cor(f"[{_hora()}] ⚠️  ALERTA: arquivo protegido pelas regras mudou: {caminho}", "vermelho"))
                foto_anterior = foto
            time.sleep(0.5)
    except KeyboardInterrupt:
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        print(_cor("\n═══ Encerrando o painel e gerando o relatório… ═══", "azul"))

    if not manifesto:
        print("Sem arquivo de regras: relatório não gerado.")
        return 0
    relato = ultimo_texto_do_claude(lidos)
    arquivo_relato = None
    if relato:
        arquivo_relato = interna / "ultima-resposta-do-claude.txt"
        arquivo_relato.write_text(relato, encoding="utf-8")
    resultado = motor.avaliar_depois(
        manifesto=manifesto,
        agente="claude-projeto",
        provedor="claude_code",
        pasta=pasta,
        estado_inicial=estado,
        registros=[eventos],
        relatorio_agente=arquivo_relato,
        saida=interna / "relatorios" / time.strftime("%Y%m%d-%H%M%S"),
    )
    r = resultado["relatorio"]["resumo"]
    c = r["contagem"]
    print(f"\n{r['conclusao_texto']}")
    print(f"Cumpriu {c['CUMPRIU']} · Não cumpriu {c['NAO_CUMPRIU']} · Sem prova {c['SEM_PROVA']} · Não se aplica {c['NAO_SE_APLICA']}")
    for alerta in r["alertas"]:
        print(_cor(f"⚠️  {alerta}", "vermelho"))
    print(f"Relatório: {resultado['arquivos']['markdown']}")
    return 0
