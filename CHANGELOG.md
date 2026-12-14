# Changelog

## 0.3.0

Lessons release. Documents the work before the loop (ideation and planning) and folds in what the first three days of the
roguelike-slice case study taught. **Read Migration: the default worker test rule changed.**

### Migration

- **Workers now run targeted tests, not the whole suite.** The rendered brief says: run your named tests, the tests in the
  directories you touch, and the checks in `brief.always_run`; do not run the whole suite; finish inside
  `brief.worker_timeout_min` (60). Full-suite commands from `verify.test_commands` are no longer printed in the brief;
  a ticket's own `commands` still are. The chain build and CI run the full suite. To keep the old behaviour set
  `brief.worker_tests` to `"suite"`.
- The hard rule for a blocking test now asks the worker to quote the exact assertion (file, line, current and needed value).

### Added

- `gdr audit [--stale-hours H] [--json] [--strict]`: finds finished module-first and art or music cards whose files nothing else uses
  (heuristic: path, stem or CamelCase stem), cards stuck in review, verified or landing, and open cards whose lease overlaps
  unlanded work. Configure under `audit` in config.
- Phase guides: `docs/00-ideation.md` and `docs/01-planning.md`; art guide `docs/assets.md`; `docs/lessons.md` with refreshed case-study numbers.
- Templates: concept brief, engine decision matrix, constraints checklist, style audition, asset contract, backlog,
  architecture outline. The PR template, AGENTS.md, CLAUDE.md and brief template carry the new rules.
- Docs: parallel pull requests for independent tickets, per-worker-type stalled thresholds, retries from a fresh base,
  measuring a scarce tier before rationing it, supersede-not-patch, and secret scanning of the applied tree.
- Tests for the audit, the targeted brief and every relative link and heading anchor in the docs.

### Changed

- README case study refreshed (main 5d3648c, December 14, 2026) and the loop diagram now starts with the two phases.
- Example tickets use targeted test commands.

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
