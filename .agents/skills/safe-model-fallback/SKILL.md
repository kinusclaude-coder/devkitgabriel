---
name: safe-model-fallback
description: "Passa uma tarefa permitida para outro modelo configurado quando o atual tem limitação técnica. Nunca para contornar recusa de segurança."
user-invocable: true
---

# Safe Model Fallback

1. Classify the block:
   - `TECHNICAL`: tool unavailable, provider outage, runtime error.
   - `CAPABILITY`: allowed task exceeds current agent capability.
   - `POLICY`: safety or policy refusal.
2. If `POLICY`, stop. Explain the limitation. Do not forward the request to another model.
3. If `TECHNICAL` or `CAPABILITY`, preserve the original task, constraints and safety requirements.
4. Create a task packet in `tasks/` and include relevant evidence.
5. Invoke the configured OpenCode CLI wrapper only if OpenCode is installed and configured.
6. Record the exact command, exit code and output. Do not expose credentials.
7. Return the result to the original orchestrator for independent review.
8. Do not treat fallback output as approved or validated.
