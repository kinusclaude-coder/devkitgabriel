---
name: project-handoff
description: "Registra o estado completo do projeto para outra IA continuar. Use ao trocar de agente, sessão, ferramenta ou modelo."
user-invocable: true
---

# Project Handoff

1. Inspect the repository; do not trust documentation without checking the code.
2. Read project instructions, architecture, decisions, known issues and current plan.
3. Inspect Git branch, status, uncommitted changes and recent commits.
4. Identify completed work, partially completed work, pending work and failed tests.
5. Update `handoff/CURRENT_STATE.md` and `handoff/NEXT_STEPS.md`.
6. Create `handoff/AGENT_HANDOFF.md` with project purpose, stack, architecture, verified state, decisions, constraints, tests, risks and next executable task.
6b. Update `AGORA.md` so the next agent sees the next 2-minute step first. The entry point for any AI is `AGENTS.md`; keep it pointing to `AGORA.md` and `handoff/AGENT_HANDOFF.md`.
7. Separate verified facts, inferences and unknowns.
8. Never claim a test passed unless its output is available.
9. Do not commit, reset, stash, delete or overwrite user changes unless explicitly authorized.
10. Keep the handoff concise but sufficient for a new agent to resume without relying on the previous chat.
