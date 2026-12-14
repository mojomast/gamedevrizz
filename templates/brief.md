<!-- The shape every brief takes. 'gdr brief <ID>' renders this from a ticket.
     Keep the section order: workers read top to bottom, so the rules come first. -->
# <TICKET-ID>: <title>

<project line> | kind: <kind> | route: <tier> | source_rev: <40-char sha>

## HARD RULES
- Change ONLY the files listed under ASSIGNED FILES. Creating a listed new file is fine; touching anything else fails verify.
- Existing and approved tests are read-only: never edit, skip or weaken them. If one blocks you, stop and quote the exact assertion (file, line, current expected value, and the value your change needs) in your progress note.
- Leave your changes uncommitted unless your delegation method says otherwise. Never push, merge, tag, release or deploy.
- No new dependencies and no network access unless the ticket says so.
- No secrets, tokens, hostnames, IP addresses, usernames or absolute paths in code, docs or logs.
- Keep behaviour data-driven: tunables live in exported fields, resources or constants at the top.
- Run only targeted tests: your named tests and the tests in the directories you touch, plus the checks every ticket runs (brief.always_run). Do NOT run the whole test suite in your sandbox: the chain build and CI run it, and it can take longer than your budget. Finish inside 60 minutes.
- Print a short progress line about every 10 minutes, and wrap anything that could hang in a timeout.
- (new-files-only tickets) NEW FILES ONLY: create the listed new files and edit NO existing file. A later WIRE ticket does the wiring.
- Write a progress note at docs/progress/<TICKET-ID>.md: what is done, the test results you saw, what is left, and your assumptions.

## READ FIRST
- <files>

## PROBLEM
<why>

## SPEC
<exact behaviour>

## ASSIGNED FILES
- <lease>

## ACCEPTANCE
- <criteria and named tests>

## DONE
Done means: every acceptance item holds, your named tests and the tests in the directories you touched pass
(plus any always-run checks), only assigned files changed, and the progress note is written.
The full suite is the chain build's and CI's job, not yours.
