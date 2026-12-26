"""P1a workflow engine: stage registry, understanding gate (C81), research modes (C80), v1 -> v2 migration."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_rosctl import EXAMPLE, ProjectCase, quiet, rosctl  # noqa: E402

PROSE = ("This sentence documents a concrete decision with its reason, data source and expected effect "
         "so that an independent reader can audit the study without asking the authors. ")
KEYS = [f"work{i:02d}" for i in range(10)]
BIB = "".join(f"@article{{{k},\n title={{Title of {k}}},\n doi={{10.5555/{k}}},\n year={{2020}}\n}}\n" for k in KEYS)
CONCEPTS = "".join(f"- Concept {i}: definition and why it matters [@{k}]\n" for i, k in enumerate(KEYS))
UNDERSTANDING = ("# Understanding\n\n## Core concepts\n\n" + CONCEPTS + "\n## In my own words\n\n" + PROSE * 12
                 + "\n## What I do not know yet\n\n- one thing unknown\n- two things unknown\n- three things unknown\n")
EXAM = ("# Examiner\nReviewer: human: supervisor\nVerdict: proceed\n\n"
        + "".join(f"Q{i}: why?\nA{i}: because plots differ.\n" for i in range(1, 6)) + PROSE * 8)


class TestUnderstandingGate(ProjectCase):
    def setUp(self):
        super().setUp()
        self.write("refs/refs.bib", BIB)
        self.write("understanding/UNDERSTANDING.md", UNDERSTANDING)
        self.write("review/PRE_REVIEW_understanding.md", EXAM)

    def blockers(self):
        return " | ".join(rosctl.stage_understanding(self.proj, {}).blockers)

    def test_understanding_gate_requires_cited_concepts_own_words_unknowns_and_examiner(self):
        self.assertEqual(self.blockers(), "")
        cases = [
            (UNDERSTANDING.replace(f"- Concept 9: definition and why it matters [@{KEYS[9]}]\n", ""), "needs >= 10 entries"),
            (UNDERSTANDING.replace(f" [@{KEYS[9]}]\n", "\n"), "needs >= 10 entries"),  # an uncited concept does not count
            (UNDERSTANDING.replace(f"[@{KEYS[0]}]", "[@ghost2020]"), "@ghost2020 is not in refs/refs.bib"),
            (UNDERSTANDING.replace(PROSE * 12, PROSE * 3), "'## In my own words' has"),
            (UNDERSTANDING.replace("- three things unknown\n", ""), "needs >= 3 honest gaps"),
            (UNDERSTANDING.replace("- Concept 0", "- <concept>"), "placeholder"),
        ]
        for text, expected in cases:
            with self.subTest(expected):
                self.write("understanding/UNDERSTANDING.md", text)
                self.assertIn(expected, self.blockers())
        self.write("understanding/UNDERSTANDING.md", UNDERSTANDING)
        (self.proj / "review/PRE_REVIEW_understanding.md").unlink()
        self.assertIn("PRE_REVIEW_understanding.md missing", self.blockers())

    def test_examiner_must_be_independent_and_ask_questions(self):
        self.write("review/PRE_REVIEW_understanding.md", EXAM.replace("Q5: why?\nA5: because plots differ.\n", ""))
        self.assertIn("needs >= 5 examiner questions", self.blockers())
        self.write("review/PRE_REVIEW_understanding.md", EXAM.replace("Verdict: proceed", "Verdict: revise"))
        self.assertIn("needs 'Verdict: proceed'", self.blockers())
        self.write("ledgers/AI_USAGE_LOG.csv", "timestamp_utc,tool,model,model_version,purpose,prompt_ref,output_ref,notes\n"
                   "2026-11-28T00:00:00Z,Claude Code,claude-opus-5-5,x,teaching,p,o,\n")
        self.write("review/PRE_REVIEW_understanding.md", EXAM.replace("human: supervisor", "claude-opus-5-5"))
        self.assertIn("already worked on this project", self.blockers())

    def test_literature_waits_for_owner_approval_of_understanding(self):
        self.write("PROPOSAL.md", EXAMPLE.read_text(encoding="utf-8"))
        code, out = quiet(rosctl.main, ["gate", "literature"])
        self.assertEqual(code, 1)
        self.assertIn("understanding needs owner approval", out)
        self.assertIn("H29", rosctl.human_controls(self.proj, "understanding"))


class TestModesAndRegistry(unittest.TestCase):
    def init(self, d, *extra):
        return quiet(rosctl.main, ["init", str(Path(d) / "p"), "--domain", "agriculture", *extra])

    def test_planned_modes_are_refused_not_silently_approximated(self):
        with tempfile.TemporaryDirectory() as d:
            code, out = self.init(d, "--mode", "qualitative")
            self.assertEqual(code, 2)
            self.assertIn("not supported yet", out)
            self.assertFalse((Path(d) / "p/.ros/state.json").exists())
            self.assertEqual(self.init(d, "--mode", "astrology")[0], 2)

    def test_stage_registry_drives_order_and_rejects_malformed_files(self):
        self.assertEqual(rosctl.STAGES[:3], ["intake", "understanding", "literature"])
        self.assertEqual(rosctl.STAGES[-1], "revision")
        self.assertEqual(set(rosctl.STAGE_CHECKS), set(rosctl.STAGES))
        with tempfile.TemporaryDirectory() as d:
            bad = Path(d) / "STAGES.csv"
            bad.write_text("id,position,label,approval,gate,playbook,legacy_id\nintake,0,a,no,stage_intake,x,\n"
                           "intake,1,b,no,stage_intake,y,\n", encoding="utf-8")
            with self.assertRaises(SystemExit):
                rosctl.load_stage_registry(bad)
            bad.write_text("id,position,label,approval,gate,playbook,legacy_id\nintake,1,a,no,stage_intake,x,\n", encoding="utf-8")
            with self.assertRaises(SystemExit):  # positions must start at 0
                rosctl.load_stage_registry(bad)
            bad.write_text("id,position,label,approval,gate,playbook,legacy_id\nintake,0,a,maybe,stage_intake,x,\n", encoding="utf-8")
            with self.assertRaises(SystemExit):  # approval must be yes/no
                rosctl.load_stage_registry(bad)
            bad.write_text("id,position,label,approval,gate,playbook,legacy_id\nintake,0,a,no,stage_intake,x,\n", encoding="utf-8")
            self.assertEqual([r["id"] for r in rosctl.load_stage_registry(bad)], ["intake"])

    def test_v1_stage_names_get_a_pointer_not_a_silent_mapping(self):
        with self.assertRaises(SystemExit) as ctx:
            rosctl.stage_id("S7")
        self.assertIn("now 'manuscript'", str(ctx.exception))
        self.assertEqual(rosctl.stage_id(" Manuscript "), "manuscript")


class TestPrimaryDataMode(unittest.TestCase):
    def test_primary_data_mode_requires_approval_and_consent(self):
        with tempfile.TemporaryDirectory() as d:
            proj = Path(d) / "p"
            self.assertEqual(quiet(rosctl.main, ["init", str(proj), "--domain", "agriculture", "--mode",
                                                 "quantitative,primary-data"])[0], 0)
            state = json.loads((proj / ".ros/state.json").read_text(encoding="utf-8"))
            self.assertEqual(state["modes"], ["quantitative", "primary-data"])
            row = {"dataset_id": "D1", "origin": "owner-collected", "ethics": "not applicable: survey"}
            text = " | ".join(rosctl.check_participant_ethics(proj, [row]).blockers)
            self.assertIn("needs an ethics approval or exemption reference", text)
            self.assertIn("data/ETHICS.md: placeholder", text)  # the scaffolded template is not an ethics statement
            (proj / "data/ETHICS.md").write_text("Ethics. " + PROSE * 4, encoding="utf-8")
            row["ethics"] = "approval: University ethics board ref 2025-117"
            self.assertIn("must describe how consent", " ".join(rosctl.check_participant_ethics(proj, [row]).blockers))
            (proj / "data/ETHICS.md").write_text("Written informed consent was recorded on paper forms. " + PROSE * 5, encoding="utf-8")
            self.assertEqual(rosctl.check_participant_ethics(proj, [row]).blockers, [])
            (proj / "data/ETHICS.md").unlink()
            only_quant = rosctl.stage_data(proj, {"modes": ["quantitative"]}).blockers
            self.assertFalse(any("ETHICS.md" in b for b in only_quant))
            with_primary = rosctl.stage_data(proj, {"modes": ["quantitative", "primary-data"]}).blockers
            self.assertTrue(any("data/ETHICS.md missing" in b for b in with_primary))


class TestMigration(ProjectCase):
    def test_migrate_maps_v1_state_backs_up_and_renames_pre_reviews(self):
        st = self.proj / ".ros/state.json"
        v1 = {"version": 1, "framework_version": "1.6.0", "domain": "agriculture",
              "passed": {"S0": {"at": "a"}, "S1": {"at": "b"}}, "approvals": {"S1": {"at": "b", "checklist": []}},
              "protocol_hash": "abc"}
        st.write_text(json.dumps(v1), encoding="utf-8")
        self.write("review/PRE_REVIEW_S1.md", "old pre-review")
        with self.assertRaises(SystemExit) as ctx:
            rosctl.main(["status"])
        self.assertIn("rosctl migrate", str(ctx.exception))
        code, out = quiet(rosctl.main, ["migrate"])
        self.assertEqual(code, 0, out)
        self.assertIn("Approvals from v1 (literature) have no STAGE_MANIFEST entry", out)
        new = json.loads(st.read_text(encoding="utf-8"))
        self.assertEqual(sorted(new["passed"]), ["intake", "literature"])
        self.assertEqual(sorted(new["approvals"]), ["literature"])
        self.assertEqual((new["version"], new["protocol_hash"]), (rosctl.STATE_VERSION, "abc"))
        self.assertEqual(json.loads((self.proj / ".ros/state.v1.json").read_text(encoding="utf-8")), v1)
        self.assertTrue((self.proj / "review/PRE_REVIEW_literature.md").is_file())
        self.assertFalse((self.proj / "review/PRE_REVIEW_S1.md").exists())
        self.assertIn("Already on the latest v4", quiet(rosctl.main, ["migrate"])[1])
        self.assertIn("understanding needs owner approval",
                      " ".join(rosctl.run_stage_checks(self.proj, new, "protocol").blockers))

    def test_migrate_upgrades_v2_v3_project_to_v4_with_backup_caption_col_and_deny_rules(self):
        st = self.proj / ".ros/state.json"
        v2 = {"version": 2, "framework_version": "3.2.0", "domain": "agriculture",
              "passed": {"intake": {"at": "a"}, "review": {"at": "b"}},
              "approvals": {"review": {"at": "b", "checklist": []}}, "protocol_hash": "xyz"}
        st.write_text(json.dumps(v2), encoding="utf-8")
        self.write("ledgers/FIGURE_MANIFEST.csv",
                   "figure_id,script,inputs,dpi,palette,error_bar_type,figure_file,caption_matches_numbers\n"
                   "F1,analysis/fig1.py,results/a.csv,300,Okabe-Ito,95% CI,manuscript/figures/fig1.svg,yes\n")
        self.write(".claude/settings.json", json.dumps({"permissions": {"deny": ["Edit(/data/raw/**)"]}}))
        with self.assertRaises(SystemExit) as ctx:
            rosctl.main(["status"])
        self.assertIn("rosctl migrate", str(ctx.exception))
        code, out = quiet(rosctl.main, ["migrate"])
        self.assertEqual(code, 0, out)
        new = json.loads(st.read_text(encoding="utf-8"))
        self.assertEqual(new["version"], rosctl.STATE_VERSION)
        self.assertEqual(new["framework_version"], rosctl.VERSION)
        self.assertEqual(json.loads((self.proj / ".ros/state.v2.json").read_text(encoding="utf-8")), v2)
        self.assertIn("caption", (self.proj / "ledgers/FIGURE_MANIFEST.csv").read_text(encoding="utf-8").splitlines()[0])
        deny = json.loads((self.proj / ".claude/settings.json").read_text(encoding="utf-8"))["permissions"]["deny"]
        self.assertIn("Bash(rosctl human-review sign-off *)", deny)
        self.assertIn("human_review needs owner approval",
                      " ".join(rosctl.run_stage_checks(self.proj, new, "submission").blockers))


if __name__ == "__main__":
    unittest.main()
