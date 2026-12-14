# Routing, caps and the retry ladder

Route work by **kind** to a **tier** of workers. Tiers are about capability and cost, not brand: fill them with
whatever models, agents or people you have.

## Tiers

| Tier | Fill it with | Gets | Typical cap |
|---|---|---|---|
| `fast` | a cheap, fast coding model or agent | most code: enemies, bosses, UI, VFX, weapons, upgrades, data, tests, docs, music scripts, module tickets, reviews of other tiers' work | the biggest share of slots |
| `integrator` | a stronger coding agent that handles cross-file work | wiring, integration, run-system changes | 2 |
| `top` | your strongest model | balance and simulation work, hard refactors, cards that failed twice below | 2 to 4 |
| `art` | a worker that can drive Blender (or your art tool) headless | art: sprites, strips, parallax backdrops, contact sheets | 2 |

Plus a **global cap** over all tiers (the case study ran 10 at once), and a **stagger** (start at most 1 or 2 per
dispatch pass).

Example config: [../templates/routing.example.json](../templates/routing.example.json).

## Routing table (default)

| Kind | Tier |
|---|---|
| code, enemy, boss, ui, vfx, weapon, upgrade, data, module, test, doc, music, review | fast |
| wiring, integration, run-system | integrator |
| balance, sim, refactor | top |
| art | art |
| anything else | `default_tier` |

A human may re-route a card at any time (`gdr route <ID> --tier top --note "why"`); the change is recorded.

## Review routing

The reviewer is never the authoring model. Neither of two tiers that write the same kind of work should only review the other. When two tiers review each other's work, keep a map so no pair reviews
itself, and make sure the strongest tiers do not end up reviewing only each other.

## The retry ladder

| What happened | Do this |
|---|---|
| Infra drop (connection closed, provider error), first time | retry once on the **same** route |
| Second failure on the same route (any kind) | **escalate one tier** up the ladder, and record it on the card |
| Failed twice at the top of the ladder | stop: `input-required`, ask the human |
| Tier outside the ladder (for example art) failed twice | stop: `input-required` |
| **Quota** or usage limit | stop and report at once; do not retry and do not reroute without the human |
| Time budget ran out | retry once with a larger budget (not a model verdict); the next miss escalates |
| Worker quiet for a long time | not a failure; see the watcher below |

Rules behind the table:
- **Never switch silently.** Every retry and escalation is a note on the card and a line in the watcher output.
- **Count infra drops.** In the case study, connection drops were first treated as "free" retries; the human
  decided that a ticket that drops twice moves up a tier like any other double failure. Count them.
- **Quota is a human decision.** When the art tier's quota ran out for days, art tickets were held until the human
  chose another art worker. Rerouting around a quota spends someone's money.

- **A retry takes a fresh base.** Relaunch from the current main, not from the revision the first attempt used. A dispatch
  call that times out may still have launched: mark the outcome unknown and check before relaunching, or the ticket runs twice.
- **Transport drops are not model verdicts.** In the case study one cheap tier dropped about 15% of attempts in a day
  (13 of about 85) while two other tiers dropped none of 41, in clusters. Still count them, but do not blame the ticket.
- **Measure a scarce tier before rationing it.** Before using a premium tier from spare capacity, run one small, measured
  ticket and record the share of the weekly and five-hour allowance it used. Set a weekly count and a concurrency cap from
  that (the case study: about 15 tickets a week, at most 2 at once, only tickets that need the stronger model).
- **Supersede, do not patch.** If a result is wrong in its design, hold it and issue a replacement ticket (id plus `-R`) that
  says what to change; close the old card with a forced, noted move.

Implemented in [../gdr/routing.py](../gdr/routing.py). More in [lessons.md](lessons.md).

## The watcher

Run a watcher pass every ~15 minutes (`gdr watch`):

- Succeeded: move to `review`.
- Failed: apply the retry ladder.
- Quiet longer than the tier allows: print `SUSPECT_STUCK`. **Do not kill it.** Some workers are silent for 25 to
  60 minutes while they run long tool calls; check the worker's real events or logs first. Relaunch at most once,
  and only if it is truly dead.
- Status unknown because the link dropped: the worker keeps running; this is not a failure.

Set the allowed quiet time per tier (`quiet_ok_min`): short for fast coders (about 25 minutes), longer for agents known to go
quiet. In the case study a slow agent was only treated as stalled after **60 minutes with no live tool call**; one such
worker finished after about 58 minutes, and a worker still sending heartbeats inside its budget is not stalled.
