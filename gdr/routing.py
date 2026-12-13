"""The retry ladder: what to do after a worker attempt fails.

Rules (see docs/routing.md):
  * quota failure            -> stop and report; never retry or reroute around a quota.
  * first failure on a route -> retry once on the same route.
  * second failure on a route-> escalate one tier up the ladder, loudly.
  * nothing above            -> stop and ask the human (input-required).
A route change is always recorded on the card and printed; nothing switches silently.
"""
from dataclasses import dataclass

FAILURE_KINDS = ("infra", "test", "verify", "budget", "scope", "quota", "empty")


@dataclass
class Decision:
    action: str  # retry | escalate | stop
    tier: str
    reason: str


def failures_on(card, tier):
    return [a for a in card.get("attempts", []) if a.get("tier") == tier and a.get("outcome") == "failed"]


def next_tier(tier, cfg):
    ladder = cfg.get("ladder") or []
    if tier in ladder:
        i = ladder.index(tier)
        return ladder[i + 1] if i + 1 < len(ladder) else None
    # Tiers outside the ladder (for example art) have no automatic escalation.
    return None


def decide(card, kind, cfg):
    """Call after the failed attempt is recorded on the card."""
    tier = card["route"]["tier"]
    if kind == "quota":
        return Decision("stop", tier, f"quota exhausted on tier {tier}: stop and report; do not retry or reroute without the human")
    n = len(failures_on(card, tier))
    if n <= 1:
        return Decision("retry", tier, f"first failure on {tier} ({kind}): retry once on the same route")
    up = next_tier(tier, cfg)
    if up:
        return Decision("escalate", up, f"failed {n} times on {tier} (last: {kind}): escalate {tier} -> {up}")
    return Decision("stop", tier, f"failed {n} times on {tier} (last: {kind}) and nothing is above it: ask the human")


def apply_decision(board, card, d, cfg):
    """Apply a Decision to the board. Returns a one-line human summary."""
    if d.action == "retry":
        board.move(card["id"], "ready", note="RETRY: " + d.reason)
        return f"{card['id']}: RETRY on {d.tier} - {d.reason}"
    if d.action == "escalate":
        old = card["route"]["tier"]
        t = cfg["tiers"][d.tier]
        card["route"] = {"tier": d.tier, "adapter": t.get("adapter"), "model": t.get("model")}
        board.move(card["id"], "ready", note=f"ESCALATED {old} -> {d.tier}: " + d.reason)
        return f"{card['id']}: ESCALATED {old} -> {d.tier} - {d.reason}"
    board.move(card["id"], "input-required", note="STOPPED: " + d.reason)
    return f"{card['id']}: STOPPED (input-required) - {d.reason}"
