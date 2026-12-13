#!/usr/bin/env python3
"""A tiny worker service that speaks gdr's HTTP adapter protocol. Standard library only.

Put it in front of anything that can run a job: a CLI agent on another machine, a cloud-agent API
(replace start_job/job_status with calls to your provider), or a GPU box that renders art.

  SHIM_TOKEN=... WORKER_CMD='sh worktree-worker.sh /path/to/repo {brief_json} {brief_md} {patch}' \
      python3 http_worker_shim.py --port 8080

Protocol (POST JSON to /):
  {"op": "create", "task_id", "model", "brief"} -> {"attempt_id", "state": "running"}
  {"op": "status", "attempt_id"} -> {"state": running|succeeded|failed, "patch"?, "failure"?, "last_event_at"}
Binds to localhost by default. Put it behind your own private network or tunnel; never expose it publicly.
"""
import argparse
import json
import os
import shlex
import subprocess
import tempfile
import uuid
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

JOBS = Path(os.environ.get("SHIM_JOBS_DIR") or tempfile.mkdtemp(prefix="gdr-shim-"))
PROCS = {}


def start_job(brief):
    att = "att_" + uuid.uuid4().hex[:16]
    d = JOBS / att
    d.mkdir(parents=True)
    (d / "brief.json").write_text(json.dumps(brief))
    (d / "brief.md").write_text(brief.get("objective", ""))
    cmd = os.environ["WORKER_CMD"].format(brief_json=shlex.quote(str(d / "brief.json")),
                                          brief_md=shlex.quote(str(d / "brief.md")),
                                          patch=shlex.quote(str(d / "patch.diff")))
    with open(d / "worker.log", "w") as log:
        PROCS[att] = subprocess.Popen(["sh", "-c", cmd], stdout=log, stderr=subprocess.STDOUT, cwd=str(d))
    return att


def job_status(att):
    d = JOBS / att
    p = PROCS.get(att)
    if p is None or not d.exists():
        return {"state": "failed", "failure": "infra", "detail": "unknown attempt"}
    last = max(f.stat().st_mtime for f in d.iterdir())
    code = p.poll()
    if code is None:
        return {"state": "running", "last_event_at": last}
    patch = d / "patch.diff"
    if code == 0 and patch.exists() and patch.stat().st_size:
        return {"state": "succeeded", "patch": patch.read_text(), "last_event_at": last}
    kind = {75: "infra", 76: "quota"}.get(code, "test")
    return {"state": "failed", "failure": kind, "detail": f"exit {code}", "last_event_at": last}


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        want = os.environ.get("SHIM_TOKEN")
        if want and self.headers.get("Authorization") != "Bearer " + want:
            return self._send(401, {"error": "unauthorized"})
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        except ValueError:
            return self._send(400, {"error": "bad json"})
        if body.get("op") == "create":
            return self._send(200, {"attempt_id": start_job(body.get("brief") or {}), "state": "running"})
        if body.get("op") == "status":
            return self._send(200, job_status(str(body.get("attempt_id"))))
        return self._send(400, {"error": "unknown op"})

    def _send(self, code, obj):
        data = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, fmt, *args):  # keep request logs short and free of bodies
        print("shim:", self.command, self.path, args[1] if len(args) > 1 else "")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="localhost")
    ap.add_argument("--port", type=int, default=8080)
    a = ap.parse_args()
    if "WORKER_CMD" not in os.environ:
        raise SystemExit("set WORKER_CMD (see the docstring)")
    print(f"shim: jobs in {JOBS}; listening on {a.host}:{a.port}")
    HTTPServer((a.host, a.port), Handler).serve_forever()
