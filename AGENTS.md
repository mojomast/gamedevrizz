# AGENTS.md (for agents working on gamedevrizz itself)

- Read README.md and CONTRIBUTING.md first.
- `gdr/` is standard library only. Every behaviour change ships with a named unit test in `tests/`.
- Run `python3 -m unittest discover -s tests` before handing back work. All tests must pass.
- No secrets, hostnames, IP addresses, usernames, absolute paths or private URLs in any file. Build test fixtures
  for private addresses at runtime (see tests/test_verify_chain_land.py) so the repo never contains one.
- Docs stay agent- and vendor-neutral. Facts about the case study must come from its public history.
- Never push, merge, tag or release. A human maintainer does that.

The drop-in instruction file for **game** repos is [templates/AGENTS.md](templates/AGENTS.md).
