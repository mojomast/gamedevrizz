"""Loop audits: find work that exists but is not doing anything.

Three questions, each answered from the board and the repository, never from a worker's say-so:

  * unwired     - a finished module-first (new-files-only) or art/music card whose files nothing else
                  in the repo refers to. Built, merged, unused.
  * unlanded    - a card that has sat in review, verified or landing for longer than a threshold.
                  Verified work that never landed is invisible, and gets redone by someone else.
  * duplicates  - an open card (backlog, ready, working) whose lease overlaps a card that is verified or
                  landing but not merged. Starting it would redo work that already exists.

The unwired check is a heuristic: it looks for the file's path, its stem, or the CamelCase form of
the stem in other tracked text files. It will miss references built at runtime and flag files
that are only reachable through naming conventions. Treat a finding as a question, not a verdict.
"""
import re
import subprocess
import time
from datetime import datetime
from pathlib import Path

from .tickets import progress_note_path

DEFAULT_AUDIT = {
    "stale_hours": 6,
    "kinds": ["art", "music"],  # besides new_files_only cards
    "ignore_prefixes": ["tests/", "docs/"],  # neither subjects nor references
    "skip_suffixes": [".md", ".uid", ".import", ".txt", ".json"],  # never audited as subjects
    "min_stem_len": 4,
}

BINARY_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".ogg", ".wav", ".mp3", ".mp4", ".avi", ".blend",
                   ".ttf", ".otf", ".zip", ".gz", ".tar", ".pdf", ".ico", ".bin", ".exr", ".hdr"}
MAX_TEXT_BYTES = 1_000_000
UNLANDED_STATES = ("review", "verified", "landing")
OPEN_STATES = ("backlog", "ready", "working")


def audit_config(cfg):
    out = dict(DEFAULT_AUDIT)
    out.update((cfg or {}).get("audit") or {})
    return out


def camel(stem):
    return "".join(p[:1].upper() + p[1:] for p in re.split(r"[_\-.\s]+", stem) if p)


def name_variants(path):
    """The strings that would show a file is referenced: its path, its stem, and the CamelCase stem."""
    p = Path(path)
    stem = p.stem
    return {str(path).replace("\\", "/"), stem, camel(stem)}


def tracked_files(repo):
    r = subprocess.run(["git", "-C", str(repo), "ls-files", "-z"], capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        raise ValueError("audit needs a git repository: " + r.stderr.strip()[:200])
    return [f for f in r.stdout.split("\0") if f]


def _read_text(path):
    try:
        if path.stat().st_size > MAX_TEXT_BYTES:
            return ""
        return path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return ""


def _lease(card, cfg):
    note = progress_note_path(card["id"], cfg)
    return [f for f in (card.get("files") or []) if f != note]


def find_unwired(board, repo, cfg, a):
    kinds = set(a["kinds"])
    prefixes = tuple(a["ignore_prefixes"])
    refs_skip = prefixes + (".gdr/",)  # the board and evidence name every leased file; they are not users
    skip = tuple(a["skip_suffixes"])
    repo = Path(repo)
    files = tracked_files(repo)
    texts = {}  # lazily loaded text of reference candidates

    def text(f):
        if f not in texts:
            texts[f] = "" if Path(f).suffix.lower() in BINARY_SUFFIXES else _read_text(repo / f)
        return texts[f]

    findings = []
    for card in sorted(board.in_state("done"), key=lambda c: c["id"]):
        if not (card.get("new_files_only") or card.get("kind") in kinds):
            continue
        lease = _lease(card, cfg)
        for f in lease:
            if f.startswith(prefixes) or f.lower().endswith(skip):
                continue
            if f not in files:
                findings.append({"card": card["id"], "file": f, "why": "not in the repository (never landed?)"})
                continue
            stem = Path(f).stem
            if len(stem) < int(a["min_stem_len"]):
                continue
            needles = name_variants(f)
            used = False
            for other in files:
                if other == f or other in lease or other.startswith(refs_skip):
                    continue
                t = text(other)
                if t and any(n in t for n in needles):
                    used = True
                    break
            if not used:
                findings.append({"card": card["id"], "file": f, "why": "no other file refers to it"})
    return findings


def _age_hours(card, now):
    last = (card.get("history") or [{}])[-1].get("at")
    if not last:
        return None
    try:
        return (now - datetime.strptime(last, "%Y-%m-%dT%H:%M:%S%z").timestamp()) / 3600.0
    except ValueError:
        return None


def find_unlanded(board, a, now):
    out = []
    for card in sorted(board.in_state(*UNLANDED_STATES), key=lambda c: c["id"]):
        age = _age_hours(card, now)
        if age is not None and age > float(a["stale_hours"]):
            out.append({"card": card["id"], "state": card["state"], "hours": round(age, 1)})
    return out


def find_duplicates(board, cfg):
    held = {}
    for card in board.in_state(*UNLANDED_STATES):
        for f in _lease(card, cfg):
            held.setdefault(f, []).append(card["id"])
    out = []
    for card in sorted(board.in_state(*OPEN_STATES), key=lambda c: c["id"]):
        hit = {}
        for f in _lease(card, cfg):
            for other in held.get(f, []):
                if other != card["id"]:
                    hit.setdefault(other, []).append(f)
        for other, fs in sorted(hit.items()):
            out.append({"card": card["id"], "overlaps": other, "files": sorted(fs)})
    return out


def run_audit(board, repo, cfg, now=None, stale_hours=None):
    a = audit_config(cfg)
    if stale_hours is not None:
        a["stale_hours"] = stale_hours
    now = time.time() if now is None else now
    return {"unwired": find_unwired(board, repo, cfg, a),
            "unlanded": find_unlanded(board, a, now),
            "duplicates": find_duplicates(board, cfg)}


def format_report(rep):
    lines = []
    for f in rep["unwired"]:
        lines.append(f"UNWIRED   {f['card']}: {f['file']} ({f['why']})")
    for f in rep["unlanded"]:
        lines.append(f"UNLANDED  {f['card']}: {f['state']} for {f['hours']} h; land it, rebuild it or say why it waits")
    for f in rep["duplicates"]:
        lines.append(f"DUPLICATE {f['card']} overlaps unlanded {f['overlaps']} on {', '.join(f['files'])}; "
                     "land or drop the earlier work before starting this")
    return lines or ["audit: nothing found"]
