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
2. Open a PR against main.
3. Wait for CI (`gh pr checks --watch --fail-fast`).
4. Merge **only if** the human's policy allows it (`land.auto_merge: true` in config **and** `--merge` on the command).
   Otherwise stop and wait for a human to merge; rerun `gdr land` afterwards and it continues.
5. Only then open the next PR.

Each branch is stacked on the previous commit, so with merge commits every PR shows exactly one ticket. If your
repo squash-merges, rebuild the chain on main after each merge instead.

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
