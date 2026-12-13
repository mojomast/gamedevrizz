"""Rolling dispatch, the watcher and result handling: the orchestrator's loop body."""
import shutil
import subprocess
import time
from collections import Counter
from pathlib import Path

from .adapters import get_dispatcher
from .brief import brief_json, render_markdown
from .routing import apply_decision, decide
from .util import now_iso, save_json


class GuardError(Exception):
    pass


def resolve_rev(repo, ref):
    try:
        out = subprocess.run(["git", "-C", str(repo), "rev-parse", "--verify", ref + "^{commit}"],
                             capture_output=True, text=True, timeout=30)
        return out.stdout.strip() if out.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def disk_guard(root, cfg):
    need = float(cfg.get("min_free_gb") or 0)
    free = shutil.disk_usage(str(root)).free / 1e9
    if free < need:
        raise GuardError(f"disk guard: {free:.1f} GB free < {need} GB; hold dispatch and clean up worktrees")
    return free


def leased_files(board):
    files = set()
    for c in board.in_state("working", "review"):
        files.update(c.get("files") or [])
    return files


def deps_done(board, card):
    for d in card.get("deps") or []:
        dep = board.cards.get(d)
        if not dep or dep["state"] != "done":
            return False
    return True


def pick_next(board, cfg, limit=None):
    """Choose the next cards to dispatch: rolling, staggered, capped, lease-safe."""
    working = board.in_state("working")
    free_global = int(cfg["global_cap"]) - len(working)
    per_tier = Counter(c["route"]["tier"] for c in working)
    leased = leased_files(board)
    stagger = int(cfg.get("stagger") or 1)
    if limit is not None:
        stagger = min(stagger, int(limit))
    ready = sorted(board.in_state("ready"), key=lambda c: (-int(c.get("priority") or 0), c.get("created_at", ""), c["id"]))
    picked, skipped = [], []
    for c in ready:
        if len(picked) >= stagger or free_global <= 0:
            break
        tier = c["route"]["tier"]
        cap = int(cfg["tiers"].get(tier, {}).get("cap", 0))
        if not deps_done(board, c):
            skipped.append((c["id"], "waiting on deps"))
            continue
        overlap = set(c.get("files") or []) & leased
        if overlap:
            skipped.append((c["id"], "lease overlap: " + ", ".join(sorted(overlap))))
            continue
        if per_tier[tier] >= cap:
            skipped.append((c["id"], f"tier {tier} at cap {cap}"))
            continue
        picked.append(c)
        per_tier[tier] += 1
        free_global -= 1
        leased |= set(c.get("files") or [])
    return picked, skipped


def dispatch_card(board, card, cfg, root, repo, source_rev=None, dry=False):
    root = Path(root)
    tier = card["route"]["tier"]
    tconf = cfg["tiers"][tier]
    adapter = card["route"].get("adapter") or tconf.get("adapter")
    rev = source_rev or resolve_rev(repo, cfg.get("base", "HEAD")) or resolve_rev(repo, "HEAD")
    n = len(card.get("attempts") or []) + 1
    run_dir = root / "runs" / card["id"] / f"a{n}"
    run_dir.mkdir(parents=True, exist_ok=True)
    brief = brief_json(card, cfg, rev)
    md = render_markdown(card, cfg, rev)
    save_json(run_dir / "brief.json", brief)
    (run_dir / "brief.md").write_text(md, encoding="utf-8")
    if dry:
        return {"dry_run": True, "run_dir": str(run_dir), "adapter": adapter, "tier": tier}
    disp = get_dispatcher(adapter, cfg)
    att = disp.dispatch(brief, md, run_dir)
    rec = {"n": n, "tier": tier, "adapter": adapter, "model": tconf.get("model"), "source_rev": rev,
           "run_dir": str(run_dir.relative_to(root)), "started_at": now_iso(), "started_ts": time.time(),
           "outcome": "running"}
    rec.update(att)
    card.setdefault("attempts", []).append(rec)
    board.move(card["id"], "working", note=f"dispatched a{n} on {tier} via {adapter}")
    return rec


def handle_status(board, card, st, cfg, root):
    """Apply one status report to a working card. Returns a summary line or None."""
    att = card["attempts"][-1]
    if st["state"] == "succeeded":
        att["outcome"] = "succeeded"
        att["finished_at"] = now_iso()
        card["patch"] = str(Path(att["run_dir"]) / "patch.diff")
        board.move(card["id"], "review", note=f"a{att['n']} succeeded; needs verify")
        return f"{card['id']}: SUCCEEDED -> review (run: gdr verify {card['id']})"
    if st["state"] == "failed":
        kind = st.get("failure") or "test"
        att["outcome"] = "failed"
        att["failure"] = kind
        att["detail"] = st.get("detail", "")
        att["finished_at"] = now_iso()
        return apply_decision(board, card, decide(card, kind, cfg), cfg)
    return None


def watch(board, cfg, root, now=None):
    """One watcher pass. Never cancels anything; flags SUSPECT_STUCK for a human to check."""
    root = Path(root)
    now = now or time.time()
    lines = []
    for card in sorted(board.in_state("working"), key=lambda c: c["id"]):
        att = card["attempts"][-1]
        run_dir = root / att["run_dir"]
        st = get_dispatcher(att["adapter"], cfg).status(att, run_dir)
        done = handle_status(board, card, st, cfg, root)
        if done:
            lines.append(done)
            continue
        quiet_ok = float(cfg["tiers"].get(att["tier"], {}).get("quiet_ok_min", 30))
        last = st.get("last_event_at") or att.get("started_ts") or now
        quiet = (now - float(last)) / 60.0
        if st["state"] == "unknown":
            lines.append(f"{card['id']}: {st.get('detail') or 'status unknown'} (worker keeps running; not a failure)")
        elif quiet > quiet_ok:
            lines.append(f"{card['id']}: SUSPECT_STUCK quiet {quiet:.0f} min > {quiet_ok:.0f} min allowed for {att['tier']}. "
                         "Check its real events/logs before acting; relaunch at most once, and only if it is truly dead.")
        else:
            lines.append(f"{card['id']}: running on {att['tier']}, quiet {quiet:.0f} min")
    return lines


def record_result(board, card, cfg, root, patch_text=None, failure=None, detail=""):
    """Import a result by hand (manual adapter, or a worker that reports out of band)."""
    root = Path(root)
    if card["state"] != "working" or not card.get("attempts"):
        raise GuardError(f"{card['id']} is {card['state']}, not working")
    run_dir = root / card["attempts"][-1]["run_dir"]
    run_dir.mkdir(parents=True, exist_ok=True)
    if failure:
        save_json(run_dir / "failure.json", {"kind": failure, "detail": detail})
    else:
        (run_dir / "patch.diff").write_text(patch_text or "", encoding="utf-8")
        (run_dir / "done").write_text("", encoding="utf-8")
    from .adapters import read_drop
    return handle_status(board, card, read_drop(run_dir), cfg, root)
