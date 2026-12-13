# Delegation recipe: cloud agents

Hosted coding agents usually take a task and return a branch or a PR. Two ways to use them as workers:

## A. Through the HTTP adapter (recommended)

Front the provider with a tiny shim that speaks `gdr`'s protocol: `create` starts a task with the brief as its
prompt, `status` polls it and returns the diff when it finishes. [`http_worker_shim.py`](http_worker_shim.py) is a
working, standard-library skeleton: replace `start_job` and `job_status` with your provider's API calls.

```json
{
  "adapters": {
    "cloud": {"type": "http", "url": "http://localhost:8080/", "token_env": "SHIM_TOKEN", "timeout_s": 90}
  },
  "tiers": {"integrator": {"adapter": "cloud", "cap": 2, "quiet_ok_min": 60, "model": "your-cloud-agent"}}
}
```

If the provider returns a branch instead of a diff, have the shim fetch it and return
`git diff <source_rev>..<branch>`. The orchestrator still verifies and lands it; the provider's branch never merges directly.

## B. By hand

Use the `manual` adapter, paste the brief into the cloud agent's UI, and import its diff with `gdr result`.

## Things to watch

- **Cost.** Cloud agents can burn a monthly allowance quickly. Give them a small cap and the tickets that need
  them (wiring, integration), and keep bulk work on cheaper tiers.
- **Quiet periods.** Some hosted agents report nothing for long stretches. Give their tier a long `quiet_ok_min`
  (the case study used up to 60 minutes) and check real events before calling one stuck.
- **Rate limits.** Starting several at once can trip provider rate limits (the case study saw this with five
  parallel starts). Keep the stagger at 1 or 2.
- **Brief compatibility.** If a provider refuses or misreads a field in your brief, fix the brief; do not change
  routing silently.
