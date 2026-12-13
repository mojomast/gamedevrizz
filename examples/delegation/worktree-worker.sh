#!/bin/sh
# A generic CLI-agent worker for gdr's shell adapter.
#   usage: worktree-worker.sh <repo> <brief.json> <brief.md> <patch-out>
# Creates a throwaway git worktree at the brief's source_rev, runs your agent there with the
# brief as its prompt, and writes the agent's uncommitted changes as a diff to <patch-out>.
# Exit codes understood by gdr: 0 done, 75 infra drop, 76 quota, anything else = failed.
set -eu
REPO=$1; BRIEF_JSON=$2; BRIEF_MD=$3; PATCH=$4
: "$AGENT_CMD"   # set it, for example AGENT_CMD='codex exec' (check your agent's --help)
REV=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get("source_rev") or "HEAD")' "$BRIEF_JSON")
TMP=$(mktemp -d)
WT="$TMP/wt"
git -C "$REPO" worktree add -q --detach "$WT" "$REV"
cleanup() { git -C "$REPO" worktree remove --force "$WT" >/dev/null 2>&1 || true; rm -rf "$TMP"; }
trap cleanup EXIT
cd "$WT"
echo "worker: ticket brief $BRIEF_MD at $REV"
# AGENT_CMD is split into words on purpose so it can carry flags.
# shellcheck disable=SC2086
if ! $AGENT_CMD "$(cat "$BRIEF_MD")"; then
  echo "worker: agent exited non-zero"
  exit 1
fi
git add -N .
git diff HEAD --binary > "$PATCH"
[ -s "$PATCH" ] || { echo "worker: no changes"; exit 1; }
echo "worker: wrote $(wc -l < "$PATCH") diff lines"
