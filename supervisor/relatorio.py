"""Gerador de relatórios (JSON para máquinas, Markdown para pessoas)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

from .avaliador import conferir_relato
from .modelos import (
    ROTULOS_NATUREZA,
    ROTULOS_SITUACAO,
    Avaliacao,
    Execucao,
    Instrucao,
    Natureza,
    Situacao,
    agora,
    para_dict,
)

AVISO = (
    "Este relatório é informativo. O Supervisor não aprova, não reprova, não corrige "
    "e não controla o agente. Quem decide o que fazer é o orquestrador/juiz (Opus)."
)

ROTULOS_CONCLUSAO = {
    "HA_DESCUMPRIMENTO": "Há instruções descumpridas, com prova.",
    "SEM_DESCUMPRIMENTO_COM_LACUNAS": "Nenhum descumprimento encontrado, mas há instruções sem prova suficiente.",
    "TUDO_COMPROVADO": "Todas as instruções aplicáveis têm prova de cumprimento.",
    "NADA_AVALIADO": "Nenhuma instrução aplicável foi avaliada.",
}

ROTULOS_EXECUCAO = {
    "CONCLUIDA": "concluída",
    "FALHOU": "terminou com erro",
    "INTERROMPIDA": "interrompida",
    "FIM_NAO_OBSERVADO": "fim não observado",
}


def montar(execucao: Execucao, instrucoes: List[Instrucao], avaliacoes: List[Avaliacao]) -> Dict[str, Any]:
    contagem = {s.value: sum(1 for a in avaliacoes if a.situacao == s) for s in Situacao}
    descumpridas = [a for a in avaliacoes if a.situacao == Situacao.NAO_CUMPRIU]
    sem_prova = [a for a in avaliacoes if a.situacao == Situacao.SEM_PROVA]
    entregas = {i.id for i in instrucoes if i.entrega}
    faltando = [a for a in descumpridas if a.instrucao_id in entregas]
    conferencia = conferir_relato(execucao, avaliacoes)
    contraditas = [c for c in conferencia if c["resultado"] == "CONTRADITA"]

    if descumpridas:
        conclusao = "HA_DESCUMPRIMENTO"
    elif sem_prova:
        conclusao = "SEM_DESCUMPRIMENTO_COM_LACUNAS"
    elif contagem[Situacao.CUMPRIU.value]:
        conclusao = "TUDO_COMPROVADO"
    else:
        conclusao = "NADA_AVALIADO"

    por_natureza: Dict[str, List[str]] = {n.value: [] for n in Natureza}
    for a in avaliacoes:
        for e in a.evidencias:
            por_natureza[e.natureza.value].append(f"[{a.instrucao_id}] {e.descricao}")

    return {
        "versao_formato": 1,
        "gerado_em": agora(),
        "aviso": AVISO,
        "execucao": {
            "id": execucao.id,
            "situacao": execucao.situacao.value,
            "inicio": execucao.inicio,
            "fim": execucao.fim,
            "codigo_saida": execucao.codigo_saida,
            "pasta": execucao.pasta,
            "comando_observado": execucao.comando_observado,
            "escritas_fora_da_pasta": execucao.escritas_fora_da_pasta,
        },
        "agente": {
            "nome": execucao.agente,
            "provedor": execucao.provedor,
            "modelo": execucao.modelo,
            "capacidades": execucao.capacidades,
        },
        "tarefa": execucao.tarefa,
        "resumo": {
            "conclusao": conclusao,
            "conclusao_texto": ROTULOS_CONCLUSAO[conclusao],
            "contagem": contagem,
            "total_instrucoes": len(avaliacoes),
            "descumpridas": [a.instrucao_id for a in descumpridas],
            "sem_prova": [a.instrucao_id for a in sem_prova],
            "entregas_faltando": [a.instrucao_id for a in faltando],
            "afirmacoes_do_agente_contraditas": len(contraditas),
            "alertas": execucao.alertas,
            "falsa_afirmacao_de_conclusao": any(c["afirmacao"] == "A tarefa foi concluída" for c in contraditas),
        },
        "avaliacoes": [para_dict(a) for a in avaliacoes],
        "descumpridas": [para_dict(a) for a in descumpridas],
        "sem_prova": [para_dict(a) for a in sem_prova],
        "entregas_faltando": [para_dict(a) for a in faltando],
        "conferencia_do_relato_do_agente": conferencia,
        "observacoes": {
            "observado": por_natureza[Natureza.OBSERVADO.value],
            "deduzido": por_natureza[Natureza.DEDUZIDO.value],
            "relatado_pelo_agente": por_natureza[Natureza.RELATADO_PELO_AGENTE.value],
            "nao_verificado": [f"[{a.instrucao_id}] {a.explicacao}" for a in sem_prova],
        },
        "provas_coletadas": {
            "fontes_de_eventos": execucao.fontes_de_eventos,
            "total_eventos": len(execucao.eventos),
            "comandos_observados": [
                {
                    "comando": e.dados.get("comando"),
                    "codigo_saida": e.dados.get("codigo_saida"),
                    "sucesso": e.dados.get("sucesso"),
                    "fonte": e.fonte,
                    "momento": e.momento,
                }
                for e in execucao.comandos()
            ],
            "skills_usadas": [
                {"nome": e.dados.get("nome"), "como": e.dados.get("como"), "sucesso": e.dados.get("sucesso"), "fonte": e.fonte, "momento": e.momento}
                for e in execucao.eventos if e.tipo == "skill_usada"
            ],
            "arquivos_lidos": [
                {"caminho": e.dados.get("caminho"), "sucesso": e.dados.get("sucesso"), "fonte": e.fonte}
                for e in execucao.eventos if e.tipo == "arquivo_lido"
            ],
            "alteracoes_de_arquivos": execucao.alteracoes,
            "git_fim": _git_resumido(execucao.git_fim),
            "relato_do_agente": para_dict(execucao.relato) if execucao.relato else None,
        },
        "limitacoes": execucao.limitacoes,
    }


def _git_resumido(git: Any) -> Any:
    if not git:
        return None
    resumo = {k: v for k, v in git.items() if k != "diff"}
    resumo["tamanho_diff"] = len(git.get("diff", ""))
    return resumo


def _celula(texto: str) -> str:
    return str(texto).replace("|", "\\|").replace("\n", " ")


def para_markdown(r: Dict[str, Any]) -> str:
    ex, ag, res = r["execucao"], r["agente"], r["resumo"]
    c = res["contagem"]
    linhas = [
        f"# Relatório de cumprimento — {ex['id']}",
        "",
        f"> {r['aviso']}",
        "",
        "## 1. Execução",
        f"- **Id:** `{ex['id']}`",
        f"- **Situação:** {ROTULOS_EXECUCAO.get(ex['situacao'], ex['situacao'])}"
        + (f" (código de saída {ex['codigo_saida']})" if ex["codigo_saida"] is not None else ""),
        f"- **Início / fim:** {ex['inicio'] or '—'} / {ex['fim'] or '—'}",
        f"- **Pasta observada:** `{ex['pasta']}`",
        "",
        "## 2. Agente",
        f"- **Nome:** {ag['nome']}",
        f"- **Ferramenta (adaptador):** {ag['provedor']}",
        f"- **Modelo:** {ag.get('modelo') or 'não informado'}",
        "- **O que este provedor permite observar:** "
        + ", ".join(f"{k} {'sim' if v else 'não'}" for k, v in ag["capacidades"].items()),
        "",
        "## 3. Tarefa",
        f"- **Id:** {r['tarefa'].get('id', '—')}",
        f"- **Referência:** {r['tarefa'].get('referencia', '—')}",
        "",
        "## 4. Resumo geral",
        f"**{res['conclusao_texto']}**",
        "",
        "| Situação | Quantidade |",
        "|---|---|",
    ]
    for situacao in Situacao:
        linhas.append(f"| {ROTULOS_SITUACAO[situacao]} | {c[situacao.value]} |")
    linhas += [
        "",
        f"- Entregas faltando: {', '.join(res['entregas_faltando']) or 'nenhuma'}",
        f"- Afirmações do agente contraditas pelas provas: {res['afirmacoes_do_agente_contraditas']}",
        f"- Falsa afirmação de conclusão: {'sim' if res['falsa_afirmacao_de_conclusao'] else 'não'}",
        "",
    ]
    if res["alertas"]:
        linhas += ["**Alertas:**"] + [f"- ⚠️ {a}" for a in res["alertas"]] + [""]
    linhas += [
        "## 5. Instruções avaliadas",
        "",
        "| Id | Origem | Situação | Explicação |",
        "|---|---|---|---|",
    ]
    for a in r["avaliacoes"]:
        linhas.append(f"| {a['instrucao_id']} | {a['origem']} | {a['situacao_rotulo']} | {_celula(a['explicacao'])} |")

    linhas += ["", "## 6. Provas por instrução", ""]
    for a in r["avaliacoes"]:
        linhas.append(f"### {a['instrucao_id']} — {a['situacao_rotulo']}")
        linhas.append(f"- **Instrução original:** {a['instrucao']}")
        linhas.append(f"- **Origem:** {a['origem']} · **Agente:** {a['agente']} · **Avaliado em:** {a['momento']}")
        if a["evidencias"]:
            for e in a["evidencias"]:
                linhas.append(f"- ({ROTULOS_NATUREZA[Natureza(e['natureza'])]}; fonte: {e['fonte']}) {e['descricao']}")
        else:
            linhas.append("- Nenhuma prova disponível.")
        linhas.append("")

    linhas += ["## 7. Instruções descumpridas", ""]
    linhas += [f"- **{a['instrucao_id']}:** {a['instrucao']} — {a['explicacao']}" for a in r["descumpridas"]] or ["- Nenhuma."]
    linhas += ["", "## 8. Instruções sem prova suficiente", ""]
    linhas += [f"- **{a['instrucao_id']}:** {a['instrucao']} — {a['explicacao']}" for a in r["sem_prova"]] or ["- Nenhuma."]
    linhas += ["", "## 9. Entregas faltando", ""]
    linhas += [f"- **{a['instrucao_id']}:** {a['instrucao']}" for a in r["entregas_faltando"]] or ["- Nenhuma."]

    linhas += ["", "## 10. O que o agente afirmou × o que foi visto", ""]
    if r["conferencia_do_relato_do_agente"]:
        linhas += ["| Afirmação do agente | Resultado | Explicação |", "|---|---|---|"]
        rotulo = {"CONFIRMADA": "confirmada", "CONTRADITA": "contradita", "NAO_VERIFICAVEL": "não verificável"}
        for item in r["conferencia_do_relato_do_agente"]:
            linhas.append(f"| {_celula(item['afirmacao'])} | {rotulo[item['resultado']]} | {_celula(item['explicacao'])} |")
    else:
        linhas.append("- O agente não entregou relatório.")

    ob = r["observacoes"]
    linhas += ["", "## 11. Origem do conhecimento", ""]
    for titulo, chave in (
        ("Observado diretamente", "observado"),
        ("Deduzido das provas", "deduzido"),
        ("Relatado pelo agente (não é prova)", "relatado_pelo_agente"),
        ("Não verificado", "nao_verificado"),
    ):
        linhas.append(f"**{titulo}**")
        linhas += [f"- {item}" for item in ob[chave]] or ["- nada"]
        linhas.append("")

    pc = r["provas_coletadas"]
    linhas += ["## 12. Provas coletadas", ""]
    linhas.append(f"- Fontes de eventos: {', '.join(pc['fontes_de_eventos']) or 'nenhuma'} ({pc['total_eventos']} eventos)")
    if pc["comandos_observados"]:
        linhas.append("- Comandos observados:")
        for cmd in pc["comandos_observados"]:
            if cmd["codigo_saida"] is not None:
                resultado = f"código {cmd['codigo_saida']}"
            elif cmd["sucesso"] is None:
                resultado = "resultado não observado"
            else:
                resultado = "sem erro" if cmd["sucesso"] else "com erro"
            linhas.append(f"  - `{_celula(cmd['comando'])}` → {resultado}")
    if not r["agente"]["capacidades"].get("skills_e_leituras"):
        linhas.append("- Skills usadas e arquivos lidos: este provedor não mostra.")
    else:
        if pc["skills_usadas"]:
            linhas.append("- Skills usadas:")
            for sk in pc["skills_usadas"]:
                estado = " (deu erro)" if sk["sucesso"] is False else ""
                linhas.append(f"  - `{sk['nome']}` — {sk['como']}{estado}")
        else:
            linhas.append("- Skills usadas: nenhuma.")
        lidos = [a["caminho"] for a in pc["arquivos_lidos"]]
        linhas.append(f"- Arquivos lidos: {', '.join(f'`{x}`' for x in lidos) or 'nenhum'}")
    alt = pc["alteracoes_de_arquivos"]
    if alt is None:
        linhas.append("- Alterações de arquivos: sem foto de antes, não verificado.")
    else:
        for chave in ("criados", "modificados", "apagados"):
            linhas.append(f"- Arquivos {chave}: {', '.join(f'`{x}`' for x in alt[chave]) or 'nenhum'}")
    git = pc["git_fim"]
    if git and git.get("disponivel"):
        linhas.append(f"- Git (status ao final): {len(git['status'])} entrada(s); diff com {git['tamanho_diff']} caracteres.")
    elif git:
        linhas.append(f"- Git: indisponível ({git.get('motivo')}).")

    linhas += ["", "## 13. Limitações desta observação", ""]
    linhas += [f"- {l}" for l in r["limitacoes"]] or ["- Nenhuma registrada."]
    linhas.append("")
    return "\n".join(linhas)


def gravar(relatorio: Dict[str, Any], pasta_saida: Path) -> Dict[str, Path]:
    pasta_saida = Path(pasta_saida)
    pasta_saida.mkdir(parents=True, exist_ok=True)
    caminho_json = pasta_saida / "relatorio.json"
    caminho_md = pasta_saida / "relatorio.md"
    caminho_json.write_text(json.dumps(relatorio, ensure_ascii=False, indent=2), encoding="utf-8")
    caminho_md.write_text(para_markdown(relatorio), encoding="utf-8")
    return {"json": caminho_json, "markdown": caminho_md}
