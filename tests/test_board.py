import unittest

from helpers import Sandbox
from gdr.board import Board, BoardError, norm_id


class BoardTests(Sandbox):
    def test_add_move_persist(self):
        b = Board(self.root)
        b.add({"id": "enm-1", "title": "Enemy", "route": {"tier": "fast"}})
        b.move("ENM-1", "ready")
        b.save()
        b2 = Board(self.root)
        c = b2.get("enm-1")
        self.assertEqual(c["state"], "ready")
        self.assertEqual([h["to"] for h in c["history"]], ["backlog", "ready"])

    def test_illegal_transition_needs_force(self):
        b = Board(self.root)
        b.add({"id": "X-1", "title": "x", "route": {"tier": "fast"}})
        with self.assertRaises(BoardError):
            b.move("X-1", "done")
        b.move("X-1", "done", note="human closed it", force=True)
        self.assertTrue(b.get("X-1")["history"][-1]["forced"])

    def test_bad_ids_rejected(self):
        for bad in ("", "../x", "a b", "x" * 80):
            with self.assertRaises(BoardError):
                norm_id(bad)
        self.assertEqual(norm_id("wire-15"), "WIRE-15")

    def test_markdown_export_groups_by_state(self):
        b = Board(self.root)
        b.add({"id": "A-1", "title": "a | b", "kind": "code", "route": {"tier": "fast"}})
        md = b.to_markdown()
        self.assertIn("## backlog (1)", md)
        self.assertIn("a / b", md)


if __name__ == "__main__":
    unittest.main()
