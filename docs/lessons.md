# Lessons from the first three days

What the case study ([roguelike-slice](https://github.com/mojomast/roguelike-slice), December 11 to 14, 2026) taught
after the first version of this workflow was written. Each lesson says what happened, the rule it became, and where the
rule lives. Numbers come from the project's public history unless noted.

## Refreshed numbers

As of main `5d3648c` (December 14, 2026, 12:04 AM Eastern):

| | |
|---|---|
| First commit | December 11, 2026, 2:03 PM Eastern |
| Commits on main | 996 |
| Pull requests | 488 opened: 465 merged, 16 closed without merging, 7 open |
| Merged per day | 63 on Dec 11, 254 on Dec 12, 146 on Dec 13 |
| GDScript | 849 files, about 110.9k lines, about 49.3k of them in 465 test files |
| Tests | 1,924 GUT test functions, plus 134 Python asset-test files |
| Content | 5 levels, 35 scenes, 21 shaders, 815 PNGs, 57 sound and music files, 585 Markdown docs |

(At the earlier snapshot, main `6deb92a` at 11:43 PM on December 13, the figures were 982 commits, 846 GDScript files
with 110.7k lines, 1,916 test functions and 794 PNGs.)

## 1. Workers never run the full suite (velocity)

**What happened.** Workers were told to pass "the whole suite" in their sandbox. As the suite grew past a thousand tests, a full
run took roughly 25 to 35 minutes inside the sandbox, workers hit their time budget with working code, and a run of
tickets timed out and had to be retried on a stronger tier. Development velocity visibly slowed.

**Rule.** A worker runs only (a) its named tests, (b) the tests in the directories it touches and (c) a short
**always-run** list such as the asset-contract tests, under a time limit of about 60 minutes. The full suite is run by the **chain build**
and by **CI on every supported operating system**, which is the gate. Worker branches go up as parallel pull requests and CI is the
verifier. Set the CI job timeout above the real run time: a 20-minute limit cancelled slow Windows jobs until it was raised to 40.

**Where.** [routing.md](routing.md), [verify.md](verify.md), [landing.md](landing.md); `brief.worker_tests`,
`brief.always_run` and `brief.worker_timeout_min` in [templates/routing.example.json](../templates/routing.example.json).

## 2. Every art key gets a contract row and fallback aliases

Wiring pull requests that introduced new art keys failed CI on both operating systems until the contract rows and aliases
existed. See [assets.md](assets.md#1-the-asset-contract).

## 3. Split art from wiring, and audit for what was built but never wired

Art pull requests only add files; a WIRE ticket hooks them up. Then audit: about 18 modules and 15 set-piece images had zero
users, and HUD art for four levels had been verified but never landed, so it was made twice. A "verified but not landed" check
belongs in every loop iteration: `gdr audit`. See [assets.md](assets.md#5-audit-for-built-but-never-wired) and
[workflow.md](workflow.md).

## 4. Art workers write build scripts, contact sheets and small tests, and get re-rendered

Reproducible art catches non-determinism and makes review a diff of a script. See [assets.md](assets.md#3-art-workers-write-deterministic-builds).

## 5. Look at the game

Screenshots and clips caught busy backgrounds and track layers, blank shop cards and a duplicated stats list that no
test caught. Dim before you add. See [assets.md](assets.md#6-readability-review-look-at-the-game-not-the-tests) and [media.md](media.md).

## 6. Protected and pinned tests: escalate the exact assertion

**What happened.** Correct fixes kept colliding with tests that pinned old behaviour: a test pinning a placeholder key, a test pinning a
balance value, a protected assertion that a new mechanic would break, a seeded autopilot run that a tuning change
flipped from win to loss.

**Rule.** The worker does not edit the test, and does not work around it. It stops and quotes the exact assertion (file, line,
the current expected value and the value the change needs) in its progress note. The orchestrator takes that to the **human**, who approves
the exact edit (for example "update this assertion and re-pin this seed"), and the approved edit is made in a separate,
labelled change. Updating pinned placeholder values while building a chain is the orchestrator's job; changing protected or
behaviour-pinning tests is the human's call. See [verify.md](verify.md) and [tickets.md](tickets.md).

## 7. Retry and routing policy, made explicit

- A first drop retries **once on the same model**. A second drop **escalates to a stronger model**, and that is recorded on the card.
  Connection drops count; they are not free retries.
- **Never review with the authoring model.** Keep a map of who reviews whom; two tiers should not only review each other.
- **Quota and rate-limit failures stop and report.** Do not retry and do not reroute; the human decides whether to wait, pay or switch.
  In the case study a premium art tier ran out of quota for days; tickets were parked, then moved to another tier only on the
  human's decision.
- **Stalled thresholds differ per worker type.** A fast coding agent is suspect after about 25 quiet minutes. A slow agent that
  works in long uninterrupted tool calls is only treated as stalled after about **60 quiet minutes** with no live tool call, and
  a worker that is sending heartbeats inside its time budget is not stalled (one such worker finished after about 58 minutes, so a stall call at 30 would have been wrong).
- **Budgets are per ticket.** A ticket that failed on its time budget is retried once with a larger budget, not forever.
- **Measure a scarce tier before you ration it.** When the human allowed a premium tier from spare subscription capacity, one small,
  test-only ticket went first. It used about 4% of the weekly allowance and 8% of the five-hour one, so the working budget was set
  at roughly 15 such tickets a week, at most two at once, only for tickets that need the stronger model.
- **Transport drops are not model verdicts.** One cheap tier dropped about 15% of attempts (13 of about 85) on a single day while two other tiers dropped
  none of 41; the drops clustered in time. Treat clusters as provider trouble, not as bad tickets.

See [routing.md](routing.md).

## 8. Stagger, cap, gate on merges, keep the backlog full

Start workers one or two at a time, never a burst. Keep a capped concurrency target below the hard cap (about 8 of 10) so retries
have room. A WIRE ticket's `deps` mean **merged**, not verified. Keep the backlog full by auditing for gaps after every wave: write gap
tickets from the design docs, and check things like "do the enemy definitions use their own art?" and "can a normal run
reach every level?". See [tickets.md](tickets.md).

## 9. Supersede, do not patch

When a worker's result is wrong in a way that touches its design (an effect that would have drawn a square block at every kill),
hold it and issue a replacement ticket with an `-R` suffix that says what to change, rather than editing the first patch by hand.
Close the old card with a forced move and a note so the board shows the history. The same goes for a pull request
that went red because it was stacked on another red one: rebuild it from main under a new branch name. Never force-push.

## 10. Secret scanning of patches

A secret scanner flagged base85-encoded PNG data inside a raw patch (generic API-key rule) and, separately, colour variables
named like `body_key`. Scan the **applied tree** and the squashed commit as well as the patch, record both results in the
evidence, rename the variable where you can, and use a line-level allow comment only after reading the line. Never silence a rule to get green.

## 11. Run one thing at a time on a shared machine

- Two landing queues pushing at once, or two suites running in the same user-data directory, produced conflicts and flaky tests. Serialise
  landing with one lock, and wrap suite runs in a lock.
- Tests that write to a user-data file (a run history, for example) fill it over many runs and start failing; make them hermetic.
- A state file with two concurrent writers lost dispatch records; use one writer or a lock (the board file lock in `gdr`).
- A dispatch call that times out client-side may still have launched. Record the outcome as unknown and check before
  relaunching, or you will run the same ticket twice. A relaunch must take a **fresh** `source_rev`: one reused a stale base
  and its output had to be redone.
- Ticket ids collide: twice a new ticket reused an id that had already merged and overwrote its brief. Check merged history, not just the board.
- Files that every wiring ticket edits (key tables, contract rows) are the conflict hotspot. Give them a merge-by-key helper, or split them
  into per-level files, instead of resolving text conflicts by hand.

## 12. Stacked versus parallel pull requests

The reference landing queue stacks verified commits and lands them one at a time ([landing.md](landing.md)). That is right when
tickets depend on each other. For independent, disjoint tickets the case study moved to **parallel pull requests, each branched from
main**, with CI as the verifier and a small driver that merges each when it goes green. Stacking independent work only
made one red pull request turn every PR above it red.
