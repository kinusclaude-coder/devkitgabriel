---
name: encerrar
description: "Encerra a sessão do dia: salva o estado, testes reais, pendências e o primeiro passo de amanhã. Antes chamada end-of-day."
user-invocable: true
disable-model-invocation: true
---

# End of Day

1. Run `scripts/checkpoint.sh "end-of-day"`.
2. Update `handoff/CURRENT_STATE.md`.
3. Update `handoff/NEXT_STEPS.md` with the first action for the next session.
4. Update `handoff/AGENT_HANDOFF.md` so another agent can resume.
4b. Update `AGORA.md`: next step of at most 2 minutes, where we stopped (with the date from `date`), and add finished items to "Feito".
5. Record tests actually run and their exact outcomes.
6. List unfinished work and risks.
7. Do not commit, push, deploy, delete or shut down services unless separately authorized.
8. End with a short Portuguese summary of what is saved and what remains.
