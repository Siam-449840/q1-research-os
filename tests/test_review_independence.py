"""Who wrote each review: recorded runs, honest 'not verified', copied reviews, shared sessions. [C46, C47, H20]"""

from __future__ import annotations

import json
import subprocess
import unittest
from pathlib import Path
from unittest import mock

from tests.test_rosctl import ProjectCase, quiet, rosctl

rosreview = rosctl.rosreview


def claude_says(text="Major: the sample is small. " * 40, model="claude-haiku-4-5", session="s-1", error=False, code=0):
    body = {"result": text, "session_id": session, "is_error": error,
            "modelUsage": {model: {"outputTokens": 90}, "claude-helper": {"outputTokens": 2}}}
    return subprocess.CompletedProcess([], code, json.dumps(body), "")


class TestIndependence(ProjectCase):
    def setUp(self):
        super().setUp()
        self.write("ledgers/AI_USAGE_LOG.csv", "timestamp_utc,tool,model,model_version,purpose,prompt_ref,output_ref,notes\n"
                   "t,Claude Code,claude-opus-5-5,v,drafting,p,o,\n")
        self.write("manuscript/manuscript.md", "# Title\n\nText.\n")
        self.write("PROPOSAL.md", "secret intent of the author\n")

    def review(self, role, who, text=None, v=1):
        self.write(f"review/REVIEW_{role}_v{v}.md",
                   f"Reviewer: {who}\n\n" + (text or " ".join(f"{role}{n}" for n in range(170))) + "\n")

    def run_it(self, answer, role="methods", brain="claude", *extra):
        self.seen = {}

        def runner(argv, cwd, **_):
            self.seen = {"argv": argv, "files": {p.relative_to(cwd).as_posix() for p in Path(cwd).rglob("*") if p.is_file()}}
            return answer
        with mock.patch.object(rosctl.rossetup, "find_tool", return_value="/bin/brain"), \
                mock.patch.object(rosreview.run_review, "__defaults__", (runner,)):
            return quiet(rosctl.main, ["review-run", role, "--brain", brain, *extra])

    def test_a_recorded_run_names_the_model_and_session_and_sees_only_blind_files(self):
        code, out = self.run_it(claude_says())
        self.assertEqual(code, 0, out)
        text = (self.proj / "review/REVIEW_methods_v1.md").read_text(encoding="utf-8")
        self.assertTrue(text.startswith("Reviewer: claude-haiku-4-5\n"))
        self.assertIn("manuscript/manuscript.md", self.seen["files"])
        self.assertFalse({"PROPOSAL.md", "CLAUDE.md"} & self.seen["files"])
        row = rosreview.provenance(self.proj, rosctl.read_manifest(self.proj)[0])[0]
        self.assertEqual((row["status"], row["model"], row["session"]), ("recorded", "claude-haiku-4-5", "s-1"))
        self.assertIn("independent review (methods)", (self.proj / "ledgers/AI_USAGE_LOG.csv").read_text(encoding="utf-8"))
        self.assertEqual(rosreview.drafting_models(self.proj), ["claude-opus-5-5"])  # reviewing is not drafting

    def test_the_statistical_auditor_can_be_run_and_is_missed_when_absent(self):
        missing = lambda: any("statistical auditor" in w for w in rosctl.check_review(self.proj).warnings)  # noqa: E731
        self.assertTrue(missing())
        code, out = self.run_it(claude_says(), role="stats")
        self.assertEqual(code, 0, out)
        self.assertIn("Act as a statistical auditor", self.seen["argv"][-1])
        self.assertFalse(missing())

    def test_a_failed_reviewer_writes_nothing(self):
        for answer in (claude_says(error=True), claude_says(text=""), claude_says(code=1),
                       subprocess.CompletedProcess([], 0, "not json", "")):
            code, out = self.run_it(answer)
            self.assertEqual(code, 1, out)
            self.assertIn("Nothing was written", out)
        self.assertEqual(list((self.proj / "review").glob("REVIEW_*")), [])

    def test_a_second_run_never_overwrites_the_first(self):
        self.run_it(claude_says())
        self.run_it(claude_says(session="s-2"))
        self.assertEqual(rosreview.latest_reviews(self.proj)["methods"].name, "REVIEW_methods_v2.md")
        self.assertTrue((self.proj / "review/REVIEW_methods_v1.md").is_file())

    def test_a_brain_that_does_not_name_its_model_is_not_presented_as_confirmed(self):
        lines = "\n".join(json.dumps(x) for x in ({"type": "thread.started", "thread_id": "T9"},
                          {"type": "item.completed", "item": {"type": "agent_message", "text": "Minor: typo. " * 60}}))
        code, out = self.run_it(subprocess.CompletedProcess([], 0, lines, ""), "domain", "codex", "--model", "gpt-5")
        self.assertEqual(code, 0, out)
        row = rosreview.provenance(self.proj, rosctl.read_manifest(self.proj)[0])[0]
        self.assertEqual(row["session"], "T9")
        self.assertIn("not confirmed by codex", row["model"])

    def test_same_family_everywhere_blocks_even_under_another_model_name(self):
        for role in rosctl.REVIEW_ROLES:
            self.review(role, "Claude Haiku 5.5")
        self.assertIn("no review comes from a person", rosctl.check_reviewer_diversity(self.proj).blockers[0])
        self.review("domain", "human: a colleague")
        self.assertEqual(rosctl.check_reviewer_diversity(self.proj).blockers, [])

    def test_a_name_that_is_neither_a_person_nor_a_known_model_does_not_count(self):
        self.review("domain", "role-play (no independent reviewer)")
        self.assertIn("no review comes from a person", rosctl.check_reviewer_diversity(self.proj).blockers[0])

    def test_a_background_run_loads_only_the_projects_own_connectors(self):
        agent = {**next(a for a in rosctl.rosstudio.AGENTS if a["id"] == "claude"), "can_background": True, "cli_found": "claude"}
        argv = rosctl.rosstudio.agent_background_argv(agent, "task", self.proj)
        tools = ["--tools", "Read,Edit,Write,Bash,PowerShell"]
        self.assertEqual(argv, ["claude", "--strict-mcp-config", *tools, "-p", "task"])
        for off in ("--safe-mode", "--bare", "--setting-sources", "--dangerously-skip-permissions"):  # they drop the rules or the deny list
            self.assertNotIn(off, argv)
        self.write(".mcp.json", "{}")
        argv = rosctl.rosstudio.agent_background_argv(agent, "task", self.proj)
        self.assertEqual(argv, ["claude", "--mcp-config", ".mcp.json", "--strict-mcp-config", *tools, "-p", "task"])
        self.assertIn("--strict-mcp-config", rosctl.roseval.LIVE_CLI_SPECS["claude"][1])

    def test_reviewing_the_manuscript_is_not_drafting_it(self):
        self.write("ledgers/AI_USAGE_LOG.csv", "timestamp_utc,tool,model,model_version,purpose,prompt_ref,output_ref,notes\n"
                   "t,CLI,gemini-3-pro,v,independent review of the manuscript,p,o,\n")
        self.assertEqual(rosreview.drafting_models(self.proj), [])

    def test_an_old_review_by_someone_else_does_not_count_for_the_new_one(self):
        self.review("domain", "gemini-3-pro")
        self.review("domain", "claude-opus-5-5", v=2)
        self.assertIn("no review comes from a person", rosctl.check_reviewer_diversity(self.proj).blockers[0])

    def test_a_named_reviewer_nobody_recorded_is_shown_as_not_verified(self):
        self.review("domain", "gemini-3-pro")
        warnings = " ".join(rosctl.check_reviewer_diversity(self.proj).warnings)
        self.assertIn("স্বাধীনতা যাচাই হয়নি", warnings)
        self.assertIn("domain (gemini-3-pro)", warnings)
        self.assertEqual(rosctl.check_reviewer_diversity(self.proj).blockers, [])  # another family is enough

    def test_editing_a_recorded_review_ends_its_record(self):
        self.run_it(claude_says())
        path = self.proj / "review/REVIEW_methods_v1.md"
        path.write_text(path.read_text(encoding="utf-8").replace("Major", "Minor"), encoding="utf-8")
        row = rosreview.provenance(self.proj, rosctl.read_manifest(self.proj)[0])[0]
        self.assertIn("changed after the recorded run", row["status"])

    def test_one_text_under_two_names_blocks(self):
        same = " ".join(f"word{n}" for n in range(200))
        self.review("domain", "gemini-3-pro", same)
        self.review("editor", "human: colleague", same + " and a different ending")
        self.assertIn("share 100% of their wording", rosctl.check_reviewer_diversity(self.proj).blockers[0])

    def test_partly_shared_text_warns(self):
        same = " ".join(f"word{n}" for n in range(80))
        self.review("domain", "gemini-3-pro", same + " " + " ".join(f"d{n}" for n in range(100)))
        self.review("editor", "human: colleague", same + " " + " ".join(f"e{n}" for n in range(100)))
        rep = rosctl.check_reviewer_diversity(self.proj)
        self.assertEqual(rep.blockers, [])
        self.assertTrue(any("of their wording" in w for w in rep.warnings))

    def test_two_reviews_from_one_session_block(self):
        self.run_it(claude_says(text=" ".join(f"m{n}" for n in range(170))), "methods")
        self.run_it(claude_says(text=" ".join(f"d{n}" for n in range(170))), "domain")
        self.assertTrue(any("one session" in b for b in rosctl.check_reviewer_diversity(self.proj).blockers))

    def test_the_owner_sees_who_reviewed_before_confirming(self):
        self.review("domain", "gemini-3-pro")
        with mock.patch("builtins.input", return_value="no"):
            out = quiet(rosctl.confirm_checklist, self.proj, "review")[1]
        self.assertIn("domain: gemini-3-pro: independence NOT verified", out)
        self.assertIn("domain: gemini-3-pro: independence NOT verified",
                      rosctl.packet_text(self.proj, rosctl.load_state(self.proj), "review")[0])


if __name__ == "__main__":
    unittest.main()
