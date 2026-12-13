# Board recipe: a plain file board

The simplest board is a file in the repo (or next to it). `gdr` uses one JSON file, `.gdr/board.json`, with the
schema in [../../templates/board.schema.json](../../templates/board.schema.json).

```sh
gdr init
gdr ticket add tickets.json
gdr board                 # terminal view
gdr board --md BOARD.md   # Markdown view for humans and chat
```

## Why it works

- Atomic writes (temp file plus rename) and a lock file, so two orchestrator commands never clobber each other.
- Every move carries a timestamp and a note, so the history is the audit log.
- It diffs nicely if you choose to commit it.

## Commit it or not?

- **Commit it** when several humans or agents share the board through git. Commit only `board.json` and
  `config.json`; `gdr init` writes a `.gdr/.gitignore` that keeps runs, evidence, patches and worktrees out.
- **Keep it local** when one orchestrator owns the board and humans read the Markdown export.

## Hand-written alternative

If you do not want any tool, a `BOARD.md` with one heading per state and one line per card works:

```md
## ready
- ENM-12 [code -> fast] Shieldbearer enemy · files: src/enemies/shieldbearer.gd, tests/enemies/test_shieldbearer.gd
## working
- WIRE-15 [wiring -> integrator] Boss cores wiring · attempt 1 · started 10:05
```

The rules stay the same: one state per card, leases never overlap in flight, every move has a reason.
