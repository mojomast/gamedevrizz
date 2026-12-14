# The board

The board is the single source of truth. Any kanban works (GitHub Projects, Linear, Trello, a JSON file); what
matters is the states, the card fields and the transition rules.

## States

| State | Meaning | Who moves it out |
|---|---|---|
| `backlog` | written, not yet safe to start (deps open, spec unsure) | orchestrator |
| `ready` | exact, leased, deps merged, can be dispatched now | dispatcher |
| `working` | a worker has it | watcher (result or failure) |
| `review` | a worker says done; not yet trusted | verify |
| `verified` | passed verify (and eyes, for art) | chain build |
| `landing` | in a chain; PR open or queued | lander |
| `done` | merged to main | (terminal) |
| `input-required` | blocked on a human: quota, two failures at the top tier, a design question | decider |

## Transitions

```
backlog -> ready | input-required
ready   -> working | backlog | input-required
working -> review | ready (retry or escalate) | input-required
review  -> verified | ready (verify failed: retry or escalate) | input-required
verified-> landing | ready (rebuild on a newer main) | input-required
landing -> done | verified (dropped from a chain) | ready | input-required
input-required -> backlog | ready
```

Anything else needs an explicit human override, which the reference CLI records on the card (`gdr move --force`).

## Card fields

| Field | Why it exists |
|---|---|
| `id` | short, stable, greppable (`ENM-12`, `WIRE-15`, `BAL-3H`) |
| `title` | one line a human can read in a list |
| `kind` | drives routing (`code`, `wiring`, `art`, `balance`, `test`, `doc`, `music` ...) |
| `files` | the **lease**: the only paths the worker may touch (globs allowed; `*` stays within one directory, `**` recurses) |
| `new_files_only` | module tickets that must not edit existing files |
| `tests` / `acceptance` | what "done" means, by name |
| `approved_tests` | tests written before dispatch that the worker may not edit |
| `deps` | ids that must be `done` first (WIRE tickets depend on their module tickets) |
| `route` | tier, adapter and model chosen by routing; changes are recorded |
| `attempts` | every dispatch: tier, adapter, attempt id, source revision, outcome, failure kind |
| `history` | every move with a timestamp and a note (retries and escalations are spelled out) |

The full JSON Schema is [../templates/board.schema.json](../templates/board.schema.json).

## Hygiene

- Keep the open column small. The case study's shared board had a hard limit on open entries, and a stale pile
  of finished review entries once blocked new cards until it was cleared.
- Close the loop on every card: `done`, or `input-required` with a reason. Never leave a card in `working` for a
  worker that no longer exists.
- Run `gdr audit` regularly: a card stuck in review, verified or landing, or an open card that overlaps one, is work being lost
  or duplicated.
- Retire a bad result with a replacement ticket (`-R`) and a forced, noted move on the old card; the history stays readable.
- Export a Markdown view (`gdr board --md board.md`) when the decider asks "what's on the board?".
