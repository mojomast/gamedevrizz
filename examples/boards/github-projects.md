# Board recipe: GitHub Projects

Use a GitHub Project (v2) as the board and issues as cards.

## Setup (once, by the human)

1. Create a project and add a single-select field **Status** with exactly these options:
   `backlog`, `ready`, `working`, `review`, `verified`, `landing`, `done`, `input-required`.
2. Create labels for kinds and tiers: `kind:code`, `kind:wiring`, `kind:art`, `kind:balance`, `kind:test`,
   `kind:doc`, `kind:music` ... and `tier:fast`, `tier:integrator`, `tier:top`, `tier:art`.
3. Copy [../../templates/ticket.md](../../templates/ticket.md) to `.github/ISSUE_TEMPLATE/ticket.md` so every
   card has the lease, named tests and acceptance sections.

## Orchestrator commands (GitHub CLI)

```sh
# create a card
gh issue create --title "ENM-12: Shieldbearer enemy" --body-file ticket.md --label kind:code --label tier:fast
gh project item-add <PROJECT_NUMBER> --owner <OWNER> --url <ISSUE_URL>

# read the board (filter in your orchestrator)
gh project item-list <PROJECT_NUMBER> --owner <OWNER> --format json --limit 500

# move a card: look up ids once with 'gh project field-list <PROJECT_NUMBER> --owner <OWNER> --format json'
gh project item-edit --project-id <PROJECT_ID> --id <ITEM_ID> \
  --field-id <STATUS_FIELD_ID> --single-select-option-id <OPTION_ID_FOR_working>
```

## Source of truth

Pick one. Either the Project is the truth and the orchestrator reads it every pass, or `gdr`'s `board.json` is the
truth and a small sync step mirrors state changes to the Project for humans to watch. Never edit both by hand.

## Tips

- Put the retry and escalation notes in issue comments so the history is visible.
- Link each landing PR to its issue (`Closes #123`) so merging moves the card to done.
- Agents must not change repository or project settings themselves; the human does the setup above.
