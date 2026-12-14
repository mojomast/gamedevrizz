<!-- Copy this into an issue, a card description or a chat message. Every heading is required. -->
# <TICKET-ID>: <one-line title>

**Kind:** code | wiring | art | balance | sim | test | doc | music | data | refactor
**Route:** (filled by routing; leave blank unless a human overrides it)
**Depends on:** <ticket ids that must be merged first, or "none">
**New files only:** yes | no

## Lease (the only files the worker may touch)
- path/to/new_module.gd
- tests/path/test_new_module.gd
- docs/progress/<TICKET-ID>.md

## Read first
- AGENTS.md
- <the files whose style or API the worker must match>

## Problem
<Why this ticket exists, in two or three sentences.>

## Spec (exact)
<Names, signatures, fields, units, defaults, edge cases. What NOT to do.>

## Named tests
- test_<behaviour_one>
- test_<behaviour_two>

## Acceptance
- every named test passes
- the tests in the touched directories pass (the chain build and CI run the full suite)
- <ticket-specific checks, for example "autopilot sims still clear" or "contact sheet reviewed by eye">

## Test commands (targeted: your tests, not the whole suite)
- `timeout 600 tools/run_tests.sh -gselect=test_<module>.gd`
