import json
import unittest

from helpers import Sandbox
from gdr.cli import main


class CliTests(Sandbox):
    def test_manual_flow_end_to_end(self):
        self.assertEqual(main(["ticket", "new", "UI-1", "--title", "Score popup", "--kind", "ui",
                               "--files", "src/ui.txt", "--tests", "test_popup", "--state", "ready"]), 0)
        self.assertEqual(main(["brief", "UI-1"]), 0)
        self.assertEqual(main(["next"]), 0)
        board = json.loads((self.root / "board.json").read_text())
        self.assertEqual(board["cards"]["UI-1"]["state"], "working")
        patch = self.repo / "ui.patch"
        patch.write_text(self.make_patch("src/ui.txt", "popup\n"))
        self.assertEqual(main(["result", "UI-1", "--patch", str(patch)]), 0)
        self.assertEqual(main(["verify", "UI-1"]), 0)
        card = json.loads((self.root / "board.json").read_text())["cards"]["UI-1"]
        self.assertEqual(len(card["verified_patch_sha256"]), 64, "verify records the patch hash for chain to re-check")
        self.assertEqual(main(["chain", "build", "UI-1", "--name", "c1"]), 0)
        self.assertEqual(main(["land", "c1"]), 0)
        self.assertEqual(main(["board", "--md", str(self.repo / "board.md")]), 0)
        self.assertIn("landing", (self.repo / "board.md").read_text())

    def test_errors_are_clean(self):
        self.assertEqual(main(["move", "NOPE-1", "ready"]), 2)
        main(["ticket", "new", "A-1", "--title", "a", "--files", "src/a.txt", "--tests", "t"])
        self.assertEqual(main(["move", "A-1", "done"]), 2)

    def test_import_examples(self):
        import pathlib
        ex = pathlib.Path(__file__).resolve().parents[1] / "examples" / "roguelike-slice" / "tickets.json"
        self.assertEqual(main(["ticket", "add", str(ex)]), 0)
        self.assertEqual(main(["doctor"]), 0)


if __name__ == "__main__":
    unittest.main()
