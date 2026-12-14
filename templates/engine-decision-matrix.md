<!-- Phase 0 template. Fill it in once, put the summary at the top of the architecture doc. -->
# Engine and stack decision

**Candidates:** <A>, <B>, <C> · **Decided by:** <name> · **Date:** <date>

Score 0 (poor) to 3 (excellent). Weight 1 to 3 by how much it matters to *this* project. The human's constraints
(platform, filming, existing skills) override a higher total.

| Criterion | Weight | A | B | C | Evidence or note |
|---|---|---|---|---|---|
| Agent-friendliness: plain-text scenes, resources and scripts that diff and merge by file | 3 | | | | |
| Many workers can edit different parts at once without clobbering each other | 3 | | | | |
| Runs natively and captures cleanly on the human's operating system | 3 | | | | |
| Headless tests and CI on every shipping operating system | 3 | | | | |
| Iteration speed: start time, hot reload, editor weight | 2 | | | | |
| Licence and cost for continuing after the demo | 2 | | | | |
| Fit for the one hard feature (special compute, rendering, networking) | 2 | | | | |
| The human's existing projects and skills | 1 | | | | |
| Long-term growth: ecosystem, export targets | 1 | | | | |
| **Weighted total** | | | | | |

## Decision
**Chosen:** <name and version pin> · **Because:** <three bullets, each tied to a row above>

**Rejected:** <name> because <one line each>. **What would change this:** <a new constraint, for example "the human will not film natively">

## Pins
- Engine version: <exact>
- Test framework: <name and version>
- One script that runs the tests headless: <path>, selectable down to a single file
