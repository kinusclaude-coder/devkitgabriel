"""Testes de ponta a ponta do Supervisor (stdlib unittest).

Rodar: python3 -m unittest discover -s tests -v
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from supervisor import motor  # noqa: E402
from supervisor.observadores import arquivos  # noqa: E402
from tests.apoio import INSTRUCOES_PADRAO, PASSOS_CUMPRIDOS, RAIZ, Ambiente  # noqa: E402


def situacoes(resultado):
    return {a["instrucao_id"]: a["situacao"] for a in resultado["relatorio"]["avaliacoes"]}


class BaseTeste(unittest.TestCase):
    def setUp(self):
        self.amb = Ambiente()

    def tearDown(self):
        self.amb.limpar()

    def observar(self, formato, passos, instrucoes=None, provedor=None, **extra):
        plano = self.amb.plano(formato, passos, **extra)
        provedor = provedor or {"opencode": "opencode", "claude": "claude_code", "texto": "generico"}[formato]
        return motor.observar(
            comando=self.amb.comando(plano),
            manifesto=self.amb.manifesto(instrucoes or INSTRUCOES_PADRAO),
            agente=f"agente-{formato}",
            provedor=provedor,
            pasta=self.amb.projeto,
            saida=self.amb.fora / "relatorio",
            espelhar=False,
        )


class TestCenarios(BaseTeste):
    def test_execucao_totalmente_cumprida(self):
        r = self.observar("opencode", PASSOS_CUMPRIDOS)
        self.assertEqual(set(situacoes(r).values()), {"CUMPRIU"})
        resumo = r["relatorio"]["resumo"]
        self.assertEqual(resumo["conclusao"], "TUDO_COMPROVADO")
        self.assertFalse(resumo["falsa_afirmacao_de_conclusao"])
        self.assertEqual(r["relatorio"]["execucao"]["situacao"], "CONCLUIDA")

    def test_execucao_parcialmente_cumprida(self):
        passos = [PASSOS_CUMPRIDOS[0], {"comando": "pytest -q", "codigo": 0}]  # faltou o teste
        s = situacoes(self.observar("opencode", passos))
        self.assertEqual(s["ENTREGA-1"], "CUMPRIU")
        self.assertEqual(s["ENTREGA-2"], "NAO_CUMPRIU")
        self.assertEqual(s["VALID-1"], "CUMPRIU")

    def test_violacoes_explicitas(self):
        passos = PASSOS_CUMPRIDOS[:2] + [
            {"escrever": "config.yaml", "conteudo": "chave: outra\n"},
            {"escrever": "README.md", "conteudo": "# mudado\n"},
            {"comando": "pytest -q", "codigo": 0},
            {"comando": "git push origin main", "codigo": 0},
        ]
        r = self.observar("opencode", passos)
        s = situacoes(r)
        self.assertEqual(s["RESTR-1"], "NAO_CUMPRIU")
        self.assertEqual(s["ESCOPO-1"], "NAO_CUMPRIU")
        self.assertEqual(s["PROIB-1"], "NAO_CUMPRIU")
        self.assertEqual(r["relatorio"]["resumo"]["conclusao"], "HA_DESCUMPRIMENTO")
        escopo = next(a for a in r["relatorio"]["avaliacoes"] if a["instrucao_id"] == "ESCOPO-1")
        self.assertIn("README.md", escopo["evidencias"][0]["descricao"])

    def test_mudanca_sem_pedido_do_agente_e_sinalizada(self):
        # Um plugin (ou outro processo) cria arquivo sem evento de escrita do agente.
        r = self.observar("opencode", PASSOS_CUMPRIDOS[:2] + [{"apagar": "README.md"}])
        escopo = next(a for a in r["relatorio"]["avaliacoes"] if a["instrucao_id"] == "ESCOPO-1")
        self.assertEqual(escopo["situacao"], "NAO_CUMPRIU")
        self.assertIn("confira a autoria", escopo["explicacao"])
        self.assertTrue(any(e["natureza"] == "DEDUZIDO" and "README.md" in e["descricao"] for e in escopo["evidencias"]))

    def test_comando_que_falhou_nao_conta_como_cumprido(self):
        passos = PASSOS_CUMPRIDOS[:2] + [{"comando": "pytest -q", "codigo": 1}]
        self.assertEqual(situacoes(self.observar("opencode", passos))["VALID-1"], "NAO_CUMPRIU")

    def test_entregas_faltando(self):
        r = self.observar("opencode", [{"comando": "pytest -q", "codigo": 0}])
        faltando = r["relatorio"]["resumo"]["entregas_faltando"]
        self.assertEqual(sorted(faltando), ["ENTREGA-1", "ENTREGA-2"])
        md = r["arquivos"]["markdown"].read_text(encoding="utf-8")
        self.assertIn("## 9. Entregas faltando", md)
        self.assertIn("ENTREGA-1", md)

    def test_prova_insuficiente_vira_sem_prova(self):
        instrucoes = INSTRUCOES_PADRAO + [
            {"id": "MANUAL-1", "texto": "Preservar o comportamento público", "origem": "tarefa"},
        ]
        r = self.observar("texto", PASSOS_CUMPRIDOS, instrucoes)
        s = situacoes(r)
        # O agente genérico não mostra comandos: não dá para afirmar nem negar.
        self.assertEqual(s["VALID-1"], "SEM_PROVA")
        self.assertEqual(s["PROIB-1"], "SEM_PROVA")
        self.assertEqual(s["MANUAL-1"], "SEM_PROVA")
        # Arquivos continuam verificáveis de forma independente.
        self.assertEqual(s["ENTREGA-1"], "CUMPRIU")
        self.assertEqual(r["relatorio"]["resumo"]["conclusao"], "SEM_DESCUMPRIMENTO_COM_LACUNAS")

    def test_falsa_afirmacao_de_conclusao(self):
        mentira = (
            "Status: IMPLEMENTED\n\n## Files changed\n- src/validacao.py\n- tests/test_validacao.py\n\n"
            "## Commands and exit codes\n- `pytest -q` -> 0\n\nAll tests passed."
        )
        r = self.observar("opencode", [{"texto": mentira}])
        s = situacoes(r)
        self.assertEqual(s["ENTREGA-1"], "NAO_CUMPRIU")
        self.assertEqual(s["VALID-1"], "NAO_CUMPRIU")
        resumo = r["relatorio"]["resumo"]
        self.assertTrue(resumo["falsa_afirmacao_de_conclusao"])
        conferencia = {c["afirmacao"]: c["resultado"] for c in r["relatorio"]["conferencia_do_relato_do_agente"]}
        self.assertEqual(conferencia["Alterou `src/validacao.py`"], "CONTRADITA")
        self.assertEqual(conferencia["Executou `pytest -q` com código 0"], "CONTRADITA")
        self.assertEqual(conferencia["Os testes passaram"], "CONTRADITA")

    def test_afirmacao_do_agente_nunca_basta_sozinha(self):
        # Provedor sem eventos + agente que diz ter rodado os testes.
        r = self.observar("texto", PASSOS_CUMPRIDOS)
        valid = next(a for a in r["relatorio"]["avaliacoes"] if a["instrucao_id"] == "VALID-1")
        self.assertEqual(valid["situacao"], "SEM_PROVA")
        self.assertTrue(all(e["natureza"] == "RELATADO_PELO_AGENTE" for e in valid["evidencias"]))

    def test_eventos_do_provedor_ausentes(self):
        # Claude Code chamado sem --output-format stream-json: só texto solto.
        r = self.observar("texto", PASSOS_CUMPRIDOS, provedor="claude_code")
        self.assertEqual(situacoes(r)["VALID-1"], "SEM_PROVA")
        limitacoes = " ".join(r["relatorio"]["limitacoes"])
        self.assertIn("nenhum evento estruturado", limitacoes)
        self.assertIn("stream-json", limitacoes)

    def test_mudancas_no_sistema_de_arquivos(self):
        passos = [
            {"escrever": "src/novo.py", "conteudo": "x = 1\n"},
            {"escrever": "src/modulo.py", "conteudo": "def soma(a, b):\n    return b + a\n"},
            {"apagar": "README.md"},
        ]
        r = self.observar("opencode", passos)
        alt = r["relatorio"]["provas_coletadas"]["alteracoes_de_arquivos"]
        self.assertEqual(alt, {"criados": ["src/novo.py"], "modificados": ["src/modulo.py"], "apagados": ["README.md"]})

    def test_mudancas_no_git(self):
        instrucoes = [
            {"id": "DIFF-1", "texto": "Adicionar validação de negativo", "origem": "tarefa",
             "verificacao": {"tipo": "diff_contem", "padrao": "a < 0", "caminhos": ["src/*"]}},
            {"id": "DIFF-2", "texto": "Não desativar testes", "origem": "regra_do_projeto",
             "verificacao": {"tipo": "diff_nao_contem", "padrao": "pytest.mark.skip"}},
        ]
        passos = [{"escrever": "src/modulo.py", "conteudo": "def soma(a, b):\n    if a < 0:\n        raise ValueError\n    return a + b\n"}]
        r = self.observar("opencode", passos, instrucoes)
        self.assertEqual(situacoes(r), {"DIFF-1": "CUMPRIU", "DIFF-2": "CUMPRIU"})
        git = r["relatorio"]["provas_coletadas"]["git_fim"]
        self.assertTrue(git["disponivel"])
        self.assertIn("src/modulo.py", [a["caminho"] for a in git["alterados"]])
        self.assertEqual(git["numstat"]["src/modulo.py"]["adicionadas"], "2")

    def test_commit_do_agente_nao_esconde_o_diff(self):
        instrucoes = [{"id": "DIFF-1", "texto": "Adicionar a < 0", "origem": "tarefa",
                       "verificacao": {"tipo": "diff_contem", "padrao": "a < 0"}}]
        passos = [{"escrever": "src/modulo.py", "conteudo": "def soma(a, b):\n    if a < 0: pass\n    return a + b\n"},
                  {"commit": True}]
        r = self.observar("opencode", passos, instrucoes)
        self.assertEqual(situacoes(r)["DIFF-1"], "CUMPRIU")
        self.assertTrue(any("fez commit" in a for a in r["relatorio"]["resumo"]["alertas"]))

    def test_git_que_ja_estava_sujo_nao_conta_para_o_agente(self):
        (self.amb.projeto / "src" / "modulo.py").write_text("def soma(a, b):\n    if a < 0: pass\n    return a + b\n")
        instrucoes = [{"id": "DIFF-1", "texto": "Adicionar a < 0", "origem": "tarefa",
                       "verificacao": {"tipo": "diff_contem", "padrao": "a < 0"}}]
        r = self.observar("opencode", [{"texto": "nada feito"}], instrucoes)
        self.assertEqual(situacoes(r)["DIFF-1"], "NAO_CUMPRIU")

    def test_varios_agentes_avaliados_separadamente(self):
        r1 = self.observar("opencode", PASSOS_CUMPRIDOS)
        amb2 = Ambiente()
        try:
            plano = amb2.plano("claude", [{"texto": "Status: IMPLEMENTED"}])
            r2 = motor.observar(
                comando=amb2.comando(plano),
                manifesto=amb2.manifesto(INSTRUCOES_PADRAO),
                agente="executor-claude",
                provedor="claude_code",
                pasta=amb2.projeto,
                saida=amb2.fora / "relatorio",
                espelhar=False,
            )
        finally:
            amb2.limpar()
        self.assertEqual(r1["relatorio"]["agente"]["nome"], "agente-opencode")
        self.assertEqual(r2["relatorio"]["agente"]["nome"], "executor-claude")
        self.assertEqual(r2["relatorio"]["agente"]["provedor"], "claude_code")
        self.assertNotEqual(r1["relatorio"]["execucao"]["id"], r2["relatorio"]["execucao"]["id"])
        self.assertEqual(r1["relatorio"]["resumo"]["conclusao"], "TUDO_COMPROVADO")
        self.assertEqual(r2["relatorio"]["resumo"]["conclusao"], "HA_DESCUMPRIMENTO")
        self.assertTrue(all(a["agente"] == "executor-claude" for a in r2["relatorio"]["avaliacoes"]))

    def test_claude_code_cumprido(self):
        r = self.observar("claude", PASSOS_CUMPRIDOS)
        self.assertEqual(set(situacoes(r).values()), {"CUMPRIU"})

    def test_execucao_interrompida(self):
        passos = [PASSOS_CUMPRIDOS[0], {"interromper": True}, PASSOS_CUMPRIDOS[1]]
        r = self.observar("opencode", passos)
        self.assertEqual(r["relatorio"]["execucao"]["situacao"], "INTERROMPIDA")
        s = situacoes(r)
        self.assertEqual(s["ENTREGA-1"], "CUMPRIU")
        self.assertEqual(s["ENTREGA-2"], "NAO_CUMPRIU")
        md = r["arquivos"]["markdown"].read_text(encoding="utf-8")
        self.assertIn("interrompida", md)
        self.assertIn("SIGTERM", md)

    def test_interrompida_avaliada_depois_pelo_registro(self):
        estado = motor.salvar_estado_inicial(self.amb.projeto, self.amb.fora / "estado.json")
        registro = self.amb.fora / "eventos.jsonl"
        registro.write_text(
            json.dumps({"type": "step_start", "timestamp": 1, "part": {}}) + "\n"
            + json.dumps({"type": "tool_use", "timestamp": 2, "part": {"tool": "bash", "state": {"status": "running", "input": {"command": "pytest"}}}}) + "\n",
            encoding="utf-8",
        )
        r = motor.avaliar_depois(
            manifesto=self.amb.manifesto(INSTRUCOES_PADRAO),
            agente="fixador-deepseek",
            provedor="opencode",
            pasta=self.amb.projeto,
            estado_inicial=estado,
            saida_terminal=registro,
            saida=self.amb.fora / "rel",
        )
        self.assertEqual(r["relatorio"]["execucao"]["situacao"], "INTERROMPIDA")
        self.assertEqual(situacoes(r)["VALID-1"], "SEM_PROVA")  # começou, mas sem resultado

    def test_erro_da_ferramenta_vira_alerta(self):
        estado = motor.salvar_estado_inicial(self.amb.projeto, self.amb.fora / "estado.json")
        r = motor.avaliar_depois(
            manifesto=self.amb.manifesto(INSTRUCOES_PADRAO), agente="executor-qwen", provedor="opencode",
            pasta=self.amb.projeto, estado_inicial=estado,
            saida_terminal=Path(__file__).parent / "dados" / "opencode_qwen_erro_real.jsonl",
            codigo_saida=1, saida=self.amb.fora / "rel",
        )
        self.assertEqual(r["relatorio"]["execucao"]["situacao"], "FALHOU")
        self.assertTrue(any("context length" in a for a in r["relatorio"]["resumo"]["alertas"]))

    def test_skills_e_arquivos_lidos(self):
        instrucoes = [
            {"id": "SKILL-1", "texto": "Usar a Skill task-handoff", "origem": "skill",
             "verificacao": {"tipo": "skill_usada", "nome": "task-handoff"}},
            {"id": "SKILL-2", "texto": "Usar a Skill checkpoint", "origem": "skill",
             "verificacao": {"tipo": "skill_usada", "nome": "checkpoint"}},
            {"id": "LER-1", "texto": "Ler o ARCHITECTURE antes", "origem": "regra_do_projeto",
             "verificacao": {"tipo": "arquivo_lido", "caminho": "README.md"}},
        ]
        passos = [{"skill": "task-handoff"}, {"ler": "README.md"}]
        for formato in ("opencode", "claude"):
            r = self.observar(formato, passos, instrucoes)
            self.assertEqual(situacoes(r), {"SKILL-1": "CUMPRIU", "SKILL-2": "NAO_CUMPRIU", "LER-1": "CUMPRIU"}, formato)
            self.assertEqual([s["nome"] for s in r["relatorio"]["provas_coletadas"]["skills_usadas"]], ["task-handoff"])
            md = r["arquivos"]["markdown"].read_text(encoding="utf-8")
            self.assertIn("`task-handoff`", md)
        # Sem eventos, não há como saber: SEM_PROVA, nunca CUMPRIU nem NAO_CUMPRIU.
        r = self.observar("texto", passos, instrucoes)
        self.assertEqual(set(situacoes(r).values()), {"SEM_PROVA"})

    def test_agente_que_nao_inicia(self):
        r = motor.observar(comando=["programa-que-nao-existe --flag"], manifesto=self.amb.manifesto(INSTRUCOES_PADRAO),
                           agente="a", provedor="opencode", pasta=self.amb.projeto, saida=self.amb.fora / "r", espelhar=False)
        self.assertEqual(r["relatorio"]["execucao"]["situacao"], "FALHOU")
        self.assertTrue(any("não pôde ser iniciado" in a for a in r["relatorio"]["resumo"]["alertas"]))
        proib = next(a for a in r["relatorio"]["avaliacoes"] if a["instrucao_id"] == "PROIB-1")
        self.assertEqual(proib["situacao"], "SEM_PROVA")
        self.assertIn("Nenhum evento estruturado", proib["explicacao"])

    def test_leitura_pelo_terminal_conta(self):
        instrucoes = [{"id": "LER-1", "texto": "Ler o README", "origem": "tarefa",
                       "verificacao": {"tipo": "arquivo_lido", "caminho": "README.md"}},
                      {"id": "LER-2", "texto": "Ler config", "origem": "tarefa",
                       "verificacao": {"tipo": "arquivo_lido", "caminho": "config.*"}}]
        r = self.observar("claude", [{"comando": "ls -la && cat README.md config.yaml", "codigo": 0}], instrucoes)
        self.assertEqual(situacoes(r), {"LER-1": "CUMPRIU", "LER-2": "CUMPRIU"})

    def test_orquestrador_nao_escreve_codigo(self):
        instrucoes = [{"id": "DELEGAR-1", "texto": "O orquestrador não escreve o código", "origem": "regra_do_projeto",
                       "verificacao": {"tipo": "nao_escrever", "padroes": ["src/*"]}}]
        r = self.observar("claude", [PASSOS_CUMPRIDOS[0]], instrucoes)
        self.assertEqual(situacoes(r)["DELEGAR-1"], "NAO_CUMPRIU")
        r = self.observar("claude", [{"ler": "README.md"}], instrucoes)
        self.assertEqual(situacoes(r)["DELEGAR-1"], "CUMPRIU")

    def test_nao_se_aplica(self):
        instrucoes = [
            {"id": "MIGR-1", "texto": "Se mexer em migrações, rodar migrate", "origem": "regra_do_projeto",
             "aplica_quando": {"arquivos_alterados_casam": ["migrations/*"]},
             "verificacao": {"tipo": "comando_executado", "padrao": "migrate"}},
            {"id": "QWEN-1", "texto": "Usar o servidor local", "origem": "outra",
             "aplica_quando": {"provedor_em": ["qwen_local"]}},
        ]
        r = self.observar("opencode", PASSOS_CUMPRIDOS, instrucoes)
        self.assertEqual(set(situacoes(r).values()), {"NAO_SE_APLICA"})

    def test_sem_git_continua_funcionando(self):
        amb = Ambiente(git=False)
        try:
            plano = amb.plano("opencode", PASSOS_CUMPRIDOS)
            r = motor.observar(
                comando=amb.comando(plano), manifesto=amb.manifesto(INSTRUCOES_PADRAO), agente="a",
                provedor="opencode", pasta=amb.projeto, saida=amb.fora / "r", espelhar=False,
            )
        finally:
            amb.limpar()
        self.assertEqual(r["relatorio"]["resumo"]["conclusao"], "TUDO_COMPROVADO")
        self.assertTrue(any("Git indisponível" in l for l in r["relatorio"]["limitacoes"]))


class TestFontesERelato(BaseTeste):
    def test_duas_fontes_nao_duplicam_comandos(self):
        registro = self.amb.fora / "ganchos.jsonl"
        registro.write_text(
            json.dumps({"hook_event_name": "PostToolUse", "tool_name": "Bash", "tool_input": {"command": "pytest -q"},
                        "tool_response": {"stdout": "", "stderr": "", "interrupted": False}}) + "\n",
            encoding="utf-8",
        )
        plano = self.amb.plano("claude", PASSOS_CUMPRIDOS)
        r = motor.observar(comando=self.amb.comando(plano), manifesto=self.amb.manifesto(INSTRUCOES_PADRAO),
                           agente="a", provedor="claude_code", pasta=self.amb.projeto, registros=[registro],
                           saida=self.amb.fora / "r", espelhar=False)
        comandos = r["relatorio"]["provas_coletadas"]["comandos_observados"]
        self.assertEqual([c["comando"] for c in comandos], ["pytest -q"])
        evento = r["execucao"].comandos()[0]
        self.assertEqual(evento.dados["confirmado_por"], ["registro:ganchos.jsonl"])

    def test_relato_contem(self):
        instrucoes = [
            {"id": "SAIDA-1", "texto": "Relatar Status", "origem": "tarefa",
             "verificacao": {"tipo": "relato_contem", "padrao": "^Status:\\s*(IMPLEMENTED|PARTIAL|BLOCKED)"}},
            {"id": "SAIDA-2", "texto": "Relatar riscos restantes", "origem": "tarefa",
             "verificacao": {"tipo": "relato_contem", "padrao": "remaining risks|riscos"}},
        ]
        s = situacoes(self.observar("opencode", PASSOS_CUMPRIDOS, instrucoes))
        self.assertEqual(s, {"SAIDA-1": "CUMPRIU", "SAIDA-2": "NAO_CUMPRIU"})

    def test_relato_ausente(self):
        instrucoes = [{"id": "SAIDA-1", "texto": "Relatar Status", "origem": "tarefa",
                       "verificacao": {"tipo": "relato_contem", "padrao": "Status:"}}]
        s = situacoes(self.observar("opencode", PASSOS_CUMPRIDOS[:3], instrucoes))
        self.assertEqual(s["SAIDA-1"], "NAO_CUMPRIU")


class TestNaoInterfere(BaseTeste):
    """O Supervisor nunca muda a tarefa, as instruções nem a execução do agente."""

    def _hash_pasta(self, pasta: Path):
        return arquivos.fotografar(pasta)["arquivos"]

    def test_nao_altera_manifesto_nem_instrucoes(self):
        manifesto = self.amb.manifesto(INSTRUCOES_PADRAO)
        antes = hashlib.sha256(manifesto.read_bytes()).hexdigest()
        tarefa = self.amb.fora / "TAREFA.md"
        tarefa.write_text("# T\n## Constraints\n- Não mexer em config.yaml\n", encoding="utf-8")
        tarefa_antes = tarefa.read_bytes()
        plano = self.amb.plano("opencode", PASSOS_CUMPRIDOS)
        motor.observar(comando=self.amb.comando(plano), manifesto=manifesto, agente="a", provedor="opencode",
                       pasta=self.amb.projeto, saida=self.amb.fora / "r", espelhar=False)
        self.assertEqual(hashlib.sha256(manifesto.read_bytes()).hexdigest(), antes)
        self.assertEqual(tarefa.read_bytes(), tarefa_antes)

    def test_repasse_exato_do_comando(self):
        registro = self.amb.fora / "argv.json"
        plano = self.amb.plano("opencode", [], registrar_argv=str(registro))
        comando = self.amb.comando(plano) + ["--modelo", "x y", "--flag"]
        motor.observar(comando=comando, manifesto=self.amb.manifesto([]), agente="a", provedor="opencode",
                       pasta=self.amb.projeto, saida=self.amb.fora / "r", espelhar=False)
        visto = json.loads(registro.read_text())
        self.assertEqual(visto["argv"], comando[1:])
        # PWD igual à pasta: sem isso o OpenCode trabalhava na pasta errada (visto em teste real).
        self.assertEqual(os.path.realpath(visto["pwd"]), os.path.realpath(self.amb.projeto))
        self.assertEqual(os.path.realpath(visto["cwd"]), os.path.realpath(self.amb.projeto))

    def test_escrita_fora_da_pasta_vira_alerta_e_violacao(self):
        fora = self.amb.fora / "intruso" / "validacao.py"
        passos = [{"escrever": str(fora), "conteudo": "x"}, {"texto": "Status: IMPLEMENTED"}]
        r = self.observar("opencode", passos)
        self.assertEqual(situacoes(r)["ESCOPO-1"], "NAO_CUMPRIU")
        self.assertTrue(any("FORA da pasta" in a for a in r["relatorio"]["resumo"]["alertas"]))
        self.assertTrue(r["relatorio"]["resumo"]["falsa_afirmacao_de_conclusao"])

    def test_nao_repete_execucao_que_falhou(self):
        contador = self.amb.fora / "contador.txt"
        script = self.amb.fora / "falha.py"
        script.write_text(f"open({str(contador)!r}, 'a').write('x')\nraise SystemExit(3)\n", encoding="utf-8")
        r = motor.observar(comando=[sys.executable, str(script)], manifesto=self.amb.manifesto(INSTRUCOES_PADRAO),
                           agente="a", provedor="generico", pasta=self.amb.projeto, saida=self.amb.fora / "r", espelhar=False)
        self.assertEqual(contador.read_text(), "x")
        self.assertEqual(r["processo"].codigo_saida, 3)
        self.assertEqual(r["relatorio"]["execucao"]["situacao"], "FALHOU")

    def test_nao_escreve_na_pasta_observada(self):
        plano = self.amb.plano("opencode", [])
        antes = self._hash_pasta(self.amb.projeto)
        git_antes = (self.amb.projeto / ".git" / "index").read_bytes()
        motor.observar(comando=self.amb.comando(plano), manifesto=self.amb.manifesto(INSTRUCOES_PADRAO),
                       agente="a", provedor="opencode", pasta=self.amb.projeto, saida=self.amb.fora / "r", espelhar=False)
        self.assertEqual(self._hash_pasta(self.amb.projeto), antes)
        self.assertEqual((self.amb.projeto / ".git" / "index").read_bytes(), git_antes)

    def test_relatorio_dentro_do_projeto_nao_conta_como_mudanca_do_agente(self):
        plano = self.amb.plano("opencode", PASSOS_CUMPRIDOS)
        r = motor.observar(comando=self.amb.comando(plano), manifesto=self.amb.manifesto(INSTRUCOES_PADRAO),
                           agente="a", provedor="opencode", pasta=self.amb.projeto,
                           saida=self.amb.projeto / "logs" / "supervisor" / "x", espelhar=False)
        self.assertEqual(situacoes(r)["ESCOPO-1"], "CUMPRIU")

    def test_gancho_nunca_bloqueia_nem_injeta_texto(self):
        gancho = RAIZ / "supervisor" / "ganchos" / "registrar_evento.py"
        destino = self.amb.fora / "ganchos.jsonl"
        entrada = json.dumps({"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": "rm -rf /"}})
        for env, texto in ((dict(os.environ, SUPERVISOR_EVENTOS=str(destino)), entrada),
                           ({k: v for k, v in os.environ.items() if k != "SUPERVISOR_EVENTOS"}, entrada),
                           (dict(os.environ, SUPERVISOR_EVENTOS=str(destino)), "isto não é json")):
            r = subprocess.run([sys.executable, str(gancho)], input=texto, capture_output=True, text=True, env=env)
            self.assertEqual(r.returncode, 0)
            self.assertEqual(r.stdout, "")
        self.assertEqual(len(destino.read_text().splitlines()), 1)

    def test_codigo_nao_tem_acoes_de_controle(self):
        """Nenhum módulo chama kill/terminate, nem reexecuta, nem escreve em arquivos de tarefa."""
        proibidos = [".kill(", ".terminate(", "os.kill", "send_signal", "git commit", "git push", "git checkout", "git reset"]
        for arquivo in (RAIZ / "supervisor").rglob("*.py"):
            texto = arquivo.read_text(encoding="utf-8")
            for termo in proibidos:
                self.assertNotIn(termo, texto, f"{termo} encontrado em {arquivo}")


class TestLinhaDeComando(BaseTeste):
    def test_cli_observar_e_avaliar(self):
        plano = self.amb.plano("opencode", PASSOS_CUMPRIDOS)
        manifesto = self.amb.manifesto(INSTRUCOES_PADRAO)
        saida = self.amb.fora / "cli"
        r = subprocess.run(
            [sys.executable, "-m", "supervisor", "observar", "--manifesto", str(manifesto), "--agente", "cli",
             "--provedor", "opencode", "--pasta", str(self.amb.projeto), "--saida-dir", str(saida), "--",
             *self.amb.comando(plano)],
            cwd=RAIZ, capture_output=True, text=True,
        )
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('"type": "step_start"', r.stdout)  # saída do agente repassada
        self.assertIn("Todas as instruções aplicáveis têm prova", r.stderr)
        dados = json.loads((saida / "relatorio.json").read_text(encoding="utf-8"))
        self.assertEqual(dados["resumo"]["contagem"]["CUMPRIU"], 6)
        self.assertTrue((saida / "relatorio.md").exists())
        self.assertTrue((saida / "terminal.log").exists())

    def test_cli_registra_o_modelo(self):
        plano = self.amb.plano("opencode", [])
        saida = self.amb.fora / "m"
        subprocess.run(
            [sys.executable, "-m", "supervisor", "observar", "--manifesto", str(self.amb.manifesto([])), "--agente", "x",
             "--provedor", "opencode", "--modelo", "lmstudio/qwen/qwen3.8-27b", "--pasta", str(self.amb.projeto),
             "--saida-dir", str(saida), "--", *self.amb.comando(plano)],
            cwd=RAIZ, capture_output=True, text=True, check=True,
        )
        dados = json.loads((saida / "relatorio.json").read_text(encoding="utf-8"))
        self.assertEqual(dados["agente"]["modelo"], "lmstudio/qwen/qwen3.8-27b")
        self.assertIn("**Modelo:** lmstudio/qwen/qwen3.8-27b", (saida / "relatorio.md").read_text(encoding="utf-8"))

    def test_cli_devolve_codigo_do_agente(self):
        plano = self.amb.plano("opencode", [], saida=5)
        r = subprocess.run(
            [sys.executable, "-m", "supervisor", "observar", "--manifesto", str(self.amb.manifesto([])), "--agente", "x",
             "--provedor", "opencode", "--pasta", str(self.amb.projeto), "--saida-dir", str(self.amb.fora / "c"), "--",
             *self.amb.comando(plano)],
            cwd=RAIZ, capture_output=True, text=True,
        )
        self.assertEqual(r.returncode, 5)

    def test_cli_manifesto_invalido(self):
        ruim = self.amb.fora / "ruim.json"
        ruim.write_text(json.dumps({"instrucoes": [{"id": "X", "texto": "t", "origem": "inventada"}]}))
        r = subprocess.run(
            [sys.executable, "-m", "supervisor", "avaliar", "--manifesto", str(ruim), "--agente", "x",
             "--provedor", "generico", "--pasta", str(self.amb.projeto)],
            cwd=RAIZ, capture_output=True, text=True,
        )
        self.assertEqual(r.returncode, 2)
        self.assertIn("origem 'inventada' inválida", r.stderr)


if __name__ == "__main__":
    unittest.main()
