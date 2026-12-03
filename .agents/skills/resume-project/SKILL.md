---
name: resume-project
description: "Retoma o projeto a partir do AGORA.md e do último registro, conferindo com o repositório real."
user-invocable: true
disable-model-invocation: true
---

# Resume Project

0. Read `AGORA.md` first and show the user its "Próximo passo" and "Onde parei" (modo TDAH).
1. Read `handoff/CURRENT_STATE.md`, `handoff/NEXT_STEPS.md` and `handoff/AGENT_HANDOFF.md`.
2. Inspect Git status and recent commits.
3. Compare the checkpoint with the actual repository; report discrepancies.
4. Re-run only the checks necessary to establish current state.
5. Do not repeat completed work.
6. Continue with the next action only if it is clear, allowed and within scope.
7. If material ambiguity remains, use `decision-clarification`.
