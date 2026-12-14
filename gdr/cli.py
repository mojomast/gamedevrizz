"""gdr: the gamedevrizz reference CLI. Run 'gdr <command> -h' for help on each command."""
import argparse
import json
import shutil
import sys
from pathlib import Path

from . import __version__
from .board import STATES, Board, BoardError
from .brief import brief_json, render_markdown
from .chain import ChainError, build_chain, load_chain
from .config import DEFAULT_CONFIG, DIRNAME, find_root, load_config, repo_path
from .land import land
from .orchestrate import GuardError, disk_guard, dispatch_card, pick_next, record_result, watch
from .routing import apply_decision, decide
from .tickets import make_ticket, route_for
from .util import file_lock, load_json, save_json, sha256_file
from .verify import run_verify
from .adapters import DispatchError
from .audit import format_report, run_audit


def _ctx(args):
    root = Path(args.dir).resolve() / DIRNAME if args.dir else find_root()
    if root is None or not root.is_dir():
        raise SystemExit("no .gdr directory found here or above; run 'gdr init' in your game repo")
    cfg = load_config(root)
    return root, cfg, repo_path(root, cfg)


def cmd_init(args):
    base = Path(args.dir or ".").resolve()
    root = base / DIRNAME
    if (root / "config.json").exists() and not args.force:
        raise SystemExit(f"{root}/config.json exists (use --force to overwrite)")
    root.mkdir(parents=True, exist_ok=True)
    cfg = load_json(args.config) if args.config else DEFAULT_CONFIG
    save_json(root / "config.json", cfg)
    if not (root / "board.json").exists():
        save_json(root / "board.json", {"version": 1, "cards": {}})
    (root / ".gitignore").write_text("runs/\nevidence/\nchains/\nworktrees/\npatches/\n*.lock\n*.tmp\n", encoding="utf-8")
    print(f"initialised {root} (board.json, config.json). Next: edit config.json tiers/adapters, then 'gdr ticket new'.")


def cmd_doctor(args):
    root, cfg, repo = _ctx(args)
    ok = True
    for tool, need in (("git", True), ("gitleaks", bool(cfg["verify"].get("require_gitleaks"))), ("gh", False)):
        found = shutil.which(cfg["verify"].get("gitleaks", "gitleaks") if tool == "gitleaks" else tool)
        print(f"{tool:9} {'ok' if found else ('MISSING (required)' if need else 'missing (optional)')}")
        ok &= bool(found) or not need
    try:
        print(f"disk      ok ({disk_guard(root, cfg):.1f} GB free)")
    except GuardError as e:
        print(e)
        ok = False
    print(f"repo      {'ok' if (repo / '.git').exists() else 'NOT A GIT REPO'} ({repo.name})")
    for kind, tier in sorted(cfg["routing"].items()):
        if tier not in cfg["tiers"]:
            print(f"routing   kind {kind} -> unknown tier {tier}")
            ok = False
    for t, tc in cfg["tiers"].items():
        if tc.get("adapter") not in cfg["adapters"]:
            print(f"tier      {t} uses undefined adapter {tc.get('adapter')}")
            ok = False
    print("doctor:", "ok" if ok else "problems found")
    return 0 if ok else 1


def _list(v):
    if v is None:
        return None
    return [x.strip() for x in v.split(",") if x.strip()]


def cmd_ticket(args):
    root, cfg, repo = _ctx(args)
    with file_lock(root / "board.lock"):
        b = Board(root)
        if args.tcmd == "show":
            print(json.dumps(b.get(args.id), indent=2))
            return 0
        if args.tcmd == "add":
            data = load_json(args.file)
            items = data if isinstance(data, list) else [data]
            for it in items:
                card = make_ticket(it, cfg)
                b.add(card)
                print(f"added {card['id']} ({card['kind']} -> {card['route']['tier']}) in {card['state']}")
        else:
            fields = {"id": args.id, "title": args.title, "kind": args.kind, "problem": args.problem,
                      "spec": args.spec, "files": _list(args.files), "tests": _list(args.tests),
                      "acceptance": _list(args.acceptance), "deps": _list(args.deps),
                      "read_first": _list(args.read_first), "new_files_only": args.new_files_only or None,
                      "priority": args.priority, "state": args.state}
            card = make_ticket(fields, cfg)
            b.add(card)
            print(f"created {card['id']} ({card['kind']} -> {card['route']['tier']}) in {card['state']}")
        b.save()
    return 0


def cmd_board(args):
    root, cfg, repo = _ctx(args)
    b = Board(root)
    if args.md:
        Path(args.md).write_text(b.to_markdown(), encoding="utf-8")
        print(f"wrote {args.md}")
        return 0
    states = [args.state] if args.state else list(STATES)
    print(" | ".join(f"{s}: {n}" for s, n in b.counts().items()))
    for s in states:
        for c in sorted(b.in_state(s), key=lambda c: c["id"]):
            print(f"{s:15} {c['id']:24} {c.get('kind', ''):9} {c['route']['tier']:11} {c.get('title', '')}")
    return 0


def cmd_move(args):
    root, cfg, repo = _ctx(args)
    with file_lock(root / "board.lock"):
        b = Board(root)
        c = b.move(args.id, args.state, note=args.note or "", force=args.force)
        b.save()
    print(f"{c['id']} -> {c['state']}")
    return 0


def cmd_route(args):
    root, cfg, repo = _ctx(args)
    with file_lock(root / "board.lock"):
        b = Board(root)
        c = b.get(args.id)
        if args.tier:
            if args.tier not in cfg["tiers"]:
                raise SystemExit(f"unknown tier {args.tier}")
            old = c["route"]["tier"]
            t = cfg["tiers"][args.tier]
            c["route"] = {"tier": args.tier, "adapter": t.get("adapter"), "model": t.get("model")}
            b.note(c["id"], f"REROUTED {old} -> {args.tier} by a human: {args.note or 'no reason given'}")
            b.save()
        print(json.dumps(c["route"]))
    return 0


def cmd_brief(args):
    root, cfg, repo = _ctx(args)
    c = Board(root).get(args.id)
    print(json.dumps(brief_json(c, cfg, args.source_rev), indent=2) if args.json else render_markdown(c, cfg, args.source_rev))
    return 0


def cmd_dispatch(args):
    root, cfg, repo = _ctx(args)
    with file_lock(root / "board.lock"):
        b = Board(root)
        c = b.get(args.id)
        if c["state"] != "ready":
            raise SystemExit(f"{c['id']} is {c['state']}; only ready cards are dispatched")
        if not args.dry_run:
            disk_guard(root, cfg)
        rec = dispatch_card(b, c, cfg, root, repo, source_rev=args.source_rev, dry=args.dry_run)
        b.save()
    print(json.dumps(rec, indent=2))
    return 0


def cmd_next(args):
    root, cfg, repo = _ctx(args)
    with file_lock(root / "board.lock"):
        b = Board(root)
        picked, skipped = pick_next(b, cfg, limit=args.max)
        for cid, why in skipped:
            print(f"skip {cid}: {why}")
        if not picked:
            print("nothing to dispatch (no free slot, or nothing ready)")
            return 0
        if not args.dry_run:
            disk_guard(root, cfg)
        for c in picked:
            rec = dispatch_card(b, c, cfg, root, repo, dry=args.dry_run)
            print(f"{'would dispatch' if args.dry_run else 'dispatched'} {c['id']} on {c['route']['tier']} via {rec.get('adapter')}")
        b.save()
    return 0


def cmd_watch(args):
    root, cfg, repo = _ctx(args)
    with file_lock(root / "board.lock"):
        b = Board(root)
        lines = watch(b, cfg, root)
        b.save()
    print("\n".join(lines) if lines else "no working cards")
    return 0


def cmd_result(args):
    root, cfg, repo = _ctx(args)
    with file_lock(root / "board.lock"):
        b = Board(root)
        c = b.get(args.id)
        text = Path(args.patch).read_text(encoding="utf-8") if args.patch else None
        if args.patch and not text.strip():
            args.failed, args.detail = "empty", "empty patch"
        line = record_result(b, c, cfg, root, patch_text=text, failure=args.failed, detail=args.detail or "")
        b.save()
    print(line or "recorded")
    return 0


def cmd_verify(args):
    root, cfg, repo = _ctx(args)
    with file_lock(root / "board.lock"):
        b = Board(root)
        c = b.get(args.id)
        if c["state"] != "review":
            raise SystemExit(f"{c['id']} is {c['state']}; verify runs on cards in review")
        patch = Path(args.patch) if args.patch else root / c.get("patch", "")
        ev = run_verify(c, patch, cfg, repo, root, source_rev=args.source_rev, keep=args.keep, run_tests=not args.no_tests)
        print(f"verify {c['id']}: {ev['verdict'].upper()}")
        for r in ev["reasons"]:
            print("  -", r)
        print(f"  gitleaks: {ev['checks']['gitleaks']}; private-address hits: {len(ev['checks']['private_address_hits'])}; "
              f"tests: {[t['exit'] for t in ev['checks']['tests']]}")
        if ev["verdict"] == "pass":
            dest = root / "patches" / f"{c['id']}.patch"
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(patch, dest)
            c["verified_patch"] = str(dest.relative_to(root))
            c["verified_patch_sha256"] = ev.get("patch_sha256") or sha256_file(dest)
            if ev["needs_eyes"]:
                b.note(c["id"], "machine verify passed; a human must look at the contact sheet, then: gdr move <ID> verified")
                print("  needs eyes: open the contact sheet, then 'gdr move %s verified --note \"sheet ok\"'" % c["id"])
            else:
                b.move(c["id"], "verified", note="verify passed")
        else:
            if c.get("attempts"):
                a = c["attempts"][-1]
                a["outcome"], a["failure"] = "failed", "verify"
            print("  " + apply_decision(b, c, decide(c, "verify", cfg), cfg))
        b.save()
    return 0 if ev["verdict"] == "pass" else 1


def cmd_chain(args):
    root, cfg, repo = _ctx(args)
    with file_lock(root / "board.lock"):
        b = Board(root)
        rec = build_chain(b, args.ids, cfg, repo, root, base=args.base, name=args.name, run_suite=not args.no_suite,
                          skip_conflicts=args.skip_conflicts, fetch=args.fetch)
        b.save()
    print(f"chain {rec['name']}: {'OK' if rec['ok'] else 'NOT OK'} on {rec['base_sha'][:10]}; "
          f"{len(rec['commits'])} commit(s), dropped {len(rec['dropped'])}, gitleaks {rec['gitleaks']}, "
          f"private hits {len(rec['private_address_hits'])}, suite {[s['exit'] for s in rec['suite']]}")
    for d in rec["dropped"]:
        print(f"  dropped {d['id']}: {d['reason']}")
    return 0 if rec["ok"] else 1


def cmd_land(args):
    root, cfg, repo = _ctx(args)
    with file_lock(root / "board.lock"):
        b = Board(root)
        rec = load_chain(root, args.name)
        land(rec, b, cfg, root, repo, execute=args.execute, merge=args.merge)
        b.save()
    return 0


def cmd_audit(args):
    root, cfg, repo = _ctx(args)
    rep = run_audit(Board(root), repo, cfg, stale_hours=args.stale_hours)
    if args.json:
        print(json.dumps(rep, indent=2))
    else:
        print("\n".join(format_report(rep)))
    found = any(rep.values())
    return 1 if (found and args.strict) else 0


def build_parser():
    p = argparse.ArgumentParser(prog="gdr", description="gamedevrizz: kanban + delegation workflow for building games with agents")
    p.add_argument("--version", action="version", version=f"gdr {__version__}")
    p.add_argument("-C", "--dir", help="game repo that holds .gdr/ (default: search upward from cwd)")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("init", help="create .gdr/ with config.json and board.json")
    s.add_argument("--config", help="start from this config JSON (for example templates/routing.example.json)")
    s.add_argument("--force", action="store_true")
    s.set_defaults(fn=cmd_init)

    sub.add_parser("doctor", help="check tools, disk, routing and adapters").set_defaults(fn=cmd_doctor)

    s = sub.add_parser("ticket", help="create, import or show tickets")
    ts = s.add_subparsers(dest="tcmd", required=True)
    n = ts.add_parser("new", help="create one ticket from flags")
    n.add_argument("id")
    n.add_argument("--title", required=True)
    n.add_argument("--kind", default="code")
    n.add_argument("--files", required=True, help="comma-separated lease (files the worker may touch)")
    n.add_argument("--tests", help="comma-separated named tests the worker must write or pass")
    n.add_argument("--acceptance", help="comma-separated acceptance criteria")
    n.add_argument("--problem")
    n.add_argument("--spec")
    n.add_argument("--read-first", dest="read_first")
    n.add_argument("--deps", help="comma-separated ticket ids that must be done first")
    n.add_argument("--new-files-only", action="store_true")
    n.add_argument("--priority", type=int)
    n.add_argument("--state", choices=STATES, default="backlog")
    a = ts.add_parser("add", help="import tickets from a JSON file (one object or a list)")
    a.add_argument("file")
    sh = ts.add_parser("show")
    sh.add_argument("id")
    s.set_defaults(fn=cmd_ticket)

    s = sub.add_parser("board", help="list cards, or export Markdown")
    s.add_argument("--state", choices=STATES)
    s.add_argument("--md", help="write the board as Markdown to this path")
    s.set_defaults(fn=cmd_board)

    s = sub.add_parser("move", help="move a card (guarded transitions)")
    s.add_argument("id")
    s.add_argument("state", choices=STATES)
    s.add_argument("--note")
    s.add_argument("--force", action="store_true", help="record a human override of the transition rules")
    s.set_defaults(fn=cmd_move)

    s = sub.add_parser("route", help="show a card's route, or re-route it explicitly (recorded)")
    s.add_argument("id")
    s.add_argument("--tier")
    s.add_argument("--note")
    s.set_defaults(fn=cmd_route)

    s = sub.add_parser("brief", help="render the worker brief")
    s.add_argument("id")
    s.add_argument("--json", action="store_true")
    s.add_argument("--source-rev")
    s.set_defaults(fn=cmd_brief)

    s = sub.add_parser("dispatch", help="dispatch one ready card")
    s.add_argument("id")
    s.add_argument("--dry-run", action="store_true")
    s.add_argument("--source-rev")
    s.set_defaults(fn=cmd_dispatch)

    s = sub.add_parser("next", help="rolling dispatch: fill free slots, 'stagger' at a time")
    s.add_argument("--max", type=int)
    s.add_argument("--dry-run", action="store_true")
    s.set_defaults(fn=cmd_next)

    sub.add_parser("watch", help="one watcher pass: collect results, apply the retry ladder, flag SUSPECT_STUCK").set_defaults(fn=cmd_watch)

    s = sub.add_parser("result", help="record a result by hand (manual adapter)")
    s.add_argument("id")
    g = s.add_mutually_exclusive_group(required=True)
    g.add_argument("--patch")
    g.add_argument("--failed", choices=["infra", "test", "quota", "budget", "empty"])
    s.add_argument("--detail")
    s.set_defaults(fn=cmd_result)

    s = sub.add_parser("verify", help="verify a card in review")
    s.add_argument("id")
    s.add_argument("--patch")
    s.add_argument("--source-rev")
    s.add_argument("--keep", action="store_true", help="keep the verify worktree")
    s.add_argument("--no-tests", action="store_true", help="scope and scans only (fast verify; the chain suite still runs)")
    s.set_defaults(fn=cmd_verify)

    s = sub.add_parser("chain", help="build a chain of verified tickets on the latest base")
    cs = s.add_subparsers(dest="ccmd", required=True)
    cb = cs.add_parser("build")
    cb.add_argument("ids", nargs="+")
    cb.add_argument("--base")
    cb.add_argument("--name")
    cb.add_argument("--fetch", action="store_true")
    cb.add_argument("--skip-conflicts", action="store_true")
    cb.add_argument("--no-suite", action="store_true")
    s.set_defaults(fn=cmd_chain)

    s = sub.add_parser("audit", help="find built-but-unwired modules and art, verified-but-unlanded cards and duplicate work")
    s.add_argument("--stale-hours", type=float, help="hours in review/verified/landing before a card is flagged (default 6)")
    s.add_argument("--json", action="store_true")
    s.add_argument("--strict", action="store_true", help="exit 1 when anything is found")
    s.set_defaults(fn=cmd_audit)

    s = sub.add_parser("land", help="landing queue for a chain (dry run unless --execute)")
    s.add_argument("name")
    s.add_argument("--execute", action="store_true")
    s.add_argument("--merge", action="store_true", help="merge green PRs; also needs land.auto_merge in config")
    s.set_defaults(fn=cmd_land)
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        rc = args.fn(args)
    except (BoardError, ValueError, GuardError, ChainError, DispatchError) as e:
        print(f"gdr: {e}", file=sys.stderr)
        return 2
    return rc or 0


if __name__ == "__main__":
    raise SystemExit(main())
