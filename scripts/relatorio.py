#!/usr/bin/env python3
"""Relatório de tokens e custos por modelo e papel neste projeto.

Fontes (todas locais, nada é enviado para fora):
  Claude Code  ~/.claude/projects/<pasta-do-projeto>/   (conversas, papéis chamados e subagentes)
  OpenCode     opencode session list / export            (DeepSeek, Qwen e outros)
  Codex        ~/.codex/sessions/                        (sessões com a pasta deste projeto)
  Jev          handoff/jev/*.resposta.json

Uso: python3 scripts/relatorio.py [--desde AAAA-MM-DD] [--salvar]
"""
import argparse
import datetime as dt
import glob
import json
import os
import re
import subprocess
import tempfile
from collections import defaultdict
from pathlib import Path

# US$ por milhão de tokens: entrada, saída, leitura de cache (preço de tabela da API).
# Gravação de cache: entrada × 1,25 (5 minutos) ou × 2 (1 hora).
PRECOS_CLAUDE = {
    "claude-opus-5-5": (4.0, 20.0, 0.20),
    "claude-sonnet-5-5": (2.0, 10.0, 0.20),
    "claude-haiku-4-5": (1.0, 5.0, 0.10),
    "claude-fable-5-1": (10.0, 50.0, 0.25),
}
PRECO_JEV = 0.042e-6  # US$ por token de entrada (scripts/jev-decidir.mjs)
PAPEL_RE = re.compile(r"Você foi chamado como (EXECUTOR|CORRETOR|JUIZ|AUDITOR)")


def raiz_do_projeto():
    try:
        r = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=True)
        return Path(r.stdout.strip()).resolve()
    except Exception:
        return Path.cwd().resolve()


def nova_linha():
    return {"sessoes": set(), "entrada": 0, "saida": 0, "raciocinio": 0, "cache_lido": 0, "cache_gravado": 0,
            "custo": 0.0, "custo_conhecido": True}


def papel_do_texto(texto, padrao):
    m = PAPEL_RE.search(texto or "")
    return m.group(1).lower() if m else padrao


def texto_de(conteudo):
    if isinstance(conteudo, str):
        return conteudo
    if isinstance(conteudo, list):
        return " ".join(c.get("text", "") for c in conteudo if isinstance(c, dict))
    return ""


def ler_claude(raiz, desde, linhas):
    pasta = Path.home() / ".claude" / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(raiz))
    arquivos = glob.glob(str(pasta / "*.jsonl")) + glob.glob(str(pasta / "**" / "*.jsonl"), recursive=True)
    for arq in sorted(set(arquivos)):
        subagente = "/subagents/" in arq
        papel, por_msg = None, {}
        for linha in open(arq, encoding="utf-8", errors="replace"):
            try:
                d = json.loads(linha)
            except ValueError:
                continue
            m = d.get("message") or {}
            if papel is None and d.get("type") == "user" and not subagente:
                papel = papel_do_texto(texto_de(m.get("content")), "sessão principal (orquestrador e juiz)")
            u, mid, modelo = m.get("usage"), m.get("id"), m.get("model", "")
            if not u or not mid or not modelo.startswith("claude-"):
                continue
            if desde and d.get("timestamp", "")[:10] < desde:
                continue
            cc = u.get("cache_creation") or {}
            v = [u.get("input_tokens", 0), u.get("output_tokens", 0), u.get("cache_read_input_tokens", 0),
                 cc.get("ephemeral_5m_input_tokens", 0), cc.get("ephemeral_1h_input_tokens", 0),
                 u.get("cache_creation_input_tokens", 0)]
            antigo = por_msg.get(mid, (modelo, [0] * 6))[1]
            por_msg[mid] = (modelo, [max(a, b) for a, b in zip(antigo, v)])
        papel = "subagente" if subagente else (papel or "sessão principal (orquestrador e juiz)")
        for modelo, (ent, sai, lido, g5, g1, gtot) in por_msg.values():
            if g5 + g1 < gtot:
                g5 += gtot - g5 - g1
            l = linhas[("Claude", modelo, papel)]
            l["sessoes"].add(arq)
            l["entrada"] += ent
            l["saida"] += sai
            l["cache_lido"] += lido
            l["cache_gravado"] += g5 + g1
            p = next((v for k, v in PRECOS_CLAUDE.items() if modelo.startswith(k)), None)  # aceita nome com data
            if p:
                l["custo"] += (ent * p[0] + sai * p[1] + lido * p[2] + g5 * p[0] * 1.25 + g1 * p[0] * 2) / 1e6
            else:
                l["custo_conhecido"] = False


def ler_opencode(raiz, desde, linhas):
    try:
        r = subprocess.run(["opencode", "session", "list", "--format", "json"], cwd=raiz,
                           capture_output=True, text=True, timeout=120)
        sessoes = json.loads(r.stdout or "[]")
    except Exception:
        return
    for s in sessoes:
        if Path(s.get("directory", "")).resolve() != raiz:
            continue
        if desde and dt.datetime.fromtimestamp(s["created"] / 1000).strftime("%Y-%m-%d") < desde:
            continue
        try:  # a saída do export vem cortada quando lida por cano; gravar em arquivo vem completa
            with tempfile.TemporaryFile("w+", encoding="utf-8") as f:
                subprocess.run(["opencode", "export", s["id"]], cwd=raiz, stdout=f, stderr=subprocess.DEVNULL, timeout=120)
                f.seek(0)
                bruto = f.read()
            d = json.loads(bruto[bruto.find("{"):])
        except Exception:
            continue
        papel = None
        for m in d.get("messages", []):
            info = m.get("info", m)
            if info.get("role") == "user" and papel is None:
                t = " ".join(p.get("text", "") for p in m.get("parts", []) if isinstance(p, dict))
                padrao = "corretor" if re.search(r"(?i)corre[çc][ãa]o|bug.?fix|repair", t) else "executor"
                papel = papel_do_texto(t, padrao)
            if info.get("role") != "assistant":
                continue
            modelo = f'{info.get("providerID")}/{info.get("modelID")}'
            t = info.get("tokens") or {}
            l = linhas[("OpenCode", modelo, papel or "executor")]
            l["sessoes"].add(s["id"])
            l["entrada"] += t.get("input", 0)
            l["saida"] += t.get("output", 0)
            l["raciocinio"] += t.get("reasoning", 0)
            l["cache_lido"] += (t.get("cache") or {}).get("read", 0)
            l["cache_gravado"] += (t.get("cache") or {}).get("write", 0)
            l["custo"] += info.get("cost") or 0


def ler_codex(raiz, desde, linhas):
    for arq in glob.glob(str(Path.home() / ".codex" / "sessions" / "**" / "rollout-*.jsonl"), recursive=True):
        cwd = modelo = data = None
        papel, total = None, None
        for linha in open(arq, encoding="utf-8", errors="replace"):
            try:
                d = json.loads(linha)
            except ValueError:
                continue
            p = d.get("payload") if isinstance(d.get("payload"), dict) else {}
            if d.get("type") == "session_meta":
                cwd, data = p.get("cwd"), (p.get("timestamp") or d.get("timestamp") or "")[:10]
            elif d.get("type") == "turn_context":
                modelo = p.get("model") or modelo
            elif p.get("type") == "message" and p.get("role") == "user" and papel is None:
                t = texto_de(p.get("content"))
                if "Você foi chamado como" in t or not t.lstrip().startswith("<"):
                    papel = papel_do_texto(t, "sessão Codex")
            elif p.get("type") == "token_count" and (p.get("info") or {}).get("total_token_usage"):
                total = p["info"]["total_token_usage"]
        if not cwd or Path(cwd).resolve() != raiz or not total:
            continue
        if desde and data and data < desde:
            continue
        l = linhas[("Codex", modelo or "codex", papel or "sessão Codex")]
        l["sessoes"].add(arq)
        lido = total.get("cached_input_tokens", 0)
        l["entrada"] += total.get("input_tokens", 0) - lido
        l["cache_lido"] += lido
        l["saida"] += total.get("output_tokens", 0)
        l["raciocinio"] += total.get("reasoning_output_tokens", 0)
        l["custo_conhecido"] = False


def ler_jev(raiz, desde, linhas):
    for arq in glob.glob(str(raiz / "handoff" / "jev" / "*.resposta.json")):
        if desde and dt.datetime.fromtimestamp(os.path.getmtime(arq)).strftime("%Y-%m-%d") < desde:
            continue
        try:
            ent = (json.load(open(arq, encoding="utf-8")).get("usage") or {}).get("input_tokens", 0)
        except ValueError:
            continue
        l = linhas[("Jev", "jev-latest", "decisões (Jev)")]
        l["sessoes"].add(arq)
        l["entrada"] += ent
        l["custo"] += ent * PRECO_JEV


def n(x):
    return f"{x:,}".replace(",", ".")


def montar(raiz, desde, linhas):
    hoje = dt.date.today().strftime("%d/%m/%Y")
    periodo = f"desde {desde}" if desde else "todo o histórico"
    out = [f"# Gastos de IA — {raiz.name} ({periodo}, gerado em {hoje})", "",
           "| Papel | Modelo | Onde | Sessões | Entrada | Saída | Pensar | Cache lido | Cache gravado | Custo (US$) |",
           "|---|---|---|---|---|---|---|---|---|---|"]
    por_modelo, total = defaultdict(float), 0.0
    for (fonte, modelo, papel), l in sorted(linhas.items(), key=lambda kv: -kv[1]["custo"]):
        custo = f'{l["custo"]:.4f}' if l["custo_conhecido"] else "assinatura"
        out.append(f'| {papel} | {modelo} | {fonte} | {len(l["sessoes"])} | {n(l["entrada"])} | {n(l["saida"])} | '
                   f'{n(l["raciocinio"])} | {n(l["cache_lido"])} | {n(l["cache_gravado"])} | {custo} |')
        por_modelo[modelo] += l["custo"]
        total += l["custo"]
    out += ["", "**Custo por modelo:** " + " · ".join(f"{m}: US$ {c:.4f}" for m, c in
                                                   sorted(por_modelo.items(), key=lambda kv: -kv[1])),
            "", f"**Total: US$ {total:.4f}**", "",
            "Observações:",
            "- Claude: preço de tabela da API. Na assinatura do Claude Code não há cobrança por token; o uso desconta do limite do plano. "
            "\"Pensar\" do Claude já está dentro de \"Saída\".",
            "- OpenCode: custo informado pelo próprio OpenCode (modelos locais, como o Qwen, custam US$ 0).",
            "- Codex: coberto pela assinatura; só os tokens são mostrados.",
            "- Papel: lido do aviso \"Você foi chamado como ...\" de `scripts/chamar-papel.sh`. Chamadas antigas, sem esse aviso, "
            "aparecem como sessão principal, executor ou corretor."]
    return "\n".join(out)


def main():
    a = argparse.ArgumentParser(description="Relatório de tokens e custos por modelo e papel.")
    a.add_argument("--desde", help="só a partir desta data (AAAA-MM-DD)")
    a.add_argument("--salvar", action="store_true", help="grava em docs/relatorios/")
    args = a.parse_args()
    raiz = raiz_do_projeto()
    linhas = defaultdict(nova_linha)
    for ler in (ler_claude, ler_opencode, ler_codex, ler_jev):
        ler(raiz, args.desde, linhas)
    texto = montar(raiz, args.desde, linhas) if linhas else "Nenhum uso de IA encontrado para este projeto."
    print(texto)
    if args.salvar:
        destino = raiz / "docs" / "relatorios" / f"gastos-{dt.date.today().isoformat()}.md"
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(texto + "\n", encoding="utf-8")
        print(f"\nSalvo em {destino.relative_to(raiz)}")


if __name__ == "__main__":
    main()
