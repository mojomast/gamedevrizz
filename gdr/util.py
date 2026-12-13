"""Small helpers shared by every module. Standard library only."""
import contextlib
import fnmatch
import hashlib
import json
import os
import signal
import subprocess
import time
from pathlib import Path

# Variables a process needs to run at all, and nothing that grants access to anything.
# Everything else (provider keys, GH_TOKEN, cloud credentials, SSH agent sockets) must be
# named in config to reach a worker or a test run.
BASE_ENV = [
    "PATH", "HOME", "USER", "LOGNAME", "SHELL", "LANG", "LANGUAGE", "LC_*", "TERM", "TZ",
    "TMPDIR", "TEMP", "TMP",
    # Windows needs these for Python and most CLIs to start.
    "SYSTEMROOT", "SYSTEMDRIVE", "COMSPEC", "PATHEXT", "WINDIR", "USERPROFILE", "APPDATA", "LOCALAPPDATA",
    "PROGRAMFILES", "PROGRAMDATA", "HOMEDRIVE", "HOMEPATH",
]


def scrubbed_env(passthrough=None, extra=None, source=None):
    """Return a minimal environment: BASE_ENV plus the names in passthrough, plus literal extras.

    passthrough entries are exact names or fnmatch globs ("GODOT_*"); a single "*" passes
    the whole environment through (the old behaviour, now an explicit choice).
    """
    source = os.environ if source is None else source
    pats = list(BASE_ENV) + list(passthrough or [])
    if "*" in pats:
        env = dict(source)
    else:
        upper = os.name == "nt"  # Windows variable names are case-insensitive
        norm = (lambda s: s.upper()) if upper else (lambda s: s)
        pats = [norm(p) for p in pats]
        env = {k: v for k, v in source.items() if any(fnmatch.fnmatchcase(norm(k), p) for p in pats)}
    env.update({k: str(v) for k, v in (extra or {}).items()})
    return env


def run_logged(cmd, cwd, timeout, log, env=None, append=False):
    """Run a shell command with output going straight to a log file.

    subprocess.run(..., shell=True, timeout=...) only kills the shell on timeout; whatever the
    shell started (a test runner, a headless engine) keeps running, now orphaned, after verify
    has already removed its worktree. Here the command gets its own process group and a timeout
    kills all of it. Returns (exit_code, seconds); 124 means timeout.

    Limits, by design: a child that starts its own session (setsid, a daemonising engine) is
    outside the process group and can survive the kill. On Windows the kill is
    "taskkill /F /T" on the shell's process tree; that path is not covered by the test suite
    (the kill test is POSIX-only), so treat it as untested.
    """
    t0 = time.time()
    log = Path(log)
    log.parent.mkdir(parents=True, exist_ok=True)
    posix = os.name == "posix"
    with open(log, "a" if append else "w", encoding="utf-8", errors="replace") as fh:
        if append:
            fh.write(f"$ {cmd}\n")
            fh.flush()
        proc = subprocess.Popen(cmd, shell=True, cwd=str(cwd), env=env, stdin=subprocess.DEVNULL,
                                stdout=fh, stderr=subprocess.STDOUT, start_new_session=posix)
        try:
            code = proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            if posix:
                with contextlib.suppress(ProcessLookupError, PermissionError):
                    os.killpg(proc.pid, signal.SIGKILL)
            else:  # pragma: no cover - Windows
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
            proc.wait()
            fh.write(f"\nTIMEOUT after {timeout}s: process group killed\n")
            code = 124
    return code, round(time.time() - t0, 1)


def now_iso():
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


def load_json(path, default=None):
    path = Path(path)
    if not path.exists():
        return default
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def save_json(path, data):
    """Write JSON atomically (temp file + rename) so a crash never leaves half a board."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, sort_keys=False)
        fh.write("\n")
    os.replace(tmp, path)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


@contextlib.contextmanager
def file_lock(path):
    """Exclusive advisory lock (POSIX). On platforms without fcntl it is a no-op."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fh = open(path, "w")
    try:
        try:
            import fcntl
            fcntl.flock(fh, fcntl.LOCK_EX)
        except ImportError:  # pragma: no cover - Windows
            pass
        yield
    finally:
        fh.close()
