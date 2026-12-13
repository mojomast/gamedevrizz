# Changelog

## 0.2.0

Hardening release. Read the **Migration** notes before upgrading a config that uses shell workers.

### Migration

- **Shell workers and test commands run with a scrubbed environment.** Only `PATH`, `HOME`, locale, temp-dir and the
  Windows system variables survive. If a worker or a test command inherited a key from your shell (an API key,
  `DISPLAY`, a proxy variable, `GODOT`), list it in `verify.env_passthrough` / the worker's `env_passthrough`
  (exact names or globs such as `GODOT_*`). `templates/routing.example.json` now lists `GODOT` and `GODOT_*`.
- **`env` values are literal strings.** There is no `${VAR}` expansion, and `env` is no longer layered on top of the
  full environment.
- **Lease globs are per path segment.** `*` and `?` no longer cross `/`: `src/*.txt` does not match
  `src/sub/x.txt`. Use `**` (`src/**`) for recursion. Exact paths are unchanged.
- **`gdr chain` re-checks the patch hash recorded at verify time.** Cards verified under 0.1.0 have no hash on the
  card; chain uses the passing evidence file when present, otherwise re-run `gdr verify <ID>`.
- **Landing branch names end with the first 8 characters of the commit sha**, so a rebuilt chain does not collide with
  closed PRs or old branches.

### Added

- Three-view scope check (gdr's parser, `git apply --numstat`, the paths that changed on disk after applying).
- Symlink and submodule changes rejected unless `verify.allow_symlinks` is true, including in-place retargeting of an
  existing link; mode changes are recorded as `checks.mode_changes`.
- Process-group kill for test commands and workers that run past their timeout.
- Landing stops: stale base, closed PR, no checks reported, squash-only merges, and `gh` failures (no longer treated
  as "no PR").
- `PROGRAMFILES`, `PROGRAMDATA`, `HOMEDRIVE` and `HOMEPATH` in the Windows base environment.

### Known limits

- The scrubbed environment is not a sandbox; `HOME` and the network stay reachable. See `docs/verify.md`.
- A child that starts its own session (`setsid`) can outlive the timeout kill. The Windows kill path is untested.

## 0.1.0

First release.
