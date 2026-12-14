## <TICKET-ID>: <title>

**Kind:** <kind> · **Route:** <tier> · **Chain:** <chain name>, commit <k> of <n>

### What changed
<one paragraph, in plain words>

### Evidence (from verify)
- [ ] Scope: only leased files changed; approved tests untouched
- [ ] Tests: named and touched-directory tests pass; full suite <passed>/<total>, 0 failing (chain build or CI on both OSes, not the worker)
- [ ] Art keys: every new key has an asset-contract row and fallback aliases (or: no new keys)
- [ ] Pinned tests: none edited by the worker; any approved edit is listed here with the human's yes
- [ ] Secret scan (gitleaks): clean
- [ ] Private-address scan: 0 hits
- [ ] Art only: contact sheet reviewed by eye (link or attach it); build script re-rendered identically; art-only change (no data, scene or code files)
- [ ] UI or effects: a real screenshot or clip was looked at for readability (link it)
- [ ] Media only: clip is labelled preview / placeholder where that applies

### Reviewer
Reviewed by <reviewer>, which is not the model or person that wrote this change.

### Human gate
Merge per the project's policy. Tags, releases, deploys, PR closes and settings changes need the human decider's explicit yes.
