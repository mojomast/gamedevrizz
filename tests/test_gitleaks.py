import random
import shutil
import string
import unittest

from helpers import Sandbox
from gdr.verify import gitleaks_scan

GL = shutil.which("gitleaks")


@unittest.skipUnless(GL, "gitleaks not installed")
class GitleaksTests(Sandbox):
    def test_fake_token_in_patch_fails(self):
        # A random token-shaped string built at runtime, so this repo never holds one.
        tok = "gh" + "p_" + "".join(random.choice(string.ascii_letters + string.digits) for _ in range(36))
        p = self.root / "leak.patch"
        p.write_text(f"diff --git a/a.py b/a.py\n+++ b/a.py\n+TOKEN = '{tok}'\n")
        self.assertEqual(gitleaks_scan(p, {"verify": {"gitleaks": GL}}), "fail")
        p.write_text("diff --git a/a.py b/a.py\n+++ b/a.py\n+x = 1\n")
        self.assertEqual(gitleaks_scan(p, {"verify": {"gitleaks": GL}}), "pass")


if __name__ == "__main__":
    unittest.main()
