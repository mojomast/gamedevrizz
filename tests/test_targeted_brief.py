import unittest

from helpers import Sandbox
from gdr.brief import brief_json, render_markdown, test_rule
from gdr.config import DEFAULT_CONFIG, deep_merge
from gdr.tickets import make_ticket


class TargetedTestsBriefTests(Sandbox):
    def card(self, cfg, **kw):
        fields = {"id": "T-1", "title": "t", "files": ["src/a.txt"], "tests": ["test_a"]}
        fields.update(kw)
        return make_ticket(fields, cfg)

    def test_default_brief_keeps_full_suites_out_of_the_sandbox(self):
        cfg = deep_merge(DEFAULT_CONFIG, {"verify": {"test_commands": ["run-the-whole-suite"]}})
        md = render_markdown(self.card(cfg), cfg)
        self.assertIn("Do NOT run the whole test suite", md)
        self.assertIn("Finish inside 60 minutes", md)
        self.assertNotIn("AND the whole suite pass", md)
        self.assertNotIn("run-the-whole-suite", md)  # the full-suite command is not offered to workers
        self.assertIn("job of the chain build", md.replace("The full suite is the chain build's and CI's", "job of the chain build"))
        self.assertEqual(brief_json(self.card(cfg), cfg)["commands"], [])
        self.assertEqual(brief_json(self.card(cfg), cfg)["budget"]["timeout_s"], 3600)

    def test_always_run_checks_and_timeout_come_from_config(self):
        cfg = deep_merge(DEFAULT_CONFIG, {"brief": {"always_run": ["asset-contract tests"], "worker_timeout_min": 45}})
        rule = test_rule(cfg)
        self.assertIn("asset-contract tests", rule)
        self.assertIn("45 minutes", rule)
        self.assertEqual(brief_json(self.card(cfg), cfg)["budget"]["timeout_s"], 2700)

    def test_a_ticket_can_still_name_its_own_targeted_command(self):
        cfg = DEFAULT_CONFIG
        card = self.card(cfg, commands=["run-tests --only test_a"])
        self.assertEqual(brief_json(card, cfg)["commands"], ["run-tests --only test_a"])

    def test_suite_mode_restores_the_old_rule_and_commands(self):
        cfg = deep_merge(DEFAULT_CONFIG, {"brief": {"worker_tests": "suite"}, "verify": {"test_commands": ["run-the-whole-suite"]}})
        md = render_markdown(self.card(cfg), cfg)
        self.assertIn("AND the whole suite pass", md)
        self.assertIn("the whole suite has no new failures against source_rev", md)
        self.assertIn("run-the-whole-suite", md)

    def test_blocking_test_rule_asks_for_the_exact_assertion(self):
        md = render_markdown(self.card(DEFAULT_CONFIG), DEFAULT_CONFIG)
        self.assertIn("quote the exact assertion", md)


if __name__ == "__main__":
    unittest.main()
