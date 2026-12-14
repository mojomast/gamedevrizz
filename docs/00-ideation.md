# Phase 0: Ideation (a rough brief becomes a decided concept and stack)

Everything in the build loop assumes three decisions already exist: **what the game is**, **what it is built with**,
and **what it must never do**. Phase 0 produces them in an hour or two, before a single ticket is written, because
every one of them is cheap to change now and expensive to change once workers are running.

| You bring | You leave with | Template |
|---|---|---|
| a rough brief (spoken or typed) | a one-page **concept brief** and one chosen concept | [concept-brief.md](../templates/concept-brief.md) |
| a habit or a favourite stack | an argued **engine decision** | [engine-decision-matrix.md](../templates/engine-decision-matrix.md) |
| a pile of "also it must..." | a **constraints checklist** the planner cannot skip | [constraints-checklist.md](../templates/constraints-checklist.md) |

**Gate:** the human decider says yes to the concept and the stack. Nothing in phase 1 starts before that.
Phase 1 is [01-planning.md](01-planning.md); the loop proper starts at [workflow.md](workflow.md).

## 1. Take the brief apart

A brief rarely arrives as a spec. In the case study it was a short spoken request. Pull these things out of whatever you get,
and write down every one you cannot find:

- **The direction.** A genre plus a twist ("a familiar genre, made into a roguelike").
- **The deliverable.** Here: a vertical slice that is easy to show iterating, not a finished game.
- **Where it will be shown.** A short clip on a particular operating system decides engine, capture method and
  visual priorities.
- **The one hard feature.** A single thing that needs special compute (the case study: one feature built and verified on a
  cloud GPU) so it gets a module boundary early.
- **How it will be built.** Which workers, how many, and that the structure must let many of them work at once.
- **What must not happen.** Nothing public, nothing pushed, no spend, until the human says so.

If a constraint arrives late, treat it as a re-plan, not a patch (see "Probe, then pivot" below).

## 2. Write the concept brief, then propose three

Fill in [concept-brief.md](../templates/concept-brief.md). Then ask the planner for **three** concept options and
pick one against a rubric instead of by taste alone:

| Criterion | Question |
|---|---|
| Twist | Does the twist change the rules the player already knows, and can you see it in ten seconds? |
| Clip | Is a 30 to 60 second capture readable by someone who has never seen the game? |
| Run-building | Does each run stack choices that visibly bend the rules (the draft, the power bar, the modifier)? |
| Parallel | Can the content be split into small data-driven pieces with disjoint files? |
| Constraints | Does it fit the checklist (platform, hard feature, honesty about placeholders)? |

The case study's direction was "a roguelike twist on a familiar genre, in the spirit of a game that turned a card
game into a roguelike, but not necessarily cards". The planner proposed three options and built the best one.
It was a roguelike Snake whose fruit scores chips times a multiplier, with a draft of rule-rewriting "mutations" after each round.

## 3. Choose the engine with a matrix

Do not default to a stack. Argue it, once, in writing, and keep the argument at the top of the architecture
document so later workers know why. Score the candidates with
[engine-decision-matrix.md](../templates/engine-decision-matrix.md). The criteria that decided the case study, in
order of weight for an agent swarm:

1. **Agent-friendliness.** Are scenes, resources and scripts plain text that diff cleanly and merge by file? Many workers
   editing in parallel need this more than any other property.
2. **Capture where the human films.** Native on the human's operating system, with a frame-perfect capture mode.
3. **Headless tests and CI** on the operating systems you ship on.
4. **Iteration speed.** Small editor, instant start, hot reload.
5. **Continuation.** A licence with no strings, so the project can go on after the demo.
6. **Fit for the one hard feature**, and the human's existing familiarity.

The case study compared a browser stack, one commercial engine and one open-source engine. A browser stack was the planner's default.
Then the human said they would film natively on Windows, which removed its main advantage. The open-source engine won on
text scenes, native capture, headless tests, no licence and the human's existing projects. Switching cost about a
minute of re-planning because no code existed yet. That is the point of deciding in phase 0.

## 4. Build the checklist before the planner starts

[constraints-checklist.md](../templates/constraints-checklist.md) turns the brief into yes/no items the planner's
output is checked against: platform, filming, honesty about fallbacks, the one hard feature, structure for parallel
workers, tests and CI, art pipeline, public or private, and "never" rules. The planner gets the checklist in its
prompt and the orchestrator checks the plan against it at the gate.

## 5. Probe, then pivot

The first slice is a **probe**. Its job is to exercise the pipeline (project scaffold, tests, CI, the filming command,
the board, the delegation path) and give the human something real to react to. It is not the game.

In the case study the probe took under an hour and shipped as a small roguelike with about 97 headless tests, CI on two
operating systems, a one-command filming script and a 19-ticket backlog. The human watched the autoplay clip and said
it was a good first effort but they wanted something more complex visually: a horizontal side-scrolling shooter.

The pivot cost little because the probe had been built from reusable parts: seeded randomness, run state, an event
bus, a modifier registry, juice and audio hooks, the filming script, the test runner and CI. The shooter kept all of
them and retired the concept-specific code (the Snake logic) cleanly, with no dead code left behind.

Rules for probes:

- Build the pipeline pieces to be concept-agnostic and keep game rules in data and in one folder per system.
- Make the probe filmable immediately. A clip is the cheapest way for a human to decide.
- Merge the probe so its tests, CI and film setup carry over, then start the new concept from main.
- Re-run phase 0's checklist for the new concept. The pivot in the case study kept the platform, the twist
  and the hard feature, and added "visually complex" as a new requirement that shaped phase 1 (art audition, an effects
  research pass).

## 6. Planner and implementers

Phase 0 and phase 1 use your strongest model as a **planner**. It writes specs and high-level design, not line-by-line
code. Fast models implement. Give the planner the brief, the checklist and the decision, and have it open a
branch and a pull request as it goes so the human can read the plan in the repo, not in chat.

## Case study timeline (December 11, 2026, Eastern time, from the repository history)

| Time | What happened |
|---|---|
| about 2:00 PM | Spoken brief received; first plan defaults to a browser stack |
| about 2:02 PM | Human's filming constraint arrives; stack re-decided in favour of the open-source engine; repository created (first commit 2:03 PM) |
| about 2:05 PM | Worker rules and model-routing tags agreed (see [01-planning.md](01-planning.md)) |
| 2:41 PM | Probe slice opened as a pull request, both CI jobs green |
| 3:00 PM | Human asks for a more visually complex concept; probe merged, shooter planning starts |
| 3:06 PM | Shared audition asset list and acceptance tests committed |
| 3:12 PM | Effects research merged as a doc |
| 3:58 to 4:10 PM | Five style auditions merged; human picks the neon style for level 1 |
| 4:37 PM | Shooter foundation, architecture doc and backlog merged |

Source: the commit and pull request times of [roguelike-slice](https://github.com/mojomast/roguelike-slice).
The next step is [phase 1: planning](01-planning.md).
