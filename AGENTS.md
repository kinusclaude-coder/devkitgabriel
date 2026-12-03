# Kit de orquestração de IAs

Este repositório é o **kit**, não um projeto. Ele instala, em qualquer pasta de projeto, um jeito de trabalhar com várias IAs: regras únicas para todas, papéis (orquestrador, juiz, executor, corretor), roteiro de trabalho, skills universais, modo TDAH e um Supervisor que confere se as instruções foram cumpridas.

- Responda em português do Brasil, seguindo a seção "Como responder" de `templates/projeto/AGENTS.md` (vale para todas as respostas).

## Se o usuário quer usar o kit num projeto

1. Instalar numa pasta (de preferência um repositório Git): `bash scripts/instalar-kit.sh <pasta-do-projeto>`
2. Atualizar um projeto que já usa o kit: `bash scripts/instalar-kit.sh --atualizar <pasta-do-projeto>`
3. Depois, na pasta do projeto, as regras ficam no `AGENTS.md` dela, e o início do dia é a skill `devkitgabriel` (no Claude Code: `/devkitgabriel`). Para lembrar todos os atalhos: `/ajudadevkit`.

O instalador nunca apaga código nem a escolha de modelos do projeto (`config/`). Veja `README-PT-BR.md`.

## Se o usuário quer mudar o próprio kit

- O que vai para os projetos está em `templates/projeto/` (`AGENTS.md`, `CLAUDE.md`, `AGORA.md`, `handoff/`, `docs/`), em `.agents/skills/`, `agents/`, `orchestrator/`, `governance/`, `config/`, `supervisor/` e `scripts/`.
- Skills ficam só em `.agents/skills/`. Os atalhos em `.claude/skills/` são do terminal (`ln -s`); crie com `bash scripts/instalar-skill.sh --indice`.
- Depois de mudar, rode os testes: `python3 -m unittest discover -s tests`. Para testar a instalação, instale numa pasta temporária.
- Não coloque segredos, chaves, dados pessoais nem registros de execução reais sem limpar.

## Mapa

| Pasta ou arquivo | O que é |
|---|---|
| `README-PT-BR.md` | Guia de uso |
| `ARCHITECTURE.md` | Arquitetura (vai para `orchestrator/ARCHITECTURE.md` nos projetos) |
| `templates/projeto/` | Arquivos que cada projeto recebe limpos |
| `.agents/skills/` | Skills universais (Claude, Codex, OpenCode) |
| `agents/` | Contratos de cada papel |
| `orchestrator/WORKFLOW.md` | Roteiro do orquestrador |
| `governance/` | Limites, permissões e auditoria |
| `config/` | Quem faz cada papel (modelos) |
| `supervisor/` | Supervisor independente (`docs/SUPERVISOR.md`) |
| `scripts/` | Instalador, skills, modo, checkpoint, chamada de executores, Jev |
| `tests/` | Testes do kit |
