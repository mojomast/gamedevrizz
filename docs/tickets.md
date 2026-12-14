# Writing tickets that parallel workers can finish

A good ticket is small, exact and leased. A worker with no memory of your project should finish it in one
sitting and be provably right.

## The three ticket shapes

### 1. Module tickets (new files only)

Most work starts here. The worker creates a standalone module and its tests, and edits **no existing file**: no
registration, autoload, scene or project-settings edits. Because module tickets never touch shared files, ten of
them can run at once without conflicts.

Rules that made module tickets reliable in the case study:
- Headless-safe: `RefCounted`/`Resource` or static functions, no scene tree unless a test builds one.
- Deterministic: take time and randomness as parameters (a seeded RNG), never read the clock.
- Tunables as constants or exported fields at the top.

### 2. WIRE tickets (register what landed)

After a module merges, a WIRE ticket plugs it in: registry entries, data references, scene hookups. WIRE tickets
touch shared files, so they run one or two at a time and route to a stronger tier. They depend on (`deps`) the
module tickets they wire, and `deps` means **merged**, not verified. A WIRE ticket that introduces an art key also owns its
asset-contract row and fallback aliases ([assets.md](assets.md)). Art tickets add files only; a WIRE ticket hooks them up.

### 3. Gap tickets (keep the pipeline full)

When the ready column runs low, the orchestrator reads the design docs and the backlog and writes the next
tickets: a missing enemy variant, a lint test for a data folder, a per-level boss track, a balance probe. Writing
gap tickets is part of the orchestrator's job, not an extra. Find gaps by **auditing**: run `gdr audit` for built-but-unwired
modules and art, then ask design questions the tool cannot ("do these enemies use their own art or a stand-in?", "can a normal run
reach every level?"). In the case study an audit found about 18 unwired modules and 15 unused images.

Other kinds that recur: **test-only** tickets (lint and coverage for data folders), **balance probes** (change one
field, prove the effect with seeded autopilot sims), **art** tickets (render from a script, commit script and
output, produce a contact sheet), **doc** tickets.

## Anatomy

```json
{
  "id": "RUNHIST-1",
  "title": "RunHistory: bounded log of finished runs",
  "kind": "code",
  "new_files_only": true,
  "files": ["src/core/run_history.gd", "tests/core/test_run_history.gd"],
  "read_first": ["AGENTS.md", "src/core/profile.gd", "tests/core/test_profile.gd (style)"],
  "spec": "class_name RunHistory extends RefCounted ... (exact API, fields, defaults, edge cases)",
  "tests": ["test_ring_buffer_drops_oldest", "test_json_round_trip", "test_summary_stats"],
  "acceptance": ["named tests and the tests in tests/core/ pass"],
  "commands": ["timeout 600 tools/run_tests.sh -gselect=test_run_history.gd"]
}
```

Templates: [../templates/ticket.json](../templates/ticket.json) and [../templates/ticket.md](../templates/ticket.md).
More real-shaped examples: [../examples/roguelike-slice/tickets.json](../examples/roguelike-slice/tickets.json).

## The brief

A brief is the ticket rendered for a worker. Section order is fixed because workers read top to bottom:

1. **HARD RULES**: lease only, approved tests read-only, no commit/push/merge, no new dependencies or network, no
   secrets, hosts or absolute paths, data-driven, run the tests yourself, progress line every ~10 minutes, timeouts.
2. **READ FIRST**: the files whose style and API to match.
3. **PROBLEM**: why.
4. **SPEC**: exact names, signatures, units, defaults, edge cases, and what not to do.
5. **ASSIGNED FILES**: the lease.
6. **ACCEPTANCE**: named tests and checks.
7. **DONE**: named tests and the tests in the touched directories pass (the chain build and CI run the full suite), only leased files changed,
   progress note written.

`gdr brief <ID>` renders it; [../templates/brief.md](../templates/brief.md) shows the shape.

## Sizing and leases

- One concern per ticket, about 1 to 6 files.
- Two tickets in flight never share a file. The dispatcher refuses overlapping leases.
- Name every test exactly, so verify can check for it.
- If a ticket needs a design decision, it is not ready: put it in `input-required` and ask.
- If existing tests block a correct change, the worker stops and quotes the exact assertion; the orchestrator updates
  pinned placeholder values by hand when it builds the chain and says so in the commit, and takes protected or
  behaviour-pinning assertions to the human ([verify.md](verify.md)).

## Pitfalls seen in the case study

- **Id collisions, twice.** A new ticket reused an id that had already merged and overwrote its brief. Check merged history, not just the board.
- **Shared registry files** (key tables, contract rows) are where every WIRE ticket conflicts. Use a merge-by-key helper or split them per level.
- **Stand-in keys** pass tests and hide gaps. Keep a list and a guard test.
- **A dispatch that timed out may have launched.** Check before relaunching.
- **Duplicate ids.** A new ticket reused an id that had already merged and overwrote the old brief file. Check the
  board before naming.
- **Two art tickets writing the same test file name.** Leases are per ticket; check them across tickets too.
- **Data in two places.** A level's real length came from its track, not its stage file; a lint test flagged it.
  Lint tests for data folders pay for themselves.
