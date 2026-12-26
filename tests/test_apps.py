"""The three local apps: Studio, Hermes and Maintainer (bin/rosapps.py).

Safety properties from the owner's brief (2026-12-05) are tested here: local-only server with a token and a Host
check, no approval endpoint, Hermes off by default, a whitelist-only bundle, a scrubber corpus, preview before save.
"""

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
from test_rosctl import ProjectCase, quiet, rosctl  # noqa: E402

rosapps = rosctl.rosapps

# Each line holds one secret or personal item; none may survive the scrubber.
SCRUB_CORPUS = [
    ("EMAIL", "contact jane.doe+lab@uni-example.ac.bd for access"),
    ("API_KEY", "ANTHROPIC key sk-ant-api03-AbCdEfGhIjKlMnOpQrStUvWx was rejected"),
    ("API_KEY", "push failed with ghp_A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6Q7r8"),
    ("API_KEY", "AWS AKIAIOSFODNN7EXAMPLE leaked"),
    ("SECRET_ASSIGNMENT", "OPENALEX_API_KEY=hunter2secret in env"),
    ("BEARER", "Authorization: Bearer eyJhbGciOiJIUzI1NiJ9.payload.sig"),
    ("HOME_PATH", "File /Users/rahim/research/p2/manuscript.md not found"),
    ("HOME_PATH", "File /home/karim/papers/x.csv not found"),
    ("HOME_PATH", r"File C:\Users\Nasrin\Documents\paper.docx not found"),
    ("URL_CREDENTIALS", "git clone https://user:p4ssw0rd@github.com/x/y failed"),
    ("IP", "proxy 192.168.10.24 refused"),
    ("QUOTED_TEXT", "consensus claim: 'Our unpublished maize yields fell by 31% in Rajshahi'"),
    ("PRIVATE_KEY", "-----BEGIN RSA PRIVATE KEY-----\nMIIEow\n-----END RSA PRIVATE KEY-----"),
]
LEAKS = ["jane.doe", "sk-ant-api03", "ghp_A1b2", "AKIAIOSFODNN7", "hunter2", "eyJhbGci", "rahim", "karim", "Nasrin",
         "p4ssw0rd", "192.168.10.24", "unpublished maize", "MIIEow"]


class TestScrubber(unittest.TestCase):
    def test_scrubber_corpus_leaves_nothing_sensitive(self):
        for kind, line in SCRUB_CORPUS:
            out = rosapps.scrub(line)
            self.assertIn(f"<{kind}>", out, (kind, out))
        joined = rosapps.scrub("\n".join(line for _, line in SCRUB_CORPUS))
        for leak in LEAKS:
            self.assertNotIn(leak, joined)

    def test_high_entropy_tokens_go_but_commit_hashes_stay(self):
        out = rosapps.scrub("token Zx8Qp2Lm9Rt4Vn7Bc1Kd6Hs3Jf5Gw0Ya8Ue2Io token and commit "
                            "c7be8b3f1e2d4c5b6a7980112233445566778899")
        self.assertIn("c7be8b3f1e2d4c5b6a7980112233445566778899", out)
        self.assertNotIn("Zx8Qp2Lm9Rt4Vn7Bc1Kd6Hs3Jf5Gw0Ya8Ue2Io", out)

    def test_codes_and_plain_words_survive(self):
        out = rosapps.scrub("[figures] internal IDs drawn in the figure [C109,C113]")
        self.assertEqual(out, "[figures] internal IDs drawn in the figure [C109,C113]")


class TestBundle(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.env = {"XDG_CONFIG_HOME": self.tmp.name, "HOME": self.tmp.name}

    def tearDown(self):
        self.tmp.cleanup()

    def bundle(self):
        return rosapps.make_bundle(version="1.6.0", stage="manuscript", command="rosctl gate manuscript",
                                   message="manuscript/manuscript.md:13 'pre-registered' but no registry entry [C110]")

    def test_bundle_has_only_whitelisted_fields_and_no_location_or_quote(self):
        b = self.bundle()
        self.assertEqual(list(b), list(rosapps.BUNDLE_FIELDS))
        self.assertEqual(b["codes"], ["C110"])
        self.assertNotIn("manuscript.md:13", b["message"])
        self.assertNotIn("pre-registered", b["message"])

    def test_hermes_is_off_by_default_and_save_refuses(self):
        self.assertFalse(rosapps.hermes_enabled(self.env))
        with self.assertRaises(PermissionError):
            rosapps.save_bundle(self.bundle(), self.env)

    def test_save_after_enable_writes_only_to_the_local_outbox(self):
        rosapps.set_hermes(True, self.env)
        p = rosapps.save_bundle(self.bundle(), self.env)
        self.assertTrue(p.is_relative_to(Path(self.tmp.name)))
        self.assertEqual(json.loads(p.read_text(encoding="utf-8"))["codes"], ["C110"])

    def test_extra_fields_or_residual_secrets_are_refused(self):
        rosapps.set_hermes(True, self.env)
        b = self.bundle()
        with self.assertRaises(ValueError):
            rosapps.save_bundle({**b, "manuscript": "full text"}, self.env)
        with self.assertRaises(ValueError):
            rosapps.save_bundle({**b, "message": "mail me at a@b.org"}, self.env)

    def test_bundle_id_is_stable_between_preview_and_save(self):
        self.assertEqual(self.bundle()["id"], self.bundle()["id"])


class TestMaintainer(unittest.TestCase):
    def test_same_friction_clusters_and_triage_is_kept(self):
        with tempfile.TemporaryDirectory() as d:
            inbox = Path(d)
            for i, line in enumerate([13, 30, 64]):
                b = rosapps.make_bundle(version="1.6.0", stage="manuscript", check="readability",
                                        message=f"[manuscript] [readability] m.md:{line} pre-registered but no registry [C110]")
                (inbox / f"{i}.json").write_text(json.dumps(b), encoding="utf-8")
            other = rosapps.make_bundle(version="1.6.0", stage="figures", message="figure leaks [C113]")
            (inbox / "x.json").write_text(json.dumps({**other, "manuscript": "must be ignored"}), encoding="utf-8")
            (inbox / "junk.json").write_text("not json", encoding="utf-8")
            cl = rosapps.clusters(rosapps.load_bundles(inbox))
            self.assertEqual(sorted(c["count"] for c in cl), [1, 3])
            big = next(c for c in cl if c["count"] == 3)
            rosapps.write_triage(inbox, big["signature"], "accepted", "fix in v3.1, mail me a@b.org")
            cl = rosapps.clusters(rosapps.load_bundles(inbox), rosapps.read_triage(inbox))
            row = next(c for c in cl if c["signature"] == big["signature"])
            self.assertEqual(row["status"], "accepted")
            self.assertNotIn("a@b.org", row["note"])
            self.assertIn("self.fail", rosapps.test_stub(row))
            with self.assertRaises(ValueError):
                rosapps.write_triage(inbox, big["signature"], "released", "")


class ServerCase(ProjectCase):
    def start(self, app, routes):
        server = rosapps.AppServer(0, app, routes, token="t0ken-for-tests")
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return f"http://127.0.0.1:{server.server_address[1]}"

    def get(self, url, headers=None, data=None):
        req = urllib.request.Request(url, headers=headers or {}, data=data)
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            with e:
                return e.code, e.read()


class TestStudioServer(ServerCase):
    def test_the_server_starts_without_asking_the_name_service(self):
        """Python's HTTPServer looks up the name of 127.0.0.1; on a Mac without a quick name service that takes half a minute."""
        with mock.patch("socket.getfqdn", side_effect=AssertionError("name lookup")):
            server = rosapps.AppServer(0, "studio", {})
        self.addCleanup(server.server_close)
        self.assertEqual((server.server_name, server.server_port), ("127.0.0.1", server.server_address[1]))

    def test_server_binds_locally_and_checks_token_and_host(self):
        base = self.start("studio", rosctl.studio_routes(self.proj))
        self.assertTrue(base.startswith("http://127.0.0.1:"))
        self.assertEqual(self.get(base + "/")[0], 403)
        self.assertEqual(self.get(base + "/?token=t0ken-for-tests")[0], 200)
        self.assertEqual(self.get(base + "/api/overview")[0], 403)
        self.assertEqual(self.get(base + "/api/overview?token=t0ken-for-tests")[0], 403)  # API: header only
        code, body = self.get(base + "/api/overview", {"X-Ros-Token": "t0ken-for-tests"})
        self.assertEqual(code, 200)
        self.assertEqual(json.loads(body)["current"], "intake")
        self.assertEqual(self.get(base + "/api/overview", {"X-Ros-Token": "t0ken-for-tests", "Host": "evil.example"})[0], 403)

    def test_next_and_reader_views_return_plain_reports(self):
        base = self.start("studio", rosctl.studio_routes(self.proj))
        h = {"X-Ros-Token": "t0ken-for-tests"}
        d = json.loads(self.get(base + "/api/next", h)[1])
        self.assertEqual(d["stage"], "intake")
        self.assertIn("blockers", d["report"])
        d = json.loads(self.get(base + "/api/reader", h)[1])
        self.assertIn("ok", d)

    def test_no_route_can_approve_freeze_or_submit(self):
        routes = rosctl.studio_routes(self.proj)
        for method, path in routes:
            self.assertNotRegex(path, r"approve|freeze|submit|relock|retain|rehash|ack")
        base = self.start("studio", routes)
        code, _ = self.get(base + "/api/approve", {"X-Ros-Token": "t0ken-for-tests", "Content-Type": "application/json"},
                           data=b'{"stage": "protocol"}')
        self.assertEqual(code, 404)
        d = json.loads(self.get(base + "/api/approvals", {"X-Ros-Token": "t0ken-for-tests"})[1])
        self.assertTrue(all(a["command"].startswith("rosctl approve ") for a in d["approvals"]))

    def test_hermes_save_from_studio_needs_enable_and_rebuilds_the_bundle(self):
        state = rosctl.load_state(self.proj)
        state["blocked"] = {"stage": "intake", "at": "now", "count": 1,
                            "blockers": ["[intake] PROPOSAL.md missing 'Rahim's draft' [E1]"]}
        rosctl.save_state(self.proj, state)
        base = self.start("studio", rosctl.studio_routes(self.proj))
        h = {"X-Ros-Token": "t0ken-for-tests", "Content-Type": "application/json"}
        d = json.loads(self.get(base + "/api/hermes/preview", h, b"{}")[1])
        self.assertFalse(d["enabled"])
        bid = d["bundles"][0]["id"]
        self.assertNotIn("Rahim", d["bytes"][0])
        code, body = self.get(base + "/api/hermes/save", h, json.dumps({"id": bid}).encode())
        self.assertEqual(code, 400)
        self.assertIn("off", json.loads(body)["error"])
        rosapps.set_hermes(True)
        code, body = self.get(base + "/api/hermes/save", h, json.dumps({"id": bid}).encode())
        self.assertEqual(code, 200, body)


class TestHermesCli(ProjectCase):
    def test_preview_then_save_by_id(self):
        code, out = quiet(rosctl.main, ["hermes", "preview", "--message", "gate crashed for jane@x.org [E31]"])
        self.assertEqual(code, 0)
        self.assertNotIn("jane@x.org", out)
        bid = json.loads(out.split("\n\n")[0])["id"]
        code, out = quiet(rosctl.main, ["hermes", "save", "--id", bid, "--message", "gate crashed for jane@x.org [E31]"])
        self.assertEqual(code, 1)
        self.assertIn("off", out)
        quiet(rosctl.main, ["hermes", "enable"])
        code, out = quiet(rosctl.main, ["hermes", "save", "--id", bid, "--message", "gate crashed for jane@x.org [E31]"])
        self.assertEqual(code, 0, out)
        self.assertEqual(len(rosapps.outbox()), 1)


class TestMaintainerServer(ServerCase):
    def test_clusters_stub_and_triage_endpoints(self):
        inbox = Path(self.tmp.name) / "inbox"
        inbox.mkdir()
        b = rosapps.make_bundle(version="1.6.0", stage="figures", check="figure text", message="leak [C113]")
        (inbox / "a.json").write_text(json.dumps(b), encoding="utf-8")
        base = self.start("maintainer", rosctl.maintainer_routes(inbox))
        h = {"X-Ros-Token": "t0ken-for-tests"}
        d = json.loads(self.get(base + "/api/clusters", h)[1])
        sig = d["clusters"][0]["signature"]
        self.assertIn("class TestFriction_", json.loads(self.get(base + f"/api/stub?sig={sig}", h)[1])["stub"])
        code, _ = self.get(base + "/api/triage", {**h, "Content-Type": "application/json"},
                           json.dumps({"signature": sig, "status": "fixed", "note": "v3.1"}).encode())
        self.assertEqual(code, 200)
        self.assertEqual(rosapps.read_triage(inbox)[sig]["status"], "fixed")


if __name__ == "__main__":
    unittest.main()
