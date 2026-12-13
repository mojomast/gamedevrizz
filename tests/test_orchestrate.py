import json
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

from helpers import PY, Sandbox
from gdr.adapters import HttpDispatcher, read_drop
from gdr.board import Board
from gdr.orchestrate import dispatch_card, pick_next, record_result, watch
from gdr.routing import decide
from gdr.tickets import make_ticket


class Base(Sandbox):
    def add(self, b, cid, kind="code", files=None, deps=None, state="ready", **kw):
        c = make_ticket({"id": cid, "title": cid, "kind": kind, "files": files or [f"src/{cid.lower()}.txt"],
                         "tests": ["t"], "deps": deps or [], "state": state, **kw}, self.cfg())
        return b.add(c)


class RollingDispatchTests(Base):
    def test_stagger_caps_and_leases(self):
        self.write_cfg({"stagger": 2, "global_cap": 4, "tiers": {
            "fast": {"adapter": "manual", "cap": 2, "quiet_ok_min": 25},
            "top": {"adapter": "manual", "cap": 1, "quiet_ok_min": 40}},
            "routing": {"code": "fast", "balance": "top"}, "ladder": ["fast", "top"], "adapters": {"manual": {"type": "manual"}}})
        cfg = self.cfg()
        b = Board(self.root)
        for i in range(4):
            self.add(b, f"C-{i}", priority=1)
        self.add(b, "B-1", kind="balance")
        self.add(b, "OVER", files=["src/c-0.txt"])
        self.add(b, "DEP", deps=["C-0"])
        picked, _ = pick_next(b, cfg)
        self.assertEqual(len(picked), 2, "stagger: never more than 2 per call")
        for c in picked:
            dispatch_card(b, c, cfg, self.root, self.repo)
        picked, skipped = pick_next(b, cfg)
        ids = [c["id"] for c in picked]
        self.assertEqual(ids, ["B-1"], "fast tier is at its cap of 2; only the top tier has room")
        reasons = dict(skipped)
        self.assertIn("lease overlap", reasons["OVER"])
        self.assertIn("deps", reasons["DEP"])
        dispatch_card(b, picked[0], cfg, self.root, self.repo)
        picked, _ = pick_next(b, cfg)
        self.assertEqual(picked, [], "everything left is capped, leased or waiting on deps")
        b.move("C-0", "review")
        b.move("C-0", "verified")
        cfg["global_cap"] = 2
        picked, _ = pick_next(b, cfg)
        self.assertEqual(picked, [], "global cap of 2 reached (C-1 and B-1 still working)")


class RetryLadderTests(Base):
    def fail(self, b, c, kind):
        cfg = self.cfg()
        dispatch_card(b, c, cfg, self.root, self.repo)
        return record_result(b, c, cfg, self.root, failure=kind, detail="x")

    def test_retry_then_escalate_then_stop(self):
        b = Board(self.root)
        c = self.add(b, "E-1")
        self.assertIn("RETRY on fast", self.fail(b, c, "infra"))
        self.assertEqual(c["route"]["tier"], "fast")
        self.assertIn("ESCALATED fast -> integrator", self.fail(b, c, "infra"))
        self.assertEqual(c["route"]["tier"], "integrator")
        self.assertEqual(c["state"], "ready")
        self.fail(b, c, "test")
        self.assertIn("ESCALATED integrator -> top", self.fail(b, c, "test"))
        self.fail(b, c, "test")
        self.assertIn("STOPPED", self.fail(b, c, "test"))
        self.assertEqual(c["state"], "input-required")
        notes = " ".join(h["note"] for h in c["history"])
        self.assertIn("ESCALATED", notes)

    def test_quota_stops_immediately(self):
        b = Board(self.root)
        c = self.add(b, "Q-1")
        self.assertIn("STOPPED", self.fail(b, c, "quota"))
        self.assertEqual(c["route"]["tier"], "fast", "a quota failure never reroutes")

    def test_art_has_no_automatic_escalation(self):
        b = Board(self.root)
        c = self.add(b, "ART-1", kind="art")
        self.fail(b, c, "test")
        self.assertIn("STOPPED", self.fail(b, c, "test"))


class AdapterTests(Base):
    def test_shell_adapter_end_to_end(self):
        script = self.repo / "fake_agent.py"
        script.write_text("import sys,pathlib\npathlib.Path(sys.argv[1]).write_text('diff --git a/x b/x\\n')\n")
        self.write_cfg({"adapters": {"cli": {"type": "shell", "command": f"{PY} {script} {{patch}}"}},
                        "tiers": {"fast": {"adapter": "cli", "cap": 2, "quiet_ok_min": 25}},
                        "routing": {}, "ladder": ["fast"]})
        cfg = self.cfg()
        b = Board(self.root)
        c = self.add(b, "S-1")
        dispatch_card(b, c, cfg, self.root, self.repo)
        for _ in range(100):
            if (self.root / c["attempts"][-1]["run_dir"] / "exit_code").exists():
                break
            time.sleep(0.05)
        lines = watch(b, cfg, self.root)
        self.assertIn("SUCCEEDED", lines[0])
        self.assertEqual(c["state"], "review")

    def test_shell_exit_codes_map_to_failure_kinds(self):
        d = self.root / "drop"
        d.mkdir()
        (d / "exit_code").write_text("75\n")
        self.assertEqual(read_drop(d)["failure"], "infra")
        (d / "exit_code").write_text("76\n")
        self.assertEqual(read_drop(d)["failure"], "quota")
        (d / "exit_code").write_text("0\n")
        self.assertEqual(read_drop(d)["failure"], "empty")

    def test_suspect_stuck_is_only_a_flag(self):
        b = Board(self.root)
        c = self.add(b, "M-1")
        cfg = self.cfg()
        dispatch_card(b, c, cfg, self.root, self.repo)
        lines = watch(b, cfg, self.root, now=time.time() + 3600)
        self.assertIn("SUSPECT_STUCK", lines[0])
        self.assertEqual(c["state"], "working", "the watcher never cancels or fails a quiet worker")

    def test_http_adapter(self):
        calls = []

        class H(BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                calls.append((body, self.headers.get("Authorization")))
                out = {"attempt_id": "att_1", "state": "running"} if body["op"] == "create" else \
                      {"state": "succeeded", "patch": "diff --git a/y b/y\n"}
                data = json.dumps(out).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *a):
                pass

        srv = HTTPServer(("localhost", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            import os
            os.environ["GDR_TEST_TOKEN"] = "t0ken"
            d = HttpDispatcher("svc", {"url": f"http://localhost:{srv.server_port}/", "token_env": "GDR_TEST_TOKEN"})
            run = self.root / "run"
            run.mkdir()
            att = d.dispatch({"id": "H-1", "route": {"model": "m"}}, "md", run)
            self.assertEqual(att["attempt_id"], "att_1")
            st = d.status(att, run)
            self.assertEqual(st["state"], "succeeded")
            self.assertTrue((run / "patch.diff").exists())
            self.assertEqual(calls[0][1], "Bearer t0ken")
        finally:
            srv.shutdown()

    def test_http_transport_blip_is_not_a_failure(self):
        d = HttpDispatcher("svc", {"url": "http://localhost:9/", "timeout_s": 2})
        run = self.root / "run2"
        run.mkdir()
        self.assertEqual(d.status({"attempt_id": "a"}, run)["state"], "unknown")


if __name__ == "__main__":
    unittest.main()
