# Delegation recipe: humans

People are workers too: an artist, a composer, a friend who fixes one level.

```sh
gdr route LVL-3-ART --tier art --note "our artist takes this one"   # optional explicit routing
gdr next                                    # with the manual adapter the brief lands in .gdr/runs/<ID>/a1/brief.md
gdr brief LVL-3-ART > LVL-3-ART.md          # send this file however you like
```

The person works in their own clone or worktree and hands back a diff (`git diff HEAD --binary > work.patch`), or a
branch you diff yourself. Then:

```sh
gdr result LVL-3-ART --patch work.patch
gdr verify LVL-3-ART
```

The same gates apply to humans: the lease, named tests, the scans and, for art, a contact sheet looked at by
someone else. The human decider's gates (merges per policy, tags, releases, closes, settings, spend) apply to
everyone.

## Tips

- Give people the Markdown brief, not the JSON.
- Agree on a deadline and set the tier's `quiet_ok_min` to match, so the watcher does not flag them early.
- Credit them in the commit message and the PR body.
