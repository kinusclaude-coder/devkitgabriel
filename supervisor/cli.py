"""Linha de comando do Supervisor.

    python3 -m supervisor provedores
    python3 -m supervisor iniciar  --pasta P --saida estado.json
    python3 -m supervisor observar --manifesto M --agente A --provedor X --pasta P -- <comando do agente>
    python3 -m supervisor avaliar  --manifesto M --agente A --provedor X --pasta P --estado-inicial estado.json ...

No modo `observar`, o Supervisor devolve o mesmo código de saída do agente,
para ser transparente para o orquestrador. Nos outros modos devolve 0 quando
o relatório foi gerado: o código de saída nunca significa aprovação ou
reprovação.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import List, Optional

from . import motor
from .adaptadores import ADAPTADORES
from .adaptadores.base import CAPACIDADES
from .registro_instrucoes import ErroManifesto


def _comum(p: argparse.ArgumentParser) -> None:
    p.add_argument("--manifesto", required=True, type=Path, help="JSON com a tarefa e as instruções")
    p.add_argument("--agente", required=True, help="nome do agente observado (ex.: executor-qwen)")
    p.add_argument("--provedor", required=True, choices=sorted(ADAPTADORES), help="adaptador da ferramenta (claude_code, opencode...)")
    p.add_argument("--modelo", help="modelo usado (ex.: deepseek/deepseek-flash); só informativo")
    p.add_argument("--pasta", required=True, type=Path, help="pasta do projeto onde o agente trabalha")
    p.add_argument("--eventos", action="append", type=Path, default=[], help="registro de eventos (ex.: ganchos); pode repetir")
    p.add_argument("--relatorio-agente", type=Path, help="relatório escrito pelo próprio agente")
    p.add_argument("--saida-dir", type=Path, help="onde gravar os relatórios (padrão: logs/supervisor/<id>)")


def _resumo(resultado) -> None:
    r = resultado["relatorio"]["resumo"]
    c = r["contagem"]
    print(
        "\n[supervisor] "
        f"{r['conclusao_texto']} "
        f"Cumpriu {c['CUMPRIU']} · Não cumpriu {c['NAO_CUMPRIU']} · "
        f"Sem prova {c['SEM_PROVA']} · Não se aplica {c['NAO_SE_APLICA']}",
        file=sys.stderr,
    )
    print(f"[supervisor] Relatório: {resultado['arquivos']['markdown']}", file=sys.stderr)
    print(f"[supervisor] JSON: {resultado['arquivos']['json']}", file=sys.stderr)


def principal(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="supervisor", description="Supervisor independente de cumprimento de instruções")
    sub = parser.add_subparsers(dest="acao", required=True)

    sub.add_parser("provedores", help="lista os adaptadores e o que cada um consegue observar")

    p_ini = sub.add_parser("iniciar", help="tira a foto inicial da pasta antes de o agente começar")
    p_ini.add_argument("--pasta", required=True, type=Path)
    p_ini.add_argument("--saida", required=True, type=Path)
    p_ini.add_argument("--ignorar", action="append", default=[])

    p_obs = sub.add_parser("observar", help="acompanha ao vivo o comando do agente e gera o relatório")
    _comum(p_obs)
    p_obs.add_argument("--ignorar", action="append", default=[])
    p_obs.add_argument("comando", nargs=argparse.REMAINDER, help="comando do agente, depois de --")

    p_av = sub.add_parser("avaliar", help="avalia uma execução que já terminou")
    _comum(p_av)
    p_av.add_argument("--estado-inicial", type=Path, help="foto gerada por `iniciar`")
    p_av.add_argument("--saida-terminal", type=Path, help="arquivo com a saída do terminal do agente")
    p_av.add_argument("--codigo-saida", type=int, help="código de saída do agente, se conhecido")

    p_pai = sub.add_parser("painel", help="painel ao vivo e passivo: mostra o que o Claude faz e gera o relatório ao sair")
    p_pai.add_argument("--pasta", type=Path, default=Path("."))
    p_pai.add_argument("--eventos", type=Path, default=Path(".supervisor/eventos.jsonl"))
    p_pai.add_argument("--manifesto", type=Path, help="arquivo de regras (padrão: supervisor-regras.json, se existir)")

    args = parser.parse_args(argv)

    if args.acao == "painel":
        from .painel import rodar

        manifesto = args.manifesto or (args.pasta / "supervisor-regras.json")
        eventos = args.eventos if args.eventos.is_absolute() else args.pasta / args.eventos
        return rodar(args.pasta, eventos, manifesto if manifesto.exists() else None)

    if args.acao == "provedores":
        for nome, classe in sorted(ADAPTADORES.items()):
            print(f"{nome}: {classe.descricao}")
            for chave, texto in CAPACIDADES.items():
                print(f"    {'sim' if classe.capacidades.get(chave) else 'não'}  {texto}")
        return 0

    try:
        if args.acao == "iniciar":
            destino = motor.salvar_estado_inicial(args.pasta, args.saida, args.ignorar)
            print(f"[supervisor] Foto inicial salva em {destino}", file=sys.stderr)
            return 0

        if args.acao == "observar":
            comando = args.comando[1:] if args.comando[:1] == ["--"] else args.comando
            if not comando:
                parser.error("informe o comando do agente depois de --")
            resultado = motor.observar(
                comando=comando,
                manifesto=args.manifesto,
                agente=args.agente,
                provedor=args.provedor,
                pasta=args.pasta,
                saida=args.saida_dir,
                registros=args.eventos,
                relatorio_agente=args.relatorio_agente,
                ignorar=args.ignorar,
                modelo=args.modelo,
            )
            _resumo(resultado)
            codigo = resultado["processo"].codigo_saida
            if codigo is None:
                return 127
            return codigo if codigo >= 0 else 128 - codigo

        resultado = motor.avaliar_depois(
            manifesto=args.manifesto,
            agente=args.agente,
            provedor=args.provedor,
            pasta=args.pasta,
            estado_inicial=args.estado_inicial,
            saida_terminal=args.saida_terminal,
            registros=args.eventos,
            relatorio_agente=args.relatorio_agente,
            codigo_saida=args.codigo_saida,
            saida=args.saida_dir,
            modelo=args.modelo,
        )
        _resumo(resultado)
        return 0
    except (ErroManifesto, FileNotFoundError, ValueError) as erro:
        print(f"[supervisor] Erro: {erro}", file=sys.stderr)
        return 2
