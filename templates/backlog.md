<!-- Phase 1 template. Copy to BACKLOG.md. The index is the plan; each ticket becomes a board card. -->
# BACKLOG: <project>

Small, independent tickets. **No two open tickets own the same file**, so any subset can run in parallel.

- **Contracts first.** Every ticket has a contract before code: the files it owns, what done looks like, named tests.
- **Done means proof.** Named tests pass and CI is green. A worker's "done" is a claim.
- **No self-review.** The author's model never reviews its own ticket.

**Routing tags:** planner (specs, contracts, cross-system review) · architect (multi-file work, the hard feature) ·
fast (small single-system tickets) · routine (edits, tests, retries). Escalate one tier after two failed tries.

**Status keys:** todo, in-progress (<worker>), review, done, partial (landed, remaining scope listed).

## Shared contracts (one owner each)
| File | Owner |
|---|---|
| <event bus> | <ticket id> |
| <main scene> | <ticket id> |
| <rule set> | <ticket id> |

## Index
| ID | Title | Route | Status |
|---|---|---|---|
| <SYS-1> | <one-line title> | fast | todo |

## Tickets
### <SYS-1> <title>
- **Files (lease):** <paths, new files only for a module ticket>
- **Depends on:** <ids that must be merged first>
- **Spec:** <exact names, signatures, units, defaults, edge cases, what not to do>
- **Named tests:** <test_...>, <test_...>
- **Acceptance:** <checks beyond the tests>
- **Route:** fast
