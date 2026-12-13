"""Pluggable dispatchers. A dispatcher hands a brief to a worker and reports on it.

Contract (see docs/workflow.md "Delegation contract"):
  dispatch(brief, brief_md, run_dir) -> {"attempt_id": str, "state": "running", ...extra}
  status(attempt, run_dir) -> {"state": running|succeeded|failed|unknown,
                               "failure": kind or None, "detail": str,
                               "last_event_at": epoch seconds or None}
A worker's result lands in run_dir as patch.diff (success) or failure.json
({"kind": "infra|test|quota|budget", "detail": "..."}). Adapters never cancel work.
"""
import importlib
import json
import os
import shlex
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

from .util import load_json, save_json, scrubbed_env

EXIT_INFRA = 75  # EX_TEMPFAIL: transport or provider dropped
EXIT_QUOTA = 76  # quota or rate limit exhausted: stop and report


class DispatchError(Exception):
    pass


def _last_event(run_dir):
    run_dir = Path(run_dir)
    times = [p.stat().st_mtime for p in run_dir.iterdir() if p.is_file()] if run_dir.exists() else []
    return max(times) if times else None


def read_drop(run_dir):
    """Read a worker's drop files. Shared by every file-based adapter."""
    run_dir = Path(run_dir)
    last = _last_event(run_dir)
    fail = load_json(run_dir / "failure.json")
    if fail is not None:
        return {"state": "failed", "failure": fail.get("kind", "test"), "detail": str(fail.get("detail", ""))[:500], "last_event_at": last}
    patch = run_dir / "patch.diff"
    exit_file = run_dir / "exit_code"
    if exit_file.exists():
        try:
            code = int(exit_file.read_text().strip() or "1")
        except ValueError:
            code = 1
        if code == 0:
            if patch.exists() and patch.stat().st_size > 0:
                return {"state": "succeeded", "failure": None, "detail": "", "last_event_at": last}
            return {"state": "failed", "failure": "empty", "detail": "worker exited 0 without a patch", "last_event_at": last}
        kind = {EXIT_INFRA: "infra", EXIT_QUOTA: "quota"}.get(code, "test")
        return {"state": "failed", "failure": kind, "detail": f"worker exited {code}", "last_event_at": last}
    if patch.exists() and patch.stat().st_size > 0 and (run_dir / "done").exists():
        return {"state": "succeeded", "failure": None, "detail": "", "last_event_at": last}
    return {"state": "running", "failure": None, "detail": "", "last_event_at": last}


class Dispatcher:
    type = "base"

    def __init__(self, name, conf):
        self.name = name
        self.conf = conf or {}

    def dispatch(self, brief, brief_md, run_dir):  # pragma: no cover - interface
        raise NotImplementedError

    def status(self, attempt, run_dir):
        return read_drop(run_dir)


class ManualDispatcher(Dispatcher):
    """A human (or a chat agent you paste into) does the work.

    The brief is written to run_dir/brief.md. When the work is done, drop the diff at
    run_dir/patch.diff and touch run_dir/done, or run: gdr result <ID> --patch <file>.
    """
    type = "manual"

    def dispatch(self, brief, brief_md, run_dir):
        return {"attempt_id": f"manual-{brief['id']}-{int(time.time())}", "state": "running",
                "instructions": f"brief at {Path(run_dir) / 'brief.md'}; finish with: gdr result {brief['id']} --patch <file>"}


class ShellDispatcher(Dispatcher):
    """Run any CLI agent. conf: {"command": "...", "cwd": optional, "env": optional dict,
    "env_passthrough": optional list of variable names or globs}.

    Placeholders (shell-quoted): {brief_json} {brief_md} {run_dir} {ticket} {model} {patch}
    The command must write its diff to {patch}. Exit 0 = done; 75 = infra drop; 76 = quota.

    The worker does NOT inherit the orchestrator's environment. It gets util.BASE_ENV (PATH,
    HOME, locale, temp dirs) plus exactly the variables named in env_passthrough, e.g. the one
    provider key its agent needs. ["*"] restores full inheritance, as an explicit choice.
    """
    type = "shell"

    def dispatch(self, brief, brief_md, run_dir):
        run_dir = Path(run_dir)
        if not self.conf.get("command"):
            raise DispatchError(f"adapter {self.name}: 'command' is required")
        q = shlex.quote
        fields = {
            "brief_json": q(str(run_dir / "brief.json")), "brief_md": q(str(run_dir / "brief.md")),
            "run_dir": q(str(run_dir)), "ticket": q(brief["id"]),
            "model": q(str(brief["route"].get("model") or "")), "patch": q(str(run_dir / "patch.diff")),
        }
        cmd = self.conf["command"].format(**fields)
        wrapper = f"( {cmd} ) > {q(str(run_dir / 'worker.log'))} 2>&1; echo $? > {q(str(run_dir / 'exit_code'))}"
        env = scrubbed_env(self.conf.get("env_passthrough"), self.conf.get("env"))
        proc = subprocess.Popen(["sh", "-c", wrapper], cwd=self.conf.get("cwd") or str(run_dir),
                                env=env, start_new_session=True,
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return {"attempt_id": f"{self.name}-{brief['id']}-{proc.pid}", "state": "running", "pid": proc.pid}


class HttpDispatcher(Dispatcher):
    """POST briefs to any worker service. conf: {"url": "...", "token_env": "ENV_NAME", "timeout_s": 90}.

    create: POST {"op": "create", "task_id", "model", "brief"} -> {"attempt_id", "state"}
    status: POST {"op": "status", "attempt_id"} -> {"state", "patch"?, "failure"?, "detail"?, "last_event_at"?}
    The token is read from the named environment variable and never written anywhere.
    """
    type = "http"

    def _post(self, body):
        url = self.conf.get("url")
        if not url:
            raise DispatchError(f"adapter {self.name}: 'url' is required")
        headers = {"Content-Type": "application/json"}
        env_name = self.conf.get("token_env")
        if env_name:
            tok = os.environ.get(env_name)
            if not tok:
                raise DispatchError(f"adapter {self.name}: environment variable {env_name} is not set")
            headers["Authorization"] = "Bearer " + tok
        req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=self.conf.get("timeout_s", 90)) as resp:
            return json.loads(resp.read().decode() or "{}")

    def dispatch(self, brief, brief_md, run_dir):
        resp = self._post({"op": "create", "task_id": brief["id"], "model": brief["route"].get("model"), "brief": brief})
        if not resp.get("attempt_id"):
            raise DispatchError(f"adapter {self.name}: create returned no attempt_id")
        return {"attempt_id": str(resp["attempt_id"]), "state": resp.get("state", "running")}

    def status(self, attempt, run_dir):
        run_dir = Path(run_dir)
        try:
            resp = self._post({"op": "status", "attempt_id": attempt["attempt_id"]})
        except (urllib.error.URLError, OSError, ValueError) as e:
            # A dropped link is not a dropped worker: report unknown, never fail the ticket for it.
            return {"state": "unknown", "failure": None, "detail": f"TRANSPORT_BLIP: {type(e).__name__}", "last_event_at": None}
        state = resp.get("state", "running")
        if resp.get("patch"):
            (run_dir / "patch.diff").write_text(resp["patch"], encoding="utf-8")
        if state == "cancelled":
            state = "failed"
        last = resp.get("last_event_at")
        if state == "failed":
            return {"state": "failed", "failure": resp.get("failure") or "test", "detail": str(resp.get("detail", ""))[:500], "last_event_at": last}
        if state == "succeeded" and not (run_dir / "patch.diff").exists():
            return {"state": "failed", "failure": "empty", "detail": "succeeded without a patch", "last_event_at": last}
        return {"state": state, "failure": None, "detail": str(resp.get("detail", ""))[:500], "last_event_at": last}


BUILTIN = {"manual": ManualDispatcher, "shell": ShellDispatcher, "http": HttpDispatcher}


def get_dispatcher(name, cfg):
    conf = (cfg.get("adapters") or {}).get(name)
    if conf is None:
        raise DispatchError(f"adapter {name!r} is not defined in config.adapters")
    typ = conf.get("type", name)
    if typ in BUILTIN:
        return BUILTIN[typ](name, conf)
    if typ.startswith("python:"):
        mod, _, cls = typ[len("python:"):].partition(":")
        return getattr(importlib.import_module(mod), cls)(name, conf)
    raise DispatchError(f"adapter {name!r}: unknown type {typ!r} (use manual, shell, http or python:module:Class)")
