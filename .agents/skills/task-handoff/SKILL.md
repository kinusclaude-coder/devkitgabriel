---
name: task-handoff
description: "Prepara um pacote de tarefa delimitado para outra IA executar, com contexto, arquivos, limites e critérios de aceitação."
user-invocable: true
---

# Task Handoff

1. Read the project instructions and current project state.
2. Define one task with a unique ID, objective and explicit non-goals.
3. Include only relevant architecture/business rules and source paths.
4. Include dependencies, constraints and expected output.
5. Define observable acceptance criteria and exact validation commands.
6. Include current Git status and relevant diff context.
7. Mark unknowns; do not invent requirements.
8. Write the packet to `tasks/<TASK-ID>.md`.
9. State which agent/model role should execute it and why.
10. Do not launch an agent unless the orchestrator/runtime explicitly supports that action.
