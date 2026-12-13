"""Landing queue: one PR at a time, in chain order, merge only when CI is green and policy allows.

Default is a dry run that prints the exact commands. --execute runs them. Merging also
needs land.auto_merge: true in config (a standing human policy) AND --merge on the command.
Never force-pushes: a branch that already exists with other commits makes the push fail.
"""
import re
import shlex
import subprocess
from pathlib import Path

from .util import save_json


def slug(text):
    return re.sub(r"[^a-z0-9._-]+", "-", text.lower()).strip("-")[:60]


class Runner:
    def __init__(self, cwd, execute=False, echo=print):
        self.cwd = str(cwd)
        self.execute = execute
        self.echo = echo

    def __call__(self, cmd, readonly=False):
        self.echo(("$ " if self.execute or readonly else "[dry-run] $ ") + shlex.join(cmd))
        if not self.execute and not readonly:
            return 0, ""
        r = subprocess.run(cmd, cwd=self.cwd, capture_output=True, text=True)
        return r.returncode, (r.stdout or "") + (r.stderr or "")


def pr_state(run, branch):
    code, out = run(["gh", "pr", "view", branch, "--json", "state", "-q", ".state"], readonly=True)
    return out.strip() if code == 0 else None


def land(rec, board, cfg, root, repo, execute=False, merge=False, run=None, echo=print):
    lcfg = cfg.get("land") or {}
    remote, base_branch = lcfg.get("remote", "origin"), lcfg.get("base_branch", "main")
    prefix, method = lcfg.get("branch_prefix", "gdr/"), lcfg.get("merge_method", "merge")
    may_merge = bool(merge and lcfg.get("auto_merge"))
    if merge and not lcfg.get("auto_merge"):
        echo("NOTE: --merge ignored: land.auto_merge is false. A human merges each PR (human gate).")
    run = run or Runner(repo, execute=execute, echo=echo)
    if not rec.get("ok"):
        echo(f"chain {rec['name']} is not ok (suite, secret or private-address check failed); refusing to land")
        return rec
    for c in rec["commits"]:
        if c.get("state") == "merged":
            continue
        branch = prefix + slug(f"{c['id']}-{c.get('title', '')}")
        c["branch"] = branch
        state = pr_state(run, branch) if execute else None
        if state == "MERGED":
            c["state"] = "merged"
            if c["id"] in board.cards and board.cards[c["id"]]["state"] == "landing":
                board.move(c["id"], "done", note=f"merged via {branch}")
            continue
        if state is None:
            code, out = run(["git", "push", remote, f"{c['sha']}:refs/heads/{branch}"])
            if code != 0:
                echo(f"push failed for {branch} (no force-push, ever): {out.strip()[:300]}")
                break
            body = f"Ticket {c['id']}. Verified before landing: scope, tests, secret scan, private-address scan."
            code, out = run(["gh", "pr", "create", "--base", base_branch, "--head", branch,
                             "--title", f"{c['id']}: {c.get('title', '')}", "--body", body])
            if code != 0:
                echo(f"PR create failed for {branch}: {out.strip()[:300]}")
                break
            c["state"] = "pr-open"
        code, out = run(["gh", "pr", "checks", branch, "--watch", "--fail-fast"])
        if code != 0:
            c["state"] = "ci-red"
            echo(f"{c['id']}: CI is red on {branch}. Queue stopped; fix and rebuild, or drop it from the chain.")
            break
        if not execute:
            echo(f"[dry-run] {c['id']}: after CI is green, {'gdr merges it' if may_merge else 'a human merges it'}; "
                 "the next PR opens only after that merge")
            break
        c["state"] = "green"
        if not may_merge:
            echo(f"{c['id']}: PR is green and waits for a human merge. Re-run 'gdr land {rec['name']}' after it merges.")
            break
        code, out = run(["gh", "pr", "merge", branch, f"--{method}"])
        if code != 0:
            echo(f"merge failed for {branch}: {out.strip()[:300]}")
            break
        c["state"] = "merged"
        if c["id"] in board.cards and board.cards[c["id"]]["state"] == "landing":
            board.move(c["id"], "done", note=f"merged via {branch}")
    if execute:
        save_json(Path(root) / "chains" / f"{rec['name']}.json", rec)
    return rec
