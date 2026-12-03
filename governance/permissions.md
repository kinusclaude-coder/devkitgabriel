# Governance and Permissions

Governance means the rules that constrain what agents may do, what they must verify, and when they must stop.

## Default posture
- Read broadly; write only within the task scope.
- No production deployment by default.
- No destructive migrations or data deletion without explicit authorization.
- No secrets in prompts, logs, checkpoints or reports.
- Preserve pre-existing uncommitted user changes.
- Use isolated branches/worktrees for concurrent agents.
- Every model-produced claim about tests must be backed by captured command output.

## Model refusal and fallback
A refusal caused by a safety or policy restriction is not a technical obstacle. Do not send the same prohibited request to DeepSeek, Qwen, or another model to obtain the denied result.

Fallback is allowed for non-policy limitations such as unavailable tool, provider outage, context/tool incompatibility, or a model's inability to complete an otherwise allowed task. Preserve the original task and all applicable safeguards.

## Approval model
The desired workflow is autonomous for reversible, scoped work. User questions are reserved for material decisions and stop conditions listed in `autonomy.yaml`.
