# Contributing to gamedevrizz

Thanks for helping. This repo follows its own workflow, so contributions look like tickets.

## Ground rules

- **One concern per PR.** Small and exact beats big and vague.
- **Named tests.** New CLI behaviour comes with a unit test in `tests/` that names the behaviour.
- **Standard library only** for `gdr/`. No runtime dependencies.
- **No secrets, hostnames, IP addresses, usernames, absolute paths or private URLs** anywhere: code, docs,
  examples, screenshots. Use placeholders like `example.invalid` and environment-variable names.
- **Agent- and vendor-neutral docs.** Describe tiers by capability ("a cheap fast coder"), not by product.
- **No invented numbers.** Facts about the case study must come from its public history.

## Before you open a PR

```sh
python3 -m unittest discover -s tests        # all tests pass
gitleaks detect --source . --redact          # secret scan of the tree and history (uses .gitleaks.toml)
```

The test suite runs in CI on every push and PR.

## Adding an adapter

1. Subclass `gdr.adapters.Dispatcher` and implement `dispatch()` and `status()` (see the module docstring for the
   contract). File-based workers can reuse `read_drop()`.
2. Reference it from config as `"type": "python:your_module:YourClass"`, or add it to `BUILTIN` with tests.
3. Never write tokens to disk or logs: read them from an environment variable named in config.

## Adding a board or delegation recipe

Recipes live in `examples/boards/` and `examples/delegation/`. Show the state mapping, the exact commands, and how
the result comes back as a diff. Keep every example free of real accounts and private addresses.

## Code of conduct

Be kind, be specific, assume good intent.
