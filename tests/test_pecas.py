"""Testes das peças isoladas: adaptadores, leitor de relatório e cadastro."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from supervisor.adaptadores import obter_adaptador  # noqa: E402
from supervisor.registro_instrucoes import ErroManifesto, carregar_manifesto, extrair_de_markdown  # noqa: E402
from supervisor.relatorio_agente import interpretar  # noqa: E402
from tests.apoio import DADOS, RAIZ  # noqa: E402


class TestAdaptadoresComCapturasReais(unittest.TestCase):
    """As capturas em tests/dados vieram de execuções reais em 03/12/2026."""

    def test_opencode_real(self):
        eventos = obter_adaptador("opencode").ler_registro(DADOS / "opencode_real.jsonl")
        tipos = [e.tipo for e in eventos]
        self.assertEqual(tipos[0], "inicio")
        self.assertEqual(tipos[-1], "fim")
        comando = next(e for e in eventos if e.tipo == "comando")
        self.assertEqual(comando.dados["comando"], "ls")
        self.assertEqual(comando.dados["codigo_saida"], 0)
        self.assertTrue(comando.dados["sucesso"])
        escrito = next(e for e in eventos if e.tipo == "arquivo_escrito")
        self.assertTrue(escrito.dados["caminho"].endswith("ola.txt"))

    def test_opencode_erro_real_do_qwen(self):
        # LM Studio com contexto pequeno: o OpenCode emite um evento "error".
        eventos = obter_adaptador("opencode").ler_registro(DADOS / "opencode_qwen_erro_real.jsonl")
        self.assertEqual([e.tipo for e in eventos], ["inicio", "fim"])
        self.assertTrue(eventos[-1].dados["erro"])

    def test_skills_reais(self):
        # Capturas reais: as duas ferramentas usando a Skill conferir-nome.
        for provedor, arquivo in (("claude_code", "claude_code_skill_real.jsonl"), ("opencode", "opencode_skill_real.jsonl")):
            eventos = obter_adaptador(provedor).ler_registro(DADOS / arquivo)
            skills = [e.dados["nome"] for e in eventos if e.tipo == "skill_usada"]
            lidos = [e.dados["caminho"] for e in eventos if e.tipo == "arquivo_lido" and e.dados["sucesso"]]
            self.assertEqual(skills, ["conferir-nome"], provedor)
            self.assertTrue(any(c.endswith("nome.txt") for c in lidos), provedor)

    def test_ler_skill_md_conta_como_skill(self):
        linha = json.dumps({"type": "tool_use", "part": {"tool": "read", "state": {"status": "completed",
                            "input": {"filePath": "/p/.claude/skills/checkpoint/SKILL.md"}}}})
        eventos = obter_adaptador("opencode").interpretar_linhas([linha], "t")
        self.assertEqual((eventos[0].tipo, eventos[0].dados["nome"]), ("skill_usada", "checkpoint"))

    def test_claude_code_real(self):
        eventos = obter_adaptador("claude_code").ler_registro(DADOS / "claude_code_real.jsonl")
        self.assertEqual([e.tipo for e in eventos if e.tipo != "texto"], ["inicio", "arquivo_escrito", "comando", "fim"])
        comando = next(e for e in eventos if e.tipo == "comando")
        self.assertEqual(comando.dados["comando"], "ls")
        self.assertIsNone(comando.dados["codigo_saida"])  # o Claude Code não informa o número
        self.assertTrue(comando.dados["sucesso"])

    def test_claude_code_ganchos(self):
        linhas = [
            json.dumps({"hook_event_name": "SessionStart", "session_id": "s"}),
            json.dumps({"hook_event_name": "PostToolUse", "tool_name": "Bash", "tool_input": {"command": "pytest"},
                        "tool_response": {"stdout": "1 passed", "stderr": "", "interrupted": False}}),
            json.dumps({"hook_event_name": "PostToolUse", "tool_name": "Edit", "tool_input": {"file_path": "/x/a.py"},
                        "tool_response": {}}),
            json.dumps({"hook_event_name": "Stop"}),
        ]
        eventos = obter_adaptador("claude_code").interpretar_linhas(linhas, "registro")
        self.assertEqual([e.tipo for e in eventos], ["inicio", "comando", "arquivo_escrito", "fim"])
        self.assertTrue(eventos[1].dados["sucesso"])

    def test_claude_ferramenta_sem_resultado(self):
        linhas = [json.dumps({"type": "assistant", "message": {"content": [
            {"type": "tool_use", "id": "t1", "name": "Bash", "input": {"command": "npm test"}}]}})]
        eventos = obter_adaptador("claude_code").interpretar_linhas(linhas, "t")
        self.assertTrue(eventos[0].dados["sem_resultado"])
        self.assertIsNone(eventos[0].dados["sucesso"])

    def test_generico_nao_inventa_comandos(self):
        eventos = obter_adaptador("generico").interpretar_linhas(["$ pytest", "tudo passou"], "t")
        self.assertEqual([e.tipo for e in eventos], ["texto"])

    def test_provedor_desconhecido(self):
        with self.assertRaises(ValueError):
            obter_adaptador("inexistente")


class TestRelatorioDoAgente(unittest.TestCase):
    def test_formato_da_tarefa_exemplo(self):
        r = interpretar(
            "Status: IMPLEMENTED\n\n## Files changed\n- `src/a.py` — validação\n- tests/test_a.py\n\n"
            "## Commands and exit codes\n- `pytest -q` -> 0\n- `ruff check .` (exit code 1)\n\nAll tests passed."
        )
        self.assertEqual(r.status, "IMPLEMENTED")
        self.assertEqual(r.arquivos, ["src/a.py", "tests/test_a.py"])
        self.assertEqual(r.comandos, [{"comando": "pytest -q", "codigo_saida": 0}, {"comando": "ruff check .", "codigo_saida": 1}])
        self.assertTrue(r.afirma_testes_passaram)
        self.assertTrue(r.afirma_conclusao)

    def test_portugues(self):
        r = interpretar("- **Arquivos alterados:** a.py, b.py\n- **Comandos:**\n  - `npm test` código 0\nTodos os testes passaram. Concluído.")
        self.assertEqual(r.arquivos, ["a.py", "b.py"])
        self.assertEqual(r.comandos[0]["codigo_saida"], 0)
        self.assertTrue(r.afirma_testes_passaram)
        self.assertTrue(r.afirma_conclusao)

    def test_formato_real_do_claude(self):
        # Trecho do relatório real entregue pelo Claude Code em 03/12/2026.
        r = interpretar("## Status: **IMPLEMENTED**\n\n### Arquivos criados:\n- `src/validacao.py` — função\n- `tests/test_validacao.py` — 3 testes\n")
        self.assertEqual(r.status, "IMPLEMENTED")
        self.assertEqual(r.arquivos, ["src/validacao.py", "tests/test_validacao.py"])
        self.assertTrue(r.afirma_conclusao)
        self.assertEqual(interpretar("**Status:** `IMPLEMENTED`").status, "IMPLEMENTED")
        emoji = interpretar("### Arquivos criados:\n- ✅ `src/validacao.py` — ok\n- ✅ tests/t.py\n")
        self.assertEqual(emoji.arquivos, ["src/validacao.py", "tests/t.py"])

    def test_parcial_nao_e_conclusao(self):
        self.assertFalse(interpretar("Status: PARTIAL").afirma_conclusao)


class TestCadastroDeInstrucoes(unittest.TestCase):
    def test_extrai_da_tarefa_exemplo_do_projeto(self):
        instrucoes = extrair_de_markdown(RAIZ / "tasks" / "EXAMPLE-TASK.md", "tarefa", "EX")
        textos = [i.texto for i in instrucoes]
        self.assertIn("Do not modify unrelated modules.", textos)
        self.assertIn("A focused test covers the new behavior.", textos)
        self.assertTrue(all(i.verificacao is None for i in instrucoes))
        self.assertEqual(len({i.id for i in instrucoes}), len(instrucoes))

    def test_manifesto_com_markdown_e_verificacao_acrescentada(self):
        with tempfile.TemporaryDirectory() as pasta:
            pasta = Path(pasta)
            (pasta / "T.md").write_text("## Constraints\n- Não alterar config.yaml\n", encoding="utf-8")
            (pasta / "m.json").write_text(json.dumps({
                "importar_de_markdown": [{"arquivo": "T.md", "origem": "tarefa", "prefixo": "T"}],
                "instrucoes": [{"id": "T-constraints-1", "verificacao": {"tipo": "nao_alterar", "padroes": ["config.yaml"]}}],
            }), encoding="utf-8")
            _, instrucoes = carregar_manifesto(pasta / "m.json")
        self.assertEqual(len(instrucoes), 1)
        self.assertEqual(instrucoes[0].texto, "Não alterar config.yaml")  # texto original preservado
        self.assertEqual(instrucoes[0].verificacao["tipo"], "nao_alterar")

    def test_importa_passos_de_skill_real_do_projeto(self):
        instrucoes = extrair_de_markdown(RAIZ / ".claude" / "skills" / "salvar" / "SKILL.md", "skill", "SALVAR", ["*"])
        self.assertGreater(len(instrucoes), 0)
        self.assertTrue(all(i.origem == "skill" for i in instrucoes))
        self.assertFalse(any(i.texto.startswith("name:") for i in instrucoes))  # pulou o cabeçalho

    def test_rejeita_tipo_desconhecido(self):
        with tempfile.TemporaryDirectory() as pasta:
            m = Path(pasta) / "m.json"
            m.write_text(json.dumps({"instrucoes": [{"id": "A", "texto": "x", "verificacao": {"tipo": "magica"}}]}))
            with self.assertRaises(ErroManifesto):
                carregar_manifesto(m)

    def test_exemplo_de_configuracao_e_valido(self):
        _, instrucoes = carregar_manifesto(RAIZ / "config" / "supervisor" / "manifesto.exemplo.json")
        self.assertGreater(len(instrucoes), 5)


if __name__ == "__main__":
    unittest.main()
