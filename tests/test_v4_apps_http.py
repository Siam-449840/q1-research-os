"""Real HTTP loopback route tests covering Studio, Hermes, and Maintainer (Phase G)."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_rosctl import ProjectCase, rosctl  # noqa: E402

rosapps = rosctl.rosapps
rosstudio = rosctl.rosstudio
roshermes = rosctl.roshermes


def _req(url: str, token: str = "", body=None, headers=None):
    hdrs = dict(headers or {})
    if token:
        hdrs["X-Ros-Token"] = token
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        hdrs["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=hdrs, method="POST" if body is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            raw = resp.read().decode("utf-8")
            try:
                return resp.status, json.loads(raw)
            except ValueError:
                return resp.status, raw
    except urllib.error.HTTPError as err:
        try:
            raw = err.read().decode("utf-8")
        finally:
            err.close()
        try:
            return err.code, json.loads(raw)
        except ValueError:
            return err.code, raw


class TestV4AppsHttpRoutes(ProjectCase):
    def setUp(self):
        super().setUp()
        self.xdg = tempfile.TemporaryDirectory()
        self.env_patch = mock.patch.dict(
            os.environ,
            {"XDG_DATA_HOME": self.xdg.name, "XDG_CONFIG_HOME": self.xdg.name},
        )
        self.env_patch.start()
        # Pin platform for terminal_script() so headless Linux CI runners without gnome-terminal/xterm stay deterministic.
        self.plat_patch = mock.patch.object(rosstudio, "platform_name", return_value="mac")
        self.plat_patch.start()

    def tearDown(self):
        self.plat_patch.stop()
        self.env_patch.stop()
        self.xdg.cleanup()
        super().tearDown()

    def _start(self, app_name: str, routes: dict):
        srv = rosapps.AppServer(0, app_name, routes)
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        return srv, f"http://127.0.0.1:{srv.server_address[1]}"

    def test_studio_all_core_and_v4_routes_over_http(self):
        launched = []
        studio = rosstudio.Studio(rosctl, self.proj, launcher=launched.append)
        srv, base = self._start("studio", studio.routes())
        try:
            tok = srv.token
            # Unauthenticated API request must fail with 403
            code, _ = _req(f"{base}/api/overview")
            self.assertEqual(code, 403)
            # Foreign Host header (DNS rebinding) must fail with 403
            code_h, _ = _req(f"{base}/api/overview", token=tok, headers={"Host": "evil.example"})
            self.assertEqual(code_h, 403)

            # Static index & assets
            code, html = _req(f"{base}/?token={tok}")
            self.assertEqual(code, 200)
            self.assertIn('role="main"', html)
            code, js = _req(f"{base}/studio.js")
            self.assertEqual(code, 200)
            self.assertIn("hl_title", js)

            # Core GET routes
            for path in (
                "/api/overview", "/api/status", "/api/stage?id=human_review", "/api/next",
                "/api/reader", "/api/runs", "/api/approvals", "/api/catalog", "/api/guide",
                "/api/jobs", "/api/agents", "/api/projects", "/api/settings", "/api/tools",
                "/api/hermes/learning", "/api/human-review",
            ):
                code, data = _req(f"{base}{path}", token=tok)
                self.assertEqual(code, 200, f"GET {path} failed: {data}")

            # Verify overview exposes all 13 stages incl. human_review
            _, ov = _req(f"{base}/api/overview", token=tok)
            self.assertEqual(len(ov["stages"]), 13)
            self.assertIn("human_review", [s["id"] for s in ov["stages"]])

            # v4 Hermes learning routes via Studio HTTP
            for _ in range(2):
                code, d = _req(f"{base}/api/hermes/learn", token=tok, body={
                    "guidance": "Always report units in axis labels", "stage": "figures",
                    "pattern": r"unitless_bad", "kind": "lint",
                })
                self.assertEqual(code, 200, d)
            code, props = _req(f"{base}/api/hermes/propose", token=tok, body={"min_repeats": 2})
            self.assertEqual(code, 200)
            self.assertEqual(len(props["proposals"]), 1)
            rid = props["proposals"][0]["id"]

            # Reject & pin are human-only: Studio opens secure terminal, never mutates rules over HTTP
            code, sw_rej = _req(f"{base}/api/secure-window", token=tok, body={"action": "hermes-reject-rule", "values": {"rule_id": rid}})
            self.assertEqual(code, 200, sw_rej)
            code, sw_pin = _req(f"{base}/api/secure-window", token=tok, body={"action": "hermes-pin-rules", "values": {}})
            self.assertEqual(code, 200, sw_pin)

            # Non-object JSON body returns 400 cleanly (never 500)
            code_bad, _ = _req(f"{base}/api/hermes/propose", token=tok, body=["not-a-dict"])
            self.assertEqual(code_bad, 400)

            # Unmigrated v2 project returns 200 needs_migration instead of crashing the HTTP thread
            st_path = self.proj / ".ros/state.json"
            orig_st = st_path.read_text(encoding="utf-8")
            st_path.write_text(json.dumps({"version": 2, "domain": "agriculture", "passed": {}}), encoding="utf-8")
            try:
                code_mig, mig_ov = _req(f"{base}/api/overview", token=tok)
                self.assertEqual(code_mig, 200, mig_ov)
                self.assertTrue(mig_ov.get("needs_migration"))
            finally:
                st_path.write_text(orig_st, encoding="utf-8")

            # Human-only sign-off opens secure terminal launcher (never approves in HTTP)
            code, sw = _req(f"{base}/api/secure-window", token=tok, body={"action": "human-review-sign-off", "values": {}})
            self.assertEqual(code, 200, sw)
            self.assertEqual(len(launched), 3)
        finally:
            srv.shutdown()
            srv.server_close()

    def test_hermes_and_maintainer_all_routes_over_http(self):
        # 1) Hermes app HTTP routes (friction outbox + v4 local learning)
        srv_h, base_h = self._start("hermes", rosctl.hermes_routes())
        try:
            tok = srv_h.token
            code, html = _req(f"{base_h}/?token={tok}")
            self.assertEqual(code, 200)
            self.assertIn("Hermes Local Learning", html)
            code, st = _req(f"{base_h}/api/state", token=tok)
            self.assertEqual(code, 200)
            self.assertFalse(st["enabled"])
            code, prev = _req(f"{base_h}/api/preview", token=tok, body={"command": "rosctl gate figures", "message": "failed [C121]"})
            self.assertEqual(code, 200)
            self.assertIn("bundle", prev)
            code, hl = _req(f"{base_h}/api/learning", token=tok)
            self.assertEqual(code, 200)
            self.assertIn("lessons", hl)
            for _ in range(2):
                code, lr = _req(f"{base_h}/api/learn", token=tok, body={"guidance": "Avoid repeated captions", "stage": "manuscript"})
                self.assertEqual(code, 200, lr)
            code, pr = _req(f"{base_h}/api/propose", token=tok, body={"min_repeats": 2})
            self.assertEqual(code, 200)
            self.assertEqual(len(pr["proposals"]), 1)
        finally:
            srv_h.shutdown()
            srv_h.server_close()

        # 2) Maintainer app HTTP routes (clusters, triage, regression stub)
        inbox = Path(self.xdg.name) / "inbox"
        inbox.mkdir(parents=True, exist_ok=True)
        b = rosapps.make_bundle(version=rosctl.VERSION, stage="figures", command="rosctl gate figures", message="overlap [C121]")
        (inbox / f"b1_{b['id']}.json").write_text(rosapps.bundle_bytes(b), encoding="utf-8")
        srv_m, base_m = self._start("maintainer", rosctl.maintainer_routes(inbox))
        try:
            tok = srv_m.token
            code, html = _req(f"{base_m}/?token={tok}")
            self.assertEqual(code, 200)
            self.assertIn('id="search"', html)
            code, cl = _req(f"{base_m}/api/clusters", token=tok)
            self.assertEqual(code, 200)
            self.assertEqual(len(cl["clusters"]), 1)
            sig = cl["clusters"][0]["signature"]
            code, tr = _req(f"{base_m}/api/triage", token=tok, body={"signature": sig, "status": "accepted", "note": "triaged"})
            self.assertEqual(code, 200, tr)
            code, st = _req(f"{base_m}/api/stub?sig={sig}", token=tok)
            self.assertEqual(code, 200)
            self.assertIn("ProjectCase", st["stub"])
        finally:
            srv_m.shutdown()
            srv_m.server_close()


if __name__ == "__main__":
    unittest.main()
