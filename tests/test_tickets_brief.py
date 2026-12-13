import unittest

from helpers import Sandbox
from gdr.brief import brief_json, render_markdown
from gdr.tickets import make_ticket


class TicketTests(Sandbox):
    def t(self, **kw):
        base = {"id": "runhist-1", "title": "Run history log", "kind": "code",
                "files": ["src/core/run_history.gd", "tests/core/test_run_history.gd"],
                "tests": ["test_ring_buffer_drops_oldest"], "new_files_only": True}
        base.update(kw)
        return make_ticket(base, self.cfg())

    def test_routing_by_kind(self):
        self.assertEqual(self.t()["route"]["tier"], "fast")
        self.assertEqual(self.t(kind="wiring")["route"]["tier"], "integrator")
        self.assertEqual(self.t(kind="balance")["route"]["tier"], "top")
        self.assertEqual(self.t(kind="art")["route"]["tier"], "art")
        self.assertEqual(self.t(kind="never-seen")["route"]["tier"], "fast")

    def test_progress_note_joins_the_lease(self):
        self.assertIn("docs/progress/RUNHIST-1.md", self.t()["files"])

    def test_validation(self):
        with self.assertRaises(ValueError):
            self.t(files=[])
        with self.assertRaises(ValueError):
            self.t(files=["/etc/passwd"])
        with self.assertRaises(ValueError):
            self.t(files=["../outside.gd"])
        with self.assertRaises(ValueError):
            self.t(tests=[], acceptance=[])
        with self.assertRaises(ValueError):
            self.t(bogus_field=1)

    def test_brief_sections_in_order(self):
        md = render_markdown(self.t(), self.cfg(), "abc123")
        order = ["## HARD RULES", "## READ FIRST", "## PROBLEM", "## SPEC", "## ASSIGNED FILES", "## ACCEPTANCE", "## DONE"]
        idx = [md.index(s) for s in order]
        self.assertEqual(idx, sorted(idx))
        self.assertIn("NEW FILES ONLY", md)
        self.assertIn("source_rev: abc123", md)
        self.assertIn("test_ring_buffer_drops_oldest", md)

    def test_brief_json_shape(self):
        b = brief_json(self.t(), self.cfg(), "abc123")
        for k in ("id", "route", "source_rev", "assigned_files", "acceptance", "commands", "budget", "objective"):
            self.assertIn(k, b)
        self.assertEqual(b["route"]["tier"], "fast")


if __name__ == "__main__":
    unittest.main()
