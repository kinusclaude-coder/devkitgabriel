---
name: decision-clarification
description: "Investiga uma dúvida importante do projeto, junta evidências e prepara a pergunta para o Jev decidir."
user-invocable: true
---

# Decision Clarification

1. Search project instructions, code, tests, history and decision records before asking.
2. State the exact ambiguity and why it matters.
3. Separate verified evidence from inference.
4. Determine whether the issue is material: business behavior, architecture, privacy, security, data integrity, cost or irreversible action.
5. If non-material and reversible, choose the least-surprising option consistent with documented decisions; record the rationale.
6. If material, create `handoff/QUESTIONS_FOR_JEV.md` containing one question at a time, context, evidence, options, consequences and a recommended default if justified.
7. Do not claim Jev was contacted unless a real integration confirms delivery.
8. When the user's answer returns, record it in `docs/DECISIONS.md` with date, decision and affected scope.
9. Resume only the work that depended on that decision.
