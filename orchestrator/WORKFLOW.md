# Orchestration Workflow

1. Load project instructions and latest `handoff/CURRENT_STATE.md`.
2. Inspect `git status`, current branch, recent commits and relevant files.
3. Compare requested outcome with current project plan.
4. **Checagem de contradições (obrigatória, sempre):** liste cada item de "No escopo" e cada critério de aceitação e confira se alguma restrição, regra ou ferramenta disponível impede cumpri-lo. Registre o resultado, mesmo que seja "nenhuma contradição". Se houver contradição ou outra dúvida importante, use `decision-clarification` (Jev). Nunca repasse ao executor uma exigência que ele não consegue cumprir.
5. Create a task file using `templates/TASK-TEMPLATE.md`.
6. Route the task to the executor: `bash scripts/chamar-papel.sh executor tasks/<TASK-ID>.md` (o modelo vem de `config/models.yaml`).
7. Run deterministic checks.
8. If checks fail, call the bug fixer: `bash scripts/chamar-papel.sh corretor <pacote>`, with a maximum of two repair attempts by default.
9. If risk is high, call the security auditor: `bash scripts/chamar-papel.sh auditor <pacote>`.
10. Ask the judge for independent review: se o juiz configurado for outro modelo, `bash scripts/chamar-papel.sh juiz <pacote>`; se for o desta sessão, julgue aqui.
11. Accept, reject, queue a user question, or stop on policy.
12. Update project state and audit log. Horários e durações vêm de `date` e dos registros; nunca de memória.
13. Rode `scripts/checkpoint.sh "<TASK-ID>"` e atualize `AGORA.md` (próximo passo de até 2 minutos, onde parei, feito).

## Automatic decisions
The orchestrator may choose reversible implementation details within documented architecture and acceptance criteria. It must record the choice and rationale.

## User decisions
Queue only decisions that materially change business behavior, architecture, privacy, security, data integrity, cost commitments, or irreversible outcomes. Do not interrupt for trivial implementation details.

## Retry limits
Default maximum repair attempts: 2. After that, mark BLOCKED and provide evidence rather than looping indefinitely.
