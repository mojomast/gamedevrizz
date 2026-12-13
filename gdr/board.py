"""A file-based kanban board: one JSON file, explicit states, guarded transitions."""
import re
from pathlib import Path

from .util import load_json, now_iso, save_json

STATES = ("backlog", "ready", "working", "review", "verified", "landing", "done", "input-required")

# Allowed moves. "ready" from working/review/verified is a retry or a re-route.
TRANSITIONS = {
    "backlog": {"ready", "input-required"},
    "ready": {"working", "backlog", "input-required"},
    "working": {"review", "ready", "input-required"},
    "review": {"verified", "ready", "input-required"},
    "verified": {"landing", "ready", "input-required"},
    "landing": {"done", "verified", "ready", "input-required"},
    "done": set(),
    "input-required": {"backlog", "ready"},
}

ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


class BoardError(Exception):
    pass


def norm_id(cid):
    cid = str(cid).strip()
    if not ID_RE.match(cid):
        raise BoardError(f"bad ticket id {cid!r}: use letters, digits, '.', '_' or '-' (max 64)")
    return cid.upper()


class Board:
    def __init__(self, root):
        self.root = Path(root)
        self.path = self.root / "board.json"
        self.data = load_json(self.path, None) or {"version": 1, "cards": {}}

    @property
    def cards(self):
        return self.data["cards"]

    def save(self):
        save_json(self.path, self.data)

    def get(self, cid):
        cid = norm_id(cid)
        if cid not in self.cards:
            raise BoardError(f"no such card: {cid}")
        return self.cards[cid]

    def add(self, card):
        cid = norm_id(card["id"])
        if cid in self.cards:
            raise BoardError(f"card {cid} already exists")
        card["id"] = cid
        card.setdefault("state", "backlog")
        if card["state"] not in STATES:
            raise BoardError(f"unknown state {card['state']!r}")
        card.setdefault("attempts", [])
        card.setdefault("history", [])
        card.setdefault("created_at", now_iso())
        card["history"].append({"at": now_iso(), "from": None, "to": card["state"], "note": "created"})
        self.cards[cid] = card
        return card

    def move(self, cid, to, note="", force=False):
        card = self.get(cid)
        frm = card["state"]
        if to not in STATES:
            raise BoardError(f"unknown state {to!r}; states are: {', '.join(STATES)}")
        if to == frm:
            return card
        if not force and to not in TRANSITIONS[frm]:
            raise BoardError(f"{card['id']}: {frm} -> {to} is not allowed "
                             f"(allowed: {', '.join(sorted(TRANSITIONS[frm])) or 'none'}; "
                             "--force records a human override)")
        card["state"] = to
        entry = {"at": now_iso(), "from": frm, "to": to, "note": note}
        if force:
            entry["forced"] = True
        card["history"].append(entry)
        return card

    def note(self, cid, text):
        card = self.get(cid)
        card["history"].append({"at": now_iso(), "from": card["state"], "to": card["state"], "note": text})

    def in_state(self, *states):
        return [c for c in self.cards.values() if c["state"] in states]

    def counts(self):
        out = {s: 0 for s in STATES}
        for c in self.cards.values():
            out[c["state"]] += 1
        return out

    def to_markdown(self):
        lines = ["# Board", ""]
        counts = self.counts()
        lines.append(" | ".join(f"{s}: {n}" for s, n in counts.items()))
        for s in STATES:
            cards = [c for c in self.cards.values() if c["state"] == s]
            if not cards:
                continue
            lines += ["", f"## {s} ({len(cards)})", "", "| id | kind | tier | title |", "|---|---|---|---|"]
            for c in sorted(cards, key=lambda c: c["id"]):
                tier = (c.get("route") or {}).get("tier", "")
                title = str(c.get("title", "")).replace("|", "/")
                lines.append(f"| {c['id']} | {c.get('kind', '')} | {tier} | {title} |")
        return "\n".join(lines) + "\n"
