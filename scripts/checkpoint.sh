#!/usr/bin/env bash
set -euo pipefail

ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$ROOT"

STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
LABEL="${1:-manual}"
SAFE_LABEL="$(printf '%s' "$LABEL" | tr -cs 'A-Za-z0-9._-' '-')"
OUT_DIR="handoff/checkpoints"
mkdir -p "$OUT_DIR"
OUT="$OUT_DIR/${STAMP}-${SAFE_LABEL}.txt"

{
  echo "# Checkpoint"
  echo "UTC: $STAMP"
  echo "Label: $LABEL"
  echo "Project: $(basename "$ROOT")"
  echo
  echo "## Branch"
  git branch --show-current 2>/dev/null || true
  echo
  echo "## Git status"
  git status --short --branch 2>/dev/null || echo "Not a Git repository"
  echo
  echo "## Diff stat (tracked files)"
  git diff --stat 2>/dev/null || true
  echo
  echo "## Staged diff stat"
  git diff --cached --stat 2>/dev/null || true
  echo
  echo "## Recent commits"
  git log -5 --oneline --decorate 2>/dev/null || true
  echo
  echo "## Reminder"
  echo "This checkpoint is a report, not a backup and not a Git commit."
  echo "Review untracked files and protect secrets before sharing this report."
} > "$OUT"

echo "Checkpoint created: $OUT"
