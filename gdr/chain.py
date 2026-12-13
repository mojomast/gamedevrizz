"""Chain build: stack verified tickets as ordered commits on the latest base, then run the suite."""
import subprocess
import time
from pathlib import Path

from .util import load_json, now_iso, run_logged, save_json, sha256_file
from .verify import gitleaks_scan, scan_private, test_env


class ChainError(Exception):
    pass


def _git(args, cwd, check=True):
    r = subprocess.run(["git", *args], cwd=str(cwd), capture_output=True, text=True)
    if check and r.returncode != 0:
        raise ChainError(f"git {' '.join(args)}: {r.stderr.strip()[:300]}")
    return r


def recorded_patch_hash(card, root):
    """The sha256 verify recorded for this card's patch: on the card, else in the evidence file."""
    h = card.get("verified_patch_sha256")
    if h:
        return h
    ev = load_json(Path(root) / "evidence" / card["id"] / "verify.json", None) or {}
    return ev.get("patch_sha256") if ev.get("verdict") == "pass" else None


def check_patch_hash(card, root):
    """Refuse a patch that changed on disk since verify passed it (or has no recorded hash)."""
    want = recorded_patch_hash(card, root)
    if not want:
        raise ChainError(f"{card['id']}: no patch_sha256 from a passing verify is recorded; run 'gdr verify {card['id']}' again")
    path = (Path(root) / card["verified_patch"]).resolve()
    if not path.is_file():
        raise ChainError(f"{card['id']}: verified patch {card['verified_patch']} is missing")
    got = sha256_file(path)
    if got != want:
        raise ChainError(f"{card['id']}: {card['verified_patch']} changed since verify passed it "
                         f"(recorded {want[:12]}, now {got[:12]}); refusing to apply it. Re-run 'gdr verify {card['id']}'")


def build_chain(board, ids, cfg, repo, root, base=None, name=None, run_suite=True, skip_conflicts=False, fetch=False):
    root = Path(root)
    repo = Path(repo)
    name = name or time.strftime("chain-%Y%m%d-%H%M%S")
    base_ref = base or cfg.get("base", "origin/main")
    if fetch:
        _git(["fetch", "-q", (cfg.get("land") or {}).get("remote", "origin")], repo)
    base_sha = _git(["rev-parse", "--verify", base_ref + "^{commit}"], repo).stdout.strip()
    cards = []
    for cid in ids:
        c = board.get(cid)
        if c["state"] != "verified":
            raise ChainError(f"{c['id']} is {c['state']}; only verified tickets go into a chain")
        if not c.get("verified_patch"):
            raise ChainError(f"{c['id']} has no verified_patch recorded")
        check_patch_hash(c, root)
        cards.append(c)
    wt = root / "worktrees" / name
    if wt.exists():
        raise ChainError(f"worktree {wt} already exists; pick another --name")
    wt.parent.mkdir(parents=True, exist_ok=True)
    _git(["worktree", "add", "-q", "--detach", str(wt), base_sha], repo)
    rec = {"name": name, "base_ref": base_ref, "base_sha": base_sha, "built_at": now_iso(), "commits": [], "dropped": []}
    for c in cards:
        patch = (root / c["verified_patch"]).resolve()
        ap = _git(["apply", "--index", "--whitespace=nowarn", str(patch)], wt, check=False)
        if ap.returncode != 0:
            _git(["reset", "-q", "--hard"], wt)
            _git(["clean", "-fdq"], wt)
            rec["dropped"].append({"id": c["id"], "reason": "does not apply on the chain: rebuild it on the latest base"})
            if not skip_conflicts:
                save_json(root / "chains" / f"{name}.json", rec)
                raise ChainError(f"{c['id']} does not apply on top of the chain (see chains/{name}.json); rerun with --skip-conflicts to drop it")
            continue
        body = f"Verified by gdr before landing: scope, tests, secret scan, private-address scan. Ticket {c['id']}."
        _git(["commit", "-q", "-m", f"{c['id']}: {c.get('title', '')}", "-m", body], wt)
        sha = _git(["rev-parse", "HEAD"], wt).stdout.strip()
        _git(["update-ref", f"refs/gdr/{name}/{c['id']}", sha], repo)  # keep commits reachable
        rec["commits"].append({"id": c["id"], "sha": sha, "title": c.get("title", ""), "state": "built"})
    tip = rec["commits"][-1]["sha"] if rec["commits"] else base_sha
    diff = _git(["diff", f"{base_sha}..{tip}"], wt).stdout
    rec["private_address_hits"] = scan_private(diff, cfg)
    rec["gitleaks"] = gitleaks_scan(None, cfg, log_opts=f"{base_sha}..{tip}", repo=wt) if rec["commits"] else "skipped"
    rec["suite"] = []
    ok = not rec["private_address_hits"] and rec["gitleaks"] != "fail"
    if run_suite and ok:
        env = test_env(cfg)
        timeout = int((cfg.get("verify") or {}).get("timeout_s") or 1800)
        log = root / "chains" / f"{name}.suite.log"
        for cmd in (cfg.get("verify") or {}).get("test_commands") or []:
            code, secs = run_logged(cmd, wt, timeout, log, env=env, append=True)
            rec["suite"].append({"cmd": cmd, "exit": code, "seconds": secs})
            if code != 0:
                ok = False
                break
    rec["ok"] = ok
    rec["worktree"] = str(wt)
    if ok:
        for c in cards:
            if any(x["id"] == c["id"] for x in rec["commits"]):
                board.move(c["id"], "landing", note=f"in chain {name}")
        _git(["worktree", "remove", "--force", str(wt)], repo, check=False)
        rec["worktree"] = None
    save_json(root / "chains" / f"{name}.json", rec)
    return rec


def load_chain(root, name):
    rec = load_json(Path(root) / "chains" / f"{name}.json")
    if rec is None:
        raise ChainError(f"no chain named {name}")
    return rec
