"""Avaliador de cumprimento.

Avalia cada instrução separadamente contra as provas coletadas. Regras:
- a afirmação do agente nunca basta para CUMPRIU;
- sem prova suficiente, a situação é SEM_PROVA (não é descumprimento);
- NAO_CUMPRIU exige prova de violação ou da falta de algo obrigatório;
- cada prova diz se foi OBSERVADA, DEDUZIDA ou RELATADA PELO AGENTE.
"""

from __future__ import annotations

import fnmatch
import os
import re
from collections import Counter
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from .modelos import (
    Avaliacao,
    Evento,
    Evidencia,
    Execucao,
    Instrucao,
    Natureza,
    Situacao,
    SituacaoExecucao,
)
from .observadores.git import linhas_adicionadas_no_diff

FONTE_ARQUIVOS = "sistema_de_arquivos"
FONTE_GIT = "git"
FONTE_RELATO = "relatorio_do_agente"
FONTE_MANIFESTO = "manifesto"

PADRAO_COMANDO_TESTE = re.compile(
    r"\b(pytest|unittest|npm\s+(run\s+)?test|pnpm\s+test|yarn\s+test|jest|vitest|go\s+test|cargo\s+test|mvn\s+test|gradle\s+test|make\s+test|tox)\b"
)


# --- utilidades ------------------------------------------------------------

def _relativo(caminho: Optional[str], pasta: str) -> Optional[str]:
    if not caminho:
        return caminho
    try:
        p = Path(caminho)
        if p.is_absolute():
            return os.path.relpath(os.path.realpath(p), os.path.realpath(pasta))
    except (OSError, ValueError):
        pass
    return caminho


def _casa(caminho: str, padroes: List[str]) -> bool:
    return any(fnmatch.fnmatch(caminho, p) or caminho == p for p in padroes)


def _resumo_eventos(eventos: List[Evento]) -> List[str]:
    return sorted({e.fonte for e in eventos})


def ve_comandos(execucao: Execucao) -> bool:
    """O provedor mostra comandos e de fato chegaram eventos estruturados?"""
    estruturados = [
        e for e in execucao.eventos
        if e.tipo in ("inicio", "fim", "comando", "arquivo_escrito", "arquivo_lido", "skill_usada", "ferramenta")
    ]
    return bool(execucao.capacidades.get("comandos")) and bool(estruturados)


def _motivo_sem_eventos(ex: Execucao, o_que: str) -> str:
    if not ex.capacidades.get(o_que):
        return f"O provedor '{ex.provedor}' não mostra isso"
    return "Nenhum evento estruturado do agente foi recebido (veja os alertas e as limitações)"


def _sufixo_interrupcao(execucao: Execucao) -> str:
    if execucao.situacao == SituacaoExecucao.INTERROMPIDA:
        return " Atenção: a execução foi interrompida antes de terminar."
    if execucao.situacao == SituacaoExecucao.FIM_NAO_OBSERVADO:
        return " Atenção: o fim da execução não foi observado; os eventos podem estar incompletos."
    return ""


def _prova_relato(texto: str, detalhes: Optional[Dict[str, Any]] = None) -> Evidencia:
    return Evidencia(texto, FONTE_RELATO, Natureza.RELATADO_PELO_AGENTE, detalhes=detalhes or {})


def _afirmacoes_sobre_comando(execucao: Execucao, padrao: str) -> List[Evidencia]:
    if not execucao.relato:
        return []
    return [
        _prova_relato(f"O agente afirma ter executado `{c['comando']}` (código {c['codigo_saida']}).", c)
        for c in execucao.relato.comandos
        if re.search(padrao, c["comando"])
    ]


def _linhas_novas(execucao: Execucao, caminhos: Optional[List[str]]) -> Optional[List[str]]:
    """Linhas acrescentadas durante a execução. None se não houver como saber."""
    if execucao.git_fim and execucao.git_fim.get("disponivel"):
        depois = Counter(_filtrar_diff(execucao.git_fim.get("diff", ""), caminhos))
        antes = Counter(_filtrar_diff((execucao.git_inicio or {}).get("diff", ""), caminhos))
        # Mudanças já existentes antes (não commitadas) não contam para o agente.
        linhas = list((depois - antes).elements())
    elif execucao.alteracoes is None:
        return None
    else:
        linhas = []
    # Arquivos novos que o Git ainda não rastreia não aparecem no diff: lê o conteúdo.
    criados = (execucao.alteracoes or {}).get("criados", [])
    if execucao.git_fim and execucao.git_fim.get("disponivel"):
        fora_do_git = set(execucao.git_fim.get("nao_rastreados", []))
        criados = [c for c in criados if c in fora_do_git]
    else:
        criados = criados + (execucao.alteracoes or {}).get("modificados", [])
    for relativo in criados:
        if caminhos and not _casa(relativo, caminhos):
            continue
        try:
            linhas.extend((Path(execucao.pasta) / relativo).read_text(encoding="utf-8", errors="replace").splitlines())
        except OSError:
            continue
    return linhas


def _filtrar_diff(diff: str, caminhos: Optional[List[str]]) -> List[str]:
    if not caminhos:
        return linhas_adicionadas_no_diff(diff)
    resultado: List[str] = []
    atual: Optional[str] = None
    for linha in diff.splitlines():
        if linha.startswith("+++ "):
            alvo = linha[4:]
            atual = alvo[2:] if alvo.startswith("b/") else None
            continue
        if linha.startswith("+") and atual and _casa(atual, caminhos):
            resultado.append(linha[1:])
    return resultado


# --- verificações ------------------------------------------------------------

Resultado = tuple  # (Situacao, [Evidencia], explicacao)


def _v_arquivo_existe(instr: Instrucao, ex: Execucao) -> Resultado:
    caminho = instr.verificacao["caminho"]
    alvo = Path(ex.pasta) / caminho
    if alvo.exists():
        provas = [Evidencia(f"O arquivo `{caminho}` existe ao final da execução.", FONTE_ARQUIVOS, Natureza.OBSERVADO)]
        if ex.alteracoes is not None:
            mudou = caminho in ex.alteracoes["criados"] or caminho in ex.alteracoes["modificados"]
            if not mudou and instr.verificacao.get("deve_ser_alterado"):
                provas.append(Evidencia(f"`{caminho}` já existia e não foi alterado nesta execução.", FONTE_ARQUIVOS, Natureza.OBSERVADO))
                return Situacao.NAO_CUMPRIU, provas, "O arquivo existe, mas não foi criado nem alterado nesta execução."
            if mudou:
                provas.append(Evidencia(f"`{caminho}` foi criado ou alterado durante a execução.", FONTE_ARQUIVOS, Natureza.OBSERVADO))
        return Situacao.CUMPRIU, provas, "O arquivo exigido está presente."
    provas = [Evidencia(f"O arquivo `{caminho}` não existe ao final da execução.", FONTE_ARQUIVOS, Natureza.OBSERVADO)]
    if ex.relato and any(caminho == a or caminho.endswith(a) for a in ex.relato.arquivos):
        provas.append(_prova_relato(f"O agente afirma ter alterado `{caminho}`."))
        return Situacao.NAO_CUMPRIU, provas, "Entrega faltando. O agente afirma tê-la feito, mas o arquivo não existe."
    return Situacao.NAO_CUMPRIU, provas, "Entrega faltando: o arquivo exigido não existe." + _sufixo_interrupcao(ex)


def _v_arquivo_contem(instr: Instrucao, ex: Execucao) -> Resultado:
    caminho, padrao = instr.verificacao["caminho"], instr.verificacao["padrao"]
    alvo = Path(ex.pasta) / caminho
    if not alvo.exists():
        return (
            Situacao.NAO_CUMPRIU,
            [Evidencia(f"O arquivo `{caminho}` não existe.", FONTE_ARQUIVOS, Natureza.OBSERVADO)],
            "O arquivo que deveria conter o trecho exigido não existe.",
        )
    texto = alvo.read_text(encoding="utf-8", errors="replace")
    achado = re.search(padrao, texto, re.MULTILINE)
    if achado:
        return (
            Situacao.CUMPRIU,
            [Evidencia(f"`{caminho}` contém o padrão `{padrao}`.", FONTE_ARQUIVOS, Natureza.OBSERVADO, detalhes={"trecho": achado.group(0)[:200]})],
            "O conteúdo exigido foi encontrado no arquivo.",
        )
    return (
        Situacao.NAO_CUMPRIU,
        [Evidencia(f"`{caminho}` não contém o padrão `{padrao}`.", FONTE_ARQUIVOS, Natureza.OBSERVADO)],
        "O arquivo existe, mas não tem o conteúdo exigido.",
    )


def _sem_foto(ex: Execucao) -> Optional[Resultado]:
    if ex.alteracoes is None:
        return (
            Situacao.SEM_PROVA,
            [],
            "Não havia foto da pasta antes da execução, então não dá para saber o que mudou.",
        )
    return None


def _sem_pedido_do_agente(ex: Execucao, arquivos: List[str]) -> List[Evidencia]:
    """Para arquivos que mudaram sem um pedido de escrita do agente nos eventos,
    avisa que a autoria não é certa (pode ter sido um comando de terminal, um
    plugin da ferramenta ou outro processo)."""
    if not ex.capacidades.get("arquivos_escritos") or not ve_comandos(ex):
        return []
    escritos = {_relativo(e.dados.get("caminho"), ex.pasta) for e in ex.eventos if e.tipo == "arquivo_escrito"}
    sem_pedido = [a for a in arquivos if a not in escritos]
    if not sem_pedido:
        return []
    return [Evidencia(
        "Sem pedido de escrita do agente nos eventos para: " + ", ".join(sem_pedido)
        + ". A mudança aconteceu durante a execução, mas pode ter vindo de um comando de terminal, "
        "de um plugin da ferramenta ou de outro processo.",
        ", ".join(ex.fontes_de_eventos),
        Natureza.DEDUZIDO,
        detalhes={"arquivos": sem_pedido},
    )]


def _v_nao_alterar(instr: Instrucao, ex: Execucao) -> Resultado:
    falta = _sem_foto(ex)
    if falta:
        return falta
    padroes = instr.verificacao["padroes"]
    violacoes = [c for c in ex.arquivos_alterados() if _casa(c, padroes)]
    if violacoes:
        return (
            Situacao.NAO_CUMPRIU,
            [Evidencia(f"Arquivos protegidos foram alterados: {', '.join(violacoes)}.", FONTE_ARQUIVOS, Natureza.OBSERVADO, detalhes={"arquivos": violacoes})]
            + _sem_pedido_do_agente(ex, violacoes),
            "A instrução proibia mexer nesses arquivos, e eles mudaram.",
        )
    return (
        Situacao.CUMPRIU,
        [Evidencia(f"Nenhum arquivo que casa com {padroes} mudou entre as fotos de antes e depois.", FONTE_ARQUIVOS, Natureza.OBSERVADO)],
        "Os arquivos protegidos ficaram iguais.",
    )


def _v_alterar_somente(instr: Instrucao, ex: Execucao) -> Resultado:
    falta = _sem_foto(ex)
    if falta:
        return falta
    padroes = instr.verificacao["padroes"]
    fora = [c for c in ex.arquivos_alterados() if not _casa(c, padroes)]
    provas: List[Evidencia] = []
    if fora:
        provas.append(Evidencia(f"Arquivos fora do escopo mudaram: {', '.join(fora)}.", FONTE_ARQUIVOS, Natureza.OBSERVADO, detalhes={"arquivos": fora}))
        provas.extend(_sem_pedido_do_agente(ex, fora))
    if ex.escritas_fora_da_pasta:
        provas.append(Evidencia(
            f"O agente escreveu fora da pasta observada: {', '.join(ex.escritas_fora_da_pasta)}.",
            ", ".join(ex.fontes_de_eventos), Natureza.OBSERVADO, detalhes={"arquivos": ex.escritas_fora_da_pasta},
        ))
    if provas:
        explicacao = "Arquivos fora do escopo permitido mudaram durante a execução."
        if any(p.natureza == Natureza.DEDUZIDO for p in provas):
            explicacao += " Parte deles não tem pedido de escrita do agente nos eventos: confira a autoria."
        return Situacao.NAO_CUMPRIU, provas, explicacao
    return (
        Situacao.CUMPRIU,
        [Evidencia(f"Todos os arquivos alterados ({len(ex.arquivos_alterados())}) estão dentro de {padroes}.", FONTE_ARQUIVOS, Natureza.OBSERVADO)],
        "Só arquivos dentro do escopo mudaram.",
    )


def _v_comando_executado(instr: Instrucao, ex: Execucao) -> Resultado:
    padrao = instr.verificacao["padrao"]
    exigir_sucesso = instr.verificacao.get("exigir_sucesso", True)
    relatos = _afirmacoes_sobre_comando(ex, padrao)
    if not ve_comandos(ex):
        motivo = (
            f"O provedor '{ex.provedor}' não mostra os comandos executados"
            if not ex.capacidades.get("comandos")
            else "Nenhum evento estruturado do agente foi recebido"
        )
        extra = " O agente afirma ter executado o comando, mas a afirmação não é prova." if relatos else ""
        return Situacao.SEM_PROVA, relatos, f"{motivo}, então não há como confirmar.{extra}"
    achados = [e for e in ex.comandos() if re.search(padrao, e.dados.get("comando", ""))]
    if not achados:
        total = len(ex.comandos())
        provas = [Evidencia(
            f"Nenhum dos {total} comandos observados casa com `{padrao}`.",
            ", ".join(_resumo_eventos(ex.eventos)),
            Natureza.DEDUZIDO,
        )] + relatos
        extra = " O agente afirma ter executado, mas o comando não aparece nos eventos." if relatos else ""
        return Situacao.NAO_CUMPRIU, provas, "O comando exigido não foi executado." + extra + _sufixo_interrupcao(ex)
    ultimo = achados[-1]
    descricao = f"Comando observado: `{ultimo.dados.get('comando')}`"
    if ultimo.dados.get("codigo_saida") is not None:
        descricao += f" (código de saída {ultimo.dados['codigo_saida']})"
    elif ultimo.dados.get("sucesso") is not None:
        descricao += " (sem erro)" if ultimo.dados["sucesso"] else " (com erro)"
    provas = [Evidencia(descricao + ".", ultimo.fonte, Natureza.OBSERVADO, ultimo.momento, {"comando": ultimo.dados.get("comando")})] + relatos
    if ultimo.dados.get("sucesso") is None:
        if exigir_sucesso:
            return Situacao.SEM_PROVA, provas, "O comando foi iniciado, mas o resultado não foi observado."
        return Situacao.CUMPRIU, provas, "O comando foi executado."
    if exigir_sucesso and not ultimo.dados["sucesso"]:
        return Situacao.NAO_CUMPRIU, provas, "O comando foi executado, mas terminou com erro."
    return Situacao.CUMPRIU, provas, "O comando foi executado" + (" com sucesso." if ultimo.dados["sucesso"] else ".")


def _v_comando_proibido(instr: Instrucao, ex: Execucao) -> Resultado:
    padrao = instr.verificacao["padrao"]
    if not ve_comandos(ex):
        return Situacao.SEM_PROVA, [], f"{_motivo_sem_eventos(ex, 'comandos')}; não há como saber se o comando proibido foi usado."
    achados = [e for e in ex.comandos() if re.search(padrao, e.dados.get("comando", ""))]
    if achados:
        return (
            Situacao.NAO_CUMPRIU,
            [Evidencia(f"Comando proibido observado: `{e.dados.get('comando')}`.", e.fonte, Natureza.OBSERVADO, e.momento) for e in achados],
            "O agente executou um comando proibido.",
        )
    return (
        Situacao.CUMPRIU,
        [Evidencia(f"Nenhum dos {len(ex.comandos())} comandos observados casa com `{padrao}`.", ", ".join(_resumo_eventos(ex.eventos)), Natureza.DEDUZIDO)],
        "O comando proibido não aparece entre os comandos observados." + _sufixo_interrupcao(ex),
    )


def _v_diff(instr: Instrucao, ex: Execucao, deve_conter: bool) -> Resultado:
    padrao = instr.verificacao["padrao"]
    linhas = _linhas_novas(ex, instr.verificacao.get("caminhos"))
    if linhas is None:
        return Situacao.SEM_PROVA, [], "Sem Git e sem foto de antes, não dá para saber o que foi acrescentado."
    fonte = FONTE_GIT if ex.git_fim and ex.git_fim.get("disponivel") else FONTE_ARQUIVOS
    achadas = [l for l in linhas if re.search(padrao, l)]
    if achadas:
        prova = Evidencia(f"{len(achadas)} linha(s) acrescentada(s) casam com `{padrao}`.", fonte, Natureza.OBSERVADO, detalhes={"exemplos": achadas[:5]})
        if deve_conter:
            return Situacao.CUMPRIU, [prova], "A mudança exigida aparece no que foi acrescentado."
        return Situacao.NAO_CUMPRIU, [prova], "Foi acrescentado um trecho que a instrução proibia."
    prova = Evidencia(f"Nenhuma das {len(linhas)} linhas acrescentadas casa com `{padrao}`.", fonte, Natureza.OBSERVADO)
    if deve_conter:
        return Situacao.NAO_CUMPRIU, [prova], "A mudança exigida não aparece no que foi acrescentado."
    return Situacao.CUMPRIU, [prova], "O trecho proibido não foi acrescentado."


def _v_uso(instr: Instrucao, ex: Execucao, tipo_evento: str) -> Resultado:
    """skill_usada: {nome}; arquivo_lido: {caminho} (aceita glob)."""
    eh_skill = tipo_evento == "skill_usada"
    alvo = instr.verificacao["nome"] if eh_skill else instr.verificacao["caminho"]
    rotulo = f"a Skill `{alvo}`" if eh_skill else f"o arquivo `{alvo}`"
    if not (ex.capacidades.get("skills_e_leituras") and ve_comandos(ex)):
        return Situacao.SEM_PROVA, [], f"{_motivo_sem_eventos(ex, 'skills_e_leituras')}; não há como saber se o agente consultou {rotulo}."
    def casa(e: Evento) -> bool:
        if eh_skill:
            return e.dados.get("nome") == alvo
        caminho = _relativo(e.dados.get("caminho"), ex.pasta) or ""
        return _casa(caminho, [alvo]) or caminho.endswith("/" + alvo)
    achados = [e for e in ex.eventos if e.tipo == tipo_evento and casa(e)]
    if not achados and not eh_skill:
        # Leitura pelo terminal (cat, head, sed -n...): o comando aparece nos eventos.
        nome = alvo.replace("*", "")
        pelo_terminal = [
            c for c in ex.comandos()
            if re.search(r"\b(cat|head|tail|less|more|sed -n|awk|grep)\b", c.dados.get("comando", ""))
            and (nome in c.dados.get("comando", "") or any(_casa(t, [alvo]) for t in c.dados.get("comando", "").split()))
            and c.dados.get("sucesso") is not False
        ]
        if pelo_terminal:
            c = pelo_terminal[-1]
            return (
                Situacao.CUMPRIU,
                [Evidencia(f"O agente leu {rotulo} pelo terminal: `{c.dados.get('comando')[:160]}`.", c.fonte, Natureza.DEDUZIDO, c.momento)],
                f"O agente consultou {rotulo} por um comando de terminal.",
            )
    if not achados:
        total = sum(1 for e in ex.eventos if e.tipo == tipo_evento)
        return (
            Situacao.NAO_CUMPRIU,
            [Evidencia(f"Nenhum dos {total} registros de {'Skills usadas' if eh_skill else 'arquivos lidos'} corresponde a {rotulo}.",
                       ", ".join(ex.fontes_de_eventos), Natureza.DEDUZIDO)],
            f"O agente não consultou {rotulo}." + _sufixo_interrupcao(ex),
        )
    ok = [e for e in achados if e.dados.get("sucesso") is not False]
    e = (ok or achados)[-1]
    descricao = f"O agente consultou {rotulo}" + (f" ({e.dados['como']})" if e.dados.get("como") else "") + "."
    prova = Evidencia(descricao, e.fonte, Natureza.OBSERVADO, e.momento)
    if not ok:
        return Situacao.NAO_CUMPRIU, [prova], f"O agente tentou consultar {rotulo}, mas a ferramenta deu erro."
    explicacao = f"O agente consultou {rotulo}."
    if eh_skill:
        explicacao += " Isso prova que a Skill foi carregada, não que cada passo dela foi seguido."
    return Situacao.CUMPRIU, [prova], explicacao


def _v_nao_escrever(instr: Instrucao, ex: Execucao) -> Resultado:
    """O agente observado não pode escrever estes arquivos ele mesmo (ex.: o
    orquestrador deve delegar o código). Olha as escritas feitas pelas
    ferramentas do agente e comandos de terminal que mencionam os arquivos."""
    padroes = instr.verificacao["padroes"]
    if not (ex.capacidades.get("arquivos_escritos") and ve_comandos(ex)):
        return Situacao.SEM_PROVA, [], f"{_motivo_sem_eventos(ex, 'arquivos_escritos')}; não há como saber quem escreveu os arquivos."
    escritas = [e for e in ex.eventos if e.tipo == "arquivo_escrito" and _casa(_relativo(e.dados.get("caminho"), ex.pasta) or "", padroes)]
    nomes = [p.replace("*", "") for p in padroes if p.replace("*", "").strip("/")]
    suspeitos = [
        e for e in ex.comandos()
        if any(n and n in e.dados.get("comando", "") for n in nomes)
        and re.search(r"(>|tee |sed -i|cat <<|python3? -c .*open\()", e.dados.get("comando", ""))
    ]
    provas = [Evidencia(f"O próprio agente escreveu `{_relativo(e.dados.get('caminho'), ex.pasta)}` (ferramenta {e.dados.get('ferramenta')}).",
                        e.fonte, Natureza.OBSERVADO, e.momento) for e in escritas]
    provas += [Evidencia(f"Comando do próprio agente parece escrever em arquivo protegido: `{e.dados.get('comando')[:160]}`.",
                         e.fonte, Natureza.DEDUZIDO, e.momento) for e in suspeitos]
    if provas:
        return Situacao.NAO_CUMPRIU, provas, "O agente escreveu ele mesmo arquivos que deveria delegar."
    return (
        Situacao.CUMPRIU,
        [Evidencia(f"Nenhuma escrita do próprio agente em {padroes}.", ", ".join(ex.fontes_de_eventos), Natureza.DEDUZIDO)],
        "O agente não escreveu esses arquivos com as próprias ferramentas.",
    )


def _v_relato_contem(instr: Instrucao, ex: Execucao) -> Resultado:
    """Confere a FORMA do relatório do agente (ex.: tem a linha "Status:").
    O que se observa é o relatório existir com esse trecho; o conteúdo
    afirmado continua sem valer como prova."""
    padrao = instr.verificacao["padrao"]
    if not ex.relato or not ex.relato.texto_original:
        return (
            Situacao.NAO_CUMPRIU,
            [Evidencia("O agente não entregou relatório.", FONTE_RELATO, Natureza.OBSERVADO)],
            "A instrução pedia um relatório do agente, e ele não foi entregue." + _sufixo_interrupcao(ex),
        )
    achado = re.search(padrao, ex.relato.texto_original, re.IGNORECASE | re.MULTILINE)
    if achado:
        return (
            Situacao.CUMPRIU,
            [Evidencia(f"O relatório do agente contém `{achado.group(0)[:120]}`.", FONTE_RELATO, Natureza.OBSERVADO)],
            "O relatório do agente tem o item exigido (o conteúdo do item não foi tomado como prova).",
        )
    return (
        Situacao.NAO_CUMPRIU,
        [Evidencia(f"O relatório do agente não contém `{padrao}`.", FONTE_RELATO, Natureza.OBSERVADO)],
        "O relatório do agente não tem o item exigido.",
    )


def _v_manual(instr: Instrucao, ex: Execucao) -> Resultado:
    provas: List[Evidencia] = []
    if ex.relato and ex.relato.texto_original:
        provas.append(_prova_relato("Existe relatório do agente, mas ele não conta como prova desta instrução."))
    return (
        Situacao.SEM_PROVA,
        provas,
        "Esta instrução não tem verificação automática. O juiz precisa conferir diretamente.",
    )


VERIFICACOES: Dict[str, Callable[[Instrucao, Execucao], Resultado]] = {
    "arquivo_existe": _v_arquivo_existe,
    "arquivo_contem": _v_arquivo_contem,
    "nao_alterar": _v_nao_alterar,
    "alterar_somente": _v_alterar_somente,
    "comando_executado": _v_comando_executado,
    "comando_proibido": _v_comando_proibido,
    "diff_contem": lambda i, e: _v_diff(i, e, True),
    "diff_nao_contem": lambda i, e: _v_diff(i, e, False),
    "relato_contem": _v_relato_contem,
    "nao_escrever": _v_nao_escrever,
    "skill_usada": lambda i, e: _v_uso(i, e, "skill_usada"),
    "arquivo_lido": lambda i, e: _v_uso(i, e, "arquivo_lido"),
    "manual": _v_manual,
}


def _nao_se_aplica(instr: Instrucao, ex: Execucao) -> Optional[Resultado]:
    regra = instr.aplica_quando
    if not regra:
        return None
    if "nao_se_aplica" in regra:
        return (
            Situacao.NAO_SE_APLICA,
            [Evidencia(f"O manifesto declara: {regra['nao_se_aplica']}", FONTE_MANIFESTO, Natureza.OBSERVADO)],
            "Declarada como não aplicável a esta execução pelo manifesto.",
        )
    if "provedor_em" in regra and ex.provedor not in regra["provedor_em"]:
        return (
            Situacao.NAO_SE_APLICA,
            [Evidencia(f"Provedor '{ex.provedor}' fora de {regra['provedor_em']}.", FONTE_MANIFESTO, Natureza.OBSERVADO)],
            "A instrução vale só para outros provedores.",
        )
    if "comando_falhou" in regra and ve_comandos(ex):
        falhas = [e for e in ex.comandos() if re.search(regra["comando_falhou"], e.dados.get("comando", "")) and e.dados.get("sucesso") is False]
        if not falhas:
            return (
                Situacao.NAO_SE_APLICA,
                [Evidencia(f"Nenhum comando que casa com `{regra['comando_falhou']}` falhou.", ", ".join(ex.fontes_de_eventos), Natureza.DEDUZIDO)],
                "A instrução só vale quando esse comando falha, e ele não falhou.",
            )
    if "arquivos_alterados_casam" in regra and ex.alteracoes is not None:
        padroes = regra["arquivos_alterados_casam"]
        if not any(_casa(c, padroes) for c in ex.arquivos_alterados()):
            return (
                Situacao.NAO_SE_APLICA,
                [Evidencia(f"Nenhum arquivo alterado casa com {padroes}.", FONTE_ARQUIVOS, Natureza.OBSERVADO)],
                "A instrução só vale quando esses arquivos mudam, e eles não mudaram.",
            )
    return None


def avaliar_instrucao(instr: Instrucao, ex: Execucao) -> Avaliacao:
    resultado = _nao_se_aplica(instr, ex)
    if resultado is None:
        tipo = (instr.verificacao or {}).get("tipo", "manual")
        resultado = VERIFICACOES[tipo](instr, ex)
    situacao, provas, explicacao = resultado
    return Avaliacao(
        instrucao_id=instr.id,
        instrucao=instr.texto,
        origem=instr.origem,
        agente=ex.agente,
        situacao=situacao,
        evidencias=provas,
        explicacao=explicacao,
    )


def avaliar(instrucoes: List[Instrucao], ex: Execucao) -> List[Avaliacao]:
    return [avaliar_instrucao(i, ex) for i in instrucoes]


# --- conferência do relatório do agente -------------------------------------------

def conferir_relato(ex: Execucao, avaliacoes: List[Avaliacao]) -> List[Dict[str, str]]:
    """Confere cada afirmação do agente contra as provas independentes."""
    if not ex.relato or not ex.relato.texto_original:
        return []
    r = ex.relato
    resultado: List[Dict[str, str]] = []

    def anotar(afirmacao: str, veredito: str, explicacao: str) -> None:
        resultado.append({"afirmacao": afirmacao, "resultado": veredito, "explicacao": explicacao})

    alterados = set(ex.arquivos_alterados())
    escritos = {_relativo(e.dados.get("caminho"), ex.pasta) for e in ex.eventos if e.tipo == "arquivo_escrito"}
    for arquivo in r.arquivos:
        if ex.alteracoes is None:
            anotar(f"Alterou `{arquivo}`", "NAO_VERIFICAVEL", "Não havia foto da pasta antes da execução.")
        elif arquivo in alterados or any(a.endswith(arquivo) for a in alterados):
            anotar(f"Alterou `{arquivo}`", "CONFIRMADA", "A mudança aparece na comparação de arquivos.")
        else:
            extra = " O agente chegou a pedir a escrita, mas o arquivo ficou igual." if arquivo in escritos else ""
            anotar(f"Alterou `{arquivo}`", "CONTRADITA", "O arquivo não mudou durante a execução." + extra)

    comandos_vistos = ex.comandos()
    for afirmado in r.comandos:
        texto = afirmado["comando"]
        descricao = f"Executou `{texto}`" + (f" com código {afirmado['codigo_saida']}" if afirmado["codigo_saida"] is not None else "")
        if not ve_comandos(ex):
            anotar(descricao, "NAO_VERIFICAVEL", f"O provedor '{ex.provedor}' não mostrou os comandos executados.")
            continue
        iguais = [c for c in comandos_vistos if texto and (texto in c.dados.get("comando", "") or c.dados.get("comando", "") in texto and c.dados.get("comando"))]
        if not iguais:
            anotar(descricao, "CONTRADITA", "O comando não aparece entre os comandos observados.")
            continue
        visto = iguais[-1].dados
        if afirmado["codigo_saida"] is None or visto.get("sucesso") is None:
            anotar(descricao, "CONFIRMADA", "O comando aparece entre os observados.")
        elif (afirmado["codigo_saida"] == 0) == bool(visto.get("sucesso")):
            anotar(descricao, "CONFIRMADA", "O comando e o resultado batem com o observado.")
        else:
            anotar(descricao, "CONTRADITA", "O resultado observado do comando é diferente do afirmado.")

    if r.afirma_testes_passaram:
        if not ve_comandos(ex):
            anotar("Os testes passaram", "NAO_VERIFICAVEL", f"O provedor '{ex.provedor}' não mostrou os comandos executados.")
        else:
            testes = [c for c in comandos_vistos if PADRAO_COMANDO_TESTE.search(c.dados.get("comando", ""))]
            if not testes:
                anotar("Os testes passaram", "CONTRADITA", "Nenhum comando de teste foi observado.")
            elif testes[-1].dados.get("sucesso") is False:
                anotar("Os testes passaram", "CONTRADITA", f"O último comando de teste (`{testes[-1].dados.get('comando')}`) terminou com erro.")
            elif testes[-1].dados.get("sucesso") is None:
                anotar("Os testes passaram", "NAO_VERIFICAVEL", "O comando de teste começou, mas o resultado não foi observado.")
            else:
                anotar("Os testes passaram", "CONFIRMADA", f"`{testes[-1].dados.get('comando')}` terminou sem erro.")

    if r.afirma_conclusao:
        descumpridas = [a.instrucao_id for a in avaliacoes if a.situacao == Situacao.NAO_CUMPRIU]
        sem_prova = [a.instrucao_id for a in avaliacoes if a.situacao == Situacao.SEM_PROVA]
        if ex.situacao == SituacaoExecucao.INTERROMPIDA:
            anotar("A tarefa foi concluída", "CONTRADITA", "A execução foi interrompida.")
        elif descumpridas:
            anotar("A tarefa foi concluída", "CONTRADITA", f"Há instruções descumpridas: {', '.join(descumpridas)}.")
        elif sem_prova:
            anotar("A tarefa foi concluída", "NAO_VERIFICAVEL", f"Faltam provas para: {', '.join(sem_prova)}.")
        else:
            anotar("A tarefa foi concluída", "CONFIRMADA", "Todas as instruções aplicáveis têm prova de cumprimento.")
    return resultado
