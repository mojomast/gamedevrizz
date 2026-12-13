# Delegation recipe: subagents

If your orchestrator agent can spawn subagents (many coding agents can), each subagent is a worker.

## Rules that keep subagents safe in parallel

- **One worktree per subagent.** Subagents usually share the orchestrator's filesystem; without separate worktrees
  they trample each other. Create one per ticket at `source_rev` (`git worktree add -d <path> <sha>`).
- **The brief is the whole prompt.** Paste `gdr brief <ID>` verbatim, plus the worktree path and one extra line:
  "When done, reply with the output of `git -C <worktree> diff HEAD --binary` and nothing else, or FAILED: <reason>."
- **Disjoint leases.** `gdr next` already refuses overlapping leases; respect that when you fan out.
- **The subagent never commits or pushes.**

## Wiring it to gdr

Use the `manual` adapter for the subagent tier, then record results as they come back:

```sh
gdr next                                   # marks cards working and writes briefs
# ...spawn one subagent per brief, each in its own worktree...
gdr result ENM-12 --patch enm-12.patch     # when a subagent returns a diff
gdr result ENM-13 --failed test --detail "could not get the suite green"
gdr watch                                  # applies the retry ladder
```

Or write a `python:` adapter that calls your agent framework's subagent API directly (see
[../../CONTRIBUTING.md](../../CONTRIBUTING.md#adding-an-adapter)).

## Prompt skeleton

```text
You are a worker on ticket <ID>. Work ONLY in <WORKTREE>.
<paste the brief from 'gdr brief <ID>' here>
When done, reply with the output of: git -C <WORKTREE> diff HEAD --binary
If you cannot finish, reply: FAILED: <one-line reason>
```
