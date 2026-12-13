"""Ticket (card) creation, validation and routing."""
from pathlib import PurePosixPath

from .board import norm_id

KINDS_HINT = ("code", "wiring", "art", "balance", "test", "doc", "music", "data", "sim", "refactor")

TICKET_FIELDS = (
    "id", "title", "kind", "problem", "spec", "files", "new_files_only", "read_first",
    "tests", "approved_tests", "acceptance", "commands", "deps", "priority", "budget",
    "notes", "route",
)


def route_for(kind, cfg):
    tier = cfg["routing"].get(kind) or cfg.get("default_tier")
    if tier not in cfg["tiers"]:
        raise ValueError(f"kind {kind!r} routes to tier {tier!r}, which is not in config.tiers")
    t = cfg["tiers"][tier]
    return {"tier": tier, "adapter": t.get("adapter"), "model": t.get("model")}


def progress_note_path(cid, cfg):
    d = (cfg.get("brief") or {}).get("progress_dir")
    return f"{d.rstrip('/')}/{cid}.md" if d else None


def make_ticket(fields, cfg):
    """Build a card dict from user fields, fill defaults and routing. Raises ValueError on bad input."""
    unknown = set(fields) - set(TICKET_FIELDS) - {"state", "created_at", "history", "attempts"}
    if unknown:
        raise ValueError(f"unknown ticket fields: {', '.join(sorted(unknown))}")
    card = {k: v for k, v in fields.items() if v is not None}
    card["id"] = norm_id(card.get("id", ""))
    card.setdefault("kind", "code")
    card.setdefault("files", [])
    card.setdefault("tests", [])
    card.setdefault("approved_tests", [])
    card.setdefault("acceptance", [])
    card.setdefault("read_first", [])
    card.setdefault("deps", [])
    card.setdefault("priority", 0)
    card.setdefault("new_files_only", False)
    card["deps"] = [norm_id(d) for d in card["deps"]]
    note = progress_note_path(card["id"], cfg)
    if note and note not in card["files"]:
        card["files"] = list(card["files"]) + [note]
    if not card.get("route"):
        card["route"] = route_for(card["kind"], cfg)
    errs = validate_ticket(card, cfg)
    if errs:
        raise ValueError("; ".join(errs))
    return card


def validate_ticket(card, cfg):
    errs = []
    if not card.get("title"):
        errs.append("title is required")
    files = card.get("files") or []
    if not [f for f in files if f != progress_note_path(card["id"], cfg)]:
        errs.append("files (the lease) must list at least one file")
    for f in files:
        p = PurePosixPath(str(f).replace("\\", "/"))
        if p.is_absolute() or ".." in p.parts or (len(str(f)) > 1 and str(f)[1] == ":"):
            errs.append(f"file {f!r} must be a relative path inside the repo")
    if not (card.get("tests") or card.get("acceptance")):
        errs.append("give named tests or acceptance criteria")
    tier = (card.get("route") or {}).get("tier")
    if tier not in cfg["tiers"]:
        errs.append(f"route tier {tier!r} is not in config.tiers")
    return errs
