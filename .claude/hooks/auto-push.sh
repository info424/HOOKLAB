#!/usr/bin/env bash
# Claude Code Stop hook: commit + push the current branch when Claude finishes a turn.
# Opt in by wiring it in your own .claude/settings.local.json (see CLAUDE.md).
# Runs api smoke tests first; failures only warn, they never block the push.
set -u

input=$(cat)
# Avoid loops if Claude is already continuing because of a stop hook.
if printf '%s' "$input" | grep -q '"stop_hook_active"[[:space:]]*:[[:space:]]*true'; then exit 0; fi

cd "${CLAUDE_PROJECT_DIR:-$(git rev-parse --show-toplevel 2>/dev/null)}" || exit 0
git rev-parse --git-dir >/dev/null 2>&1 || exit 0

msg() { printf '{"systemMessage": %s}\n' "$(printf '%s' "$1" | python3 -c 'import json,sys; print(json.dumps(sys.stdin.read()))')"; }

branch=$(git symbolic-ref --short -q HEAD) || { msg "auto-push: detached HEAD, skipped."; exit 0; }

notes=""

# 1) Smoke tests (warn only)
if [ -d api/tests ] && [ -x api/.venv/bin/python ]; then
  if out=$(cd api && .venv/bin/python -m pytest -q -x 2>&1); then
    notes+="tests ok. "
  else
    notes+="WARNING tests failed: $(printf '%s' "$out" | tail -3 | tr '\n' ' ') "
  fi
fi

# 2) Commit if anything changed
if [ -n "$(git status --porcelain)" ]; then
  git add -A
  # never commit secrets or huge files, even if .gitignore missed them
  git diff --cached --name-only | grep -E '(^|/)\.env($|\.)|\.pem$|\.key$|settings\.local\.json$' | while read -r f; do
    git reset -q -- "$f"; done
  git diff --cached --name-only | while read -r f; do
    [ -f "$f" ] && [ "$(wc -c <"$f")" -gt 50000000 ] && git reset -q -- "$f"; done
  if ! git diff --cached --quiet; then
    files=$(git diff --cached --name-only | head -8 | tr '\n' ' ')
    n=$(git diff --cached --name-only | wc -l | tr -d ' ')
    git commit -q -m "wip($branch): auto-commit $n file(s)" -m "$files" \
      -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" || true
    notes+="committed $n file(s). "
  fi
  [ -n "$(git status --porcelain)" ] && notes+="Some files left uncommitted (secret/large filter). "
fi

# 3) Push if ahead of remote (or no upstream yet)
if ! git rev-parse -q --verify "@{u}" >/dev/null 2>&1 || [ -n "$(git log '@{u}..HEAD' --oneline 2>/dev/null)" ]; then
  if git push -q -u origin "$branch" 2>/dev/null; then
    notes+="pushed $branch."
  elif git pull -q --rebase origin "$branch" 2>/dev/null && git push -q -u origin "$branch" 2>/dev/null; then
    notes+="rebased on origin/$branch and pushed."
  else
    git rebase --abort 2>/dev/null
    notes+="PUSH FAILED on $branch (conflict or no network). Resolve manually."
  fi
fi

[ -n "$notes" ] && msg "auto-push: $notes"
exit 0
