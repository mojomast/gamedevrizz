# Delegation recipe: CLI agents in sandboxes

Any agent with a non-interactive mode can be a worker. `gdr`'s `shell` adapter runs a command per attempt; the
command must write the worker's changes as a diff to `{patch}`.

## 1. The worker script

[`worktree-worker.sh`](worktree-worker.sh) makes a throwaway git worktree at the brief's `source_rev`, runs your
agent there with the brief as its prompt, writes `git diff HEAD --binary` to the patch file and removes the worktree.

Set `AGENT_CMD` to your agent's non-interactive command. Common shapes (check your version's `--help`; flags change):

| Agent | Non-interactive shape |
|---|---|
| Claude Code | `claude -p "<prompt>"` |
| Codex CLI | `codex exec "<prompt>"` |
| OpenCode | `opencode run "<prompt>"` |
| anything else | whatever runs one prompt and exits |

Grant the agent edit permissions only inside the worktree, and nothing else.

## 2. Config

```json
{
  "adapters": {
    "cli-fast": {
      "type": "shell",
      "command": "sh examples/delegation/worktree-worker.sh /path/to/your-game {brief_json} {brief_md} {patch}",
      "env": {"AGENT_CMD": "codex exec"},
      "env_passthrough": ["OPENAI_API_KEY"]
    }
  },
  "tiers": {"fast": {"adapter": "cli-fast", "cap": 6, "quiet_ok_min": 25, "model": "your-fast-model"}}
}
```

The worker does not inherit your shell's environment. It gets `PATH`, `HOME`, locale and temp-dir variables,
the literal values under `env`, and exactly the names in `env_passthrough` (globs such as `"LC_*"` work). Name the
one key the agent needs, never `GH_TOKEN` or cloud credentials. `["*"]` passes everything, as an explicit choice.
`DISPLAY` and the proxy variables are dropped unless listed too. `env` values are literal strings (no `${VAR}` expansion).

**This is not a sandbox.** A scrubbed environment keeps secrets out of the worker's variables, but the process still
runs as you: it can read `HOME` / `USERPROFILE`, your SSH keys and credential files, and use the network. gdr
does not contain it. That is what the next section is for.

## 3. Sandboxing (strongly recommended)

Run each attempt in a container or VM:
- a copy or worktree of the repo, the engine and the test runner installed;
- **no git credentials, no cloud credentials, no SSH keys**;
- no network if your agent can run without it (model API access aside);
- CPU and memory limits, and a wall-clock timeout matching the brief's budget.

The case study ran each worker attempt in a disposable Docker sandbox with the engine and Blender preinstalled,
no GitHub credentials, and a one-hour default budget (longer for agents known to be slow).

## 4. Exit codes

| Exit | Meaning to gdr |
|---|---|
| 0 and a non-empty patch | succeeded, goes to review |
| 75 | infra drop (retry once on the same route) |
| 76 | quota (stop and report) |
| anything else | failed (retry ladder) |

Wrap your agent so a provider "rate limit" or "quota" error exits 76 and a dropped connection exits 75; that is
what lets the retry ladder do the right thing.
