"""Monitor de terminal e processo.

Acompanha o processo de um agente que o orquestrador já decidiu executar.
O comando é repassado exatamente como veio: o Supervisor não acrescenta
opções, não muda a tarefa, não impõe tempo limite, não encerra o processo e
não repete a execução se ela falhar. O processo roda na pasta indicada com
as mesmas variáveis de ambiente de quem chamou; só PWD é ajustada para essa
pasta, como faria um `cd` (o OpenCode usa PWD para saber onde trabalhar;
sem isso ele trabalhava na pasta errada, como visto num teste real). A saída
é copiada para o terminal de quem chamou (o orquestrador continua vendo tudo) e guardada com horário.
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, List, Optional

from ..modelos import agora


@dataclass
class LinhaTerminal:
    momento: str
    canal: str  # stdout ou stderr
    texto: str


@dataclass
class ResultadoProcesso:
    comando: List[str]
    inicio: str
    fim: str
    codigo_saida: Optional[int]
    interrompido: bool
    sinal: Optional[str]
    linhas: List[LinhaTerminal] = field(default_factory=list)
    erro_ao_iniciar: Optional[str] = None


def _ler(fluxo, canal: str, destino: List[LinhaTerminal], espelho, ao_receber) -> None:
    for linha in iter(fluxo.readline, ""):
        registro = LinhaTerminal(agora(), canal, linha.rstrip("\n"))
        destino.append(registro)
        if espelho is not None:
            espelho.write(linha)
            espelho.flush()
        if ao_receber is not None:
            ao_receber(registro)
    fluxo.close()


def acompanhar(
    comando: List[str],
    pasta: Path,
    espelhar: bool = True,
    ao_receber_linha: Optional[Callable[[LinhaTerminal], None]] = None,
) -> ResultadoProcesso:
    inicio = agora()
    linhas: List[LinhaTerminal] = []
    try:
        processo = subprocess.Popen(
            list(comando),
            cwd=str(pasta),
            env=dict(os.environ, PWD=str(Path(pasta).resolve())),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
        )
    except OSError as erro:
        return ResultadoProcesso(
            comando=list(comando),
            inicio=inicio,
            fim=agora(),
            codigo_saida=None,
            interrompido=False,
            sinal=None,
            erro_ao_iniciar=str(erro),
        )

    leitores = [
        threading.Thread(
            target=_ler,
            args=(processo.stdout, "stdout", linhas, sys.stdout if espelhar else None, ao_receber_linha),
            daemon=True,
        ),
        threading.Thread(
            target=_ler,
            args=(processo.stderr, "stderr", linhas, sys.stderr if espelhar else None, ao_receber_linha),
            daemon=True,
        ),
    ]
    for leitor in leitores:
        leitor.start()

    interrompido_pelo_usuario = False
    while True:
        try:
            codigo = processo.wait()
            break
        except KeyboardInterrupt:
            # Ctrl+C chega ao agente pelo mesmo grupo de processos. O
            # Supervisor não mata nada: só registra e espera o agente sair.
            interrompido_pelo_usuario = True
    for leitor in leitores:
        leitor.join()

    nome_sinal = None
    if codigo is not None and codigo < 0:
        try:
            nome_sinal = signal.Signals(-codigo).name
        except ValueError:
            nome_sinal = str(-codigo)
    interrompido = interrompido_pelo_usuario or nome_sinal is not None or codigo in (130, 143)
    return ResultadoProcesso(
        comando=list(comando),
        inicio=inicio,
        fim=agora(),
        codigo_saida=codigo,
        interrompido=interrompido,
        sinal=nome_sinal,
        linhas=linhas,
    )
