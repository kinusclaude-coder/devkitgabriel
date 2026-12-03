---
name: salvar
description: "Salva onde você está (estado do Git, handoff e AGORA.md) para retomar depois ou em outra IA. Antes chamada checkpoint."
user-invocable: true
disable-model-invocation: true
---

# Checkpoint

1. Run `scripts/checkpoint.sh` from the repository root.
2. Inspect its output and current Git state.
3. Update `handoff/CURRENT_STATE.md` with the task, verified progress, files changed, tests and blockers.
4. Update `handoff/NEXT_STEPS.md` with the next concrete action.
4b. Update `AGORA.md` ("Próximo passo" of at most 2 minutes and "Onde parei").
5. Separate verified facts from assumptions.
6. Never claim that uncommitted work is safely backed up merely because a checkpoint report exists.
7. Do not commit automatically.
