# Chains and the landing queue

Verified tickets do not merge one by one from wherever they were built. They are **rebuilt on the latest main as an
ordered chain**, tested together, then landed **one PR at a time**.

## Build a chain

```sh
gdr chain build RUNHIST-1 PATGEN-1 TST-STAGE-LINT --fetch --name b75
```

1. Start a worktree at the latest base (`origin/main`).
2. Apply each verified patch in order and commit it with the ticket id in the message.
3. Scan the chain's whole diff for secrets and private addresses.
4. Run the full suite on the tip.
5. If it is green, the tickets move to `landing`. If not, find the culprit (bisect the chain), drop it, rebuild.

Order matters: modules before the WIRE tickets that use them; tickets that touch shared data files in a stable
order so conflicts show up at build time, not in CI.

A ticket that no longer applies because main moved is dropped from the chain (`--skip-conflicts`) and sent back to
be rebuilt on the new main.

## Land a chain

```sh
gdr land b75            # dry run: prints the exact commands
gdr land b75 --execute  # push the first branch, open its PR, wait for CI
```

For each commit, in order:
1. Push the commit to its own branch (plain push; a branch that exists with other commits fails, and that is the point).
   The branch name is `<prefix><id>-<title>-<first 8 of the commit sha>`, so a chain rebuilt on a newer main never
   reuses the name of an old branch or a closed PR. If `gh` cannot report whether a PR exists (network or auth
   failure, as opposed to "no pull requests found"), the queue stops before pushing.
2. Open a PR against main.
3. Wait for CI (`gh pr checks --watch --fail-fast`). A new PR can take a moment to report its checks; the queue
   keeps asking for up to `land.checks_wait_s` seconds (default 120). If no checks ever appear, it stops: the queue
   lands only on green CI, so a repo without CI needs a human merge.
4. Merge **only if** the human's policy allows it (`land.auto_merge: true` in config **and** `--merge` on the command).
   Otherwise stop and wait for a human to merge; rerun `gdr land` afterwards and it continues.
5. Only then open the next PR.

Each branch is stacked on the previous commit, so with merge commits every PR shows exactly one ticket. If your
repo squash- or rebase-merges, rebuild the chain on main after each merge instead. The queue enforces this: before
it opens each PR it fetches the base branch and checks that the commit's parent is already on it. When a PR was
squash- or rebase-merged (by gdr or by a human in the web UI), the parent is not there, so the queue stops with
`stale-base` and asks for a rebuild rather than opening a PR that replays the earlier ticket. With
`merge_method` set to `squash` or `rebase`, `gdr land --merge` lands one PR and then stops for the same reason.

A PR that a human closed without merging stops the queue (`closed`); rebuild that ticket or drop it.

## Parallel pull requests for independent tickets

Stacking is for tickets that depend on each other. Independent tickets with disjoint leases can each be branched from the
latest main and opened as **parallel pull requests**, with CI on every supported operating system as the verifier and a small
driver (or a human) merging each one when it goes green. This is how the case study moved at speed once workers stopped
running full suites. Rules that went with it:

- Branch each from main, never from another unmerged branch. A PR stacked on a red one is red for the wrong reason.
- A PR that conflicts with main (a shared registry file moved) never runs CI. Rebuild it from main under a new branch
  name, close the old one only with the human's yes, and never force-push.
- Serialise anything that pushes: one landing lock, so two queues never push at once.
- Raise the CI job timeout above the slowest operating system's real run time; a cancelled job is not a failed one.
- The reference `gdr land` queue is the stacked, serial mode. Use plain `gh` and a driver for parallel mode.

## Why one at a time?

- Every PR gets CI on exactly the main it will merge into.
- A red PR stops the queue before it can poison the rest.
- In the case study, a batch whose PRs were opened against a stale main conflicted on a shared key table; none of
  them could run CI, they were rebuilt as a new chain on current main, and the stale PRs were closed by the human.

## Real numbers from the case study

- One chain of 28 tickets passed its suite with 1263 passing, 3 pending and 0 failing before landing, and all 28
  landed in order.
- A following chain passed with 1534 passing and 0 failing; the next one was pre-built and green (1602 passing)
  while the previous one was still landing.
- At about 8 minutes of CI per PR, a 15-PR chain lands in roughly two hours, so build the next chain while one lands.

## Human gates during landing

- Merges: only under written policy.
- Closing stale or superseded PRs, tags, releases, deploys, branch deletion and repo settings: the decider's explicit yes.
- No force-push, ever. If a branch is wrong, push a new branch name.
- Run a secret scan before every push.
