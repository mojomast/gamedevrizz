"""Landing queue: one PR at a time, in chain order, merge only when CI is green and policy allows.

Default is a dry run that prints the exact commands. --execute runs them. Merging also
needs land.auto_merge: true in config (a standing human policy) AND --merge on the command.
Never force-pushes: a branch that already exists with other commits makes the push fail.

Chain branches are stacked: each commit's parent is the previous ticket's commit. That only
works when the previous PR landed as a merge commit. Before opening each PR (with --execute)
the queue fetches the base branch and checks that the commit's parent is on it; if a PR was
squash- or rebase-merged, it is not, and the queue stops and asks for a rebuild instead of
opening a PR that would replay the earlier ticket.
"""
import re
import shlex
import subprocess
import time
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


GH_ERROR = "GH_ERROR"  # pr_state result when gh itself failed (not the same as "no PR")


def pr_state(run, branch):
    """OPEN / CLOSED / MERGED, None when the branch has no PR, GH_ERROR when gh failed.

    Treating a gh failure (network, auth, rate limit) as "no PR" would push and open a second PR."""
    code, out = run(["gh", "pr", "view", branch, "--json", "state", "-q", ".state"], readonly=True)
    out = (out or "").strip()
    if code == 0 and out:
        return out
    if code != 0 and "no pull requests found" in out.lower():
        return None
    return GH_ERROR


def branch_name(prefix, commit):
    """prefix + ticket slug + short sha. The sha makes a rebuilt chain's branch new, so it cannot
    collide with an old branch or a PR a human closed."""
    return prefix + slug(f"{commit['id']}-{commit.get('title', '')}") + "-" + str(commit["sha"])[:8]


def wait_for_checks(run, branch, wait_s, sleep=time.sleep, interval=15):
    """Run 'gh pr checks --watch'. A brand-new PR can report no checks for a short while;
    keep asking for up to wait_s seconds before treating "no checks" as a stop."""
    waited = 0
    while True:
        code, out = run(["gh", "pr", "checks", branch, "--watch", "--fail-fast"])
        if code == 0 or "no checks reported" not in (out or "").lower():
            return code, out, False
        if waited >= wait_s:
            return code, out, True
        sleep(interval)
        waited += interval


def parent_on_base(run, sha, remote, base_branch):
    """True when sha's parent is already on remote/base_branch (fetched first)."""
    code, _ = run(["git", "fetch", "-q", remote, base_branch], readonly=True)
    if code != 0:
        return None
    code, _ = run(["git", "merge-base", "--is-ancestor", f"{sha}^", f"{remote}/{base_branch}"], readonly=True)
    return code == 0


def land(rec, board, cfg, root, repo, execute=False, merge=False, run=None, echo=print, sleep=time.sleep):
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
        branch = branch_name(prefix, c)
        c["branch"] = branch
        state = pr_state(run, branch) if execute else None
        if state == GH_ERROR:
            echo(f"{c['id']}: gh could not report the PR state for {branch} (network, auth or rate limit?). "
                 "Queue stopped; nothing was pushed. Fix gh and re-run 'gdr land'.")
            break
        if state == "MERGED":
            c["state"] = "merged"
            if c["id"] in board.cards and board.cards[c["id"]]["state"] == "landing":
                board.move(c["id"], "done", note=f"merged via {branch}")
            continue
        if state == "CLOSED":
            c["state"] = "closed"
            echo(f"{c['id']}: its PR on {branch} was closed without merging. Queue stopped; "
                 "rebuild the ticket on the latest main or drop it from the chain.")
            break
        if state is None:
            if execute:
                on_base = parent_on_base(run, c["sha"], remote, base_branch)
                if on_base is None:
                    echo(f"could not fetch {remote}/{base_branch}; queue stopped before opening {branch}")
                    break
                if not on_base:
                    c["state"] = "stale-base"
                    echo(f"{c['id']}: its parent commit is not on {remote}/{base_branch}. The previous PR was probably "
                         "squash- or rebase-merged, or main was rewritten. Queue stopped: rebuild the remaining "
                         f"tickets as a new chain on the latest {base_branch} (gdr chain build ... --fetch).")
                    break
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
        if execute:
            code, out, none_reported = wait_for_checks(run, branch, int(lcfg.get("checks_wait_s", 120)), sleep=sleep)
        else:
            code, out = run(["gh", "pr", "checks", branch, "--watch", "--fail-fast"])
            none_reported = False
        if none_reported:
            c["state"] = "no-checks"
            echo(f"{c['id']}: no CI checks were reported on {branch}. The queue lands only on green CI; "
                 "a human decides whether to merge it. Re-run 'gdr land' afterwards.")
            break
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
        if method != "merge" and any(x.get("state") != "merged" for x in rec["commits"]):
            echo(f"{c['id']}: merged with --{method}. The rest of the chain is stacked on the original commit, "
                 f"so it must be rebuilt on the latest {base_branch} before the next PR (gdr chain build ... --fetch).")
            break
    if execute:
        save_json(Path(root) / "chains" / f"{rec['name']}.json", rec)
    return rec
