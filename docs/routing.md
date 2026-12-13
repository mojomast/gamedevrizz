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

The reviewer is never the authoring model. When two tiers review each other's work, keep a map so no pair reviews
itself, and make sure the strongest tiers do not end up reviewing only each other.

## The retry ladder

| What happened | Do this |
|---|---|
| Infra drop (connection closed, provider error), first time | retry once on the **same** route |
| Second failure on the same route (any kind) | **escalate one tier** up the ladder, and record it on the card |
| Failed twice at the top of the ladder | stop: `input-required`, ask the human |
| Tier outside the ladder (for example art) failed twice | stop: `input-required` |
| **Quota** or usage limit | stop and report at once; do not retry and do not reroute without the human |
| Worker quiet for a long time | not a failure; see the watcher below |

Rules behind the table:
- **Never switch silently.** Every retry and escalation is a note on the card and a line in the watcher output.
- **Count infra drops.** In the case study, connection drops were first treated as "free" retries; the human
  decided that a ticket that drops twice moves up a tier like any other double failure. Count them.
- **Quota is a human decision.** When the art tier's quota ran out for days, art tickets were held until the human
  chose another art worker. Rerouting around a quota spends someone's money.

Implemented in [../gdr/routing.py](../gdr/routing.py).

## The watcher

Run a watcher pass every ~15 minutes (`gdr watch`):

- Succeeded: move to `review`.
- Failed: apply the retry ladder.
- Quiet longer than the tier allows: print `SUSPECT_STUCK`. **Do not kill it.** Some workers are silent for 25 to
  60 minutes while they run long tool calls; check the worker's real events or logs first. Relaunch at most once,
  and only if it is truly dead.
- Status unknown because the link dropped: the worker keeps running; this is not a failure.

Set the allowed quiet time per tier (`quiet_ok_min`): short for fast coders, longer for agents known to go quiet.
