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
variables, plus (for Windows) `SYSTEMROOT`, `PROGRAMFILES`, `PROGRAMDATA`, `HOMEDRIVE` and `HOMEPATH`. Everything
else is dropped unless you list it, including `DISPLAY` and the proxy variables (`HTTP_PROXY`, `HTTPS_PROXY`,
`NO_PROXY`); a headless engine or a suite behind a proxy needs them under `verify.env_passthrough` (exact
names or globs; list GODOT and GODOT_* as two entries, since GODOT_* does not match plain GODOT) or as literal values under `verify.env`. `env` values are literal strings:
there is no `${VAR}` expansion. Never pass tokens through to tests.

**This is not a sandbox.** Scrubbing the environment keeps tokens from leaking by accident; it does not stop a
test command from reading `HOME` (or `USERPROFILE`), your SSH keys, git credentials or anything else your
user can read, and it does not restrict the network. The same is true of a worker started by a shell adapter. Run untrusted workers and tests in a container or VM with no credentials (see
[examples/delegation/cli-agents.md](../examples/delegation/cli-agents.md)).

A command that runs past `verify.timeout_s` is killed together with everything it started (its whole process
group), so a stuck engine does not keep running after its worktree is gone. The exit code is recorded as 124.
Limits: a child that deliberately starts its own session (`setsid`) leaves the process group and can outlive the
kill, and the Windows path (`taskkill /F /T`) is untested because the kill test runs on POSIX only. Use a container
if that matters.

### Lease globs

A lease entry is an exact path or a glob that works per path segment: `*` and `?` never cross a `/`, so
`src/*.txt` allows `src/a.txt` but not `src/sub/a.txt`. A whole segment of `**` matches any number of
directories (`src/**`, `**/notes.md`); a trailing `**` needs at least one segment below it.

### Symlinks and modes

A patch may not create or change a symlink or submodule unless `verify.allow_symlinks` is true. This is checked on
the patch text (new entries and in-place edits such as retargeting an existing link) and again on the applied
tree: the modes git reports after the patch is applied are the authority. Mode changes (for example a file
becoming executable) are not blocked, but are recorded under `checks.mode_changes` so a reviewer sees them.

### The verified patch is pinned

When a card passes, `gdr verify` records the SHA-256 of the patch it checked. `gdr chain` re-computes it for the
saved copy before applying anything and refuses on a mismatch or a missing hash. A card verified by 0.1.0 has no
recorded hash on the card; chain falls back to the passing evidence, and otherwise asks you to verify again.

## Workers run targeted tests; CI is the full-suite gate

A worker's sandbox runs only (a) the ticket's named tests, (b) the tests in the directories it touches and (c) the
always-run checks from `brief.always_run` (for example the asset-contract tests), inside `brief.worker_timeout_min` (default
60). It never runs the whole suite. In the case study, full suites inside sandboxes took 25 to 35 minutes, exhausted time
budgets on working code and slowed the whole loop. The **chain build** runs the full suite on the latest main, and **CI on
every supported operating system** runs it on every pull request; CI is the gate. Worker branches go up as parallel PRs
and are verified by that CI. Set the CI job timeout above the real run time (the case study's 20-minute limit cancelled
slow Windows jobs until raised to 40). Set `brief.worker_tests` to `"suite"` to restore the old behaviour.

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

**Protected and behaviour-pinning tests are different.** If a fix would break a protected assertion (a balance value, a
seeded autopilot run, a screen layout that tests assert, a mechanic's old rule), nobody edits it quietly. The worker stops and
**quotes the exact assertion**: file, line, current expected value and the value the change needs. The orchestrator takes
that to the human, who approves the **exact** edit (for example "change this assertion, re-pin this seed"). The approved edit
is a separate, labelled change. A fix that can pass without touching the test is better: prefer it.

## When a test fails on main itself

Before blaming a ticket, run the same test on the base revision. In the case study several "regressions" were
pre-existing failures on main, or were caused by another ticket in the same chain (found by bisecting the chain).

## False positives

Secret scanners can flag base64 (or base85) image data inside a raw patch, and variables named like
`body_key` trip generic API-key rules. Scan the **applied tree** and the squashed commit diff as well as the patch: if those
are clean, record all results in the evidence. Rename the variable where you can; use a line-level allow comment only after
reading the line. Never silence a rule to get green.

## Resource hygiene

- Remove each verify worktree when you are done (the case study's disk filled up twice from leftover worktrees).
- Keep a free-disk floor; hold dispatch below it (`min_free_gb`).
