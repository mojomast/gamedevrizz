# Verify: never trust a worker's "done"

A worker's report is a claim. Verify is evidence. Every ticket passes the same gates before it can join a chain.

## Gates (in order)

| Gate | Passes when | Why |
|---|---|---|
| Non-empty | the diff has content | "succeeded" with nothing to show happens |
| Scope | every touched path is in the lease; no approved test was edited | stops creep and test tampering |
| Special entries | the patch adds no symlink or submodule | a leased path that is a symlink can point anywhere |
| Private-address scan | no added line holds a private IP, mesh-VPN hostname or user-profile path | infrastructure details leak into code and docs |
| Secret scan | gitleaks finds nothing in the diff | tokens leak into code and docs |
| Apply | the diff applies cleanly on `source_rev` in a fresh worktree, and what changed on disk is still inside the lease | proves it was built on what you think |
| Tests | the ticket's commands (or the project's suite) exit 0 | the real "done" |
| Eyes (art) | a human or reviewer looked at the contact sheet | tests cannot judge style or palette |

`gdr verify <ID>` runs all of it, writes `.gdr/evidence/<ID>/verify.json` plus logs, and always removes its worktree.

### How scope reads a patch

Scope does not trust one reading of the diff. It takes every path from three views and fails on any that is
outside the lease:

1. gdr's own parser (handles git's quoted names, names with spaces, renames and copies);
2. `git apply --numstat`, git's own reading of the same patch;
3. after applying in the fresh worktree, every path that actually differs from `source_rev` (renames counted as a
   delete plus an add). Tests never run on a patch that fails this.

Binary files are listed under `checks.binary_files` in the evidence so a reviewer knows what the text scans
could not read.

### What test commands can see

Test commands run code a worker wrote, so they get a scrubbed environment: `PATH`, `HOME`, locale and temp-dir
variables only. Add what your suite needs under `verify.env_passthrough` (exact names or globs such as
`"GODOT_*"`) or as literal values under `verify.env`. Never pass tokens through to tests.

A command that runs past `verify.timeout_s` is killed together with everything it started (its whole process
group), so a stuck engine does not keep running after its worktree is gone. The exit code is recorded as 124.

## Fast verify plus chain suite

A full game suite can take many minutes. When the pipeline is busy, a ticket can get a **fast verify** (scope,
secret and private-address scans, no tests: `gdr verify <ID> --no-tests`) as long as the **chain build runs the
full suite** over every ticket before anything lands. Say when you did this: in the case study the human was told
that a run of module tickets got the quick check and the chain suite covered their tests.

## Reading the diff yourself

Reject, even when everything is green:
- edited, skipped or weakened tests;
- checks loosened to make a test pass;
- magic numbers where the codebase uses data;
- mangled lockfiles or generated files;
- absolute paths, hostnames, usernames.

## When existing tests pin old behaviour

A correct WIRE ticket can break assertions that pinned a placeholder (for example, "this enemy borrows that
sprite until its art lands"). The worker must not edit those tests. The orchestrator updates the pinned values by
hand during the chain build, and the commit says so.

## When a test fails on main itself

Before blaming a ticket, run the same test on the base revision. In the case study several "regressions" were
pre-existing failures on main, or were caused by another ticket in the same chain (found by bisecting the chain).

## False positives

Secret scanners can flag base64 image data inside a raw patch. Re-scan the squashed commit diff: if the commit is
clean, record both results in the evidence. Never silence a rule to get green.

## Resource hygiene

- Remove each verify worktree when you are done (the case study's disk filled up twice from leftover worktrees).
- Keep a free-disk floor; hold dispatch below it (`min_free_gb`).
