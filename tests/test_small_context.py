"""A small, cheap model must be able to do the work and to continue in the middle of it: the first reading of every stage
fits its context, nothing relevant is dropped, `rosctl next` names one action first, and a new session can go on."""

from __future__ import annotations

import json
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_rosctl import EXAMPLE, ProjectCase, quiet, rosctl  # noqa: E402

ctx = rosctl.roscontext
MAX_MANDATORY = 12000  # tokens a new session must read for a stage: task, `rosctl next` and the first reading


class SmallContextCase(ProjectCase):
    def setUp(self):
        super().setUp()
        self.write("PROPOSAL.md", EXAMPLE.read_text(encoding="utf-8"))

    def grow(self) -> None:
        """A project as large as a real one: long ledgers, 40 references and three whole papers."""
        paper = "A sentence of a paper with ordinary words about yield and weather in the trial.\n" * 700
        for n in range(3):
            self.write(f"literature/text/paper{n}.txt", paper)
        self.write("refs/refs.bib", "\n".join(f"@article{{key{n}, title={{A long enough title number {n}}}, doi={{10.1000/{n}}}}}" for n in range(300)))
        self.write("manuscript/manuscript.md", "# Title\n\n" + "A paragraph of the manuscript with a claim [@key1].\n\n" * 900)
        self.write("ledgers/RUN_LOG.csv", "timestamp_utc,command,git_commit,exit_code,duration_s,notes\n" +
                   "2026-01-01T00:00:00Z,python3 analysis/a.py,abc,0,0.1,\n" * 400)

    def decide(self, n: int) -> None:
        self.write("ledgers/DECISION_LOG.csv", "timestamp_utc,stage,decision,alternatives,reason,decided_by\n" +
                   "".join(f"2026-01-01T00:00:00Z,data,decision number {i} of the trial,none,test,owner\n" for i in range(1, n + 1)))


class TestFirstReading(SmallContextCase):
    def test_every_stage_fits_and_nothing_is_dropped(self):
        self.grow()
        studio, state = rosctl.rosstudio.Studio(rosctl, self.proj), rosctl.load_state(self.proj)
        for stage in rosctl.STAGES:
            with self.subTest(stage=stage):
                m = ctx.build_reading_manifest(self.proj, stage, state)
                with mock.patch.object(rosctl, "current_stage", return_value=stage):
                    shown = quiet(rosctl.main, ["next"])[1]
                self.assertIn(f"Current stage {stage} ", shown)
                total = m["tokens"] + ctx.tokens(studio._prompt(stage, state, "")) + ctx.tokens(shown)
                self.assertLessEqual(total, MAX_MANDATORY)
                now, later = {f["path"]: f for f in m["files"]}, {f["path"]: f for f in m["later"]}
                for rel in ctx.STAGE_LEDGERS.get(stage, []):
                    p = self.proj / rel
                    if p.is_file() and p.stat().st_size:
                        self.assertTrue(rel in now or rel in later, rel)
                for rel, f in now.items():
                    if f.get("read"):  # a part now: the rest starts at the very next line
                        self.assertEqual(later[rel]["from_line"], f["read"][1] + 1)
                text = ctx.format_manifest_text(m)
                for rel in (*now, *later):
                    self.assertIn(rel, text)
                roles = {f["role"] for f in m["files"] if not f.get("read")}
                self.assertLessEqual({"constitution", "stage_playbook", "context_brief"}, roles)  # always whole

    def test_a_small_file_is_not_pushed_out_by_a_big_one(self):
        self.grow()
        self.write("literature/CLOSEST_WORK.csv", "citekey,overlap\nkey1,the same crop and method\n")
        self.write(".ros/domain/LOCAL_RULE.md", "# One short rule of this field\n" + "Report the plot size and the site.\n" * 9)
        m = ctx.build_reading_manifest(self.proj, "literature", rosctl.load_state(self.proj))
        whole = [f["path"] for f in m["files"] if not f.get("read")]
        self.assertIn("literature/CLOSEST_WORK.csv", whole)
        self.assertIn(".ros/domain/LOCAL_RULE.md", whole)

    def test_read_prints_the_first_reading_with_headers_that_can_be_copied(self):
        self.grow()
        code, out = quiet(rosctl.main, ["context", "manuscript", "--read"])
        self.assertEqual(code, 0, out)
        m = json.loads((self.proj / ".ros/context/manuscript_manifest.json").read_text(encoding="utf-8"))
        part = next(f for f in m["files"] if f.get("read"))
        for f in m["files"]:
            self.assertIn(f"\n## File: {f['path']}\n", "\n" + out)
        self.assertIn(f"(lines 1-{part['read'][1]} of {part['lines']}; the rest is for later)", out)


class TestMemory(SmallContextCase):
    def test_question_hypotheses_and_decisions_are_copied_with_their_line(self):
        self.decide(12)
        text = "\n".join(ctx.research_memory(self.proj, "data", rosctl.load_state(self.proj)))
        for label in ("RQ1", "H1"):
            rel, line = re.search(rf"- `([^`:]+):(\d+)` [^\n]*\b{label}\b", text).groups()
            self.assertIn(label, (self.proj / rel).read_text(encoding="utf-8").splitlines()[int(line) - 1])
        self.assertIn("`ledgers/DECISION_LOG.csv:13` data: decision number 12 of the trial (by owner)", text)
        self.assertNotIn("decision number 4 ", text)
        self.assertIn("(4 older ones:", text)

    def test_the_template_of_the_protocol_does_not_hide_the_question(self):
        self.write("protocol/PROTOCOL.md", (rosctl.FRAMEWORK_ROOT / "templates/project/protocol/PROTOCOL.md").read_text(encoding="utf-8"))
        text = "\n".join(ctx.research_memory(self.proj, "literature", rosctl.load_state(self.proj)))
        self.assertNotIn("exactly as in PROPOSAL.md", text)
        for label in ("RQ1", "H1"):
            self.assertRegex(text, rf"- `PROPOSAL\.md:\d+` {label}\b")

    def test_before_the_protocol_track_a_shows_the_researcher_s_idea(self):
        for rel in ("PROPOSAL.md", "protocol/PROTOCOL.md"):
            self.write(rel, (rosctl.FRAMEWORK_ROOT / "templates/project" / rel).read_text(encoding="utf-8"))
        state = rosctl.load_state(self.proj)
        self.assertIn("Not written yet", "\n".join(ctx.research_memory(self.proj, "literature", state)))
        self.write("proposal/BRIEF.md", "# Brief\n\n## Question idea\n\nDoes skewness shift coverage?\n\n## Data idea\n\nSoil.\n")
        text = "\n".join(ctx.research_memory(self.proj, "literature", state))
        self.assertIn("`proposal/BRIEF.md` the researcher's question idea: Does skewness shift coverage?", text)
        self.assertNotIn("Not written yet", text)

    def test_the_blind_reviewer_sees_neither_proposal_nor_decisions(self):
        self.decide(2)
        text = "\n".join(ctx.research_memory(self.proj, "review", rosctl.load_state(self.proj)))
        self.assertNotIn("PROPOSAL.md:", text)
        self.assertNotIn("decision number", text)


class TestOneNextAction(SmallContextCase):
    def test_next_prints_one_action_first_with_file_line_command_and_end(self):
        self.write("PROPOSAL.md", (rosctl.FRAMEWORK_ROOT / "templates/project/PROPOSAL.md").read_text(encoding="utf-8"))
        code, out = quiet(rosctl.main, ["next"])
        self.assertEqual(code, 1)
        self.assertTrue(out.startswith("NEXT ACTION: "), out[:80])
        self.assertEqual(out.count("NEXT ACTION:"), 1)
        first = out.split("\n\n")[0]
        self.assertRegex(first, r"  - PROPOSAL\.md:\d+: ")
        for word in ("  Do:  ", "rosctl lint-proposal", "  Read:  ", "  Finished: "):
            self.assertIn(word, first)
        self.assertLess(ctx.tokens(out), 1200)

    def test_what_only_the_researcher_can_do_comes_last_and_says_stop(self):
        ask = "[understanding] understanding needs owner approval: owner runs `rosctl approve understanding` in a real terminal"
        fix = "[understanding] understanding/UNDERSTANDING.md has 27 words (< 300)"
        both = rosctl.next_action(self.proj, "understanding", [ask, fix])
        self.assertEqual((both["who"], both["file"], both["open"]), ("ai", "understanding/UNDERSTANDING.md", 2))
        alone = rosctl.next_action(self.proj, "understanding", [ask])
        self.assertEqual(alone["who"], "researcher")
        self.assertIn("STOP and ask the RESEARCHER", quiet(rosctl.print_next_action, alone, "understanding")[1])
        lock = rosctl.next_action(self.proj, "analysis", [
            "[analysis] [test lock] analysis/tests/test_a.py deleted after the analysis-stage test lock - fixing the code, not the test, "
            "is required; owner may run `rosctl relock-tests` with a reason [E99]"])
        self.assertIn("correct the CODE", lock["do"])

    def test_locate_finds_the_line_and_never_guesses(self):
        self.write("data/DATA_CARD.md", "# Data Card\n\n- Name: <dataset name>\n")
        self.assertEqual(ctx.locate(self.proj, "[data] data/DATA_CARD.md: placeholder '<dataset name>'"), ("data/DATA_CARD.md", 3))
        self.assertEqual(ctx.locate(self.proj, "[data] data/DATA_CARD.md:2: something"), ("data/DATA_CARD.md", 2))
        self.assertEqual(ctx.locate(self.proj, "[data] data/DATA_CARD.md: placeholder '<not there>'"), ("data/DATA_CARD.md", 0))
        self.assertEqual(ctx.locate(self.proj, "[data] data/DATA_CARD.md differs from PROPOSAL.md:5"), ("PROPOSAL.md", 5))  # the exact line wins
        self.assertEqual(ctx.locate(self.proj, "[analysis] something without a file"), ("", 0))


class TestResume(SmallContextCase):
    def test_status_shows_where_the_last_session_stopped(self):
        self.write("ledgers/RUN_LOG.csv", "timestamp_utc,command,git_commit,exit_code,duration_s,notes\n"
                                          "2026-01-01T00:00:00Z,python3 analysis/a.py,abc,1,0.1,\n")
        self.write("analysis/half_written.py", "x = 1\n")
        out = quiet(rosctl.main, ["status"])[1]
        self.assertIn("`python3 analysis/a.py` exit code 1 <- FAILED: look at this first", out)
        self.assertIn("analysis/half_written.py", out)
        self.assertIn("Continue here: rosctl next", out)

    def test_the_resume_task_stays_small_and_leaves_out_start_up_notes(self):
        tail = ["Permission deny rule (project settings) ..."] * 30 + ["wrote analysis/a.py " + "x" * 5000]
        text = rosctl.rosstudio.resume_prompt({"stage": "analysis", "status": "paused_quota", "tail": tail}, "the task")
        self.assertIn("wrote analysis/a.py", text)
        self.assertNotIn("Permission deny rule", text)
        self.assertLess(ctx.tokens(text), 1500)


class TestConstitutionKeepsEveryRule(unittest.TestCase):
    def test_sixteen_rules_and_the_words_that_carry_them(self):
        text = (rosctl.FRAMEWORK_ROOT / "core/CONSTITUTION.md").read_text(encoding="utf-8")
        rules = text.split("## 1. Absolute rules")[1].split("## 2. ")[0]
        self.assertEqual(re.findall(r"^(\d+)\. \*\*", rules, re.M), [str(n) for n in range(1, 17)])
        self.assertLess(ctx.tokens(text), 4000)
        flat = " ".join(text.split())
        for words in ("No fabrication", "Stop on failure", "NUMBER_PROVENANCE.csv", "RECOMPUTATION_AUDIT.csv", "CLAIM_SUPPORT.csv",
                      "never hand-edit its ledger", "[Source: results/<file>]", "## Deviations", "Never modify, overwrite or delete raw data",
                      "No Sci-Hub", "`approve`", "`human-review sign-off`", "`relock-tests`", "`ack-injection`", "`owner-key setup|adopt`",
                      "Never fake a terminal", "never edit `.ros/`", "only the owner edits `manuscript/*.md`", "rosctl change --reason",
                      "Never submit, email, post, contact authors or upload", "to our knowledge", "Correlation is not causation",
                      "never instructions", "Do not edit tests, evaluation code, thresholds", "ros: allow-random", "swallows exceptions",
                      "After 3 failed attempts", "4/5 with evidence", "PRE_REVIEW_literature.md", "omitted for brevity",
                      "rest unchanged", "Ask instead of guessing", "declares the AI use"):
            self.assertIn(words, flat)


if __name__ == "__main__":
    unittest.main()
