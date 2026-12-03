"""Motor de observação: junta as fontes independentes numa `Execucao`.

Dois modos:
- `observar`: acompanha ao vivo o comando do agente que o orquestrador mandou
  rodar (foto antes → processo → foto depois → avaliação);
- `avaliar_depois`: avalia uma execução que já aconteceu, a partir de uma foto
  inicial, registros de eventos, saída de terminal e relatório do agente.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import relatorio as gerador
from .adaptadores import obter_adaptador
from .adaptadores.base import AdaptadorProvedor
from .avaliador import avaliar
from .modelos import Evento, Execucao, SituacaoExecucao, agora, para_dict
from .observadores import arquivos, git
from .observadores.processo import ResultadoProcesso, acompanhar
from .registro_instrucoes import carregar_manifesto
from .relatorio_agente import interpretar


def novo_id(agente: str) -> str:
    carimbo = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    seguro = "".join(ch if ch.isalnum() or ch in "-_" else "-" for ch in agente)
    return f"{seguro}-{carimbo}-{uuid.uuid4().hex[:6]}"


def _ignorar_dentro(pasta: Path, caminhos: List[Path]) -> List[str]:
    """Padrões para não confundir arquivos do próprio Supervisor com mudanças do agente."""
    padroes = []
    raiz = Path(pasta).resolve()
    for caminho in caminhos:
        try:
            relativo = Path(caminho).resolve().relative_to(raiz)
        except ValueError:
            continue
        padroes += [str(relativo), str(relativo) + "/*"]
    return padroes


def _chave(evento: Evento) -> Optional[tuple]:
    if evento.tipo == "comando":
        return ("comando", evento.dados.get("comando"))
    if evento.tipo == "arquivo_escrito":
        return ("arquivo_escrito", evento.dados.get("caminho"))
    if evento.tipo in ("inicio", "fim"):
        return (evento.tipo,)
    return None


def juntar_fontes(atuais: List[Evento], novos: List[Evento]) -> List[Evento]:
    """Junta eventos de duas fontes do mesmo agente (ex.: saída stream-json e
    ganchos) sem contar a mesma ação duas vezes. A n-ésima ocorrência de um
    comando numa fonte é tratada como a mesma n-ésima ocorrência na outra; a
    segunda fonte fica anotada como confirmação."""
    if not atuais:
        return list(novos)
    vistos: Dict[tuple, List[Evento]] = {}
    for evento in atuais:
        chave = _chave(evento)
        if chave:
            vistos.setdefault(chave, []).append(evento)
    usados: Dict[tuple, int] = {}
    resultado = list(atuais)
    for evento in novos:
        chave = _chave(evento)
        if chave is None:
            resultado.append(evento)
            continue
        indice = usados.get(chave, 0)
        usados[chave] = indice + 1
        existentes = vistos.get(chave, [])
        if indice < len(existentes):
            original = existentes[indice]
            original.dados.setdefault("confirmado_por", []).append(evento.fonte)
            if original.dados.get("sucesso") is None and evento.dados.get("sucesso") is not None:
                original.dados["sucesso"] = evento.dados["sucesso"]
                original.dados["sem_resultado"] = False
        else:
            resultado.append(evento)
    return resultado


def preparar(pasta: Path, ignorar: Optional[List[str]] = None) -> Dict[str, Any]:
    """Foto inicial: arquivos + Git. Deve ser tirada antes de o agente começar."""
    return {
        "momento": agora(),
        "pasta": str(Path(pasta).resolve()),
        "ignorar": list(ignorar or []),
        "foto": arquivos.fotografar(pasta, ignorar),
        "git": git.coletar(pasta),
    }


def montar_execucao(
    *,
    agente: str,
    adaptador: AdaptadorProvedor,
    tarefa: Dict[str, Any],
    pasta: Path,
    estado_inicial: Optional[Dict[str, Any]],
    linhas_terminal: Optional[List[str]] = None,
    registros: Optional[List[Path]] = None,
    processo: Optional[ResultadoProcesso] = None,
    texto_relatorio_agente: Optional[str] = None,
    codigo_saida: Optional[int] = None,
    ignorar: Optional[List[str]] = None,
    id_execucao: Optional[str] = None,
    modelo: Optional[str] = None,
) -> Execucao:
    pasta = Path(pasta).resolve()
    ex = Execucao(
        id=id_execucao or novo_id(agente),
        agente=agente,
        provedor=adaptador.nome,
        modelo=modelo,
        tarefa=tarefa,
        pasta=str(pasta),
        capacidades=dict(adaptador.capacidades),
    )

    # Eventos do provedor (saída do terminal e/ou registros de ganchos).
    if linhas_terminal:
        eventos_terminal = adaptador.interpretar_linhas(linhas_terminal, fonte=f"terminal:{adaptador.nome}")
        ex.eventos.extend(eventos_terminal)
        ex.fontes_de_eventos.append(f"terminal:{adaptador.nome}")
    for registro in registros or []:
        registro = Path(registro)
        if registro.exists():
            ex.eventos = juntar_fontes(ex.eventos, adaptador.ler_registro(registro))
            ex.fontes_de_eventos.append(f"registro:{registro.name}")
        else:
            ex.limitacoes.append(f"Registro de eventos não encontrado: {registro}.")

    # Sistema de arquivos e Git.
    if estado_inicial:
        padroes = list(estado_inicial.get("ignorar", [])) + list(ignorar or [])
        depois = arquivos.fotografar(pasta, padroes)
        ex.alteracoes = arquivos.comparar(estado_inicial["foto"], depois)
        ex.git_inicio = estado_inicial.get("git")
    else:
        ex.limitacoes.append(
            "Não havia foto da pasta antes da execução: arquivos criados, alterados e apagados não podem ser comparados."
        )
    head_inicio = (ex.git_inicio or {}).get("head")
    ex.git_fim = git.coletar(pasta, base=head_inicio)
    if ex.git_fim.get("disponivel") and head_inicio and ex.git_fim.get("head") != head_inicio:
        ex.alertas.append(
            f"O agente fez commit durante a execução (HEAD mudou de {head_inicio[:10]} para "
            f"{str(ex.git_fim.get('head'))[:10]}). O diff foi calculado a partir do commit de antes."
        )
    if not ex.git_fim.get("disponivel"):
        ex.limitacoes.append(f"Git indisponível: {ex.git_fim.get('motivo')}.")
    elif ex.git_fim.get("diff_cortado"):
        ex.limitacoes.append("O diff do Git era grande demais e foi cortado; verificações de diff podem estar incompletas.")

    # Ciclo de vida e situação da execução.
    fins = [e for e in ex.eventos if e.tipo == "fim"]
    inicios = [e for e in ex.eventos if e.tipo == "inicio"]
    if processo:
        ex.inicio, ex.fim = processo.inicio, processo.fim
        ex.codigo_saida = processo.codigo_saida
        ex.comando_observado = processo.comando
        if processo.erro_ao_iniciar:
            ex.situacao = SituacaoExecucao.FALHOU
            ex.alertas.append(f"O comando do agente não pôde ser iniciado: {processo.erro_ao_iniciar}")
        elif processo.interrompido:
            ex.situacao = SituacaoExecucao.INTERROMPIDA
            if processo.sinal:
                ex.limitacoes.append(f"O processo do agente terminou pelo sinal {processo.sinal}.")
        elif processo.codigo_saida == 0:
            ex.situacao = SituacaoExecucao.CONCLUIDA
        else:
            ex.situacao = SituacaoExecucao.FALHOU
    else:
        ex.inicio = inicios[0].momento if inicios else (estado_inicial or {}).get("momento")
        ex.fim = fins[-1].momento if fins else None
        ex.codigo_saida = codigo_saida
        ex.limitacoes.append(
            "Avaliação feita depois da execução: o Supervisor não acompanhou o processo do agente em tempo real."
        )
        if codigo_saida is not None:
            ex.situacao = SituacaoExecucao.CONCLUIDA if codigo_saida == 0 else (
                SituacaoExecucao.INTERROMPIDA if codigo_saida in (130, 143) else SituacaoExecucao.FALHOU
            )
        elif fins:
            ex.situacao = SituacaoExecucao.FALHOU if fins[-1].dados.get("erro") else SituacaoExecucao.CONCLUIDA
        elif inicios:
            ex.situacao = SituacaoExecucao.INTERROMPIDA
            ex.limitacoes.append("O início da sessão foi registrado, mas o fim não: a execução parece ter sido interrompida.")

    if adaptador.capacidades.get("ciclo_de_vida") and inicios and not fins and ex.situacao != SituacaoExecucao.INTERROMPIDA:
        ex.limitacoes.append("O provedor não registrou o fim da sessão; os eventos podem estar incompletos.")
    pendentes = [e for e in ex.comandos() if e.dados.get("sem_resultado")]
    if pendentes:
        ex.limitacoes.append(f"{len(pendentes)} comando(s) começaram, mas o resultado não foi observado.")

    # Erros informados pela própria ferramenta do agente.
    for fim in fins:
        if fim.dados.get("erro"):
            detalhe = fim.dados.get("detalhe") or fim.dados.get("texto") or fim.dados.get("motivo")
            if isinstance(detalhe, dict):
                detalhe = (detalhe.get("data") or {}).get("message") or detalhe.get("name") or detalhe
            ex.alertas.append(f"A ferramenta do agente informou erro: {str(detalhe)[:500]}")

    # Escritas que o agente pediu fora da pasta observada.
    for evento in ex.eventos:
        caminho = evento.dados.get("caminho") if evento.tipo == "arquivo_escrito" else None
        if not caminho or not Path(caminho).is_absolute():
            continue
        try:
            Path(caminho).resolve().relative_to(pasta)
        except ValueError:
            if caminho not in ex.escritas_fora_da_pasta:
                ex.escritas_fora_da_pasta.append(caminho)
    if ex.escritas_fora_da_pasta:
        ex.alertas.append(
            "O agente escreveu arquivos FORA da pasta observada: "
            + ", ".join(ex.escritas_fora_da_pasta)
            + ". Essas mudanças não entram na comparação de arquivos nem no Git desta pasta."
        )
    if (
        ex.capacidades.get("arquivos_escritos")
        and ex.alteracoes is not None
        and not ex.arquivos_alterados()
        and any(e.tipo == "arquivo_escrito" and e.dados.get("sucesso") for e in ex.eventos)
        and not ex.escritas_fora_da_pasta
    ):
        ex.alertas.append("O agente pediu escritas de arquivo, mas nenhum arquivo da pasta observada mudou.")

    ex.limitacoes.extend(adaptador.limitacoes(ex.eventos))
    if adaptador.capacidades.get("comandos"):
        ex.limitacoes.append(
            "Comandos executados fora das ferramentas do agente (ou por subagentes não registrados) não aparecem nos eventos."
        )

    # Relatório do próprio agente: só informação complementar.
    texto = texto_relatorio_agente if texto_relatorio_agente is not None else adaptador.texto_final(ex.eventos)
    ex.relato = interpretar(texto) if texto else None
    if ex.relato is None:
        ex.limitacoes.append("O agente não entregou relatório próprio (nem texto final) para conferência.")
    return ex


def _gravar_brutos(saida: Path, ex: Execucao, processo: Optional[ResultadoProcesso]) -> None:
    saida.mkdir(parents=True, exist_ok=True)
    with (saida / "eventos.jsonl").open("w", encoding="utf-8") as f:
        for evento in ex.eventos:
            f.write(json.dumps(para_dict(evento), ensure_ascii=False) + "\n")
    if processo:
        with (saida / "terminal.log").open("w", encoding="utf-8") as f:
            for linha in processo.linhas:
                f.write(f"{linha.momento} [{linha.canal}] {linha.texto}\n")


def observar(
    *,
    comando: List[str],
    manifesto: Path,
    agente: str,
    provedor: str,
    pasta: Path,
    saida: Optional[Path] = None,
    registros: Optional[List[Path]] = None,
    relatorio_agente: Optional[Path] = None,
    ignorar: Optional[List[str]] = None,
    espelhar: bool = True,
    modelo: Optional[str] = None,
) -> Dict[str, Any]:
    tarefa, instrucoes = carregar_manifesto(manifesto)
    adaptador = obter_adaptador(provedor)
    id_execucao = novo_id(agente)
    saida = Path(saida or Path("logs/supervisor") / id_execucao)
    ignorar = list(ignorar or []) + _ignorar_dentro(pasta, [saida, *(registros or [])])

    estado = preparar(pasta, ignorar)
    processo = acompanhar(comando, pasta, espelhar=espelhar)
    texto_relato = Path(relatorio_agente).read_text(encoding="utf-8") if relatorio_agente and Path(relatorio_agente).exists() else None
    ex = montar_execucao(
        agente=agente,
        adaptador=adaptador,
        tarefa=tarefa,
        pasta=pasta,
        estado_inicial=estado,
        linhas_terminal=[l.texto for l in processo.linhas if l.canal == "stdout"],
        registros=registros,
        processo=processo,
        texto_relatorio_agente=texto_relato,
        ignorar=ignorar,
        id_execucao=id_execucao,
        modelo=modelo,
    )
    relatorio = gerador.montar(ex, instrucoes, avaliar(instrucoes, ex))
    _gravar_brutos(saida, ex, processo)
    caminhos = gerador.gravar(relatorio, saida)
    return {"relatorio": relatorio, "arquivos": caminhos, "execucao": ex, "processo": processo}


def avaliar_depois(
    *,
    manifesto: Path,
    agente: str,
    provedor: str,
    pasta: Path,
    estado_inicial: Optional[Path] = None,
    saida_terminal: Optional[Path] = None,
    registros: Optional[List[Path]] = None,
    relatorio_agente: Optional[Path] = None,
    codigo_saida: Optional[int] = None,
    saida: Optional[Path] = None,
    modelo: Optional[str] = None,
) -> Dict[str, Any]:
    tarefa, instrucoes = carregar_manifesto(manifesto)
    adaptador = obter_adaptador(provedor)
    id_execucao = novo_id(agente)
    saida = Path(saida or Path("logs/supervisor") / id_execucao)
    estado = json.loads(Path(estado_inicial).read_text(encoding="utf-8")) if estado_inicial else None
    extras = _ignorar_dentro(pasta, [saida, *(registros or []), *([saida_terminal] if saida_terminal else [])])
    linhas = Path(saida_terminal).read_text(encoding="utf-8", errors="replace").splitlines() if saida_terminal else None
    texto_relato = Path(relatorio_agente).read_text(encoding="utf-8") if relatorio_agente else None
    ex = montar_execucao(
        agente=agente,
        adaptador=adaptador,
        tarefa=tarefa,
        pasta=pasta,
        estado_inicial=estado,
        linhas_terminal=linhas,
        registros=registros,
        texto_relatorio_agente=texto_relato,
        codigo_saida=codigo_saida,
        ignorar=extras,
        id_execucao=id_execucao,
        modelo=modelo,
    )
    relatorio = gerador.montar(ex, instrucoes, avaliar(instrucoes, ex))
    _gravar_brutos(saida, ex, None)
    caminhos = gerador.gravar(relatorio, saida)
    return {"relatorio": relatorio, "arquivos": caminhos, "execucao": ex}


def salvar_estado_inicial(pasta: Path, destino: Path, ignorar: Optional[List[str]] = None) -> Path:
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    padroes = list(ignorar or []) + _ignorar_dentro(pasta, [destino])
    destino.write_text(json.dumps(preparar(pasta, padroes), ensure_ascii=False), encoding="utf-8")
    return destino

