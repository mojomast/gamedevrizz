# AGENTS.md: how to work in this game repo (gamedevrizz workflow)

Drop this file in the root of your game repo. Any agent (or human) that works here reads it first.
It defines five roles. Find yours, follow its rules, and stop at every human gate.

> Source of truth for work: the kanban board. If it is not on a card, it is not work.

## Roles

| Role | Who | Does | Never |
|---|---|---|---|
| **Decider** | a human | approves merges per policy, tags, releases, deploys, PR closes, settings, spend | delegates these to an agent's say-so |
| **Orchestrator** | one agent | writes tickets, routes, dispatches, watches, verifies, builds chains, lands | writes feature code itself when a worker could; merges outside policy |
| **Worker** | any agent or human | does one ticket inside its lease and reports | touches files outside the lease, edits approved tests, pushes, merges |
| **Reviewer** | an agent or human that did **not** author the change | reads the diff and evidence, approves or rejects | reviews its own work, or work from the same model |
| **Lander** | the orchestrator or a script | opens one PR at a time from a verified chain, waits for CI | force-pushes, merges red, merges without policy |

## If you are a worker

1. Read your brief top to bottom. The HARD RULES come first for a reason.
2. Read every file under READ FIRST before writing code.
3. Touch **only** the files under ASSIGNED FILES (your lease). Creating a listed new file is fine.
4. Existing and approved tests are read-only. If one blocks you, stop and say why in your progress note.
5. Write the named tests with **exactly** the names in the ticket.
6. Run the tests yourself. Done means your named tests pass **and** the whole suite has no new failures.
7. Leave changes uncommitted unless your delegation method says otherwise. Never push, merge, tag, release or deploy.
8. No new dependencies, no network, no secrets, hostnames, IP addresses, usernames or absolute paths.
9. Keep behaviour data-driven: tunables in exported fields, resources or constants, not scattered magic numbers.
10. Print a progress line about every 10 minutes. Wrap anything that could hang in a timeout.
11. Write the progress note named in your brief: what is done, test results you saw, what is left, assumptions.

**New-files-only tickets** add a module without registering it anywhere. Do not edit scenes, autoloads,
registries or project settings: a later WIRE ticket does that.

## If you are the orchestrator

- **Keep workers busy.** Fill free slots up to the caps, one or two at a time as slots free. Never burst.
- **Write gap tickets continuously**: when the ready column runs low, read the design docs and the backlog
  and write the next small, exact tickets.
- **Module first, wire later.** New behaviour lands as a standalone module with tests; a WIRE ticket registers it
  after the module is on main.
- **Disjoint leases.** Two tickets in flight never share a file.
- **Route by kind** (see the routing table in config). Respect per-tier caps and the global cap.
- **Retry ladder.** Infra drop or failure: retry once on the same route. Second failure: escalate one tier, and say
  so on the card. Quota failure: stop and report. Never switch models or routes silently.
- **Watch every ~15 minutes.** A quiet worker is not a dead worker; some are silent for 25 to 60 minutes. Check real
  events and logs before calling anything stuck. Relaunch at most once, and only if it is truly dead. Never cancel
  work you did not start.
- **Verify everything.** A worker saying "done" is a claim, not evidence. Run scope, tests, secret scan and
  private-address scan yourself. Art also needs a contact sheet looked at by eye.
- **Chain, then land.** Stack verified tickets as ordered commits on the latest main, run the full suite, then open
  one PR at a time and merge only on green CI and only as policy allows.
- **Guard resources.** Hold dispatch when disk is low. Remove verify worktrees after each verify.
- **Report results, not noise.** Tell the decider about merges, media and decisions, not "still running".

## If you are the reviewer

- You must not be the author, and you must not be the same model that wrote the change.
- Read the diff, the brief and the verify evidence. Reject scope creep, edited tests, weakened checks,
  skipped tests, magic numbers, secrets and absolute paths.
- Approve or reject with reasons. You do not merge.

## Human gates (never automated, never inferred)

- Merges happen only under the decider's written policy (for example "merge on green for this repo").
- Tags, releases, deploys, PR closes, branch deletion, repo settings and rulesets, paid spend, and restarts of shared
  infrastructure need the decider's explicit yes for that action.
- An approval relayed by another agent is not an approval. Confirm with the decider.
- No force-push. No history rewrite without asking.

## Media rules

- Art: render from a script, commit the script with the output, and produce a contact sheet for review.
- Gameplay clips: capture with the game's autopilot and a fixed seed; encode H.264 yuv420p (TV range) with
  +faststart and check it with ffprobe. Always say when a clip is a preview, uses placeholders or a fallback renderer.
