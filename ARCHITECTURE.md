# Architecture

## Operating model

The orchestrator owns the workflow state. Models are workers selected by role; Skills provide reusable procedures; repository files hold durable project knowledge.

```text
User goal
   |
   v
Opus 5.5 Orchestrator
   |-- inspect project state and plan
   |-- use decision-clarification when critical facts are missing
   |-- create bounded task package
   v
Task Dispatcher
   |-- Qwen local executor
   |-- DeepSeek bug fixer through OpenCode CLI
   |-- Fable security auditor for high-risk changes
   v
Deterministic checks (tests, lint, typecheck, policy checks)
   |
   v
Opus 5.5 Judge
   |-- accept -> next task
   |-- reject with evidence -> repair loop
   |-- unresolved material decision -> Jev question queue
   v
Checkpoint / audit trail
```

## Separation of concerns

- `config/`: model/provider routing; no procedural instructions.
- `agents/`: role contracts; no provider credentials.
- `.agents/skills/`: reusable procedures (one copy, used by every AI). Codex and OpenCode read this folder natively; Claude Code reads the symlinks in `.claude/skills/`; any other AI finds them through the list in `AGENTS.md`. Install new ones with `scripts/instalar-skill.sh`.
- `AGENTS.md`: project rules for every AI; `CLAUDE.md` only contains `@AGENTS.md`. `AGORA.md`: TDAH next step, read at start and updated at stop.
- `orchestrator/`: workflow specification and state machine.
- `governance/`: autonomy boundaries, permissions, risk classes and audit requirements.
- `integrations/`: adapters to external systems such as Jev.
- `scripts/`: deterministic operations such as checkpoint collection and OpenCode invocation.
- `handoff/`: generated state and question packets.
- `logs/`: execution reports. Do not store secrets or raw credentials.
- `supervisor/`: independent, passive instruction-compliance monitor. It observes agents (terminal, provider events, filesystem, Git) and reports per-instruction compliance to the judge; it never dispatches, corrects, approves or blocks. See `docs/SUPERVISOR.md`.

## State machine

`PLANNED -> READY -> EXECUTING -> CHECKING -> JUDGING`

From JUDGING:
- `ACCEPTED -> NEXT_TASK`
- `REJECTED -> REPAIR_READY -> EXECUTING`
- `NEEDS_USER_DECISION -> QUESTION_QUEUED -> WAITING_FOR_USER`
- `BLOCKED_BY_POLICY -> STOPPED`

No transition from `BLOCKED_BY_POLICY` to another model is allowed to obtain the prohibited result.

## Model routing

The routing table is in `config/models.yaml`. Model identifiers are environment-specific. Keep aliases separate from provider IDs.

## Context assembly

Do not send the entire repository to every worker. Assemble each task package from:
1. task objective and acceptance criteria;
2. relevant project instructions;
3. relevant architecture/business-rule excerpts;
4. files and symbols needed for the task;
5. current Git diff/status;
6. test commands and latest results;
7. explicit constraints and unresolved assumptions.

The executor must report files changed, commands run, actual test results, and known limitations.

## Independence of judgment

The judge must inspect the task specification, source diff, test output, and relevant source files directly. It must not accept the executor's summary as proof. Deterministic checks run before model judgment where possible.
