import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from gdr.config import DEFAULT_CONFIG, deep_merge  # noqa: E402
from gdr.util import save_json  # noqa: E402

PY = sys.executable


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=str(cwd), check=True, capture_output=True, text=True).stdout.strip()


class Sandbox(unittest.TestCase):
    """A temp game repo with a .gdr dir and one passing test command."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name) / "game"
        self.repo.mkdir()
        git(self.repo, "init", "-q", "-b", "main")
        git(self.repo, "config", "user.name", "Test")
        git(self.repo, "config", "user.email", "test@example.invalid")
        (self.repo / "src").mkdir()
        (self.repo / "src" / "core.txt").write_text("core\n")
        (self.repo / "check.py").write_text(
            "import pathlib,sys\n"
            "bad=[p for p in pathlib.Path('src').glob('*.txt') if 'BROKEN' in p.read_text()]\n"
            "sys.exit(1 if bad else 0)\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "base")
        self.root = self.repo / ".gdr"
        self.root.mkdir()
        self.cfg_over = {
            "base": "HEAD",
            "min_free_gb": 0,
            "verify": {"test_commands": [f"{PY} check.py"], "gitleaks": "gitleaks-not-installed-here"},
        }
        self.write_cfg()
        save_json(self.root / "board.json", {"version": 1, "cards": {}})
        self.old = os.getcwd()
        os.chdir(self.repo)

    def tearDown(self):
        os.chdir(self.old)
        self.tmp.cleanup()

    def write_cfg(self, extra=None):
        save_json(self.root / "config.json", deep_merge(self.cfg_over, extra or {}))

    def cfg(self):
        from gdr.config import load_config
        return load_config(self.root)

    def make_patch(self, path, content, new=True):
        """Return a git diff that creates or edits path."""
        p = self.repo / path
        p.parent.mkdir(parents=True, exist_ok=True)
        existed = p.exists()
        old = p.read_text() if existed else None
        p.write_text(content)
        git(self.repo, "add", "-N", path) if not existed else None
        diff = subprocess.run(["git", "diff", "HEAD", "--", path], cwd=str(self.repo), capture_output=True, text=True).stdout
        if existed:
            p.write_text(old)
        else:
            git(self.repo, "rm", "-q", "--cached", path)
            p.unlink()
        return diff
