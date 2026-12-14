"""Render a ticket into a worker brief: Markdown for humans and chat agents, JSON for machines.

Section order is fixed: HARD RULES, READ FIRST, PROBLEM, SPEC, ASSIGNED FILES,
ACCEPTANCE, DONE. Workers read top to bottom, so the rules come first.
"""
from .tickets import progress_note_path

HARD_RULES = (
    "Change ONLY the files listed under ASSIGNED FILES. Creating a listed new file is fine; touching anything else fails verify.",
    "Existing and approved tests are read-only: never edit, skip or weaken them. If one blocks you, stop and quote the exact assertion (file, line, current expected value, and the value your change needs) in your progress note.",
    "Leave your changes uncommitted unless your delegation method says otherwise. Never push, merge, tag, release or deploy.",
    "No new dependencies and no network access unless the ticket says so.",
    "No secrets, tokens, hostnames, IP addresses, usernames or absolute paths in code, docs or logs.",
    "Keep behaviour data-driven: tunables live in exported fields, resources or constants at the top, not scattered magic numbers.",
    "Print a short progress line about every 10 minutes, and wrap anything that could hang in a timeout.",
)

TEST_RULE_SUITE = "Run the tests yourself. Iterate until your named tests AND the whole suite pass."


def test_rule(cfg):
    """The worker's test rule. 'targeted' (default) keeps full suites out of worker sandboxes."""
    b = (cfg.get("brief") or {})
    if b.get("worker_tests", "targeted") == "suite":
        return TEST_RULE_SUITE
    always = [str(x) for x in (b.get("always_run") or [])]
    minutes = int(b.get("worker_timeout_min") or 60)
    rule = ("Run only targeted tests: your named tests and the tests in the directories you touch"
            + (", plus these checks every ticket runs: " + "; ".join(always) if always else "")
            + ". Do NOT run the whole test suite in your sandbox: the chain build and CI run it, and it can take longer than your budget. "
            f"Finish inside {minutes} minutes.")
    return rule


def worker_commands(card, cfg):
    """Test commands shown to the worker. In targeted mode the project's full-suite commands are not offered."""
    cmds = card.get("commands")
    if cmds:
        return list(cmds)
    if (cfg.get("brief") or {}).get("worker_tests", "targeted") == "suite":
        return list((cfg.get("verify") or {}).get("test_commands") or [])
    return []


NEW_FILES_ONLY = ("NEW FILES ONLY: create the listed new files and edit NO existing file "
                  "(no registration, autoload, scene or project-settings edits). A later WIRE ticket does the wiring. "
                  "Keep the module standalone and headless-safe, and take time and randomness as parameters so tests are deterministic.")


def done_text(cfg):
    if (cfg.get("brief") or {}).get("worker_tests", "targeted") == "suite":
        return ("Done means: every acceptance item holds, your named tests pass, the whole suite has no new failures "
                "against source_rev, only assigned files changed, and the progress note is written.")
    return ("Done means: every acceptance item holds, your named tests and the tests in the directories you touched pass "
            "(plus any always-run checks), only assigned files changed, and the progress note is written. "
            "The full suite is the chain build's and CI's job, not yours.")


def _bullets(items):
    return "\n".join(f"- {i}" for i in items) if items else "- (none)"


def render_markdown(card, cfg, source_rev=None):
    b = cfg.get("brief") or {}
    rules = list(HARD_RULES)
    rules.insert(6, test_rule(cfg))
    rules += list(b.get("extra_rules") or [])
    if card.get("new_files_only"):
        rules.append(NEW_FILES_ONLY)
    note = progress_note_path(card["id"], cfg)
    if note:
        rules.append(f"Write a progress note at {note}: what is done, the test results you saw, what is left, and your assumptions.")
    tests = card.get("tests") or []
    acc = list(card.get("acceptance") or [])
    if tests:
        acc += [f"named test exists and passes: {t}" for t in tests]
    cmds = worker_commands(card, cfg)
    head = f"# {card['id']}: {card.get('title', '')}"
    meta = [f"kind: {card.get('kind')}", f"route: {card['route'].get('tier')}"]
    if source_rev:
        meta.append(f"source_rev: {source_rev}")
    if b.get("project_line"):
        meta.insert(0, b["project_line"])
    parts = [
        head, "", " | ".join(meta), "",
        "## HARD RULES", "", _bullets(rules), "",
        "## READ FIRST", "", _bullets(card.get("read_first") or []), "",
        "## PROBLEM", "", card.get("problem") or card.get("title", ""), "",
        "## SPEC", "", card.get("spec") or "(see problem)", "",
        "## ASSIGNED FILES", "", _bullets(card.get("files") or []), "",
    ]
    if card.get("approved_tests"):
        parts += ["Approved tests (read-only, already written for you):", "", _bullets(card["approved_tests"]), ""]
    parts += ["## ACCEPTANCE", "", _bullets(acc), ""]
    if cmds:
        parts += ["Test commands:", "", _bullets([f"`{c}`".replace("`", chr(96)) for c in cmds]), ""]
    parts += ["## DONE", "", done_text(cfg), ""]
    if card.get("notes"):
        parts += ["## NOTES", "", str(card["notes"]), ""]
    return "\n".join(parts)


def brief_json(card, cfg, source_rev=None):
    """The machine brief every adapter receives."""
    md = render_markdown(card, cfg, source_rev)
    return {
        "id": card["id"],
        "title": card.get("title", ""),
        "kind": card.get("kind"),
        "project": cfg.get("project"),
        "route": dict(card["route"]),
        "source_rev": source_rev,
        "assigned_files": list(card.get("files") or []),
        "approved_tests": list(card.get("approved_tests") or []),
        "acceptance": list(card.get("acceptance") or []) + [f"test: {t}" for t in card.get("tests") or []],
        "commands": worker_commands(card, cfg),
        "deps": list(card.get("deps") or []),
        "budget": card.get("budget") or {"timeout_s": int((cfg.get("brief") or {}).get("worker_timeout_min") or 60) * 60,
                                         "max_tool_calls": 250},
        "new_files_only": bool(card.get("new_files_only")),
        "objective": md,
    }
