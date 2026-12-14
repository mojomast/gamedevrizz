# CLAUDE.md

This repo follows the gamedevrizz workflow. Read and obey **AGENTS.md** in the repo root before doing anything:
it defines your role (worker, orchestrator or reviewer), your lease, the human gates and the verify rules.

Quick reminders:
- Work only from a ticket on the board. Touch only the files in your lease.
- Never edit approved tests, never push, merge, tag or deploy.
- Run only targeted tests (your named tests, the tests in the directories you touch, the always-run checks); CI runs the full suite.
- If a protected or pinned test blocks you, quote the exact assertion and stop.
- Write the progress note your brief names.
