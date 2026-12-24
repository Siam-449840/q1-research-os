"""The Studio for somebody who has never seen it: no dead end on the first action, nothing silent, nothing cut off."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_rosctl import ProjectCase, rosctl  # noqa: E402
from test_studio import wait_job  # noqa: E402

rosstudio = rosctl.rosstudio
JS = (rosctl.rosapps.APPS_DIR / "studio" / "studio.js").read_text(encoding="utf-8")


class TestFirstProject(ProjectCase):
    def test_the_suggested_folder_is_made_when_it_does_not_exist_yet(self):
        studio = rosstudio.Studio(rosctl, None)
        parent = self.proj.parent / "research"
        code, d = studio.project_create({}, {"parent": str(parent), "name": "first", "track": "A", "domain": "_template"})
        self.assertEqual(code, 200)
        self.assertTrue((parent / "first" / ".ros/state.json").is_file())
        with self.assertRaisesRegex(ValueError, "does not exist"):  # a typing mistake must not make a tree of folders
            studio.project_create({}, {"parent": str(self.proj.parent / "a/b"), "name": "x", "track": "A"})
        for relative in ("", "research"):
            with self.assertRaisesRegex(ValueError, "full path"):
                studio.project_create({}, {"parent": relative, "name": "x", "track": "A"})
        self.assertFalse((self.proj.parent / "a").exists())


class TestDamagedProject(ProjectCase):
    def test_a_damaged_record_is_named_and_never_called_an_old_version(self):
        state = self.proj / ".ros/state.json"
        studio = rosstudio.Studio(rosctl, self.proj)
        for text in ('{"version": 3, "passed": {', "[]", '{"version": "x"}', ""):
            state.write_text(text, encoding="utf-8")
            code, ov = studio.overview({}, {})
            self.assertEqual(code, 200, text)
            self.assertNotIn("needs_migration", ov)
            self.assertIn("state.json cannot be read", ov["damaged"])
            row = studio.projects({}, {})[1]["projects"][0]
            self.assertTrue(row["exists"] and row["damaged"], text)


class TestOwnerItems(ProjectCase):
    def items(self, *blockers):
        state = rosctl.load_state(self.proj)
        state["blocked"] = {"stage": "intake", "at": "now", "count": len(blockers), "blockers": list(blockers)}
        rosctl.save_state(self.proj, state)
        return [i["you"] for i in rosstudio.Studio(rosctl, self.proj).overview({}, {})[1]["items"]]

    def test_an_item_only_the_researcher_can_close_is_marked_with_its_action(self):
        got = self.items("[x] PROPOSAL.md is not approved: run `rosctl approve proposal` [C101]",
                         "[x] the test lock is not the recorded one: the owner reviews the tests and runs `rosctl relock-tests`",
                         "[x] '## In my own words' has 0 words; the owner explains the problem [C81]",
                         "[x] understanding/UNDERSTANDING.md:18 placeholder '<your explanation>' [C01]",
                         "[x] @a2020 is not in refs.bib; add it with `rosctl add-ref <DOI>`",
                         "[x] a file was edited outside rosctl: run `rosctl verify-refs` again. On purpose: `rosctl owner-key adopt`")
        self.assertEqual(got, [{"id": "approve", "values": {"stage": "proposal"}}, {"id": "relock-tests", "values": {}},
                               {"id": "", "values": {}}, {"id": "", "values": {}}, None, None])


class TestLongJobs(ProjectCase):
    def test_stop_also_ends_what_the_job_started(self):
        jobs = rosstudio.JobManager()
        child = "import subprocess, sys; subprocess.run([sys.executable, '-c', 'import time; print(1, flush=True); time.sleep(30)'])"
        job = jobs.start("long", [sys.executable, "-c", child], self.proj)
        end = time.time() + 20
        while not jobs.output(job.id, 0)["text"] and time.time() < end:
            time.sleep(0.05)
        began = time.time()
        jobs.stop(job.id)
        out = wait_job(jobs, job.id, 20)
        self.assertLess(time.time() - began, 10)
        self.assertIn("[stopped by you in the Studio]", out["text"])

    def test_a_brain_without_permission_is_not_shown_as_finished(self):
        said = ("The shell command was blocked because it contains two operations that need approval: `echo b`.",  # real answers of Claude Code
                "Both the shell commands and the file edits were blocked because they need write permission, which hasn't been granted in this session.",
                "Once you grant write permission (or approve the Bash command), I can go on.", "Permission to use Bash has been denied.")
        for line in said:
            cp = rosstudio.finish_checkpoint(self.proj, {"stage": "intake"}, [line], 0)
            self.assertEqual((cp["status"], cp["reason"]), ("stopped_error", rosstudio.NO_PERMISSION), line)
        for line in ("The gate passes. The stage needs your approval: rosctl approve protocol.", "Permission to reuse Figure 2 is not needed.",
                     "The dataset licence grants permission to share.", "Operations on human data require ethics approval.",
                     "The checks pass. These commands need the owner's approval in a real terminal: rosctl approve understanding.", "The protocol requires the researcher's approval."):
            self.assertEqual(rosstudio.finish_checkpoint(self.proj, {"stage": "intake"}, [line], 0)["status"], "finished", line)

    def test_a_brain_that_died_with_the_app_is_not_shown_as_working(self):
        rosstudio.save_checkpoint(self.proj, {"stage": "intake", "agent": "claude", "agent_name": "Claude Code",
                                              "status": "running", "task": "t"})
        studio = rosstudio.Studio(rosctl, self.proj, which=lambda c: None)
        cp = studio.agents({}, {})[1]["checkpoint"]
        self.assertEqual(cp["status"], "stopped_error")
        self.assertIn("closed", cp["reason"])
        jobs = rosstudio.JobManager()
        studio = rosstudio.Studio(rosctl, self.proj, jobs=jobs, which=lambda c: None)
        rosstudio.save_checkpoint(self.proj, {**cp, "status": "running"})
        running = jobs.start("brain", [sys.executable, "-c", "import time; time.sleep(30)"], self.proj, "agent")
        self.assertEqual(studio.agents({}, {})[1]["checkpoint"]["status"], "running")
        jobs.stop(running.id)
        wait_job(jobs, running.id, 20)


class TestCopy(ProjectCase):
    def test_long_text_is_copied_whole_and_a_refusal_is_reported(self):
        studio = rosstudio.Studio(rosctl, self.proj, launcher=lambda c: None)
        text = "কাজ " * 20000
        with mock.patch.object(rosstudio, "copy_text", return_value=False) as copy:
            self.assertEqual(studio.clipboard({}, {"text": text})[1], {"copied": False})
        self.assertEqual(copy.call_args[0][0], text)

    @unittest.skipUnless(shutil.which("node"), "node is not installed")
    def test_a_refused_copy_never_says_copied_and_shows_the_text_selected(self):
        body = JS[JS.index("async function copyText("):JS.index("const copyBtn")]
        run = """const COPY_KEY = "K", t = x => x, area = {focus() {}, select() { area.selected = true; }};
const el = tag => tag === "textarea" ? area : {}, toast = x => log.push(x), modal = async build => { log.push("by hand"); build(() => 0); };
let log = [], browser, computer; const navigator = {clipboard: {writeText: async () => { if (!browser) throw 1; }}};
const api = async () => { if (computer === null) throw 1; return {copied: computer}; };
""" + body + """
(async () => { const out = []; for ([browser, computer] of [[true, false], [false, true], [false, false], [false, null]]) {
  log = []; const ok = await copyText("\u09ac\u09be\u0982\u09b2\u09be"); out.push([ok, log.join()]); }
  await new Promise(r => setTimeout(r, 5)); console.log(JSON.stringify([out, area.value, area.selected])); })();"""
        done = subprocess.run(["node", "-e", run], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(json.loads(done.stdout or "0"), [
            [[True, "copied"], [True, "copied"], [False, "by hand"], [False, "by hand"]], "বাংলা", True], done.stderr)

    def test_a_long_task_keeps_its_last_rules(self):
        studio = rosstudio.Studio(rosctl, self.proj, launcher=lambda c: None, which=lambda c: "/bin/x" if c == "agy" else None)
        prompt = "x" * 30000 + " Never approve."
        for copied in (True, False):
            with mock.patch.object(rosstudio, "copy_text", return_value=copied) as copy, \
                    mock.patch.object(rosstudio, "platform_name", return_value="linux"):
                d = studio.agent_open({}, {"agent": "antigravity", "prompt": prompt, "stage": "intake"})[1]
            self.assertTrue(copy.call_args[0][0].endswith("Never approve."))
            self.assertEqual((d["paste"], d["copied"]), (True, copied))
        idea = "word " * 1200
        self.assertIn(idea.strip(), studio.agent_task({}, {"extra": idea})[1]["prompt"])

    def test_an_app_without_its_command_gets_the_task_by_paste(self):
        with mock.patch.object(rosstudio, "platform_name", return_value="mac"), \
                mock.patch.object(rosstudio, "_mac_app", side_effect=lambda names: "Claude" if "Claude" in names else ""):
            claude = next(a for a in rosstudio.detect_agents(self.proj, which=lambda c: None) if a["id"] == "claude")
        self.assertEqual(claude["kind"], "ide")


class TestInstallResults(ProjectCase):
    def test_each_tool_keeps_its_own_result_and_reason(self):
        studio = rosstudio.Studio(rosctl, self.proj, which=lambda c: None)
        self.assertEqual({t["last"] for t in studio.tools({}, {})[1]["tools"]}, {""})
        out = ("[1/3] installing git (this can take a few minutes) ...\\n  install git: installed\\n"
               "[2/3] installing pandoc (this can take a few minutes) ...\\n  install pandoc: failed: brew (exit 1): no\\nnetwork\\n"
               "[3/3] installing uv ...\\n  install uv: needs you: open the page\\n  verify git OK\\n")
        label = rosstudio.find_action("setup-install")["label"]
        job = studio.jobs.start(label, [sys.executable, "-c", f"print('{out}')"], self.proj)
        wait_job(studio.jobs, job.id, 20)
        last = {t["id"]: t["last"] for t in studio.tools({}, {})[1]["tools"]}
        self.assertEqual(last["git"], "installed")
        self.assertEqual(last["pandoc"], "failed: brew (exit 1): no\nnetwork")
        self.assertEqual(last["uv"], "needs you: open the page")


class TestOverviewFacts(ProjectCase):
    def test_version_and_what_the_page_needs_to_choose_the_next_step(self):
        self.assertEqual(rosstudio.Studio(rosctl, None).overview({}, {})[1]["version"], rosctl.VERSION)
        for key in ("", "ssh-ed25519 AAAA"):
            with mock.patch.object(rosctl.rosowner, "public_key", return_value=key):
                ov = rosstudio.Studio(rosctl, self.proj).overview({}, {})[1]
            self.assertEqual((ov["version"], ov["owner_key"], ov["human_round"]), (rosctl.VERSION, bool(key), ""))
        self.write("review/HUMAN_REVIEW_ROUNDS.csv", "round,status\nr1,blocked\nr2,clean\n")
        self.assertEqual(rosstudio.Studio(rosctl, self.proj).overview({}, {})[1]["human_round"], "clean")
        template = (rosctl.FRAMEWORK_ROOT / "templates/project/PROPOSAL.md").read_text(encoding="utf-8")
        for text, blank in ((template, True), ("# My own proposal\n", False)):
            self.write("PROPOSAL.md", text)
            self.assertEqual(rosstudio.Studio(rosctl, self.proj).overview({}, {})[1]["proposal_blank"], blank)


if __name__ == "__main__":
    unittest.main()
