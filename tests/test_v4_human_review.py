"""Tests for Phase D — Stage `human_review` & deep revision loop (C126, H30)."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_rosctl import ProjectCase, quiet, rosctl  # noqa: E402

roshuman = rosctl.roshuman
roshermes = rosctl.roshermes


class TestHumanReviewStage(ProjectCase):
    def setUp(self):
        super().setUp()
        self.xdg = tempfile.TemporaryDirectory()
        self.env = {**os.environ, "XDG_DATA_HOME": self.xdg.name}
        self.write(
            "manuscript/manuscript.md",
            "# Yield study\n\n## Introduction\nInitial draft text with citation [@work00].\n\n"
            "## Methods\nCross-validation methods.\n\n## Results\nMean gain was modest.\n\n"
            "## Discussion\nScope is limited to test sites.\n",
        )
        self.write(
            "refs/refs.bib",
            "@article{work00, title={Example}, author={Doe, A.}, year={2024}, doi={10.1000/work00}}\n",
        )
        self.write(
            "ledgers/REFERENCE_VERIFICATION.csv",
            "citekey,status,title_similarity,registered_title,doi\nwork00,verified,1.0,Example,10.1000/work00\n",
        )
        self.write(
            "ledgers/CLAIM_SUPPORT.csv",
            "claim_id,manuscript_location,claim_summary,citekeys,quoted_evidence,evidence_verified\n"
            "CL1,manuscript/manuscript.md:4,Initial draft text,work00,Example quote,yes\n",
        )
        self.write(
            "ledgers/AI_USAGE_LOG.csv",
            "timestamp_utc,stage,tool,model,model_version,purpose,human_verified\n"
            "2026-12-01T00:00:00Z,manuscript,Claude Code,claude,4,language editing,yes\n",
        )

    def tearDown(self):
        self.xdg.cleanup()
        super().tearDown()

    def test_human_review_brief_multi_round_hermes_and_freeze(self):
        st = rosctl.load_state(self.proj)
        # Generating brief writes bilingual EN + BN file and baseline snapshot
        brief_path = roshuman.write_brief(self.proj, st)
        brief_text = brief_path.read_text(encoding="utf-8")
        self.assertIn("Human Review Brief", brief_text)
        self.assertIn("হিউম্যান রিভিউ ব্রিফ", brief_text)
        self.assertIn("manuscript/manuscript.md", brief_text)
        self.assertIn(roshuman.SIGN_OFF_PHRASE, brief_text)
        self.assertTrue((self.proj / roshuman.BASELINE_REL).is_file())

        # Round 1: human edits manuscript directly -> analyse diffs, records Hermes lesson, writes r1 suggestions
        ms = self.proj / "manuscript/manuscript.md"
        ms.write_text(ms.read_text(encoding="utf-8").replace("Mean gain was modest.", "Mean yield gain remained modest across regions."), encoding="utf-8")
        r1 = roshuman.analyse_round(self.proj, st, lambda r, s: rosctl.Report("ok"), env=self.env)
        self.assertEqual(r1["round"], "r1")
        self.assertEqual(r1["files_changed"], ["manuscript/manuscript.md"])
        self.assertGreater(r1["lines_added"], 0)
        self.assertEqual(r1["lessons_recorded"], 1)
        self.assertTrue((self.proj / "review/HUMAN_REVIEW_SUGGESTIONS_r1.md").is_file())
        self.assertIn("suggestions ONLY", (self.proj / "review/HUMAN_REVIEW_SUGGESTIONS_r1.md").read_text(encoding="utf-8"))
        self.assertEqual(len(roshermes.load_lessons(self.env)), 1)

        # Round 2: second human edit produces r2 without overwriting r1
        ms.write_text(ms.read_text(encoding="utf-8").replace("Scope is limited to test sites.", "Scope is bounded to five test sites."), encoding="utf-8")
        r2 = roshuman.analyse_round(self.proj, st, lambda r, s: rosctl.Report("ok"), env=self.env)
        self.assertEqual(r2["round"], "r2")
        self.assertTrue((self.proj / "review/HUMAN_REVIEW_SUGGESTIONS_r2.md").is_file())
        rounds = rosctl.read_csv(self.proj / roshuman.ROUNDS_REL)
        self.assertEqual([r["round"] for r in rounds], ["r1", "r2"])
        self.assertEqual(len(roshermes.load_lessons(self.env)), 2)

    def test_human_review_lock_blocks_ai_edits_and_post_freeze_tampering(self):
        st = rosctl.load_state(self.proj)
        roshuman.write_brief(self.proj, st)
        self.assertTrue(roshuman.check_human_review_lock(self.proj, st).ok)

        # 1) AI edit marker inside manuscript blocks C126
        ms = self.proj / "manuscript/manuscript.md"
        good = ms.read_text(encoding="utf-8")
        ms.write_text(good + "\n<!-- edited-by-ai -->\n", encoding="utf-8")
        rep = roshuman.check_human_review_lock(self.proj, st)
        self.assertFalse(rep.ok)
        self.assertTrue(any("[C126]" in b and "AI-edit marker" in b for b in rep.blockers))
        ms.write_text(good, encoding="utf-8")

        # 2) Direct AI manuscript edit logged in AI_USAGE_LOG after baseline blocks C126
        ai_log = self.proj / "ledgers/AI_USAGE_LOG.csv"
        orig_log = ai_log.read_text(encoding="utf-8")
        ai_log.write_text(
            orig_log + "2026-12-07T10:00:00Z,human_review,Codex,gpt,5,directly edited manuscript prose,no\n",
            encoding="utf-8",
        )
        rep2 = roshuman.check_human_review_lock(self.proj, st)
        self.assertFalse(rep2.ok)
        self.assertTrue(any("[C126]" in b and "direct AI manuscript edit" in b for b in rep2.blockers))
        # Suggestions-only AI log entry is allowed!
        ai_log.write_text(
            orig_log + "2026-12-07T10:00:00Z,human_review,Codex,gpt,5,suggestions-only feedback in HUMAN_REVIEW_SUGGESTIONS_r1.md,yes\n",
            encoding="utf-8",
        )
        self.assertTrue(roshuman.check_human_review_lock(self.proj, st).ok)

        # 3) Post-sign-off freeze tampering blocks C126
        st["human_review_freeze"] = roshuman.freeze_manuscript(self.proj, st)
        self.assertTrue(roshuman.check_human_review_lock(self.proj, st).ok)
        ms.write_text(good + "\nSneaky post-signoff edit.\n", encoding="utf-8")
        rep3 = roshuman.check_human_review_lock(self.proj, st)
        self.assertFalse(rep3.ok)
        self.assertTrue(any("[C126]" in b and "I ACCEPT FINAL MANUSCRIPT" in b for b in rep3.blockers))

    def test_human_review_sign_off_requires_exact_phrase_and_freezes_manuscript(self):
        # 1) Refused inside AI session / non-TTY
        with mock.patch.dict(os.environ, {"CLAUDECODE": "1"}):
            code, out = quiet(rosctl.main, ["human-review", "sign-off"])
        self.assertEqual(code, 3)
        self.assertIn("REFUSED", out)

        # 2) Prepare passing stage + fresh packet, test wrong phrase rejected & exact phrase accepted
        st = rosctl.load_state(self.proj)
        roshuman.write_brief(self.proj, st)
        roshuman.analyse_round(self.proj, st, lambda r, s: rosctl.Report("ok"), env=self.env)
        import rospacket
        with mock.patch.object(rosctl, "run_stage_checks", return_value=rosctl.Report("human_review")), \
             mock.patch.object(rospacket, "run_stage_checks", return_value=rosctl.Report("human_review")), \
             mock.patch.object(rosctl, "approval_refusal", return_value=""):
            pcode, _ = quiet(rosctl.main, ["packet", "human_review"])
            self.assertEqual(pcode, 0)
            # Wrong phrase fails
            with mock.patch("builtins.input", side_effect=["yes", "I APPROVE human_review"]):
                code_bad, out_bad = quiet(rosctl.main, ["human-review", "sign-off"])
            self.assertEqual(code_bad, 1)
            self.assertIn("I ACCEPT FINAL MANUSCRIPT", out_bad)
            self.assertNotIn("human_review", rosctl.load_state(self.proj).get("approvals", {}))

            # Exact phrase succeeds and freezes manuscript SHA-256
            with mock.patch("builtins.input", side_effect=["yes", "I ACCEPT FINAL MANUSCRIPT"]):
                code_ok, out_ok = quiet(rosctl.main, ["human-review", "sign-off"])
            self.assertEqual(code_ok, 0, out_ok)
            self.assertIn("Manuscript frozen as submission candidate", out_ok)
            final_st = rosctl.load_state(self.proj)
            self.assertIn("human_review", final_st["approvals"])
            self.assertEqual(final_st["approvals"]["human_review"]["checklist"], ["H30"])
            self.assertTrue(final_st["human_review_freeze"]["bundle_sha256"])


if __name__ == "__main__":
    unittest.main()
