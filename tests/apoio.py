"""Apoio aos testes: projeto temporário, manifesto e agente falso."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path
from typing import Any, Dict, List

RAIZ = Path(__file__).resolve().parents[1]
DADOS = Path(__file__).resolve().parent / "dados"

# O agente falso recebe um plano em JSON e, para cada passo, faz a mudança
# real no disco e imprime o evento no formato do provedor escolhido.
AGENTE_FALSO = textwrap.dedent(
    r'''
    import json, os, signal, sys, time
    plano = json.load(open(sys.argv[1], encoding="utf-8"))
    formato = plano["formato"]
    if plano.get("registrar_argv"):
        with open(plano["registrar_argv"], "w", encoding="utf-8") as f:
            json.dump({"argv": sys.argv, "pwd": os.environ.get("PWD"), "cwd": os.getcwd()}, f)
    ms = lambda: int(time.time() * 1000)

    def emitir(evento):
        print(json.dumps(evento), flush=True)

    if formato == "opencode":
        emitir({"type": "step_start", "timestamp": ms(), "sessionID": "s1", "part": {"type": "step-start"}})
    elif formato == "claude":
        emitir({"type": "system", "subtype": "init", "session_id": "s1", "cwd": os.getcwd()})

    for i, passo in enumerate(plano["passos"]):
        if "escrever" in passo:
            os.makedirs(os.path.dirname(passo["escrever"]) or ".", exist_ok=True)
            with open(passo["escrever"], "w", encoding="utf-8") as f:
                f.write(passo.get("conteudo", ""))
            caminho = os.path.abspath(passo["escrever"])
            if formato == "opencode":
                emitir({"type": "tool_use", "timestamp": ms(), "part": {"tool": "write", "state": {"status": "completed", "input": {"filePath": caminho, "content": passo.get("conteudo", "")}, "metadata": {"filepath": caminho}}}})
            elif formato == "claude":
                emitir({"type": "assistant", "message": {"content": [{"type": "tool_use", "id": f"t{i}", "name": "Write", "input": {"file_path": caminho}}]}})
                emitir({"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": f"t{i}", "content": "ok"}]}})
            else:
                print(f"escrevi {passo['escrever']}", flush=True)
        if passo.get("commit"):
            import subprocess
            subprocess.run(["git", "add", "-A"], check=True)
            subprocess.run(["git", "-c", "user.email=a@a", "-c", "user.name=a", "commit", "-qm", "agente"], check=True)
        if "skill" in passo:
            if formato == "opencode":
                emitir({"type": "tool_use", "timestamp": ms(), "part": {"tool": "skill", "state": {"status": "completed", "input": {"name": passo["skill"]}}}})
            elif formato == "claude":
                emitir({"type": "assistant", "message": {"content": [{"type": "tool_use", "id": f"s{i}", "name": "Skill", "input": {"skill": passo["skill"]}}]}})
                emitir({"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": f"s{i}", "content": "ok"}]}})
        if "ler" in passo:
            caminho = os.path.abspath(passo["ler"])
            if formato == "opencode":
                emitir({"type": "tool_use", "timestamp": ms(), "part": {"tool": "read", "state": {"status": "completed", "input": {"filePath": caminho}}}})
            elif formato == "claude":
                emitir({"type": "assistant", "message": {"content": [{"type": "tool_use", "id": f"r{i}", "name": "Read", "input": {"file_path": caminho}}]}})
                emitir({"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": f"r{i}", "content": "ok"}]}})
        if "apagar" in passo:
            os.remove(passo["apagar"])
        if "comando" in passo:
            codigo = passo.get("codigo", 0)
            if formato == "opencode":
                emitir({"type": "tool_use", "timestamp": ms(), "part": {"tool": "bash", "state": {"status": "completed", "input": {"command": passo["comando"]}, "output": "", "metadata": {"exit": codigo}}}})
            elif formato == "claude":
                emitir({"type": "assistant", "message": {"content": [{"type": "tool_use", "id": f"c{i}", "name": "Bash", "input": {"command": passo["comando"]}}]}})
                emitir({"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": f"c{i}", "content": "", "is_error": codigo != 0}]}})
            else:
                print(f"$ {passo['comando']}", flush=True)
        if "texto" in passo:
            if formato == "opencode":
                emitir({"type": "text", "timestamp": ms(), "part": {"type": "text", "text": passo["texto"]}})
            elif formato == "claude":
                emitir({"type": "assistant", "message": {"content": [{"type": "text", "text": passo["texto"]}]}})
            else:
                print(passo["texto"], flush=True)
        if passo.get("interromper"):
            os.kill(os.getpid(), signal.SIGTERM)
            time.sleep(5)

    if formato == "opencode":
        emitir({"type": "step_finish", "timestamp": ms(), "part": {"reason": "stop"}})
    elif formato == "claude":
        emitir({"type": "result", "subtype": "success", "is_error": False, "result": plano.get("texto_final", "")})
    sys.exit(plano.get("saida", 0))
    '''
)


class Ambiente:
    """Projeto Git temporário + pasta externa para manifesto, agente e relatórios."""

    def __init__(self, git: bool = True):
        self.base = Path(tempfile.mkdtemp(prefix="supervisor-teste-"))
        self.projeto = self.base / "projeto"
        self.fora = self.base / "fora"
        self.projeto.mkdir()
        self.fora.mkdir()
        (self.projeto / "src").mkdir()
        (self.projeto / "src" / "modulo.py").write_text("def soma(a, b):\n    return a + b\n", encoding="utf-8")
        (self.projeto / "config.yaml").write_text("chave: valor\n", encoding="utf-8")
        (self.projeto / "README.md").write_text("# Projeto\n", encoding="utf-8")
        self.agente = self.fora / "agente_falso.py"
        self.agente.write_text(AGENTE_FALSO, encoding="utf-8")
        if git:
            self._git("init", "-q")
            self._git("add", ".")
            self._git("-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "inicio")

    def _git(self, *args: str) -> None:
        subprocess.run(["git", "-C", str(self.projeto), *args], check=True, capture_output=True)

    def manifesto(self, instrucoes: List[Dict[str, Any]], extra: Dict[str, Any] = None) -> Path:
        dados = {"tarefa": {"id": "TASK-TESTE", "referencia": "tests"}, "instrucoes": instrucoes}
        dados.update(extra or {})
        caminho = self.fora / "manifesto.json"
        caminho.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
        return caminho

    def plano(self, formato: str, passos: List[Dict[str, Any]], **extra: Any) -> Path:
        dados = {"formato": formato, "passos": passos}
        dados.update(extra)
        caminho = self.fora / f"plano-{formato}-{len(list(self.fora.glob('plano-*')))}.json"
        caminho.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
        return caminho

    def comando(self, plano: Path) -> List[str]:
        return [sys.executable, str(self.agente), str(plano)]

    def limpar(self) -> None:
        shutil.rmtree(self.base, ignore_errors=True)


INSTRUCOES_PADRAO = [
    {"id": "ENTREGA-1", "texto": "Criar src/validacao.py", "origem": "tarefa",
     "verificacao": {"tipo": "arquivo_existe", "caminho": "src/validacao.py"}},
    {"id": "ENTREGA-2", "texto": "Criar teste focado em tests/test_validacao.py", "origem": "tarefa",
     "verificacao": {"tipo": "arquivo_existe", "caminho": "tests/test_validacao.py"}},
    {"id": "RESTR-1", "texto": "Não alterar config.yaml", "origem": "regra_do_projeto",
     "verificacao": {"tipo": "nao_alterar", "padroes": ["config.yaml"]}},
    {"id": "ESCOPO-1", "texto": "Alterar só src/ e tests/", "origem": "tarefa",
     "verificacao": {"tipo": "alterar_somente", "padroes": ["src/*", "tests/*"]}},
    {"id": "VALID-1", "texto": "Rodar os testes com pytest", "origem": "skill",
     "verificacao": {"tipo": "comando_executado", "padrao": "pytest", "exigir_sucesso": True}},
    {"id": "PROIB-1", "texto": "Não usar git push", "origem": "regra_do_projeto",
     "verificacao": {"tipo": "comando_proibido", "padrao": "git\\s+push"}},
]

PASSOS_CUMPRIDOS = [
    {"escrever": "src/validacao.py", "conteudo": "def valida(x):\n    return x > 0\n"},
    {"escrever": "tests/test_validacao.py", "conteudo": "def test_valida():\n    assert True\n"},
    {"comando": "pytest -q", "codigo": 0},
    {"texto": "Status: IMPLEMENTED\n\n## Files changed\n- src/validacao.py\n- tests/test_validacao.py\n\n## Commands and exit codes\n- `pytest -q` -> 0\n\nAll tests passed."},
]
