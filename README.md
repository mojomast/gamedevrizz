<div align="center">

# gamedevrizz

**Build a whole game with a swarm of agents, a kanban board and one human who says yes.**

[![License: MIT](https://img.shields.io/badge/license-MIT-ff2bd6.svg)](LICENSE)
[![Tests](https://github.com/mojomast/gamedevrizz/actions/workflows/tests.yml/badge.svg)](https://github.com/mojomast/gamedevrizz/actions/workflows/tests.yml)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-27e1ff.svg)
![Dependencies: none](https://img.shields.io/badge/dependencies-none-7cff6b.svg)
![Agent-agnostic](https://img.shields.io/badge/agents-any-ffd23f.svg)

<img src="docs/img/level1-neon-autopilot.jpg" alt="Level 1 of roguelike-slice: a neon synthwave shooter, filmed by the game's own autopilot" width="860">

<sub>Level 1 of <a href="https://github.com/mojomast/roguelike-slice">roguelike-slice</a>, the game this workflow built. Filmed by the game's own autopilot (seed 7) on a headless machine with no GPU.</sub>

</div>

---

Between **December 11 and December 14, 2026**, one person and an orchestrating agent shipped
[**roguelike-slice**](https://github.com/mojomast/roguelike-slice), a Godot 4 shmup roguelike with five art styles,
bosses, a fusion weapon system, a typing mode and a GPU particle feature, through **465 merged pull requests**
and **1,924 automated tests** (as of December 14, 2026). Most of the code was written by parallel workers ("bees"), checked by gates that do not trust them, and landed one green PR at a time.

**gamedevrizz is that workflow, written down so anyone can run it.** It is agent-agnostic, board-agnostic and
delegation-agnostic: Claude Code, Codex, Cursor, Devin, OpenCode, Hermes, Grok or a human can fill any role. GitHub
Projects, Linear, Trello or a JSON file can be the board. Subagents, cloud agents, CLI agents in sandboxes or people
can do the work.

## Contents

- [What this is](#what-this-is)
- [The loop](#the-loop)
- [Before the loop: ideation and planning](#before-the-loop-ideation-and-planning)
- [Quickstart (under 5 minutes)](#quickstart-under-5-minutes)
- [Adapters: any board, any delegation](#adapters-any-board-any-delegation)
- [Ticket and brief anatomy](#ticket-and-brief-anatomy)
- [Routing and the retry ladder](#routing-and-the-retry-ladder)
- [Verify and landing](#verify-and-landing)
- [Human gates](#human-gates)
- [Media: show, don't tell](#media-show-dont-tell)
- [Case study: roguelike-slice](#case-study-roguelike-slice)
- [Lessons](#lessons)
- [FAQ](#faq)
- [Repo layout](#repo-layout)
- [Credits](#credits)

## What this is

Three things, in order of importance:

1. **A method** ([docs/](docs/)): roles, board states, ticket shapes, routing tiers, a retry ladder, verify gates,
   chain builds and a landing queue, plus the game-architecture patterns that make a game buildable in parallel.
2. **Drop-in files** ([templates/](templates/)): an `AGENTS.md` / `CLAUDE.md` any agent can follow, ticket and
   brief templates, a board JSON Schema, a routing config and a PR template.
3. **A reference CLI, `gdr`** ([gdr/](gdr/)): a small, dependency-free Python tool with a file-based kanban board,
   brief rendering, pluggable dispatchers (shell, HTTP, manual), a verify runner and chain/landing helpers. Use it,
   port it, or ignore it and run the method on your own board.

What it is **not**: a hosted service, an agent, or a lock-in. It never pushes, merges or spends anything unless
you configured it to and passed the flag.

## The loop

```mermaid
flowchart LR
  I(["Phase 0: ideation<br/>brief, concept, stack"]) -->|"decided concept"| PL["Phase 1: planning<br/>research, architecture, audition, backlog"]
  PL -->|"plan and first tickets"| B
  H(["Human decider"]) -->|"policy and priorities"| O["Orchestrator agent"]
  O -->|"module, WIRE and gap tickets"| B[("Kanban board")]
  B -->|"ready, rolling, staggered"| R{"Route by kind"}
  R --> F["fast tier"]
  R --> I["integrator tier"]
  R --> T["top tier"]
  R --> A["art tier"]
  F & I & T & A -->|"diff or failure"| W["Watcher every ~15 min"]
  W -->|"failed"| L{"Retry ladder"}
  L -->|"retry or escalate"| B
  L -->|"quota, or failed at the top"| H
  W -->|"done"| V["Verify gates"]
  V -->|"fail"| L
  V -->|"pass"| C["Chain on latest main, full suite"]
  C --> Q["Landing queue, one PR at a time"]
  Q -->|"CI green and policy allows"| M[("main")]
  M -->|"clips and contact sheets"| H
  M -->|"gdr audit: unwired, unlanded, gaps"| O
```

0. **Ideate** ([phase 0](docs/00-ideation.md)): turn a rough brief into a concept brief, an argued engine choice and a
   constraints checklist. A first slice is a probe; pivot if the human wants something different.
   **Plan** ([phase 1](docs/01-planning.md)): cited research, an architecture, worker rules, an asset contract, a style
   audition and a backlog of leased tickets, ending in a first playable slice and a human yes.
1. **Ticket** small, exact, leased work: new-files-only modules first, WIRE tickets to register them, and gap
   tickets written continuously so workers never idle.
2. **Route** by kind to tiers with caps: a cheap fast coder for most code, a stronger agent for wiring, a top model
   for balance, hard refactors and failed-twice cards, an art-capable worker for art.
3. **Dispatch rolling**, one or two at a time as slots free. Never bursts.
4. **Watch** every ~15 minutes. Flag `SUSPECT_STUCK`, but check real events first: some workers are quiet for 25
   to 60 minutes.
5. **Verify** every result: scope, targeted tests, secret scan, private-address scan, and eyes on art. Workers
   never run the full suite in their sandbox; CI and the chain build are the full-suite gate.
6. **Chain** verified tickets on the latest main, run the full suite, then **land** on green CI: one PR at a time for
   dependent tickets, or parallel PRs off main for independent ones.
7. **Show** the human real output: contact sheets, screenshots and autopilot clips, honestly labelled, and look at them for readability.
8. **Audit** with `gdr audit` for modules and art nobody uses, work verified but never landed, and duplicate leases.

Full walkthrough: [docs/workflow.md](docs/workflow.md).

## Before the loop: ideation and planning

The loop needs a decided concept, a stack and a plan. The two phases that produce them are written down with templates:

| Phase | Guide | Templates |
|---|---|---|
| 0. Ideation: brief, three concepts, engine decision, constraints, probe and pivot | [docs/00-ideation.md](docs/00-ideation.md) | [concept brief](templates/concept-brief.md), [engine matrix](templates/engine-decision-matrix.md), [constraints checklist](templates/constraints-checklist.md) |
| 1. Planning: research, architecture, worker rules, asset contract, style audition, plan to tickets | [docs/01-planning.md](docs/01-planning.md), [docs/assets.md](docs/assets.md) | [architecture outline](templates/architecture-outline.md), [asset contract](templates/asset-contract.md), [style audition](templates/style-audition.md), [backlog](templates/backlog.md) |

In the case study this took about two and a half hours on December 11: a probe slice (a roguelike Snake) in under an hour,
a pivot to a visually richer side-scrolling shooter, five Blender style auditions, and a 39-ticket backlog.

## Quickstart (under 5 minutes)

You need Python 3.10+ and git. `gitleaks` and the GitHub CLI `gh` are optional (verify and landing use them when present).

```sh
# 1. Get gdr (no dependencies; or: pip install -e gamedevrizz)
git clone https://github.com/mojomast/gamedevrizz
export PATH="$PWD/gamedevrizz/bin:$PATH"

# 2. In your game repo (any git repo works), create the board
cd your-game
gdr init                      # .gdr/config.json + .gdr/board.json, manual adapter by default
cp ../gamedevrizz/templates/AGENTS.md .   # rules every agent follows

# 3. Write a ticket and dispatch it
gdr ticket new HELLO-1 --title "Add CREDITS.md" --kind doc \
  --files CREDITS.md --acceptance "CREDITS.md lists the team" --state ready
gdr next                      # rolling dispatch; the manual adapter writes the brief
gdr brief HELLO-1             # paste this into any agent, or hand it to a person

# 4. The worker does the job in a scratch worktree and hands back a diff
git worktree add -d ../wt-hello && cd ../wt-hello
echo "# Credits" > CREDITS.md && git add -N . && git diff HEAD > ../hello.patch
cd ../your-game && git worktree remove --force ../wt-hello

# 5. Verify, chain, land
gdr result HELLO-1 --patch ../hello.patch
gdr verify HELLO-1            # scope, scans, apply on source_rev, tests
gdr chain build HELLO-1 --name first --base HEAD   # default base is origin/main
gdr land first                # dry run: prints the push / PR / CI commands
gdr board
```

Next: point tiers at real workers in `.gdr/config.json` (start from
[templates/routing.example.json](templates/routing.example.json)), set your test command under
`verify.test_commands`, and turn on `verify.require_gitleaks`.

### The CLI at a glance

| Command | Does |
|---|---|
| `gdr init` / `gdr doctor` | create `.gdr/`; check git, gitleaks, gh, disk, routing |
| `gdr ticket new` / `add` / `show` | create from flags, import JSON, inspect |
| `gdr board [--md FILE]` | list cards by state, or export Markdown |
| `gdr move ID STATE` | guarded transitions (`--force` records a human override) |
| `gdr route ID [--tier T]` | show or explicitly re-route (recorded) |
| `gdr brief ID [--json]` | render the worker brief |
| `gdr next [--max N]` | rolling dispatch under caps, stagger and lease checks |
| `gdr dispatch ID` | dispatch one ready card |
| `gdr watch` | collect results, apply the retry ladder, flag `SUSPECT_STUCK` |
| `gdr result ID --patch F` or `--failed KIND` | record a result by hand |
| `gdr verify ID [--no-tests]` | the verify gates, with evidence JSON |
| `gdr chain build IDS...` | ordered commits on the latest base plus full suite |
| `gdr audit [--strict]` | unwired modules and art, verified-but-unlanded cards, duplicate leases |
| `gdr land NAME [--execute] [--merge]` | landing queue, one PR at a time |

## Adapters: any board, any delegation

**Boards.** The method needs eight states and a handful of card fields ([docs/board.md](docs/board.md)). Recipes:
[GitHub Projects](examples/boards/github-projects.md) ·
[Linear](examples/boards/linear.md) ·
[Trello](examples/boards/trello.md) ·
[plain file board](examples/boards/file-board.md).

**Delegation.** A worker takes a brief and returns a diff (or a failure kind). That's the whole contract.

| Adapter (`gdr`) | Use it for | Recipe |
|---|---|---|
| `shell` | any CLI agent: run it in a sandbox or worktree, collect `git diff` | [CLI agents](examples/delegation/cli-agents.md) |
| `http` | a worker service or cloud-agent API you front with a tiny shim | [cloud agents](examples/delegation/cloud-agents.md) |
| `manual` | a human, or a chat agent you paste the brief into | [humans](examples/delegation/humans.md) |
| your own | `"type": "python:pkg.module:Class"` | [subagents](examples/delegation/subagents.md) |

Shell workers signal with exit codes: `0` done (diff at `{patch}`), `75` infra drop, `76` quota; anything else is
a test failure. HTTP workers answer `create` and `status` ops. Tokens come from environment variables named in
config and are never written to disk.

Shell workers do **not** inherit your shell's environment. They get `PATH`, `HOME`, locale and temp-dir variables,
plus exactly the names you list in the adapter's `env_passthrough` (for example the one provider key their agent
needs). `["*"]` restores full inheritance if you really want it.

## Ticket and brief anatomy

```json
{
  "id": "RUNHIST-1",
  "title": "RunHistory: bounded log of finished runs",
  "kind": "code",
  "new_files_only": true,
  "files": ["src/core/run_history.gd", "tests/core/test_run_history.gd"],
  "read_first": ["AGENTS.md", "src/core/profile.gd", "tests/core/test_profile.gd (style)"],
  "spec": "class_name RunHistory extends RefCounted. add(record), size(), records() ...",
  "tests": ["test_ring_buffer_drops_oldest", "test_json_round_trip", "test_summary_stats"],
  "acceptance": ["named tests and the tests in tests/core/ pass"],
  "commands": ["timeout 600 tools/run_tests.sh -gselect=test_run_history.gd"]
}
```

- **`files` is a lease.** The worker may touch nothing else; verify enforces it. Two tickets in flight never share a file.
- **Workers run targeted tests only**: their named tests, the tests in the directories they touch and a short always-run list
  (`brief.always_run`, for example the asset-contract tests). Full suites in sandboxes caused timeouts; CI and the chain
  build run them.
- **`tests` are named.** "Write tests" is not a spec; `test_ring_buffer_drops_oldest` is.
- **`new_files_only`** marks a module ticket: no registration, no scene edits. A WIRE ticket plugs it in later.
- A progress note (`docs/progress/<ID>.md`) joins every lease automatically.

The brief is the ticket rendered for a worker, in a fixed order: **HARD RULES → READ FIRST → PROBLEM → SPEC →
ASSIGNED FILES → ACCEPTANCE → DONE**. Rules come first because workers read top to bottom.
See [docs/tickets.md](docs/tickets.md) and [templates/](templates/).

## Routing and the retry ladder

| Tier | Fill it with | Gets | Cap (case study) |
|---|---|---|---|
| fast | a cheap, fast coding model | enemies, bosses, UI, gore, VFX, weapons, upgrades, tests, docs, music, modules, reviews | most slots |
| integrator | a stronger coding agent | wiring, integration, run-system | 2 |
| top | your strongest model | balance and sims, hard refactors, cards that failed twice | 2, later 4 |
| art | a worker that drives Blender headless | sprites, strips, backdrops | 2 to 3 |
| **global** | | everything | **10** |

| Event | Action |
|---|---|
| infra drop or failure, first time on a route | retry once on the same route |
| second failure on the same route | escalate one tier, recorded on the card |
| failed twice at the top | stop, `input-required`, ask the human |
| quota exhausted | stop and report; never retry or reroute around it |
| quiet worker | `SUSPECT_STUCK` flag only, with a threshold per worker type (about 25 quiet minutes for a fast coder, about 60 for a slow agent); check its real events; relaunch at most once if truly dead |
| time budget ran out | retry once with a larger budget; the next miss escalates |

The reviewer is never the authoring model. Nothing switches routes silently. Details: [docs/routing.md](docs/routing.md).

## Verify and landing

**Verify** ([docs/verify.md](docs/verify.md)): a worker's "done" is a claim.

| Gate | Pass condition |
|---|---|
| scope | only leased files touched; approved tests untouched (paths read by git as well as by gdr, and re-checked after apply) |
| special entries | no symlinks or submodules (unless `verify.allow_symlinks`) |
| private-address scan | no private IPs, mesh-VPN hostnames or user-profile paths on added lines |
| secret scan | gitleaks clean |
| apply | applies on `source_rev` in a fresh worktree (removed afterwards) |
| tests | the ticket's targeted commands exit 0 (the chain suite and CI run the full suite) |
| eyes (art) | a contact sheet was looked at |

**Landing** ([docs/landing.md](docs/landing.md)): verified tickets are rebuilt as an ordered chain on the latest main
and the full suite runs on the tip. Then the landing queue pushes one branch, opens one PR, waits for CI, merges
only if policy allows, and only then opens the next. No force-push, ever.

## Human gates

The human decider is the only one who can say yes to:

- **merges**, except under a written standing policy (for example "merge on green for this repo");
- **tags, releases and deploys**;
- **closing PRs, deleting branches, rewriting history**;
- **repo settings and rulesets** (agents prepare the exact steps; the human clicks);
- **spend**: paid compute, quota overages, new subscriptions;
- **restarts** of shared infrastructure.

An approval relayed by another agent is not an approval. `gdr land --merge` does nothing unless the config also says
`"auto_merge": true`: two keys, one turned by the human.

## Media: show, don't tell

<table>
<tr>
<td width="50%"><img src="docs/img/contact-boss-cores.png" alt="Contact sheet: six-frame pulse strips for four boss weak-point cores"></td>
<td width="50%"><img src="docs/img/contact-boss-backdrop.png" alt="Contact sheet: three parallax layers and the composite for a boss arena backdrop"></td>
</tr>
<tr>
<td><sub>Contact sheet for an art ticket: boss weak-point cores, 6-frame pulse strips, rendered headless in Blender and reviewed by eye before landing.</sub></td>
<td><sub>Contact sheet for a three-layer parallax boss backdrop (layers and composite).</sub></td>
</tr>
</table>

Art ships with its build script and a contact sheet. Gameplay is filmed by the game's own autopilot with a fixed
seed, encoded H.264 yuv420p (TV range) with `+faststart`, and checked with ffprobe. Every clip says when it is a
preview, uses placeholders or ran on a fallback renderer. See [docs/media.md](docs/media.md).

## Case study: roguelike-slice

<img src="docs/img/level4-toon-midboss.jpg" alt="Level 4 of roguelike-slice: a toon-shaded carnival level with a balloon-filled sky and a mid-boss health bar" width="100%">

<sub>Level 4 (toon) mid-boss, autopilot capture on a headless machine with no GPU.</sub>

[**mojomast/roguelike-slice**](https://github.com/mojomast/roguelike-slice) is a public, MIT-licensed Godot 4 shmup
roguelike with a Balatro-like twist: the power bar is your deck, and every gun you pick up fuses into the one you
hold. It was built with exactly this workflow, starting from a rough brief ([phase 0](docs/00-ideation.md): a probe
slice, then a pivot to a visually richer shooter; [phase 1](docs/01-planning.md): five style auditions and a 39-ticket
backlog). Numbers below were read from GitHub and the repo at main `5d3648c`, December 14, 2026, 12:04 AM Eastern:

| | |
|---|---|
| First commit | December 11, 2026, 2:03 PM Eastern |
| Pull requests | 488 opened, 465 merged (146 on December 13 alone), 16 closed without merging, 7 open |
| Commits on main | 996 |
| Code | 849 GDScript files, about 110.9k lines, about 49.3k of them in 465 test files |
| Tests | 1,924 `func test_` functions (GUT), plus 134 Python asset-test files |
| Content | 815 PNGs, 57 sound and music files, 21 shaders, 35 scenes |
| Levels | 5, each with its own art style, palette, stage, stage music and bosses |
| Global worker cap | 10 at once (a working target of about 8) |
| One landing chain | 28 tickets, full suite 1263 passing / 3 pending / 0 failing before landing |

What went wrong, and became rules:

- A batch of PRs was opened against a stale main and conflicted on a shared key table; none could run CI. → Build
  chains on the **latest** main and land **one PR at a time**.
- Leftover verify worktrees filled the disk twice. → Remove worktrees after every verify; keep a free-disk floor.
- Connection drops were first retried as if they were free. → **Count** infra drops: two drops escalate like two failures.
- The art tier's quota ran out for days. → **Quota stops and reports**; the human picked another art worker.
- Every level shared one boss track because no level named its own. → Data-driven defaults hide gaps: write **gap
  tickets** for them.
- Full test suites in worker sandboxes timed out and slowed everything down. → Workers run **targeted tests only**; CI on
  both operating systems and the chain build are the full-suite gate.
- New art keys without a contract row and fallback aliases failed CI on every wiring PR. → **Every art key gets a row and aliases.**
- About 18 modules and 15 set-piece images were merged and never used, and HUD art was verified, never landed, then made
  twice. → **Split art from wiring and audit** (`gdr audit`).
- Screenshots, not tests, found blank shop cards, duplicated stats and over-busy backgrounds. → **Review real captures.**
- Correct fixes kept colliding with pinned tests. → The worker **quotes the exact assertion**; the human approves the edit.

## Lessons

[docs/lessons.md](docs/lessons.md) has the full list with numbers: velocity (no full suites in sandboxes), the asset
contract, art versus wiring, audits for built-but-never-wired work, deterministic art builds, readability review, pinned
tests, retry and routing policy, stagger and caps, supersede-not-patch, secret-scan false positives, shared-machine
locks, and stacked versus parallel PRs. Phase guides: [ideation](docs/00-ideation.md), [planning](docs/01-planning.md),
[art](docs/assets.md).

## FAQ

**Do I need `gdr`?** No. The method runs on any board with any tools. `gdr` is a reference implementation and a
fast way to start.

**Does it work with engine X?** Yes. The workflow is engine-agnostic; [docs/godot-architecture.md](docs/godot-architecture.md)
is written from a Godot project but the patterns (data-driven content, one system per folder, determinism,
autopilot sims, module-first then wire) apply to Unity, Unreal, Bevy or a web game.

**How many workers should I run?** As many as you can verify. Start with 3, keep a global cap, and raise it when
verify and landing keep up. The case study ran 10.

**Where does the game idea come from?** From [phase 0](docs/00-ideation.md): a rough brief, three concept options picked
against a rubric, an argued engine choice and a constraints checklist. Build the first slice as a probe and expect to pivot.

**Should workers run the whole test suite?** No. They run their named tests, the tests in the directories they touch and a
short always-run list, within about 60 minutes. The chain build and CI (on every supported OS) run the full suite. Set
`brief.worker_tests` to `"suite"` if your suite is fast and you prefer the old behaviour.

**Can the orchestrator also review?** It can review work from other models, but never its own, and never work from
the model that wrote it.

**What about secrets?** Workers get no credentials: the shell adapter passes only the variables you name, and
the test commands in verify and chain builds (which run worker-written code) get a scrubbed environment too
(`verify.env_passthrough` to add a name). That keeps tokens out of the environment; it is not a sandbox, so still
run workers in a container without your home directory. Verify scans every diff (gitleaks plus a private-address regex),
the chain scans its whole range again, and the landing queue never force-pushes. Add your own patterns under
`verify.private_patterns_extra`.

**My worker went quiet for 40 minutes. Is it stuck?** Maybe not. Check its real events or logs. Relaunch at most
once, and only if it is truly dead. Never cancel someone else's worker.

**Can workers commit?** In the reference flow they leave changes uncommitted and hand back a diff, so the orchestrator
controls commits. If your delegation method commits, export the diff against `source_rev` instead.

**Windows?** The method yes. The CLI's `shell` adapter uses `sh`; run it under WSL or Git Bash.

## Repo layout

```
README.md                 you are here
docs/                     00-ideation, 01-planning, workflow, board, tickets, routing, verify, landing, media,
                          assets, lessons, godot-architecture
templates/                AGENTS.md, CLAUDE.md, ticket.json/.md, brief.md, board.schema.json,
                          routing.example.json, PULL_REQUEST_TEMPLATE.md, concept-brief.md,
                          engine-decision-matrix.md, constraints-checklist.md, style-audition.md,
                          asset-contract.md, backlog.md, architecture-outline.md
gdr/                      reference CLI (standard library only; `gdr audit` lives in gdr/audit.py)
bin/gdr                   run the CLI without installing
CHANGELOG.md              what changed in each release, with migration notes
tests/                    unit tests for gdr (python3 -m unittest discover -s tests)
examples/roguelike-slice/ sample board and tickets modelled on the case study
examples/boards/          GitHub Projects, Linear, Trello, file board recipes
examples/delegation/      subagents, cloud agents, CLI agents, humans
```

## Contributing

Issues and PRs are welcome; see [CONTRIBUTING.md](CONTRIBUTING.md). This repo eats its own cooking: small leased
changes, named tests, a secret scan before every push.

## Credits

- Workflow and case study: **Kyle Durepos** ([@mojomast](https://github.com/mojomast)) and his orchestrating agent,
  running [roguelike-slice](https://github.com/mojomast/roguelike-slice) with a swarm of worker agents.
- Built on open tools: [Godot](https://godotengine.org), [GUT](https://github.com/bitwes/Gut),
  [Blender](https://www.blender.org), [gitleaks](https://github.com/gitleaks/gitleaks), [FFmpeg](https://ffmpeg.org)
  and the [GitHub CLI](https://cli.github.com).

## License

[MIT](LICENSE) © 2026 Kyle Durepos
