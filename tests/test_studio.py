"""The Research Studio (bin/rosstudio.py): every step from buttons, with the safety rules kept.

What these tests protect (owner brief, 2026-12-05: "no terminal for an ordinary researcher; approvals stay human"):
- the job catalog builds only valid `rosctl` commands and contains no owner-only command;
- owner-only decisions only open a terminal window (mocked here) and record nothing themselves;
- a job has no stdin, so even a forced `rosctl approve` from the app is refused by approval_refusal;
- field validation, the Origin check, static files, project switching, the AI-assistant task and the bilingual guide.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import sys
import threading
import time
import unittest
from unittest import mock
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_rosctl import ProjectCase, rosctl  # noqa: E402

rosstudio = rosctl.rosstudio
rosapps = rosctl.rosapps
OWNER_ONLY = {"approve", "relock-tests", "retain-run", "rehash-data", "ack-injection"}
SAMPLE = {"stage": "intake", "what": "numbers", "reason": "the requirement changed for a stated reason", "paths": "",
          "file": "/tmp/p.md", "query": "maize yield", "source": "openalex", "purpose": "main", "year_from": "2020",
          "dois": "10.1000/x 10.1000/y", "keys": "smith2020 lee2021", "url": "https://example.org/d.zip", "id": "D1",
          "license": "CC-BY-4.0", "name": "x", "src": "/tmp/data.csv", "origin": "public", "ethics": "",
          "command": "python analysis/01.py", "note": "", "apply": True, "to": "guide", "save_as": "author-guide",
          "draft": False, "with_sources": True, "pdf": "", "tool": "Claude Code", "model": "claude", "text": "a lesson",
          "evidence": "manuscript/manuscript.md", "target": "protocol", "folder": "results/run1", "dataset_id": "D1",
          "track": "A", "files": "data/a.csv", "value": "0.42", "results_file": "results/t.csv",
          "locator": "row=A1:col=estimate", "at": "manuscript/manuscript.md:12", "discipline": "hydrology",
          "rule_id": "HLR-1234abcd", "template_id": "elsarticle", "from_path": "", "template": "elsarticle",
          "compile": False, "check": False, "author_count": "multiple (2)", "language": "English",
          "english_variant": "UK", "discipline_style": "STEM (IEEE/Vancouver/Nature/Elsevier)",
          "voice": "journal default", "journal": "Field Crops Research",
          "path": "/tmp/paper.pdf", "key": "smith2020", "mode": "both", "pages": "1",
          "brain": "deterministic", "responses_dir": ""}


def sample(action):
    out = {}
    for f in action["fields"]:
        value = SAMPLE.get(f["name"], "x")
        out[f["name"]] = f["choices"][0] if f["type"] == "select" and value not in f["choices"] else value
    return out


def wait_job(jobs, jid, limit=120):
    end = time.time() + limit
    while time.time() < end:
        out = jobs.output(jid, 0)
        if not out["running"]:
            return out
        time.sleep(0.1)
    raise AssertionError("job did not finish")


class TestCatalog(unittest.TestCase):
    def test_every_action_builds_a_valid_rosctl_command(self):
        parser = rosctl.build_parser()
        for action in rosstudio.ACTIONS + rosstudio.HUMAN_ACTIONS:
            values = rosstudio.validate(action, sample(action), list(rosctl.STAGES))
            argv = action["argv"](values)
            parser.parse_args(argv)  # raises SystemExit on an invalid command line

    def test_the_job_catalog_holds_no_owner_only_command(self):
        for action in rosstudio.ACTIONS:
            values = rosstudio.validate(action, sample(action), list(rosctl.STAGES))
            argv = action["argv"](values)
            self.assertNotIn(argv[0], OWNER_ONLY, action["id"])
            self.assertFalse(argv[:2] == ["track", "set"] or argv[:2] == ["checklist", "remove"], action["id"])
            self.assertFalse(argv[0] == "knowledge" and argv[1:2] in (["accept"], ["rollback"]), action["id"])

    def test_every_rosctl_command_is_reachable_from_the_app(self):
        """A researcher should never need a terminal: each subcommand has a button, a form or a page."""
        reached = set()
        for action in rosstudio.ACTIONS + rosstudio.HUMAN_ACTIONS:
            reached.add(action["argv"](rosstudio.validate(action, sample(action), list(rosctl.STAGES)))[0])
        pages = {"init": "Projects", "status": "Home", "next": "Checks", "config": "Settings", "studio": "itself",
                 "hermes": "Report a problem"}
        commands = set(rosctl.build_parser()._subparsers._group_actions[0].choices)
        self.assertEqual(commands - reached - set(pages), set())

        self.assertEqual(sorted(rosstudio.CHECK_NAMES), sorted(rosctl.CHECKS))

    def test_every_action_has_both_languages(self):
        for action in rosstudio.ACTIONS + rosstudio.HUMAN_ACTIONS:
            for key in ("label", "label_bn", "help", "help_bn"):
                self.assertTrue(action.get(key), f"{action['id']} {key}")

    def test_validation_refuses_bad_values(self):
        check = rosstudio.find_action("check")
        with self.assertRaisesRegex(ValueError, "must be one of"):
            rosstudio.validate(check, {"what": "everything"}, list(rosctl.STAGES))
        search = rosstudio.find_action("search")
        with self.assertRaisesRegex(ValueError, "required"):
            rosstudio.validate(search, {}, list(rosctl.STAGES))
        with self.assertRaisesRegex(ValueError, "start with '-'"):
            rosstudio.validate(search, {"query": "--source=evil"}, list(rosctl.STAGES))
        with self.assertRaisesRegex(ValueError, "line breaks"):
            rosstudio.validate(search, {"query": "a\nb"}, list(rosctl.STAGES))
        gate = rosstudio.find_action("gate")
        with self.assertRaisesRegex(ValueError, "stage id"):
            rosstudio.validate(gate, {"stage": "S99"}, list(rosctl.STAGES))

    def test_run_accepts_only_script_runners(self):
        with self.assertRaisesRegex(ValueError, "start the command"):
            rosstudio.find_action("run")["argv"]({"command": "rm -rf /", "note": ""})
        argv = rosstudio.find_action("run")["argv"]({"command": "python analysis/01.py --seed 3", "note": ""})
        self.assertEqual(argv[-4:], ["python", "analysis/01.py", "--seed", "3"])

    def test_owner_only_actions_are_never_found_in_the_job_catalog(self):
        for hid in ("approve", "retain-run", "rehash-data", "relock-tests", "ack-injection", "track-set"):
            with self.assertRaises(ValueError):
                rosstudio.find_action(hid)
            self.assertTrue(rosstudio.find_action(hid, human=True))


class TestGuide(unittest.TestCase):
    def test_guide_covers_every_stage_in_both_languages(self):
        guide = json.loads((rosapps.APPS_DIR / "studio" / "guide.json").read_text(encoding="utf-8"))
        for stage in rosctl.STAGES:
            for lang in ("en", "bn"):
                g = guide["stages"][stage][lang]
                for key in ("title", "plain", "you", "ai", "done", "skip", "files"):
                    self.assertTrue(g.get(key), f"{stage} {lang} {key}")
        for part in ("glossary", "faq"):
            self.assertEqual(len(guide[part]["en"]), len(guide[part]["bn"]), part)

    def test_ui_strings_exist_in_both_languages(self):
        js = (rosapps.APPS_DIR / "studio" / "studio.js").read_text(encoding="utf-8")
        start = js.index("const T = {")
        block = js[start:js.index("let lang =")]
        en = block[block.index("en: {"):block.index("bn: {")]
        bn = block[block.index("bn: {"):]
        import re
        keys = lambda text: set(re.findall(r"\n\s+(?:[a-z_0-9]+: [\"'].*?, )*([a-z_0-9]+): [\"']", text)) | \
            set(re.findall(r"[,{]\s*([a-z_0-9]+): [\"']", text))  # noqa: E731
        self.assertEqual(keys(en) - keys(bn), set())

    def test_page_sets_text_only_never_html(self):
        js = (rosapps.APPS_DIR / "studio" / "studio.js").read_text(encoding="utf-8")
        for bad in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval("):
            self.assertNotIn(bad, js)


class TestJobs(ProjectCase):
    def test_gate_job_runs_and_records_output(self):
        studio = rosstudio.Studio(rosctl, self.proj)
        code, job = studio.start_job({}, {"action": "gate", "values": {}})
        self.assertEqual(code, 200)
        out = wait_job(studio.jobs, job["id"])
        self.assertEqual(out["code"], 1)  # a fresh project is blocked at intake
        self.assertTrue(any("intake" in line for line in out["text"]))
        self.assertEqual(studio.overview({}, {})[1]["current"], "intake")

    def test_one_os_job_at_a_time(self):
        jobs = rosstudio.JobManager()
        first = jobs.start("sleep", [sys.executable, "-c", "import time; time.sleep(2)"], self.proj)
        with self.assertRaisesRegex(ValueError, "still running"):
            jobs.start("second", [sys.executable, "-c", "pass"], self.proj)
        jobs.stop(first.id)
        wait_job(jobs, first.id)

    def test_a_job_has_no_terminal_so_even_a_forced_approval_is_refused(self):
        jobs = rosstudio.JobManager()
        job = jobs.start("forced", [sys.executable, str(rosstudio.ROSCTL), "approve", "understanding"], self.proj)
        out = wait_job(jobs, job.id)
        self.assertEqual(out["code"], 3)
        self.assertIn("REFUSED", "\n".join(out["text"]))
        self.assertNotIn("understanding", self.state().get("approvals", {}))


class PinnedPlatform(ProjectCase):
    """Window commands are platform code: pin the platform so a CI runner without a terminal emulator gives the
    same result as a desktop. Linux paths are tested on their own below."""

    def setUp(self):
        super().setUp()
        pin = mock.patch.object(rosstudio, "platform_name", return_value="mac")
        pin.start()
        self.addCleanup(pin.stop)


class TestLinuxWindows(ProjectCase):
    def test_linux_uses_the_first_terminal_found_and_says_what_to_type_without_one(self):
        with mock.patch.object(rosstudio, "platform_name", return_value="linux"), \
                mock.patch.object(rosstudio.shutil, "which", side_effect=lambda c: "/usr/bin/gnome-terminal" if c == "gnome-terminal" else None):
            _, cmd = rosstudio.terminal_script(self.proj, ["true"], "t", ["b"])
        self.assertEqual(cmd[:3], ["gnome-terminal", "--", "bash"])
        script = Path(cmd[3]).read_text(encoding="utf-8")  # a new window forgets them, and would sign with another key
        self.assertIn(f"export XDG_CONFIG_HOME={rosstudio.shlex.quote(os.environ['XDG_CONFIG_HOME'])}\n", script)
        studio = rosstudio.Studio(rosctl, self.proj, launcher=lambda c: None)
        with mock.patch.object(rosstudio, "platform_name", return_value="linux"), \
                mock.patch.object(rosstudio.shutil, "which", return_value=None):
            with self.assertRaises(ValueError) as cm:
                studio.secure_window({}, {"action": "approve", "values": {"stage": "protocol"}})
        self.assertIn("rosctl approve protocol", str(cm.exception))  # the exact command to type instead


class TestSecureWindow(PinnedPlatform):
    def test_owner_decision_only_opens_a_window_and_records_nothing(self):
        opened = []
        studio = rosstudio.Studio(rosctl, self.proj, launcher=opened.append)
        before = (self.proj / ".ros/state.json").read_bytes()
        code, d = studio.secure_window({}, {"action": "approve", "values": {"stage": "protocol"}})
        self.assertEqual(code, 200)
        self.assertEqual(len(opened), 1)
        self.assertIn("approve protocol", d["command"])
        self.assertEqual((self.proj / ".ros/state.json").read_bytes(), before)
        script = Path(next(a for a in opened[0] if a.endswith((".command", ".sh", ".bat"))))
        body = script.read_text(encoding="utf-8")
        self.assertIn("approve protocol", body)
        self.assertNotIn(str(self.proj), str(script))  # launcher scripts live in the cache, never in the project

    def test_unknown_or_bad_owner_actions_are_refused(self):
        studio = rosstudio.Studio(rosctl, self.proj, launcher=lambda c: None)
        with self.assertRaises(ValueError):
            studio.secure_window({}, {"action": "rm", "values": {}})
        with self.assertRaises(ValueError):
            studio.secure_window({}, {"action": "approve", "values": {"stage": "analysis"}})


class TestAgents(PinnedPlatform):
    def test_detection_task_and_window_command(self):
        fake = {"claude": "/usr/local/bin/claude"}
        studio = rosstudio.Studio(rosctl, self.proj, which=lambda c: fake.get(c), launcher=lambda c: None)
        code, d = studio.agents({}, {})
        by_id = {a["id"]: a for a in d["agents"]}
        self.assertTrue(by_id["claude"]["can_background"])
        self.assertEqual(sorted(by_id), ["antigravity", "claude", "codex", "opencode"])  # exactly the 4 brains
        self.assertFalse(by_id["opencode"]["cli_found"])
        prompt = d["prompt"]
        for rule in ("Never approve", "rosctl run --", "stop and report", "rosctl gate intake"):
            self.assertIn(rule, prompt)
        agent = studio._agent("claude")
        cmd = rosstudio.agent_window(agent, self.proj, "SECRET TASK TEXT")
        self.assertNotIn("SECRET TASK TEXT", " ".join(cmd))  # the task goes through a file, never the command line

    def test_task_includes_saved_blockers_and_owner_note(self):
        state = rosctl.load_state(self.proj)
        state["blocked"] = {"stage": "intake", "at": "now", "count": 1, "blockers": ["[intake] PROPOSAL.md: no question [E1]"]}
        rosctl.save_state(self.proj, state)
        studio = rosstudio.Studio(rosctl, self.proj)
        prompt = studio.agent_task({}, {"extra": "Use British spelling."})[1]["prompt"]
        self.assertIn("PROPOSAL.md: no question", prompt)
        self.assertIn("Use British spelling.", prompt)


class TestProjects(ProjectCase):
    def test_open_create_and_no_project_mode(self):
        studio = rosstudio.Studio(rosctl, None)
        self.assertIsNone(studio.overview({}, {})[1]["project"])
        with self.assertRaisesRegex(ValueError, "open or create"):
            studio.approvals({}, {})
        with self.assertRaisesRegex(ValueError, "not a Q1 Research OS project"):
            studio.project_open({}, {"path": str(self.proj.parent)})
        studio.project_open({}, {"path": str(self.proj)})
        self.assertEqual(studio.root, self.proj.resolve())
        code, d = studio.project_create({}, {"parent": str(self.proj.parent), "name": "second study", "track": "A",
                                             "domain": "_template"})
        self.assertEqual(code, 200)
        self.assertTrue((self.proj.parent / "second study" / ".ros/state.json").is_file())
        names = [p["name"] for p in studio.projects({}, {})[1]["projects"]]
        self.assertEqual(names[:2], ["second study", "paper"])
        with self.assertRaisesRegex(ValueError, "not empty"):
            studio.project_create({}, {"parent": str(self.proj.parent), "name": "paper", "track": "A", "domain": "_template"})

    def test_paths_cannot_leave_the_project(self):
        studio = rosstudio.Studio(rosctl, self.proj)
        with self.assertRaisesRegex(ValueError, "outside the project"):
            studio.doc({"rel": ["../../etc/passwd"]}, {})
        self.assertTrue(studio.doc({"rel": ["PROPOSAL.md"]}, {})[1]["exists"])
        with self.assertRaisesRegex(ValueError, "bad playbook"):
            studio.doc({"playbook": ["../../core/CONTROLS.csv"]}, {})
        self.assertIn("intake", studio.doc({"playbook": ["00_intake.md"]}, {})[1]["text"])

    def test_settings_are_saved_outside_the_project(self):
        studio = rosstudio.Studio(rosctl, self.proj)
        studio.settings_save({}, {"key": "unpaywall_email", "value": "me@example.org"})
        keys = {k["key"]: k for k in studio.settings({}, {})[1]["keys"]}
        self.assertTrue(keys["unpaywall_email"]["set"])
        self.assertFalse(any("me@example.org" in p.read_text(errors="ignore", encoding="utf-8") for p in self.proj.rglob("*") if p.is_file()))
        with self.assertRaises(ValueError):
            studio.settings_save({}, {"key": "unpaywall_email", "value": "not-an-email"})


class TestServerSafety(ProjectCase):
    def start(self):
        server = rosapps.AppServer(0, "studio", rosctl.studio_routes(self.proj), token="t0k")
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return f"http://127.0.0.1:{server.server_address[1]}", server.server_address[1]

    def req(self, url, headers=None, data=None):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers or {}, data=data), timeout=20) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            with e:
                return e.code, e.read()

    def test_origin_check_and_static_files(self):
        base, port = self.start()
        h = {"X-Ros-Token": "t0k", "Content-Type": "application/json"}
        self.assertEqual(self.req(base + "/api/jobs", {**h, "Origin": "https://evil.example"})[0], 403)
        self.assertEqual(self.req(base + "/api/jobs", {**h, "Origin": f"http://127.0.0.1:{port}"})[0], 200)
        self.assertEqual(self.req(base + "/api/projects/open", {**h, "Origin": "null"}, b'{"path": "/"}')[0], 403)
        self.assertEqual(self.req(base + "/studio.js")[0], 200)
        self.assertEqual(self.req(base + "/guide.json")[0], 200)
        self.assertEqual(self.req(base + "/../bin/rosctl.py")[0], 404)
        self.assertEqual(self.req(base + "/api/overview", {"X-Ros-Token": "t0k"})[0], 200)

    def test_route_names_carry_no_approval_words(self):
        for _, path in rosctl.studio_routes(self.proj):
            self.assertNotRegex(path, r"approve|freeze|submit|relock|retain|rehash|ack")

    def test_the_page_calls_every_route_and_the_server_has_every_route_it_calls(self):
        page = (rosapps.APPS_DIR / "studio/studio.js").read_text(encoding="utf-8")
        called = set(re.findall(r"[\"'`](/api/[a-z/-]+)", page))
        self.assertEqual({path for _, path in rosctl.studio_routes(self.proj)}, called)


if __name__ == "__main__":
    unittest.main()
