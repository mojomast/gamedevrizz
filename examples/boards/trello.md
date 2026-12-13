# Board recipe: Trello

## Setup (once, by the human)

1. Create one list per state, in order: `backlog`, `ready`, `working`, `review`, `verified`, `landing`, `done`,
   `input-required`.
2. Create labels for kinds (`art`, `code`, `wiring` ...) and, if you like, tiers.
3. Create an API key and token for the orchestrator and expose them as environment variables
   (`TRELLO_KEY`, `TRELLO_TOKEN`). Never put them in briefs, files or chats.

## Orchestrator calls (REST)

```sh
# create a card in "ready"
curl -s -X POST "https://api.trello.com/1/cards" \
  --data-urlencode "idList=<READY_LIST_ID>" --data-urlencode "name=ENM-12: Shieldbearer enemy" \
  --data-urlencode "desc@ticket.md" --data-urlencode "key=$TRELLO_KEY" --data-urlencode "token=$TRELLO_TOKEN"

# move it to "working"
curl -s -X PUT "https://api.trello.com/1/cards/<CARD_ID>" \
  --data-urlencode "idList=<WORKING_LIST_ID>" --data-urlencode "key=$TRELLO_KEY" --data-urlencode "token=$TRELLO_TOKEN"

# read every card on the board
curl -s "https://api.trello.com/1/boards/<BOARD_ID>/cards?key=$TRELLO_KEY&token=$TRELLO_TOKEN"
```

## Tips

- Put the lease and named tests in the description using [../../templates/ticket.md](../../templates/ticket.md).
- Use a checklist for acceptance items; verify ticks them.
- Post retries, escalations and verify evidence as comments.
