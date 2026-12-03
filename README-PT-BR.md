# Kit de orquestração de IAs — versão 0.2

## Uso rápido

```bash
git clone https://github.com/kinusclaude-coder/devkitgabriel.git ~/devkitgabriel
bash ~/devkitgabriel/scripts/instalar-kit.sh ~/caminho/do/meu-projeto
```

Depois, abra o projeto com qualquer IA (Claude Code, Codex, OpenCode). Todas leem o `AGENTS.md` do projeto. No Claude Code, comece com `/devkitgabriel`; para lembrar os atalhos, `/ajudadevkit`.
### Atalho no terminal (opcional)

Cole no fim do `~/.zshrc` (ajuste `DEVKIT_DIR` para onde você clonou o kit) e abra um terminal novo:

```bash
DEVKIT_DIR="$HOME/devkitgabriel"
devkit() {
  case "${1:-}" in
    atualizar)
      git -C "$DEVKIT_DIR" pull -q --ff-only 2>/dev/null || echo "[devkit] Não consegui baixar a versão nova."
      bash "$DEVKIT_DIR/scripts/instalar-kit.sh" --atualizar "${2:-.}" ;;
    *)
      local alvo="${1:-.}"; mkdir -p "$alvo" || return 1
      git -C "$alvo" rev-parse --is-inside-work-tree >/dev/null 2>&1 || git -C "$alvo" init -q
      bash "$DEVKIT_DIR/scripts/instalar-kit.sh" "$alvo" ;;
  esac
}
```

Depois: `devkit` (instala na pasta atual), `devkit ~/projetos/novo` (cria a pasta e instala) e `devkit atualizar` (baixa o kit novo e atualiza a pasta atual).

Para atualizar um projeto quando o kit mudar: `git -C ~/devkitgabriel pull` e `bash ~/devkitgabriel/scripts/instalar-kit.sh --atualizar ~/caminho/do/meu-projeto`.

---


Este pacote é um **blueprint executável parcial** para experimentar uma arquitetura multiagente em um repositório real.

Ele não instala modelos, não conecta contas e não cria por si só um orquestrador completo. Entrega:
- estrutura consistente de pastas;
- papéis e contratos dos agentes;
- configuração central de modelos;
- Skills compatíveis com Claude Code e OpenCode;
- chamada do DeepSeek pelo terminal via OpenCode;
- rotinas de checkpoint, encerramento do dia, handoff e retomada;
- regras de autonomia, segurança, auditoria e fallback;
- roteiro de validação.

## Distribuição pretendida

| Papel | Modelo planejado | Observação |
|---|---|---|
| Orquestrador | Claude Opus 5.5 | Planeja, decompõe tarefas, distribui e acompanha |
| Julgador | Claude Opus 5.5 | Avalia entregas; pode ser a mesma sessão/modelo do orquestrador em uma etapa separada |
| Auditor de segurança | Claude Fable 5.2 | Acionado em mudanças classificadas como risco alto |
| Executor | Qwen3.8-27B local | Implementa tarefas delimitadas; depende de servidor local e integração com ferramentas |
| Fixador | DeepSeek Flash ou Pro | Chamado pelo terminal através do OpenCode |

Os nomes dos modelos são identificadores lógicos. O pacote não presume que todos os provedores já estejam autenticados ou configurados. Confira os IDs disponíveis no seu ambiente antes de executar.

## Regras para qualquer IA e modo TDAH (desde 03/12/2026)

- **`AGENTS.md`** é o único arquivo com as regras do projeto. Claude Code, Codex e OpenCode (DeepSeek, Qwen) leem esse arquivo sozinhos.
- **`CLAUDE.md`** tem só a linha `@AGENTS.md`. Ele precisa existir assim: se houver um `CLAUDE.md` comum, o Claude ignora o `AGENTS.md`.
- **`AGORA.md`** (modo TDAH): próximo passo de até 2 minutos, onde parei, placar do feito. Quem trabalha lê ao começar e atualiza ao parar.
- **`/devkitgabriel`** (Claude Code) começa o dia: mostra o modo da sessão e o `AGORA.md`. Pode vir com pedido: `/devkitgabriel implemente a tarefa X`.
- **Modo de trabalho:** `/devkitgabriel direto` devolve o controle à IA da sessão (Claude, Codex ou OpenCode trabalham sozinhos, sem orquestrador, juiz, executores nem Jev); `/devkitgabriel kit` volta ao esquema completo. Fica gravado em `config/modo-trabalho` e vale para todas as IAs.
- **Como responder:** o `AGENTS.md` traz o "Explicador Claro", que vale para todas as respostas, em qualquer IA.
- **`AGENTS.md` com duas partes:** o bloco do kit (entre `<!-- kit:inicio -->` e `<!-- kit:fim -->`), que o `--atualizar` substitui, e "Regras próprias deste projeto", que nunca é mexida.
- **`/trocarmodelo`** mostra quem faz cada papel no modo kit e troca o modelo: `/trocarmodelo executor v4-pro` (basta um pedaço único do nome). Qualquer papel pode ser Claude, Codex (`codex`) ou um modelo do OpenCode; o orquestrador só Claude, e trocar o orquestrador grava o modelo das próximas sessões em `.claude/settings.json`. Os papéis são chamados por `scripts/chamar-papel.sh <papel> <pacote>`, que usa o modelo configurado e diz ao chamado quem ele é.
- **`/relatorio`** soma tokens e custos por modelo e papel neste projeto (Claude, OpenCode, Codex e Jev). Aceita `desde AAAA-MM-DD` e `salvar` (grava em `docs/relatorios/`).
- **`/ajudadevkit`** lista todos os atalhos, arquivos e comandos do kit e para que serve cada um.
- Executores chamados com pacote de tarefa não mexem em `AGORA.md` nem em `handoff/`.
- **Skills universais:** ficam em `.agents/skills/` (Codex e OpenCode leem sozinhos); o Claude Code usa atalhos em `.claude/skills/`; o `AGENTS.md` traz a lista para qualquer outra IA. Instalar uma skill nova: `scripts/instalar-skill.sh <pasta-da-skill>`.
- Atualizar um projeto antigo: `scripts/instalar-kit.sh --atualizar <pasta>`. Substitui só as peças do kit; nunca mexe em `config/`, `handoff/`, `docs/`, `AGORA.md`, `AGENTS.md`, `CLAUDE.md` nem no código.

Testado em 03/12/2026: com `OPENCODE_DISABLE_CLAUDE_CODE=1` (usado pelo `run_opencode_task.sh`) o OpenCode ignora o `CLAUDE.md` e lê só o `AGENTS.md`; o Codex só lê o `AGENTS.md`.

## Como as três Skills centrais se relacionam

1. `project-handoff`: registra e transfere o estado de um projeto inteiro entre agentes.
2. `task-handoff`: empacota uma tarefa específica com contexto e critérios de aceitação.
3. `decision-clarification`: coleta evidências e prepara perguntas para o Jev apresentar ao usuário.

Há ainda Skills operacionais:
- `safe-model-fallback`: encaminha limitações técnicas permitidas ao DeepSeek/OpenCode; **não contorna recusas de segurança**.
- `salvar` (antes `checkpoint`): salva o estado atual.
- `encerrar` (antes `end-of-day`): fecha o trabalho do dia e prepara a retomada.
- `resume-project`: recupera o último estado conhecido.

## Atalhos propostos

No Claude Code, as Skills de uso manual podem ser chamadas como comandos:

| Atalho | Efeito |
|---|---|
| `/devkitgabriel` | Começar o dia: modo da sessão e próximo passo do `AGORA.md` |
| `/ajudadevkit` | Lista todos os atalhos e para que serve cada um |
| `/salvar` | Registra o estado atual sem encerrar o projeto |
| `/encerrar` | Salva o estado, lista pendências e prepara o próximo início |
| `/handoff` | Prepara pacote para outra IA assumir |
| `/resume-project` | Lê o último checkpoint e reconstrói o estado |
| `/safe-model-fallback` | Prepara encaminhamento permitido ao OpenCode |

Os atalhos são instruções para o agente. O script `scripts/checkpoint.sh` faz a coleta determinística de Git e arquivos; a Skill complementa isso com resumo sem inventar fatos.

## Instalação inicial

1. Extraia o ZIP dentro do repositório que deseja gerenciar, ou copie o conteúdo para a raiz do projeto.
2. Revise `config/models.yaml`, `config/providers.example.env` e `governance/autonomy.yaml`.
3. Instale e autentique Claude Code, OpenCode e os provedores que realmente utilizar.
4. Confira o modelo disponível no OpenCode:
   `opencode models`
5. Teste a chamada:
   `OPENCODE_MODEL=deepseek/deepseek-flash scripts/run_opencode_task.sh tasks/EXAMPLE-TASK.md`
6. Rode:
   `scripts/checkpoint.sh "primeiro teste"`
7. Não habilite execução irrestrita. Comece com permissões limitadas e um repositório de teste.

## Supervisor de cumprimento de instruções

`supervisor/` é um monitor independente e passivo em Python. Ele confere, com provas próprias (terminal, eventos do Claude Code/OpenCode, arquivos e Git), se cada agente seguiu as instruções que recebeu. Ele só informa: não corrige, não aprova e não controla. Para cada instrução, a situação é `CUMPRIU`, `NAO_CUMPRIU`, `SEM_PROVA` ou `NAO_SE_APLICA`.

    python3 -m supervisor provedores
    python3 -m unittest discover -s tests

Documentação completa: `docs/SUPERVISOR.md`.

## Jev: integração ainda pendente

O pacote define o contrato esperado em `integrations/jev/README.md`, mas não inventa URL, API, autenticação ou comandos do Jev. Para conectar de verdade, será necessário conhecer a interface oficial disponível para sua conta/ambiente. Até lá, a Skill gera `handoff/QUESTIONS_FOR_JEV.md` para encaminhamento manual.

## Limites honestos desta versão

- Não é um orquestrador autônomo completo. O fluxo está especificado; a execução ponta a ponta ainda exige um runtime que chame os modelos e gerencie estados.
- A chamada ao OpenCode é automatizável pelo script, desde que OpenCode e o provedor estejam configurados.
- A chamada ao Qwen local depende do endpoint/servidor local e do adaptador de ferramentas. O modelo sozinho não executa comandos no repositório.
- A auditoria Fable depende de acesso ao modelo e de um identificador válido no provedor.
- Skills não são controles de segurança determinísticos. Use permissões, hooks, testes e políticas do ambiente para bloquear ações.
- Nenhum fallback pode ser usado para contornar uma recusa de segurança.

## Primeiro teste recomendado

Use uma cópia descartável de um projeto pequeno. Execute uma tarefa simples, force um teste a falhar, acione o fixador pelo OpenCode e peça ao julgador que confira o diff e as evidências. Compare o resultado com o comportamento esperado antes de usar em projeto importante.
