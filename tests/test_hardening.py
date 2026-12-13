"""Hardening: the scope gate, worker and test environments, test timeouts, and the landing queue."""
import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from helpers import PY, Sandbox, git
from gdr.board import Board
from gdr.chain import build_chain
from gdr.land import land
from gdr.orchestrate import dispatch_card, record_result
from gdr.tickets import make_ticket
from gdr.util import run_logged, scrubbed_env, sha256_file
from gdr.verify import patch_files, run_verify, special_entries

UNICODE_NAME = "src/café.txt"  # escaped so this file stays ASCII
FAKE_SECRET = "GDR_FAKE_TOKEN"


def _alive(pid):
    """True when pid runs and is not a zombie waiting to be reaped."""
    stat = Path(f"/proc/{pid}/stat")
    if Path("/proc/self").exists():  # Linux: tell a zombie from a live process
        try:
            return stat.read_text().rsplit(")", 1)[1].split()[0] != "Z"
        except (FileNotFoundError, IndexError, ProcessLookupError):
            return False
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False


class PatchParserTests(unittest.TestCase):
    def test_patch_files_reads_quoted_spaced_and_renamed_paths(self):
        diff = (
            'diff --git "a/src/caf\\303\\251.txt" "b/src/caf\\303\\251.txt"\n'
            "new file mode 100644\n--- /dev/null\n"
            '+++ "b/src/caf\\303\\251.txt"\n@@ -0,0 +1 @@\n+x\n'
            "diff --git a/src/sneaky file.txt b/src/sneaky file.txt\n"
            "new file mode 100644\n--- /dev/null\n+++ b/src/sneaky file.txt\t\n@@ -0,0 +1 @@\n+x\n"
            "diff --git a/src/old.txt b/src/new name.txt\n"
            "similarity index 100%\nrename from src/old.txt\nrename to src/new name.txt\n"
        )
        self.assertEqual(patch_files(diff), [UNICODE_NAME, "src/sneaky file.txt", "src/old.txt", "src/new name.txt"])

    def test_patch_files_ignores_removed_lines_that_look_like_headers(self):
        # Removing the line "-- note" from a Lua file shows up as "--- note" inside the hunk.
        diff = ("diff --git a/src/a.lua b/src/a.lua\n--- a/src/a.lua\n+++ b/src/a.lua\n"
                "@@ -1,2 +1,2 @@\n--- note\n+++ plus\n keep\n")
        self.assertEqual(patch_files(diff), ["src/a.lua"])

    def test_plain_unified_diff_still_parses(self):
        diff = "--- a/src/a.txt\n+++ b/src/a.txt\n@@ -1 +1 @@\n-x\n+y\n"
        self.assertEqual(patch_files(diff), ["src/a.txt"])

    def test_special_entries_flags_symlinks_and_submodules(self):
        diff = ("diff --git a/src/link b/src/link\nnew file mode 120000\n"
                "diff --git a/vendor/lib b/vendor/lib\nnew file mode 160000\n"
                "diff --git a/src/ok.txt b/src/ok.txt\nnew file mode 100644\n")
        self.assertEqual(special_entries(diff), [{"path": "src/link", "kind": "symlink"},
                                                 {"path": "vendor/lib", "kind": "submodule"}])


class EnvAndTimeoutTests(unittest.TestCase):
    def test_scrubbed_env_passes_only_named_variables(self):
        src = {"PATH": "/bin", "HOME": "/h", "LC_ALL": "C", FAKE_SECRET: "nope", "GODOT_BIN": "g", "OTHER": "o"}
        env = scrubbed_env(["GODOT_*"], {"AGENT_CMD": "run"}, source=src)
        self.assertEqual(env, {"PATH": "/bin", "HOME": "/h", "LC_ALL": "C", "GODOT_BIN": "g", "AGENT_CMD": "run"})
        self.assertEqual(scrubbed_env(["*"], source=src), src, "'*' is the explicit opt-out")

    @unittest.skipUnless(os.name == "posix", "process groups are POSIX")
    def test_test_timeout_kills_the_whole_process_group(self):
        # The old runner killed only the shell; the processes it started kept running, orphaned.
        with tempfile.TemporaryDirectory() as d:
            t0 = time.time()
            code, _ = run_logged("(sleep 30; echo late) & echo $! > child.pid; sleep 30", d, 1, Path(d) / "t.log")
            self.assertEqual(code, 124)
            self.assertLess(time.time() - t0, 10)
            self.assertIn("TIMEOUT after 1s", (Path(d) / "t.log").read_text())
            pid = int((Path(d) / "child.pid").read_text())
            for _ in range(50):
                if not _alive(pid):
                    break
                time.sleep(0.1)
            self.assertFalse(_alive(pid), "the background child was killed with the group")


class VerifyHardeningTests(Sandbox):
    def ticket(self, b, cid, files):
        c = b.add(make_ticket({"id": cid, "title": cid, "files": files, "tests": ["check"], "state": "ready"}, self.cfg()))
        dispatch_card(b, c, self.cfg(), self.root, self.repo)
        return c

    def verify(self, b, c, patch):
        record_result(b, c, self.cfg(), self.root, patch_text=patch)
        return run_verify(c, self.root / c["patch"], self.cfg(), self.repo, self.root)

    def test_scope_gate_catches_spaced_and_unicode_names(self):
        b = Board(self.root)
        c = self.ticket(b, "SNEAK-1", ["src/ok.txt"])
        patch = (self.make_patch("src/ok.txt", "fine\n") + self.make_patch("src/sneaky file.txt", "x\n")
                 + self.make_patch(UNICODE_NAME, "x\n"))
        ev = self.verify(b, c, patch)
        self.assertEqual(ev["verdict"], "fail")
        self.assertEqual(sorted(ev["checks"]["scope"]["violations"]), sorted(["src/sneaky file.txt", UNICODE_NAME]))
        self.assertEqual(ev["checks"]["tests"], [], "no tests run on an out-of-lease patch")

    def test_scope_gate_allows_leased_names_with_spaces(self):
        b = Board(self.root)
        c = self.ticket(b, "SPACE-1", ["src/my file.txt"])
        ev = self.verify(b, c, self.make_patch("src/my file.txt", "fine\n"))
        self.assertEqual(ev["verdict"], "pass", ev["reasons"])
        self.assertTrue(ev["checks"]["scope_applied"]["ok"])

    def test_rename_out_of_a_file_outside_the_lease_fails(self):
        b = Board(self.root)
        c = self.ticket(b, "MV-1", ["src/moved.txt"])
        git(self.repo, "mv", "src/core.txt", "src/moved.txt")
        patch = subprocess.run(["git", "diff", "-M", "--cached", "HEAD"], cwd=str(self.repo), capture_output=True, text=True).stdout
        git(self.repo, "reset", "-q", "--hard")
        ev = self.verify(b, c, patch)
        self.assertIn("src/core.txt", ev["checks"]["scope"]["violations"])

    @unittest.skipUnless(os.name == "posix", "symlinks")
    def test_symlink_in_patch_is_rejected(self):
        b = Board(self.root)
        c = self.ticket(b, "LINK-1", ["src/link.txt"])
        os.symlink("../../outside", self.repo / "src" / "link.txt")
        git(self.repo, "add", "-N", "src/link.txt")
        patch = subprocess.run(["git", "diff", "HEAD"], cwd=str(self.repo), capture_output=True, text=True).stdout
        git(self.repo, "rm", "-q", "--cached", "src/link.txt")
        os.unlink(self.repo / "src" / "link.txt")
        ev = self.verify(b, c, patch)
        self.assertTrue(any("symlink" in r for r in ev["reasons"]), ev["reasons"])

    def test_tests_run_without_orchestrator_secrets(self):
        probe = f"{PY} -c \"import os,sys; sys.exit(3 if os.environ.get('{FAKE_SECRET}') else 0)\""
        self.write_cfg({"verify": {"test_commands": [probe]}})
        b = Board(self.root)
        with mock.patch.dict(os.environ, {FAKE_SECRET: "not-a-real-value"}):
            c = self.ticket(b, "ENV-1", ["src/env.txt"])
            ev = self.verify(b, c, self.make_patch("src/env.txt", "x\n"))
            self.assertEqual(ev["verdict"], "pass", "the secret did not reach the test command")
            self.write_cfg({"verify": {"test_commands": [probe], "env_passthrough": [FAKE_SECRET]}})
            b2 = b
            c2 = self.ticket(b2, "ENV-2", ["src/env2.txt"])
            ev = self.verify(b2, c2, self.make_patch("src/env2.txt", "x\n"))
            self.assertEqual(ev["verdict"], "fail", "env_passthrough is how a project opts a variable in")

    def test_chain_suite_runs_without_orchestrator_secrets(self):
        probe = f"{PY} -c \"import os,sys; sys.exit(3 if os.environ.get('{FAKE_SECRET}') else 0)\""
        b = Board(self.root)
        c = self.ticket(b, "CH-1", ["src/ch.txt"])
        ev = self.verify(b, c, self.make_patch("src/ch.txt", "x\n"))
        self.assertEqual(ev["verdict"], "pass", ev["reasons"])
        card = c
        dest = self.root / "patches" / "CH-1.patch"
        dest.parent.mkdir(exist_ok=True)
        dest.write_text((self.root / card["patch"]).read_text())
        card["verified_patch"] = "patches/CH-1.patch"
        b.move("CH-1", "verified")
        self.write_cfg({"verify": {"test_commands": [probe]}})
        with mock.patch.dict(os.environ, {FAKE_SECRET: "not-a-real-value"}):
            rec = build_chain(b, ["CH-1"], self.cfg(), self.repo, self.root, name="envchain")
        self.assertTrue(rec["ok"], rec["suite"])


class ShellAdapterEnvTests(Sandbox):
    def test_shell_worker_does_not_inherit_orchestrator_secrets(self):
        out = self.repo / "seen.txt"
        script = self.repo / "probe.py"
        script.write_text(f"import os,pathlib\npathlib.Path({str(out)!r}).write_text("
                          f"str(os.environ.get('{FAKE_SECRET}')) + ',' + str(os.environ.get('AGENT_KEY')))\n")
        self.write_cfg({"adapters": {"cli": {"type": "shell", "command": f"{PY} {script}",
                                             "env_passthrough": ["AGENT_KEY"]}},
                        "tiers": {"fast": {"adapter": "cli", "cap": 2, "quiet_ok_min": 25}},
                        "routing": {}, "ladder": ["fast"]})
        b = Board(self.root)
        c = b.add(make_ticket({"id": "W-1", "title": "w", "files": ["src/w.txt"], "tests": ["t"], "state": "ready"}, self.cfg()))
        with mock.patch.dict(os.environ, {FAKE_SECRET: "not-a-real-value", "AGENT_KEY": "k"}):
            dispatch_card(b, c, self.cfg(), self.root, self.repo)
        for _ in range(200):
            if out.exists() and out.read_text():
                break
            time.sleep(0.05)
        self.assertEqual(out.read_text(), "None,k")


class LandingHardeningTests(Sandbox):
    def chain(self, ids):
        b = Board(self.root)
        for cid in ids:
            path = f"src/{cid.lower()}.txt"
            c = b.add(make_ticket({"id": cid, "title": cid, "files": [path], "tests": ["t"], "state": "ready"}, self.cfg()))
            dispatch_card(b, c, self.cfg(), self.root, self.repo)
            record_result(b, c, self.cfg(), self.root, patch_text=self.make_patch(path, cid + "\n"))
            dest = self.root / "patches" / f"{cid}.patch"
            dest.parent.mkdir(exist_ok=True)
            dest.write_text((self.root / c["patch"]).read_text())
            c["verified_patch"] = f"patches/{cid}.patch"
            c["verified_patch_sha256"] = sha256_file(dest)
            b.move(cid, "verified")
        rec = build_chain(b, ids, self.cfg(), self.repo, self.root, name="h-" + "-".join(ids).lower())
        self.assertTrue(rec["ok"], rec)
        return b, rec

    def fake(self, calls, answers=None):
        answers = answers or {}

        def run(cmd, readonly=False):
            calls.append(cmd)
            key = tuple(cmd[:3])
            if key in answers:
                a = answers[key]
                return a.pop(0) if isinstance(a, list) and len(a) > 1 else (a[0] if isinstance(a, list) else a)
            if key == ("gh", "pr", "view"):
                return 1, 'no pull requests found for branch "x"'
            return 0, ""
        return run

    def test_land_stops_on_a_closed_pr(self):
        b, rec = self.chain(["L-1"])
        calls = []
        land(rec, b, self.cfg(), self.root, self.repo, execute=True,
             run=self.fake(calls, {("gh", "pr", "view"): (0, "CLOSED\n")}), echo=lambda *_: None)
        self.assertEqual(rec["commits"][0]["state"], "closed")
        self.assertFalse(any(c[:3] == ["gh", "pr", "checks"] for c in calls))

    def test_land_refuses_a_branch_whose_parent_is_not_on_main(self):
        b, rec = self.chain(["P-1"])
        calls, out = [], []
        land(rec, b, self.cfg(), self.root, self.repo, execute=True,
             run=self.fake(calls, {("git", "merge-base", "--is-ancestor"): (1, "")}), echo=out.append)
        self.assertEqual(rec["commits"][0]["state"], "stale-base")
        self.assertFalse(any(c[:2] == ["git", "push"] for c in calls), "nothing pushed")
        self.assertIn("rebuild", "\n".join(out))

    def test_squash_merge_lands_one_pr_then_asks_for_a_rebuild(self):
        self.write_cfg({"land": {"auto_merge": True, "merge_method": "squash"}})
        b, rec = self.chain(["Q-1", "Q-2"])
        calls = []
        land(rec, b, self.cfg(), self.root, self.repo, execute=True, merge=True,
             run=self.fake(calls), echo=lambda *_: None)
        self.assertEqual(sum(c[:3] == ["gh", "pr", "create"] for c in calls), 1)
        self.assertEqual([c["state"] for c in rec["commits"]], ["merged", "built"])

    def test_land_waits_for_checks_to_appear(self):
        self.write_cfg({"land": {"auto_merge": True}})
        b, rec = self.chain(["W-1"])
        calls, slept = [], []
        none = (1, "no checks reported on the 'gdr/w-1-w-1' branch")
        land(rec, b, self.cfg(), self.root, self.repo, execute=True, merge=True,
             run=self.fake(calls, {("gh", "pr", "checks"): [none, none, (0, "")]}),
             echo=lambda *_: None, sleep=slept.append)
        self.assertEqual(len(slept), 2)
        self.assertEqual(rec["commits"][0]["state"], "merged")

    def test_no_checks_at_all_stops_for_a_human(self):
        self.write_cfg({"land": {"auto_merge": True, "checks_wait_s": 30}})
        b, rec = self.chain(["N-1"])
        calls = []
        land(rec, b, self.cfg(), self.root, self.repo, execute=True, merge=True,
             run=self.fake(calls, {("gh", "pr", "checks"): (1, "no checks reported on the 'x' branch")}),
             echo=lambda *_: None, sleep=lambda s: None)
        self.assertEqual(rec["commits"][0]["state"], "no-checks")
        self.assertFalse(any(c[:3] == ["gh", "pr", "merge"] for c in calls))


if __name__ == "__main__":
    unittest.main()
