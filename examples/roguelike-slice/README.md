# Example: a board modelled on roguelike-slice

[`tickets.json`](tickets.json) holds ten tickets shaped like real ones from
[roguelike-slice](https://github.com/mojomast/roguelike-slice): new-files-only modules (`RUNHIST-1`, `PATGEN-1`),
a hard module routed to the top tier (`SAVE-1`), WIRE tickets that depend on them (`WIRE-PATGEN`,
`WIRE-BOSSCORE`), an art ticket with a contact sheet (`ART-BOSSCORE-L1`), a one-field balance probe
(`BAL-L3-BOSS`), a lint test (`TST-STAGE-LINT`), a per-level boss music track (`MUS-BOSS-L1`) and a doc (`DOC-TESTING`).

[`board.json`](board.json) is what `gdr` produces after importing them, a snapshot you can read without running anything.

Try it in any scratch git repo:

```sh
git init demo && cd demo && git commit --allow-empty -qm base
gdr init
gdr ticket add ../gamedevrizz/examples/roguelike-slice/tickets.json
gdr board
gdr next --dry-run        # RUNHIST-1 and PATGEN-1 are ready; stagger 2 picks both
gdr brief RUNHIST-1
```

The specs are trimmed for readability. Real briefs in the case study also carried project-wide rules (engine and
test-runner instructions, "never touch art folders unless leased", "keep .uid files for new scripts") through
`brief.extra_rules`.
