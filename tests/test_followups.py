
"""Follow-up hardening: segment-aware leases, symlink retargets and mode changes, branch names,
gh failures, the verified-patch hash check and the Windows base environment."""
import json
import os
import shutil
import subprocess
import unittest
from pathlib import Path

from helpers import PY, Sandbox, git
from gdr.board import Board
from gdr.chain import ChainError, build_chain
from gdr.config import deep_merge
from gdr.land import GH_ERROR, branch_name, land, pr_state
from gdr.orchestrate import dispatch_card, record_result
from gdr.tickets import make_ticket
from gdr.util import scrubbed_env, sha256_file
from gdr.verify import glob_match, run_verify, scope_check, special_entries, worktree_modes

ROOT = Path(__file__).resolve().parents[1]
NO_PR = 'no pull requests found for branch "x"'


class GlobTests(unittest.TestCase):
    def test_star_and_question_mark_never_cross_a_slash(self):
        self.assertTrue(glob_match("src/a.txt", "src/*.txt"))
        self.assertFalse(glob_match("src/sub/evil.txt", "src/*.txt"))
        self.assertTrue(glob_match("src/a/b", "src/?/b"))
        self.assertFalse(glob_match("src/ab/b", "src/?/b"))
        self.assertFalse(glob_match("src/a.txt/extra", "src/*.txt"))

    def test_double_star_spans_directories(self):
        self.assertTrue(glob_match("src/x/y/z.gd", "src/**"))
        self.assertTrue(glob_match("c.gd", "**/c.gd"))
        self.assertTrue(glob_match("a/b/c.gd", "**/c.gd"))
        self.assertTrue(glob_match("src/a/b.gd", "src/**/b.gd"))
        self.assertTrue(glob_match("src/b.gd", "src/**/b.gd"))
        self.assertFalse(glob_match("src", "src/**"), "a trailing ** needs at least one path segment")
        self.assertFalse(glob_match("other/a.gd", "src/**"))

    def test_exact_paths_and_documented_examples_still_work(self):
        self.assertTrue(glob_match("src/[x].txt", "src/[x].txt"), "an exact path always matches itself")
        lease = ["assets/level1/bosses/cores/build.py", "assets/level1/bosses/cores/*.png", "data/bosses/*.tres"]
        for ok in ("assets/level1/bosses/cores/build.py", "assets/level1/bosses/cores/gate.png", "data/bosses/gate.tres"):
            self.assertTrue(scope_check([ok], lease)["ok"], ok)
        for bad in ("assets/level1/bosses/cores/sub/x.png", "data/bosses/sub/x.tres", "data/other.tres"):
            self.assertFalse(scope_check([bad], lease)["ok"], bad)

    def test_example_tickets_keep_their_leases_valid(self):
        for t in json.loads((ROOT / "examples" / "roguelike-slice" / "tickets.json").read_text()):
            for f in t["files"]:
                self.assertTrue(glob_match(f, f), f)


class Harness(Sandbox):
    def card(self, b, cid, files, kind="code"):
        c = b.add(make_ticket({"id": cid, "title": f"{cid} thing", "kind": kind, "files": files, "tests": ["t"], "state": "ready"}, self.cfg()))
        dispatch_card(b, c, self.cfg(), self.root, self.repo)
        return c

    def verify(self, b, c, patch_text):
        record_result(b, c, self.cfg(), self.root, patch_text=patch_text)
        return run_verify(c, self.root / c["patch"], self.cfg(), self.repo, self.root)

    def verified(self, b, cid, path, content):
        c = self.card(b, cid, [path])
        ev = self.verify(b, c, self.make_patch(path, content))
        self.assertEqual(ev["verdict"], "pass", ev["reasons"])
        dest = self.root / "patches" / f"{cid}.patch"
        dest.parent.mkdir(exist_ok=True)
        shutil.copyfile(self.root / c["patch"], dest)
        c["verified_patch"] = f"patches/{cid}.patch"
        c["verified_patch_sha256"] = ev["patch_sha256"]
        b.move(cid, "verified")
        return c


class LeaseGlobVerifyTests(Harness):
    def test_star_lease_does_not_admit_a_nested_file(self):
        b = Board(self.root)
        c = self.card(b, "G-1", ["src/*.txt"])
        ev = self.verify(b, c, self.make_patch("src/sub/evil.txt", "x\n"))
        self.assertEqual(ev["verdict"], "fail")
        self.assertIn("src/sub/evil.txt", ev["checks"]["scope"]["violations"])

    def test_star_lease_admits_a_direct_child(self):
        b = Board(self.root)
        c = self.card(b, "G-2", ["src/*.txt"])
        ev = self.verify(b, c, self.make_patch("src/fine.txt", "x\n"))
        self.assertEqual(ev["verdict"], "pass", ev["reasons"])


class SymlinkAndModeTests(Harness):
    def commit_symlink(self):
        os.symlink("core.txt", self.repo / "src" / "lnk")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "add a symlink")

    def retarget_patch(self):
        link = self.repo / "src" / "lnk"
        os.unlink(link)
        os.symlink("../check.py", link)
        diff = subprocess.run(["git", "diff", "HEAD", "--", "src/lnk"], cwd=str(self.repo), capture_output=True, text=True).stdout
        git(self.repo, "checkout", "--", "src/lnk")
        return diff

    def test_special_entries_sees_an_in_place_symlink_edit(self):
        diff = ("diff --git a/src/lnk b/src/lnk\nindex 1111111..2222222 120000\n--- a/src/lnk\n+++ b/src/lnk\n"
                "@@ -1 +1 @@\n-core.txt\n\\ No newline at end of file\n+../check.py\n\\ No newline at end of file\n")
        self.assertEqual(special_entries(diff), [{"path": "src/lnk", "kind": "symlink"}])
        plain = "diff --git a/src/a.txt b/src/a.txt\nindex 1111111..2222222 100644\n--- a/src/a.txt\n+++ b/src/a.txt\n"
        self.assertEqual(special_entries(plain), [])

    def test_retargeting_a_leased_symlink_fails_verify(self):
        self.commit_symlink()
        b = Board(self.root)
        c = self.card(b, "S-1", ["src/lnk"])
        ev = self.verify(b, c, self.retarget_patch())
        self.assertEqual(ev["verdict"], "fail")
        self.assertTrue(any("symlink" in r for r in ev["reasons"]), ev["reasons"])
        self.assertEqual(ev["checks"]["tests"], [], "tests never ran")

    def test_allow_symlinks_opts_in_and_the_disk_check_still_reports_it(self):
        self.commit_symlink()
        self.write_cfg({"verify": {"allow_symlinks": True}})
        b = Board(self.root)
        c = self.card(b, "S-2", ["src/lnk"])
        ev = self.verify(b, c, self.retarget_patch())
        self.assertEqual(ev["verdict"], "pass", ev["reasons"])
        self.assertEqual(ev["checks"]["special_entries_applied"], [{"path": "src/lnk", "kind": "symlink"}])

    def test_worktree_modes_reports_what_git_sees_on_disk(self):
        os.symlink("core.txt", self.repo / "src" / "newlink")
        git(self.repo, "add", "-A")
        modes = {m["path"]: m for m in worktree_modes(self.repo)}
        self.assertEqual(modes["src/newlink"]["new_mode"], "120000")

    @unittest.skipUnless(os.name == "posix", "needs a real executable bit")
    def test_mode_change_is_recorded_in_the_evidence(self):
        p = self.repo / "src" / "core.txt"
        p.chmod(0o755)
        diff = subprocess.run(["git", "diff", "HEAD", "--", "src/core.txt"], cwd=str(self.repo), capture_output=True, text=True).stdout
        p.chmod(0o644)
        self.assertIn("new mode 100755", diff)
        b = Board(self.root)
        c = self.card(b, "M-1", ["src/core.txt"])
        ev = self.verify(b, c, diff)
        self.assertEqual(ev["verdict"], "pass", ev["reasons"])
        self.assertEqual([(m["path"], m["old_mode"], m["new_mode"]) for m in ev["checks"]["mode_changes"]],
                         [("src/core.txt", "100644", "100755")])


class LandingFollowupTests(Harness):
    def fake(self, calls, view=None):
        def run(cmd, readonly=False):
            calls.append(cmd)
            if cmd[:3] == ["gh", "pr", "view"]:
                return view(cmd) if view else (1, NO_PR)
            return 0, ""
        return run

    def one_chain(self, name):
        b = Board(self.root)
        self.verified(b, "A-1", "src/a.txt", "a\n")
        return b, build_chain(b, ["A-1"], self.cfg(), self.repo, self.root, name=name)

    def test_branch_name_carries_the_commit_sha(self):
        c = {"id": "A-1", "title": "Add thing", "sha": "abcdef0123456789" * 2 + "abcdef01"}
        self.assertEqual(branch_name("gdr/", c), "gdr/a-1-add-thing-abcdef01")
        self.assertNotEqual(branch_name("gdr/", c), branch_name("gdr/", dict(c, sha="1234567890abcdef" * 2 + "12345678")))

    def test_rebuilt_chain_does_not_collide_with_a_closed_pr(self):
        b, rec1 = self.one_chain("r1")
        old = rec1["commits"][0]["sha"][:8]
        git(self.repo, "commit", "-q", "--allow-empty", "-m", "main moved")  # a rebuild on a newer base
        b.move("A-1", "verified", force=True)
        rec2 = build_chain(b, ["A-1"], self.cfg(), self.repo, self.root, name="r2")
        new = rec2["commits"][0]["sha"][:8]
        self.assertNotEqual(old, new)
        calls = []
        view = lambda cmd: (0, "CLOSED\n") if old in cmd[3] else (1, NO_PR)
        land(rec1, b, self.cfg(), self.root, self.repo, execute=True, run=self.fake(calls, view), echo=lambda *_: None)
        self.assertEqual(rec1["commits"][0]["state"], "closed", "the old chain still sees its closed PR")
        calls.clear()
        land(rec2, b, self.cfg(), self.root, self.repo, execute=True, run=self.fake(calls, view), echo=lambda *_: None)
        pushes = [c for c in calls if c[:2] == ["git", "push"]]
        self.assertEqual(len(pushes), 1)
        self.assertIn(new, " ".join(pushes[0]))
        self.assertTrue(any(c[:3] == ["gh", "pr", "create"] for c in calls))

    def test_pr_state_tells_no_pr_from_a_gh_failure(self):
        run = lambda out: (lambda cmd, readonly=False: out)
        self.assertEqual(pr_state(run((0, "OPEN\n")), "b"), "OPEN")
        self.assertIsNone(pr_state(run((1, NO_PR)), "b"))
        self.assertEqual(pr_state(run((1, "error connecting to api.github.com")), "b"), GH_ERROR)
        self.assertEqual(pr_state(run((1, "")), "b"), GH_ERROR)
        self.assertEqual(pr_state(run((0, "")), "b"), GH_ERROR)

    def test_a_gh_failure_stops_the_queue_before_anything_is_pushed(self):
        b, rec = self.one_chain("gh-fail")
        calls, out = [], []
        land(rec, b, self.cfg(), self.root, self.repo, execute=True,
             run=self.fake(calls, lambda cmd: (1, "error connecting to api.github.com")), echo=out.append)
        self.assertFalse(any(c[:2] == ["git", "push"] for c in calls))
        self.assertFalse(any(c[:3] == ["gh", "pr", "create"] for c in calls))
        self.assertIn("could not report the PR state", "\n".join(out))
        self.assertEqual(rec["commits"][0]["state"], "built")


class ChainPatchHashTests(Harness):
    def test_chain_refuses_a_patch_that_changed_since_verify(self):
        b = Board(self.root)
        c = self.verified(b, "H-1", "src/h.txt", "good\n")
        patch = self.root / c["verified_patch"]
        patch.write_text(patch.read_text().replace("good", "edited after verify"))
        with self.assertRaises(ChainError) as cm:
            build_chain(b, ["H-1"], self.cfg(), self.repo, self.root, name="tampered")
        self.assertIn("changed since verify", str(cm.exception))
        self.assertFalse((self.root / "worktrees" / "tampered").exists(), "refused before any worktree was made")
        self.assertEqual(b.get("H-1")["state"], "verified")

    def test_chain_refuses_when_no_hash_was_recorded(self):
        b = Board(self.root)
        c = self.card(b, "H-2", ["src/h2.txt"])
        record_result(b, c, self.cfg(), self.root, patch_text=self.make_patch("src/h2.txt", "x\n"))
        dest = self.root / "patches" / "H-2.patch"
        dest.parent.mkdir(exist_ok=True)
        shutil.copyfile(self.root / c["patch"], dest)
        c["verified_patch"] = "patches/H-2.patch"
        b.move("H-2", "review")
        b.move("H-2", "verified")
        with self.assertRaises(ChainError) as cm:
            build_chain(b, ["H-2"], self.cfg(), self.repo, self.root, name="nohash")
        self.assertIn("no patch_sha256", str(cm.exception))

    def test_the_evidence_hash_is_used_when_the_card_has_none(self):
        b = Board(self.root)
        c = self.verified(b, "H-3", "src/h3.txt", "x\n")
        del c["verified_patch_sha256"]
        rec = build_chain(b, ["H-3"], self.cfg(), self.repo, self.root, name="evidence")
        self.assertTrue(rec["ok"], rec)

    def test_matching_hash_builds(self):
        b = Board(self.root)
        c = self.verified(b, "H-4", "src/h4.txt", "x\n")
        self.assertEqual(c["verified_patch_sha256"], sha256_file(self.root / c["verified_patch"]))
        self.assertTrue(build_chain(b, ["H-4"], self.cfg(), self.repo, self.root, name="fine")["ok"])


class EnvFollowupTests(unittest.TestCase):
    SRC = {"PATH": "/bin", "PROGRAMFILES": "pf", "PROGRAMDATA": "pd", "HOMEDRIVE": "C:", "HOMEPATH": "/h",
           "GH_TOKEN": "t", "DISPLAY": ":0", "HTTPS_PROXY": "p", "GODOT": "/g", "GODOT_BIN": "b"}

    def test_windows_program_and_home_variables_are_in_the_base_environment(self):
        env = scrubbed_env(None, None, source=self.SRC)
        for k in ("PATH", "PROGRAMFILES", "PROGRAMDATA", "HOMEDRIVE", "HOMEPATH"):
            self.assertIn(k, env)
        for k in ("GH_TOKEN", "DISPLAY", "HTTPS_PROXY", "GODOT"):
            self.assertNotIn(k, env, "dropped unless listed")

    def test_display_and_proxies_pass_when_listed(self):
        env = scrubbed_env(["DISPLAY", "*_PROXY"], None, source=self.SRC)
        self.assertEqual((env["DISPLAY"], env["HTTPS_PROXY"]), (":0", "p"))
        self.assertNotIn("GH_TOKEN", env)

    def test_example_config_keeps_godot_and_its_glob(self):
        cfg = json.loads((ROOT / "templates" / "routing.example.json").read_text())
        self.assertEqual(cfg["verify"]["env_passthrough"], ["GODOT", "GODOT_*"])
        env = scrubbed_env(cfg["verify"]["env_passthrough"], None, source=self.SRC)
        self.assertEqual((env["GODOT"], env["GODOT_BIN"]), ("/g", "b"))
        self.assertNotIn("GH_TOKEN", env)


if __name__ == "__main__":
    unittest.main()
