"""The verify gate. A worker's claim of success is never trusted; this is.

Checks, in order: non-empty patch, scope (only leased files, approved tests untouched;
paths read by our parser AND by git), no symlinks or submodules, private-address scan on
added lines, secret scan (gitleaks when installed), then apply in a fresh worktree at
source_rev, re-check scope against what actually changed on disk, and run the test
commands in a scrubbed environment (see test_env). Evidence is written as JSON. The
temporary worktree is always removed.
"""
import fnmatch
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from .tickets import progress_note_path
from .util import now_iso, run_logged, save_json, scrubbed_env, sha256_file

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


_C_ESCAPES = {"a": 7, "b": 8, "t": 9, "n": 10, "v": 11, "f": 12, "r": 13, '"': 34, "\\": 92}


def _unquote(s):
    """Undo git's C-style path quoting ("caf\\303\\251.gd" -> café.gd). Unquoted input is returned as is."""
    if len(s) < 2 or not (s.startswith('"') and s.endswith('"')):
        return s
    body, out, i = s[1:-1], bytearray(), 0
    while i < len(body):
        ch = body[i]
        if ch == "\\" and i + 1 < len(body):
            nxt = body[i + 1]
            if nxt in "01234567" and re.match(r"[0-7]{3}", body[i + 1:i + 4]):
                out.append(int(body[i + 1:i + 4], 8))
                i += 4
                continue
            out.append(_C_ESCAPES.get(nxt, ord(nxt)))
            i += 2
            continue
        out.extend(ch.encode("utf-8"))
        i += 1
    return out.decode("utf-8", errors="replace")


def _strip_prefix(p, prefix):
    p = _unquote(p)
    return p[len(prefix):] if p.startswith(prefix) else p


def _git_header_paths(rest):
    """Paths from the part of a 'diff --git' line after 'diff --git '."""
    m = re.fullmatch(r'("(?:[^"\\]|\\.)*")\s+("(?:[^"\\]|\\.)*"|b/.*)', rest) or \
        re.fullmatch(r'(a/.*?)\s+("(?:[^"\\]|\\.)*")', rest)
    if m:
        return [_strip_prefix(m.group(1), "a/"), _strip_prefix(m.group(2), "b/")]
    # Unquoted on both sides; names may contain spaces. Git only writes this form unambiguously
    # when both sides are equal ("a/X b/X"); renames also carry 'rename from/to' lines.
    if rest.startswith("a/"):
        body = rest[2:]
        half = (len(body) - 3) // 2
        if half >= 0 and body[half:half + 3] == " b/" and body[:half] == body[half + 3:]:
            return [body[:half]]
        if " b/" in body:  # unequal and ambiguous: fall back to the first split, rename lines fill the gap
            a, _, b = body.partition(" b/")
            return [a, b]
    return []


def patch_files(text):
    """Every path a unified git diff touches (both sides of renames, deletions included).

    Handles git's quoted paths (non-ASCII, control characters) and names with spaces, which
    a simple whitespace split misses. Verify also asks git itself (git_patch_files) and checks
    the applied worktree, so this parser is one of three views, not the only one.
    """
    files = []

    def add(p):
        if p and p != "/dev/null" and p not in files:
            files.append(p)

    old_left = new_left = 0  # lines still owed by the current hunk
    for line in text.splitlines():
        if old_left > 0 or new_left > 0:
            # Inside a hunk: '--- x' here is a removed line '-- x', not a file header.
            tag = line[:1]
            if tag == " " or line == "":
                old_left, new_left = old_left - 1, new_left - 1
            elif tag == "-":
                old_left -= 1
            elif tag == "+":
                new_left -= 1
            elif tag == "\\":
                pass
            else:
                old_left = new_left = 0  # malformed hunk: fall through and parse as a header
            if old_left > 0 or new_left > 0 or tag in " -+\\":
                continue
        m = re.match(r"^@@ -\d+(?:,(\d+))? \+\d+(?:,(\d+))? @@", line)
        if m:
            old_left = int(m.group(1)) if m.group(1) is not None else 1
            new_left = int(m.group(2)) if m.group(2) is not None else 1
            continue
        if line.startswith("diff --git "):
            for p in _git_header_paths(line[len("diff --git "):]):
                add(p)
        elif line.startswith(("rename from ", "rename to ", "copy from ", "copy to ")):
            add(_unquote(line.split(" ", 2)[2]))
        elif line.startswith(("--- ", "+++ ")):
            name = line[4:].split("\t", 1)[0]  # git appends a tab after names with spaces
            if name != "/dev/null":
                add(_strip_prefix(name, "a/" if line[0] == "-" else "b/"))
    return files


def git_patch_files(patch_path, repo):
    """Ask git which paths a patch touches. Returns (paths, binary_paths, error or None)."""
    r = subprocess.run(["git", "apply", "--numstat", "-z", str(Path(patch_path).resolve())],
                       cwd=str(repo), capture_output=True)
    if r.returncode != 0:
        return [], [], (r.stderr.decode("utf-8", "replace").strip() or "git apply --numstat failed")[:300]
    paths, binary = [], []
    parts = r.stdout.decode("utf-8", "replace").split("\0")
    i = 0
    while i < len(parts):
        rec = parts[i]
        if not rec:
            i += 1
            continue
        added, deleted, name = (rec.split("\t", 2) + ["", ""])[:3]
        names = [name]
        if name == "":  # rename/copy under -z: the next two fields are pre- and post-image
            names = [p for p in parts[i + 1:i + 3] if p]
            i += 2
        for n in names:
            if n not in paths:
                paths.append(n)
            if added == "-" and deleted == "-" and n not in binary:
                binary.append(n)
        i += 1
    return paths, binary, None


SPECIAL_MODES = {"120000": "symlink", "160000": "submodule"}


def special_entries(text):
    """Symlinks and submodules a patch creates or turns a file into (path, kind)."""
    out, current = [], None
    for line in text.splitlines():
        if line.startswith("diff --git "):
            paths = _git_header_paths(line[len("diff --git "):])
            current = paths[-1] if paths else "?"
            continue
        # "new file mode"/"new mode": created or converted. "index a..b MODE": an existing
        # entry of that mode is edited in place (for example a symlink retargeted).
        m = re.match(r"^(?:new file mode|new mode) (\d{6})$", line) or \
            re.match(r"^index [0-9a-f]+\.\.[0-9a-f]+ (\d{6})$", line)
        if m and m.group(1) in SPECIAL_MODES:
            entry = {"path": current, "kind": SPECIAL_MODES[m.group(1)]}
            if entry not in out:
                out.append(entry)
    return out


def worktree_changes(wt):
    """Paths that differ from HEAD in an applied worktree (renames split into delete + add)."""
    subprocess.run(["git", "add", "-A", "--", "."], cwd=str(wt), capture_output=True)
    r = subprocess.run(["git", "diff", "--cached", "--name-only", "--no-renames", "-z", "HEAD"],
                       cwd=str(wt), capture_output=True)
    return [p for p in r.stdout.decode("utf-8", "replace").split("\0") if p]


def worktree_modes(wt):
    """Mode changes in an applied worktree: [{path, old_mode, new_mode, status}] from git itself."""
    r = subprocess.run(["git", "diff", "--cached", "--raw", "-z", "--no-renames", "HEAD"],
                       cwd=str(wt), capture_output=True)
    parts = r.stdout.decode("utf-8", "replace").split("\0")
    out, i = [], 0
    while i < len(parts):
        head = parts[i]
        if not head.startswith(":"):
            i += 1
            continue
        f = head[1:].split(" ")
        if len(f) >= 5 and i + 1 < len(parts):
            out.append({"path": parts[i + 1], "old_mode": f[0], "new_mode": f[1], "status": f[4][:1]})
        i += 2
    return out


def glob_match(path, pattern):
    """Segment-aware lease matching. '*' and '?' never cross a '/'; '**' as a whole segment
    matches any number of directories (and, as the last segment, one or more of them).
    A pattern with no wildcards is an exact path."""
    if path == pattern:
        return True
    return _match_segments(path.split("/"), pattern.split("/"))


def _match_segments(ps, qs):
    if not qs:
        return not ps
    if qs[0] == "**":
        if len(qs) == 1:
            return len(ps) >= 1
        return any(_match_segments(ps[i:], qs[1:]) for i in range(len(ps) + 1))
    if not ps:
        return False
    return fnmatch.fnmatchcase(ps[0], qs[0]) and _match_segments(ps[1:], qs[1:])


def _allowed(path, patterns):
    return any(glob_match(path, p) for p in patterns)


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


def test_env(cfg):
    """The environment test commands get: BASE_ENV plus verify.env_passthrough, never the whole shell.

    Verify and chain builds run code a worker wrote. That code should not see GH_TOKEN,
    provider keys or cloud credentials just because the orchestrator's shell has them.
    """
    v = (cfg or {}).get("verify") or {}
    return scrubbed_env(v.get("env_passthrough"), v.get("env"))


def _run(cmd, cwd, timeout, log, env=None):
    code, secs = run_logged(cmd, cwd, timeout, log, env=env)
    return {"cmd": cmd, "exit": code, "seconds": secs, "log": str(log)}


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
    approved = card.get("approved_tests") or []
    # Two independent views of what the patch touches: our parser and git's own. A path either
    # one sees counts, so a name one of them misreads cannot slip past the lease.
    touched = patch_files(text)
    if text.strip():
        git_paths, binary, err = git_patch_files(patch_path, repo)
        if err:
            reasons.append("git cannot parse the patch: " + err)
        for p in git_paths:
            if p not in touched:
                touched.append(p)
        ev["checks"]["binary_files"] = binary
    scope = scope_check(touched, allowed, approved)
    ev["checks"]["scope"] = scope
    if scope["tampered_tests"]:
        reasons.append("approved tests edited: " + ", ".join(scope["tampered_tests"]))
    if scope["violations"]:
        reasons.append("out of scope: " + ", ".join(scope["violations"]))
    special = special_entries(text)
    ev["checks"]["special_entries"] = special
    if special and not vcfg.get("allow_symlinks"):
        reasons.append("symlink or submodule in patch: " + ", ".join(f"{s['path']} ({s['kind']})" for s in special))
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
                    # Third view: what actually changed on disk. This is the one that counts.
                    applied = scope_check(worktree_changes(wt), allowed, approved)
                    ev["checks"]["scope_applied"] = applied
                    extra = [f for f in applied["violations"] + applied["tampered_tests"]
                             if f not in scope["violations"] + scope["tampered_tests"]]
                    if extra:
                        reasons.append("out of scope after apply: " + ", ".join(extra))
                        cmds = []  # never run tests on a patch that left its lease
                    modes = worktree_modes(wt)
                    ev["checks"]["mode_changes"] = [m for m in modes if m["old_mode"] != m["new_mode"]
                                                    and "000000" not in (m["old_mode"], m["new_mode"])]
                    disk_special = [{"path": m["path"], "kind": SPECIAL_MODES[m["new_mode"]]}
                                    for m in modes if m["new_mode"] in SPECIAL_MODES]
                    ev["checks"]["special_entries_applied"] = disk_special
                    blocked_special = bool(disk_special) and not vcfg.get("allow_symlinks")
                    if blocked_special:
                        reasons.append("symlink or submodule on disk after apply: "
                                       + ", ".join(f"{s['path']} ({s['kind']})" for s in disk_special))
                        cmds = []  # never run tests with a symlink or submodule in the tree
                    env = test_env(cfg)
                    for i, c in enumerate(cmds):
                        res = _run(c, wt, int(vcfg.get("timeout_s") or 1800), evdir / f"test{i + 1}.log", env=env)
                        ev["checks"]["tests"].append(res)
                        if res["exit"] != 0:
                            reasons.append(f"test command failed (exit {res['exit']}): {c}")
                            break
                    if extra or blocked_special:
                        ev["checks"]["tests_note"] = "tests not run: patch left its lease or added a symlink or submodule"
                    elif not cmds:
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
