"""Every relative link in the Markdown docs points at a file (and heading) that exists."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")
FENCE = re.compile(r"^\x60\x60\x60.*?^\x60\x60\x60", re.S | re.M)


def slug(heading):
    s = heading.strip().lower()
    s = re.sub(r"[\x60*_]", "", s)
    s = re.sub(r"[^\w\s-]", "", s)
    return re.sub(r"\s", "-", s)


def anchors(path):
    text = FENCE.sub("", path.read_text(encoding="utf-8"))
    return {slug(m.group(1)) for m in re.finditer(r"^#{1,6}\s+(.*)$", text, re.M)}


class DocLinkTests(unittest.TestCase):
    def test_relative_links_and_anchors_resolve(self):
        files = [ROOT / "README.md", ROOT / "CONTRIBUTING.md", ROOT / "AGENTS.md", ROOT / "CHANGELOG.md"]
        files += sorted((ROOT / "docs").glob("*.md")) + sorted((ROOT / "templates").glob("*.md"))
        files += sorted((ROOT / "examples").rglob("*.md"))
        bad = []
        for f in files:
            text = FENCE.sub("", f.read_text(encoding="utf-8"))
            for target in LINK.findall(text):
                if re.match(r"^[a-z]+:", target):
                    continue
                path, _, frag = target.partition("#")
                dest = f if not path else (f.parent / path).resolve()
                if not dest.exists():
                    bad.append(f"{f.relative_to(ROOT)} -> {target} (missing file)")
                elif frag and dest.suffix == ".md" and frag not in anchors(dest):
                    bad.append(f"{f.relative_to(ROOT)} -> {target} (no such heading)")
        self.assertEqual(bad, [])

    def test_phase_guides_and_templates_exist(self):
        for rel in ("docs/00-ideation.md", "docs/01-planning.md", "docs/assets.md", "docs/lessons.md",
                    "templates/concept-brief.md", "templates/engine-decision-matrix.md",
                    "templates/constraints-checklist.md", "templates/style-audition.md",
                    "templates/asset-contract.md", "templates/backlog.md", "templates/architecture-outline.md"):
            self.assertTrue((ROOT / rel).is_file(), rel)


if __name__ == "__main__":
    unittest.main()
