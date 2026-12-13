"""The verify gate. A worker's claim of success is never trusted; this is.

Checks, in order: non-empty patch, scope (only leased files, approved tests untouched),
private-address scan on added lines, secret scan (gitleaks when installed), then
apply in a fresh worktree at source_rev and run the test commands. Evidence is written
as JSON. The temporary worktree is always removed.
"""
import fnmatch
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from .tickets import progress_note_path
from .util import now_iso, save_json, sha256_file

# Built from pieces so this file does not trip its own scan.
_D = r"\d{1,3}"
DEFAULT_PRIVATE_PATTERNS = {
    "cgnat-ip": r"\b100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7])\." + _D + r"\." + _D + r"\b",
    "private-ip-10": r"\b10\." + _D + r"\." + _D + r"\." + _D + r"\b",
    "private-ip-192": r"\b192\.168\." + _D + r"\." + _D + r"\b",
    "private-ip-172": r"\b172\.(?:1[6-9]|2\d|3[01])\." + _D + r"\." + _D + r"\b",
    "mesh-vpn-host": r"\.ts" + r"\.net\b",
    "windows-user-path": r"[A-Za-z]:\\+Users\\+",
    "posix-home-path": r"(?<![\w.])/home/[a-z_][\w.-]*/",
    "mac-user-path": r"(?<![\w.])/Users/[A-Za-z][\w.-]*/",
}


def patch_files(text):
    """Every path a unified git diff touches (both sides of renames, deletions included)."""
    files = []
    for m in re.finditer(r"^diff --git a/(\S+) b/(\S+)$", text, re.M):
        for f in (m.group(1), m.group(2)):
            if f not in files:
                files.append(f)
    if not files:  # plain unified diff without git headers
        for m in re.finditer(r"^\+\+\+ (?:b/)?(\S+)", text, re.M):
            if m.group(1) != "/dev/null" and m.group(1) not in files:
                files.append(m.group(1))
    return files


def _allowed(path, patterns):
    return any(path == p or fnmatch.fnmatchcase(path, p) for p in patterns)


def scope_check(files, allowed, approved_tests=()):
    tampered = [f for f in files if f in set(approved_tests)]
    violations = [f for f in files if f not in tampered and not _allowed(f, allowed)]
    return {"ok": not tampered and not violations, "files": files, "violations": violations, "tampered_tests": tampered}


def private_patterns(cfg):
    v = (cfg or {}).get("verify") or {}
    pats = {k: p for k, p in DEFAULT_PRIVATE_PATTERNS.items() if k not in set(v.get("private_patterns_disable") or [])}
    pats.update(v.get("private_patterns_extra") or {})
    return {k: re.compile(p) for k, p in pats.items()}


def scan_private(text, cfg=None, added_only=True):
    """Return hits as dicts (line number, pattern name). The matched text is never echoed."""
    pats = private_patterns(cfg)
    hits = []
    for i, line in enumerate(text.splitlines(), 1):
        if added_only:
            if not line.startswith("+") or line.startswith("+++"):
                continue
        for name, rx in pats.items():
            if rx.search(line):
                hits.append({"line": i, "pattern": name})
    return hits


def gitleaks_scan(path, cfg, log_opts=None, repo=None):
    """'pass', 'fail' or 'skipped'. Uses 'detect' so it works across gitleaks 8.x."""
    exe = shutil.which(((cfg or {}).get("verify") or {}).get("gitleaks") or "gitleaks")
    if not exe:
        return "skipped"
    if log_opts:
        cmd = [exe, "detect", "--source", str(repo), "--log-opts", log_opts, "--redact", "--no-banner", "--exit-code", "1"]
    else:
        cmd = [exe, "detect", "--no-git", "--source", str(path), "--redact", "--no-banner", "--exit-code", "1"]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    except (OSError, subprocess.TimeoutExpired):
        return "fail"
    return "pass" if r.returncode == 0 else "fail"


def _run(cmd, cwd, timeout, log):
    t0 = time.time()
    try:
        r = subprocess.run(cmd, shell=True, cwd=str(cwd), capture_output=True, text=True, timeout=timeout)
        out, code = (r.stdout or "") + (r.stderr or ""), r.returncode
    except subprocess.TimeoutExpired as e:
        out, code = f"TIMEOUT after {timeout}s\n" + str(e.stdout or ""), 124
    Path(log).write_text(out, encoding="utf-8", errors="replace")
    return {"cmd": cmd, "exit": code, "seconds": round(time.time() - t0, 1), "log": str(log)}


def run_verify(card, patch_path, cfg, repo, root, source_rev=None, keep=False, run_tests=True):
    root = Path(root)
    patch_path = Path(patch_path)
    vcfg = cfg.get("verify") or {}
    evdir = root / "evidence" / card["id"]
    evdir.mkdir(parents=True, exist_ok=True)
    text = patch_path.read_text(encoding="utf-8", errors="replace") if patch_path.exists() else ""
    ev = {"ticket": card["id"], "at": now_iso(), "patch": str(patch_path), "checks": {}}
    reasons = []
    if not text.strip():
        reasons.append("empty patch")
    else:
        ev["patch_sha256"] = sha256_file(patch_path)
    allowed = list(card.get("files") or [])
    note = progress_note_path(card["id"], cfg)
    if note:
        allowed.append(note)
    scope = scope_check(patch_files(text), allowed, card.get("approved_tests") or [])
    ev["checks"]["scope"] = scope
    if scope["tampered_tests"]:
        reasons.append("approved tests edited: " + ", ".join(scope["tampered_tests"]))
    if scope["violations"]:
        reasons.append("out of scope: " + ", ".join(scope["violations"]))
    hits = scan_private(text, cfg)
    ev["checks"]["private_address_hits"] = hits
    if hits:
        reasons.append(f"{len(hits)} private-address hit(s): " + ", ".join(sorted({h['pattern'] for h in hits})))
    gl = gitleaks_scan(patch_path, cfg) if text.strip() else "skipped"
    ev["checks"]["gitleaks"] = gl
    if gl == "fail":
        reasons.append("gitleaks found a secret")
    elif gl == "skipped" and vcfg.get("require_gitleaks"):
        reasons.append("gitleaks is required but not installed")
    cmds = list(card.get("commands") or vcfg.get("test_commands") or [])
    ev["checks"]["tests"] = []
    if run_tests and text.strip() and not reasons:
        rev = source_rev or (card.get("attempts") or [{}])[-1].get("source_rev") or "HEAD"
        tmp = Path(tempfile.mkdtemp(prefix=f"gdr-verify-{card['id'].lower()}-"))
        wt = tmp / "wt"
        try:
            r = subprocess.run(["git", "-C", str(repo), "worktree", "add", "-q", "--detach", str(wt), rev],
                               capture_output=True, text=True)
            if r.returncode != 0:
                reasons.append("worktree failed: " + r.stderr.strip()[:200])
            else:
                ap = subprocess.run(["git", "apply", "--whitespace=nowarn", str(patch_path.resolve())], cwd=str(wt), capture_output=True, text=True)
                if ap.returncode != 0 and vcfg.get("apply_3way"):
                    ap = subprocess.run(["git", "apply", "-3", "--whitespace=nowarn", str(patch_path.resolve())], cwd=str(wt), capture_output=True, text=True)
                ev["checks"]["apply"] = "ok" if ap.returncode == 0 else ap.stderr.strip()[:500]
                if ap.returncode != 0:
                    reasons.append("patch does not apply on source_rev")
                else:
                    for i, c in enumerate(cmds):
                        res = _run(c, wt, int(vcfg.get("timeout_s") or 1800), evdir / f"test{i + 1}.log")
                        ev["checks"]["tests"].append(res)
                        if res["exit"] != 0:
                            reasons.append(f"test command failed (exit {res['exit']}): {c}")
                            break
                    if not cmds:
                        ev["checks"]["tests_note"] = "no test commands configured: apply-only verify"
        finally:
            if keep and wt.exists():
                ev["worktree"] = str(wt)
            else:
                subprocess.run(["git", "-C", str(repo), "worktree", "remove", "--force", str(wt)], capture_output=True)
                subprocess.run(["git", "-C", str(repo), "worktree", "prune"], capture_output=True)
                shutil.rmtree(tmp, ignore_errors=True)
    ev["verdict"] = "fail" if reasons else "pass"
    ev["reasons"] = reasons
    ev["needs_eyes"] = card.get("kind") in set(vcfg.get("eyes_required_kinds") or [])
    save_json(evdir / "verify.json", ev)
    return ev
