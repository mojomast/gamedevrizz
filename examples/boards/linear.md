# Board recipe: Linear

## Setup (once, by the human)

1. In your team's workflow settings, create states matching the eight board states (Linear groups them into
   backlog, unstarted, started, completed and canceled types; map `backlog` to Backlog, `ready` to an unstarted
   state, `working`/`review`/`verified`/`landing` to started states, `done` to Done, and `input-required` to a
   started state your team watches).
2. Create labels `kind:*` and `tier:*`.
3. Create a personal API key and expose it to the orchestrator as the environment variable `LINEAR_API_KEY`.
   Never paste it into a brief, a file or a chat.

## Orchestrator calls (GraphQL)

```sh
# create a card
curl -s https://api.linear.app/graphql \
  -H "Authorization: $LINEAR_API_KEY" -H "Content-Type: application/json" \
  -d '{"query":"mutation($i: IssueCreateInput!){ issueCreate(input:$i){ issue { id identifier } } }",
       "variables":{"i":{"teamId":"<TEAM_ID>","title":"ENM-12: Shieldbearer enemy","description":"<ticket.md body>","labelIds":["<KIND_LABEL_ID>"]}}}'

# move a card
curl -s https://api.linear.app/graphql \
  -H "Authorization: $LINEAR_API_KEY" -H "Content-Type: application/json" \
  -d '{"query":"mutation($id: String!, $s: String!){ issueUpdate(id:$id, input:{stateId:$s}){ success } }",
       "variables":{"id":"<ISSUE_ID>","s":"<STATE_ID_FOR_working>"}}'
```

Look up team, state and label ids once with a `teams { nodes { id name states { nodes { id name } } } }` query.

## Tips

- Use the issue identifier as the ticket id, or put your own id (`ENM-12`) first in the title.
- Post retry, escalation and verify results as comments.
