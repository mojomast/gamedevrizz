import unittest

from helpers import Sandbox, git
from gdr.board import Board
from gdr.chain import build_chain
from gdr.land import land
from gdr.orchestrate import dispatch_card, record_result
from gdr.tickets import make_ticket
from gdr.verify import patch_files, run_verify, scan_private, scope_check

IP = "192." + "168.4.20"  # built at runtime so the repo never contains a literal private address
TAILNET = "box.example" + ".ts" + ".net"


class ScanTests(unittest.TestCase):
    def test_patch_files_and_scope(self):
        diff = "diff --git a/src/a.gd b/src/a.gd\n+++ b/src/a.gd\n+x\ndiff --git a/tests/t.gd b/tests/t.gd\n"
        self.assertEqual(patch_files(diff), ["src/a.gd", "tests/t.gd"])
        s = scope_check(["src/a.gd", "tests/t.gd", "src/other.gd"], ["src/a.gd", "src/*.txt"], ["tests/t.gd"])
        self.assertFalse(s["ok"])
        self.assertEqual(s["tampered_tests"], ["tests/t.gd"])
        self.assertEqual(s["violations"], ["src/other.gd"])
        self.assertTrue(scope_check(["src/b.txt"], ["src/*.txt"])["ok"])

    def test_private_scan_added_lines_only(self):
        diff = f"+host = '{IP}'\n-old = '{IP}'\n+url = 'http://{TAILNET}'\n+ok = '8.8.8.8'\n"
        hits = scan_private(diff)
        self.assertEqual(sorted(h["pattern"] for h in hits), ["mesh-vpn-host", "private-ip-192"])
        self.assertEqual([h["line"] for h in hits], [1, 3])


class VerifyChainLandTests(Sandbox):
    def ticket(self, b, cid, path):
        c = b.add(make_ticket({"id": cid, "title": f"add {path}", "files": [path], "tests": ["check"], "state": "ready"}, self.cfg()))
        dispatch_card(b, c, self.cfg(), self.root, self.repo)
        return c

    def verified(self, b, cid, path, content):
        c = self.ticket(b, cid, path)
        record_result(b, c, self.cfg(), self.root, patch_text=self.make_patch(path, content))
        ev = run_verify(c, self.root / c["patch"], self.cfg(), self.repo, self.root)
        self.assertEqual(ev["verdict"], "pass", ev["reasons"])
        dest = self.root / "patches" / f"{c['id']}.patch"
        dest.parent.mkdir(exist_ok=True)
        dest.write_text((self.root / c["patch"]).read_text())
        c["verified_patch"] = f"patches/{c['id']}.patch"
        b.move(c["id"], "verified")
        return c

    def test_verify_pass_and_failures(self):
        b = Board(self.root)
        self.verified(b, "OK-1", "src/new.txt", "fine\n")
        c = self.ticket(b, "BAD-1", "src/bad.txt")
        record_result(b, c, self.cfg(), self.root, patch_text=self.make_patch("src/bad.txt", "BROKEN\n"))
        ev = run_verify(c, self.root / c["patch"], self.cfg(), self.repo, self.root)
        self.assertEqual(ev["verdict"], "fail")
        self.assertTrue(any("test command failed" in r for r in ev["reasons"]))
        c2 = self.ticket(b, "SCOPE-1", "src/mine.txt")
        record_result(b, c2, self.cfg(), self.root, patch_text=self.make_patch("src/core.txt", "edited\n"))
        ev = run_verify(c2, self.root / c2["patch"], self.cfg(), self.repo, self.root)
        self.assertTrue(any("out of scope" in r for r in ev["reasons"]))
        c3 = self.ticket(b, "LEAK-1", "src/leak.txt")
        record_result(b, c3, self.cfg(), self.root, patch_text=self.make_patch("src/leak.txt", f"server {IP}\n"))
        ev = run_verify(c3, self.root / c3["patch"], self.cfg(), self.repo, self.root)
        self.assertTrue(any("private-address" in r for r in ev["reasons"]))
        self.assertEqual(git(self.repo, "worktree", "list").count("\n"), 0, "verify worktrees are removed")

    def test_required_gitleaks_missing_fails(self):
        self.write_cfg({"verify": {"require_gitleaks": True}})
        b = Board(self.root)
        c = self.ticket(b, "GL-1", "src/gl.txt")
        record_result(b, c, self.cfg(), self.root, patch_text=self.make_patch("src/gl.txt", "x\n"))
        ev = run_verify(c, self.root / c["patch"], self.cfg(), self.repo, self.root)
        self.assertIn("gitleaks is required but not installed", ev["reasons"])

    def test_art_needs_eyes(self):
        b = Board(self.root)
        c = b.add(make_ticket({"id": "ART-1", "title": "sheet", "kind": "art", "files": ["src/art.txt"], "tests": ["t"], "state": "ready"}, self.cfg()))
        dispatch_card(b, c, self.cfg(), self.root, self.repo)
        record_result(b, c, self.cfg(), self.root, patch_text=self.make_patch("src/art.txt", "png\n"))
        ev = run_verify(c, self.root / c["patch"], self.cfg(), self.repo, self.root)
        self.assertTrue(ev["needs_eyes"])

    def test_chain_and_dry_run_landing(self):
        b = Board(self.root)
        self.verified(b, "A-1", "src/a.txt", "a\n")
        self.verified(b, "B-1", "src/b.txt", "b\n")
        rec = build_chain(b, ["A-1", "B-1"], self.cfg(), self.repo, self.root, name="c1")
        self.assertTrue(rec["ok"], rec)
        self.assertEqual([c["id"] for c in rec["commits"]], ["A-1", "B-1"])
        self.assertEqual(b.get("A-1")["state"], "landing")
        log = git(self.repo, "log", "--format=%s", rec["commits"][-1]["sha"])
        self.assertEqual(log.splitlines()[:2], ["B-1: add src/b.txt", "A-1: add src/a.txt"])
        out = []
        land(rec, b, self.cfg(), self.root, self.repo, execute=False, echo=out.append)
        text = "\n".join(out)
        self.assertIn("git push origin", text)
        self.assertNotIn("--force", text)
        self.assertIn("gh pr create", text)
        self.assertIn("a human merges it", text)
        self.assertEqual(text.count("gh pr create"), 1, "one PR at a time")

    def test_chain_conflict_is_reported(self):
        b = Board(self.root)
        self.verified(b, "A-1", "src/a.txt", "a\n")
        self.verified(b, "A-2", "src/a.txt", "other\n")
        rec = build_chain(b, ["A-1", "A-2"], self.cfg(), self.repo, self.root, name="c2", skip_conflicts=True)
        self.assertEqual([d["id"] for d in rec["dropped"]], ["A-2"])
        self.assertEqual(b.get("A-2")["state"], "verified")

    def test_land_merges_only_with_policy_and_flag(self):
        b = Board(self.root)
        self.verified(b, "A-1", "src/a.txt", "a\n")
        rec = build_chain(b, ["A-1"], self.cfg(), self.repo, self.root, name="c3")
        calls = []

        def fake(cmd, readonly=False):
            calls.append(cmd)
            if cmd[:3] == ["gh", "pr", "view"]:
                return 1, 'no pull requests found for branch "x"'
            return 0, ""

        land(rec, b, self.cfg(), self.root, self.repo, execute=True, merge=True, run=fake, echo=lambda *_: None)
        self.assertFalse(any(c[:3] == ["gh", "pr", "merge"] for c in calls), "auto_merge is off by default")
        self.write_cfg({"land": {"auto_merge": True}})
        rec["commits"][0]["state"] = "built"
        calls.clear()
        land(rec, b, self.cfg(), self.root, self.repo, execute=True, merge=True, run=fake, echo=lambda *_: None)
        self.assertTrue(any(c[:3] == ["gh", "pr", "merge"] for c in calls))
        self.assertEqual(b.get("A-1")["state"], "done")


if __name__ == "__main__":
    unittest.main()
