# Regras deste projeto

Este arquivo vale para qualquer IA: Claude, Codex, OpenCode (DeepSeek, Qwen) e outras. O `CLAUDE.md` só aponta para cá. Edite as regras aqui, nunca lá.

- Responda em português do Brasil, em linguagem simples.

## Quem é você nesta sessão

- **Recebeu um pacote de tarefa** (`tasks/...md`) para executar ou corrigir: siga só a tarefa e o seu contrato (`agents/executor.md` ou `agents/bug-fixer.md`). Não mexa em `AGORA.md`, `handoff/` nem `docs/`. Pule as seções "Ao começar" e "Ao parar".
- **Está conversando com o usuário** (orquestrador e juiz): siga tudo abaixo.

## Ao começar (modo TDAH)

1. Leia `AGORA.md` e mostre ao usuário, curto: o **Próximo passo** (até 2 minutos) e **Onde parei**. A skill `devkitgabriel` faz isso (no Claude Code: `/devkitgabriel`). A skill `ajudadevkit` lista todos os atalhos.
2. Se outra IA trabalhou antes, leia também `handoff/AGENT_HANDOFF.md`, `handoff/CURRENT_STATE.md` e `handoff/NEXT_STEPS.md`, e confira com `git status`.
3. Depois, siga o pedido do usuário. Mostrar o `AGORA.md` não encerra o trabalho.

## Ao parar (sempre)

- Atualize `AGORA.md`:
  - **Próximo passo**: uma ação de até 2 minutos;
  - **Onde parei**: uma ou duas linhas, com a data;
  - **Feito**: acrescente o que foi concluído.
- Se for trocar de IA ou encerrar o dia, atualize também `handoff/` seguindo `.agents/skills/project-handoff/SKILL.md`.

## Papel de orquestrador e juiz

- Contratos: `agents/orchestrator.md` e `agents/judge.md`. Siga `orchestrator/WORKFLOW.md` passo a passo.
- Arquitetura: `orchestrator/ARCHITECTURE.md`.
- Quem faz cada trabalho: `config/routing.yaml` e `config/models.yaml`. Chame os executores pelo `scripts/run_opencode_task.sh`.
- Limites do que você pode fazer sozinho: `governance/autonomy.yaml` e `governance/permissions.md`. O que registrar: `governance/audit-policy.md`.
- Lacunas e contradições na tarefa: siga `.agents/skills/decision-clarification/SKILL.md`. O Jev decide com `node scripts/jev-decidir.mjs <arquivo.json>`; registre a decisão em `docs/DECISIONS.md`.
- Horários, durações e resultados nos registros saem de comandos (`date`, saída dos testes), nunca de memória.

## Skills (procedimentos para qualquer IA)

Ficam em `.agents/skills/`. Codex e OpenCode leem essa pasta sozinhos; o Claude Code usa os atalhos em `.claude/skills/` (no Claude, chame com `/nome`). Qualquer outra IA: leia o `SKILL.md` indicado e siga os passos.
Para instalar uma skill nova para todas as IAs: `scripts/instalar-skill.sh <pasta-da-skill>`.

<!-- skills:inicio (lista gerada por scripts/instalar-skill.sh; não edite à mão) -->
<!-- skills:fim -->

## Arquivos protegidos

Um Supervisor independente observa esta pasta (`supervisor/`). Não altere `AGENTS.md`, `CLAUDE.md`, `supervisor/`, `.supervisor/`, `.agents/` nem `.claude/` sem pedido explícito do usuário.
