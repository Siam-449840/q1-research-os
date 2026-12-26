"""Tests for Phase F — Honest & safe AI declaration hardening (C43, C117)."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_rosctl import ProjectCase, rosctl  # noqa: E402

rosmanu = rosctl.rosmanu


class TestAiDeclarationHardening(ProjectCase):
    def setUp(self):
        super().setUp()
        self.write(
            "ledgers/AI_USAGE_LOG.csv",
            "timestamp_utc,stage,tool,model,model_version,purpose,human_verified\n"
            "2026-12-07T00:00:00Z,analysis,Claude Code,claude,4.5,writing and testing analysis code,yes\n"
            "2026-12-07T01:00:00Z,manuscript,Codex,gpt,5,language editing and verification,yes\n",
        )

    def test_self_sabotaging_wording_and_coauthorship_claims_blocked(self):
        bad_samples = [
            "This study is an autonomous AI paper prepared for submission.",
            "The analysis was generated end-to-end by AI.",
            "This manuscript was produced without human oversight.",
            "The researcher did nothing after prompting.",
            "The paper was co-authored by ChatGPT.",
            "AI wrote the entire manuscript.",
        ]
        for s in bad_samples:
            blockers, _ = rosmanu.check_declaration_wording("manuscript/manuscript.md", s)
            self.assertTrue(blockers, f"should block: {s}")
            self.assertIn("[C117]", blockers[0])

    def test_false_denial_contradicting_ai_log_is_blocked(self):
        # Sneaky case: mentions the logged tool names while denying AI use!
        self.write(
            "manuscript/manuscript.md",
            "# Paper\n\n## Declaration of generative AI use\n"
            "We did not use any generative AI tools such as Claude Code or Codex in preparing this manuscript.\n",
        )
        rep = rosctl.check_ai_log(self.proj)
        self.assertFalse(rep.ok)
        self.assertTrue(any("denies AI use" in b for b in rep.blockers))

        self.write("manuscript/manuscript.md", "# Paper\n\n## Declaration of generative AI use\n"
                   "The author used Claude Code for analysis code and Codex for language editing, and checked both.\n")
        self.assertTrue(rosctl.check_ai_log(self.proj).ok)
        self.assertTrue(rosctl.check_ai_declaration(self.proj).ok)
        self.assertTrue(rosctl.check_ai_wording(self.proj).ok)

    def test_submission_requires_verifiable_ai_policy_url_in_journal_check(self):
        self.write(
            "submission/JOURNAL_CHECK.csv",
            "journal,publisher,issn,quartile,quartile_source,checked_date,scope_fit,apc_or_route,ai_policy_url,owner_verified\n"
            "Journal X,Elsevier,0000-0000,Q1,SJR 2025,2026-12-07,yes,subscription,TBD,yes\n",
        )
        rep = rosctl.stage_submission(self.proj, {})
        self.assertTrue(any("ai_policy_url" in b for b in rep.blockers))

        self.write(
            "submission/JOURNAL_CHECK.csv",
            "journal,publisher,issn,quartile,quartile_source,checked_date,scope_fit,apc_or_route,ai_policy_url,owner_verified\n"
            "Journal X,Elsevier,0000-0000,Q1,SJR 2025,2026-12-07,yes,subscription,https://www.elsevier.com/about/policies-and-standards/generative-ai-policies-for-journals,yes\n",
        )
        rep2 = rosctl.stage_submission(self.proj, {})
        self.assertFalse(any("ai_policy_url" in b for b in rep2.blockers))


if __name__ == "__main__":
    unittest.main()
