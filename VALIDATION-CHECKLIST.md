# Validation checklist

## A. Static package checks
- [ ] All YAML files parse.
- [ ] All SKILL.md files contain valid frontmatter and non-empty descriptions.
- [ ] No credentials are present.
- [ ] All referenced paths exist.

## B. Tool discovery
- [ ] Claude Code discovers skills through the symlinks in `.claude/skills/`.
- [ ] Codex and OpenCode discover the same skills in `.agents/skills/`.
- [ ] `/devkitgabriel`, `/ajudadevkit`, `/salvar`, `/encerrar`, `/project-handoff` and `/resume-project` are recognized in Claude Code.
- [ ] Claude Code, Codex and OpenCode read the rules in `AGENTS.md`.

## C. Model connections
- [ ] `claude-opus-5-5` is available to the account/provider.
- [ ] Fable model ID is confirmed in the provider's model list.
- [ ] Qwen local server responds at the configured endpoint.
- [ ] OpenCode `opencode models` lists the chosen DeepSeek model.
- [ ] `scripts/run_opencode_task.sh` returns a real result and exit code.

## D. End-to-end test
- [ ] Run a harmless task in a disposable repo.
- [ ] Confirm executor changes only scoped files.
- [ ] Force a test failure and route to DeepSeek through OpenCode.
- [ ] Confirm the fix does not weaken tests.
- [ ] Have Opus judge inspect diff and test output independently.
- [ ] Confirm a high-risk task invokes the security review.
- [ ] Confirm a policy refusal is not sent to another model.
- [ ] Confirm checkpoint and resume recover state accurately.

## E. Not yet implemented by this starter
- [ ] Orchestrator runtime that actually dispatches tasks and tracks state.
- [ ] Qwen tool-execution adapter and local inference endpoint.
- [ ] Jev API/connector.
- [ ] Production-grade permission enforcement and isolated worktrees.
