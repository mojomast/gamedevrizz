# The workflow, end to end

gamedevrizz is a loop, not a framework. A human decides, one orchestrator runs the board, many workers do
small exact tickets, a different reviewer checks them, and a lander merges verified work one PR at a time.
Every tool in this repo is optional; the loop is the product.

## Before the loop

Two phases come first and have their own guides: [00-ideation.md](00-ideation.md) (rough brief to a decided concept,
engine and constraints, with a probe slice and room to pivot) and [01-planning.md](01-planning.md) (research,
architecture, worker rules, asset contract, style audition, plan to tickets). They end with a first playable slice and the
human's yes. The loop below then runs until the game is done.

## The loop

1. **Design** a game that is easy to build in parallel: data-driven content, one system per folder, tests per
   folder, a deterministic simulation and an autopilot that can play it (see [godot-architecture.md](godot-architecture.md)).
2. **Ticket** the work as small, exact cards with a lease of files, named tests and a kind ([tickets.md](tickets.md)).
3. **Route** each card to a worker tier by kind ([routing.md](routing.md)).
4. **Dispatch** rolling: one or two at a time as slots free, under per-tier and global caps.
5. **Watch** every ~15 minutes. Collect results, apply the retry ladder, flag (never kill) quiet workers.
6. **Verify** each result yourself: scope, targeted tests, secret scan, private-address scan, eyes on art ([verify.md](verify.md)).
   Workers never ran the full suite; that is the next step's and CI's job.
7. **Chain** verified tickets as ordered commits on the latest main and run the full suite.
8. **Land** on green CI as policy allows: one PR at a time for dependent tickets, parallel PRs off main for independent ones ([landing.md](landing.md)).
9. **Show** the result: contact sheets, screenshots and autopilot clips, honestly labelled, and **look** at them for readability ([media.md](media.md), [assets.md](assets.md)).
10. **Audit**: run `gdr audit`. Anything built but never wired, verified but never landed, or about to be duplicated becomes a
    WIRE ticket, a land-or-drop decision or a note ([lessons.md](lessons.md)).
11. **Refill**: write gap tickets for whatever the game still lacks, and go round again.

The orchestrator never waits for the whole batch. Steps 4 to 8 overlap: while one chain lands, the next is
verified and the slots it freed are already refilled.

## Roles

| Role | Typical filler | Owns | Must never |
|---|---|---|---|
| Decider | you | policy, merges per policy, tags, releases, deploys, closes, settings, spend | be bypassed by an agent's claim of approval |
| Orchestrator | one long-running agent | the board, tickets, routing, dispatch, verify, chains, landing | merge outside policy; cancel work it did not start |
| Worker | any agent, CLI, cloud agent, subagent or human | one ticket inside its lease | push, merge, edit approved tests, leave its lease |
| Reviewer | a different model or person | approve or reject with reasons | review its own work or same-model work |
| Lander | the orchestrator or a script | the landing queue | force-push; merge red; open the next PR before the last merged |

One agent can hold several roles (the orchestrator usually lands), but **reviewer and author are always different**.

## The delegation contract

Any delegation method works if it can do three things:

1. **Take a brief** (Markdown or JSON).
2. **Return a diff** (a unified git diff of the worker's uncommitted changes), or a failure with a kind:
   `infra` (the connection or provider dropped), `quota` (rate or usage limit), `test` (it could not get
   green), `budget` (time or tool-call budget ran out).
3. **Report liveness** (when it last did something), so the watcher can tell quiet from dead.

The reference CLI ships three adapters: `shell` (run any CLI agent), `http` (POST to any worker service) and
`manual` (a human or a chat agent you paste into). See [../examples/delegation/](../examples/delegation/).

## Cadence that worked

- Keep every slot busy. An idle slot is the most expensive thing in the loop.
- Stagger starts: one or two at a time, never a burst of ten (bursts trip provider rate limits). Aim for a working target
  below the hard cap (about 8 of 10) so retries have room.
- Gate dependent tickets on **merges**, not on "verified": a WIRE ticket starts when its module is on main.
- Batch landings: chain 10 to 30 verified tickets, then land them in order.
- Report to the decider only when there is something to see or decide: merges, media, a blocked ticket.

## What the orchestrator keeps in its head (and on disk)

- The board (state of every card).
- A notes file: what is running, what is held and why, decisions the human made, and gotchas found.
- Evidence per ticket (verify JSON and logs) and per chain (suite log).
- A short log of **parked** work (held for quota, waiting on a decision) so it is not redone or forgotten.
