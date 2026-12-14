import json
import subprocess
import sys
import time
import unittest
from pathlib import Path

from helpers import Sandbox, git
from gdr.audit import camel, find_duplicates, find_unlanded, format_report, name_variants, run_audit
from gdr.board import Board
from gdr.cli import main

PY = sys.executable


def stamp(ts):
    return time.strftime("%Y-%m-%dT%H:%M:%S%z", time.localtime(ts))


class AuditTests(Sandbox):
    def card(self, b, cid, state, files, **kw):
        c = {"id": cid, "title": cid, "kind": kw.pop("kind", "code"), "files": files, "route": {"tier": "fast"}, "state": state}
        c.update(kw)
        b.add(c)
        b.cards[cid]["state"] = state
        return c

    def commit(self, path, text):
        p = self.repo / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "add " + path)

    def test_name_variants_cover_path_stem_and_camel_case(self):
        self.assertEqual(camel("run_history"), "RunHistory")
        self.assertEqual(name_variants("src/core/run_history.gd"), {"src/core/run_history.gd", "run_history", "RunHistory"})

    def test_unwired_module_is_flagged_and_a_wired_one_is_not(self):
        self.commit("src/run_history.gd", "class_name RunHistory\n")
        self.commit("src/pattern_gen.gd", "class_name PatternGen\n")
        self.commit("src/registry.gd", "var g = PatternGen.new()\n")
        self.commit("tests/test_run_history.gd", "extends RunHistory\n")  # tests never count as users
        b = Board(self.root)
        self.card(b, "RUNHIST-1", "done", ["src/run_history.gd", "tests/test_run_history.gd"], new_files_only=True)
        self.card(b, "PATGEN-1", "done", ["src/pattern_gen.gd"], new_files_only=True)
        rep = run_audit(b, self.repo, self.cfg())
        self.assertEqual([(f["card"], f["file"]) for f in rep["unwired"]], [("RUNHIST-1", "src/run_history.gd")])

    def test_art_cards_are_checked_by_stem_in_data_files(self):
        self.commit("assets/hud_frame_l2.txt", "x")  # skipped suffix: not a subject
        (self.repo / "assets").mkdir(exist_ok=True)
        (self.repo / "assets" / "hud_frame_l2.png").write_bytes(b"\x89PNG")
        (self.repo / "assets" / "set_piece_a.png").write_bytes(b"\x89PNG")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "art")
        self.commit("data/art.tres", 'frame = "hud_frame_l2"\n')
        b = Board(self.root)
        self.card(b, "ART-HUD", "done", ["assets/hud_frame_l2.png", "assets/set_piece_a.png"], kind="art")
        rep = run_audit(b, self.repo, self.cfg())
        self.assertEqual([f["file"] for f in rep["unwired"]], ["assets/set_piece_a.png"])

    def test_a_done_card_whose_file_never_landed_is_reported(self):
        b = Board(self.root)
        self.card(b, "GHOST-1", "done", ["src/ghost_module.gd"], new_files_only=True)
        rep = run_audit(b, self.repo, self.cfg())
        self.assertIn("never landed", rep["unwired"][0]["why"])

    def test_ordinary_done_code_cards_are_not_audited(self):
        self.commit("src/plain_thing.gd", "x\n")
        b = Board(self.root)
        self.card(b, "CODE-1", "done", ["src/plain_thing.gd"])
        self.assertEqual(run_audit(b, self.repo, self.cfg())["unwired"], [])

    def test_verified_but_unlanded_uses_the_last_move_time(self):
        b = Board(self.root)
        now = time.time()
        old = self.card(b, "OLD-1", "verified", ["src/a.gd"])
        old["history"] = [{"at": stamp(now - 9 * 3600), "from": "review", "to": "verified", "note": ""}]
        fresh = self.card(b, "NEW-1", "verified", ["src/b.gd"])
        fresh["history"] = [{"at": stamp(now - 600), "from": "review", "to": "verified", "note": ""}]
        working = self.card(b, "RUN-1", "working", ["src/c.gd"])
        working["history"] = [{"at": stamp(now - 99 * 3600), "from": "ready", "to": "working", "note": ""}]
        rows = find_unlanded(b, {"stale_hours": 6}, now)
        self.assertEqual([(r["card"], r["state"]) for r in rows], [("OLD-1", "verified")])
        self.assertGreater(rows[0]["hours"], 8.9)

    def test_open_card_overlapping_unlanded_work_is_a_duplicate(self):
        b = Board(self.root)
        self.card(b, "HUD-L2", "verified", ["assets/hud_l2.png"])
        self.card(b, "HUD-L2B", "ready", ["assets/hud_l2.png", "assets/other.png"])
        self.card(b, "SOLO-1", "ready", ["assets/solo.png"])
        self.card(b, "MERGED-1", "done", ["assets/hud_l2.png"])
        rows = find_duplicates(b, self.cfg())
        self.assertEqual(rows, [{"card": "HUD-L2B", "overlaps": "HUD-L2", "files": ["assets/hud_l2.png"]}])

    def test_report_text_and_clean_report(self):
        self.assertEqual(format_report({"unwired": [], "unlanded": [], "duplicates": []}), ["audit: nothing found"])
        text = "\n".join(format_report({"unwired": [{"card": "A-1", "file": "x.gd", "why": "no other file refers to it"}],
                                        "unlanded": [{"card": "B-1", "state": "verified", "hours": 7.5}],
                                        "duplicates": [{"card": "C-1", "overlaps": "B-1", "files": ["y.png"]}]}))
        for word in ("UNWIRED", "UNLANDED", "DUPLICATE"):
            self.assertIn(word, text)

    def test_cli_audit_strict_exit_code_and_json(self):
        self.commit("src/lonely_module.gd", "class_name LonelyModule\n")
        b = Board(self.root)
        self.card(b, "LONE-1", "done", ["src/lonely_module.gd"], new_files_only=True)
        b.save()
        self.assertEqual(main(["audit"]), 0)
        self.assertEqual(main(["audit", "--strict"]), 1)
        out = subprocess.run([PY, str(Path(__file__).resolve().parents[1] / "bin" / "gdr"), "audit", "--json"],
                             capture_output=True, text=True, cwd=str(self.repo))
        self.assertEqual(json.loads(out.stdout)["unwired"][0]["card"], "LONE-1")


if __name__ == "__main__":
    unittest.main()
