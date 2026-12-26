"""Tests for Section 3: versioned hallucination-resistant brain prompt templates (`core/prompts/*.md`)."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_rosctl import EXAMPLE, ProjectCase, rosctl  # noqa: E402

import rosprompts  # noqa: E402


REQUIRED_TEMPLATES = ("stage_task", "resume_checkpoint", "human_review_suggest", "review_panel")
MIN_PROMPT_CHARS = 500
MAX_PROMPT_CHARS = 8000


class TestVersionedPromptTemplates(ProjectCase):
    def test_all_prompt_templates_have_valid_version_headers_and_required_sections(self):
        for name in REQUIRED_TEMPLATES:
            ver, raw = rosprompts.load_template(name)
            self.assertRegex(ver, r"^\d+\.\d+\.\d+$", name)
            self.assertIn("UNKNOWN — needs researcher", raw, f"{name} missing UNKNOWN stop-marker rule")
            self.assertIn("Mandatory Self-Check List", raw, f"{name} missing end self-check list")
            self.assertIn("rosctl context", raw, f"{name} missing context step")
        # Missing or mismatched prompt_version header must raise ValueError
        import tempfile
        from unittest import mock
        with tempfile.TemporaryDirectory() as tmp:
            bad_dir = Path(tmp)
            (bad_dir / "bad_tpl.md").write_text("# No version header\nBody\n", encoding="utf-8")
            with mock.patch.object(rosprompts, "PROMPTS_DIR", bad_dir):
                with self.assertRaises(ValueError):
                    rosprompts.load_template("bad_tpl")

    def test_stage_task_prompt_injects_writing_profile_context_hermes_and_stays_bounded(self):
        # Missing writing_profile surfaces 'UNKNOWN — needs researcher'
        self.assertTrue(rosprompts.format_writing_profile(None).startswith("- Status: UNKNOWN — needs researcher\n"))
        p_missing = rosctl.rosstudio.agent_prompt(
            self.proj, "manuscript", "Evidence-bound manuscript", {},
            "q1-pipeline/stages/08_manuscript.md", ["[manuscript] missing caption"],
            extra="Keep tables concise.", learned_lessons=["[HLR-1] Always report units on colourbars."],
            writing_profile={},
        )
        self.assertGreaterEqual(len(p_missing), MIN_PROMPT_CHARS)
        self.assertLessEqual(len(p_missing), MAX_PROMPT_CHARS)
        for must in (
            str(self.proj),
            "manuscript",
            "rosctl context manuscript",
            "rosctl context manuscript --save-from",
            "rosctl context manuscript --check",
            "UNKNOWN — needs researcher",
            "rosctl run -- <command>",
            "rosctl add-ref",
            "rosctl gate manuscript",
            "review/SCOPE_PROPOSALS.md",
            "Always report units on colourbars.",
            "missing caption",
            "Keep tables concise.",
            "Mandatory Self-Check List",
        ):
            self.assertIn(must, p_missing)

        # Populated writing_profile from EXAMPLE repeats exact profile fields
        self.write("PROPOSAL.md", EXAMPLE.read_text(encoding="utf-8"))
        wp = rosctl.roslang.effective_writing_profile(self.proj)
        p_ok = rosctl.rosstudio.agent_prompt(
            self.proj, "manuscript", "Evidence-bound manuscript", {},
            "q1-pipeline/stages/08_manuscript.md", [], writing_profile=wp,
        )
        self.assertIn("author_count: multiple (2)", p_ok)
        self.assertIn("english_variant: UK", p_ok)
        self.assertIn("manuscript_language: English", p_ok)

    def test_resume_human_review_and_review_panel_prompts_are_well_formed_and_bounded(self):
        rp = rosctl.rosstudio.resume_prompt(
            {"stage": "analysis", "agent_name": "Codex", "status": "paused_quota", "reason": "429", "tail": ["ran step 1"]},
            "ORIGINAL TASK",
        )
        self.assertTrue(MIN_PROMPT_CHARS <= len(rp) <= MAX_PROMPT_CHARS)
        self.assertIn("RESUME FROM CHECKPOINT", rp)
        self.assertIn("rosctl context analysis --check", rp)
        self.assertIn("rosctl gate analysis", rp)
        self.assertIn("UNKNOWN — needs researcher", rp)

        hp = rosprompts.render_human_review_suggest(
            self.proj, "r1", "review/HUMAN_REVIEW_SUGGESTIONS_r1.md",
            writing_profile={"author_count": "single (1)", "manuscript_language": "English", "english_variant": "US",
                             "discipline_style": "STEM", "voice_preference": "mostly passive"},
            learned_lessons=["[HLR-2] Avoid contractions."],
        )
        self.assertTrue(MIN_PROMPT_CHARS <= len(hp) <= MAX_PROMPT_CHARS)
        self.assertIn("NEVER directly edit `manuscript/*.md`", hp)
        self.assertIn("author_count: single (1)", hp)
        self.assertIn("Avoid contractions.", hp)

        for role in ("editor", "methods", "domain", "reproducibility"):
            rv = rosprompts.render_review_panel(self.proj, role, "Field Crops Research", f"review/REVIEW_{role}_v1.md")
            self.assertTrue(MIN_PROMPT_CHARS <= len(rv) <= MAX_PROMPT_CHARS)
            self.assertIn("SCORE|<dimension_id>|<1-5>|<evidence with file:line>", rv)
            self.assertIn("UNKNOWN — needs researcher", rv)

    def test_after_a_round_of_human_edits_the_brain_gets_the_suggestions_only_task(self):
        import rosstudio
        ask = lambda: rosstudio.agent_prompt(self.proj, "human_review", "Human review", {}, "", [], extra="Note from the researcher.")
        self.assertNotIn("Suggestions-Only Task", ask())  # no round yet: the ordinary stage task
        self.write("review/HUMAN_REVIEW_ROUNDS.csv", "round,suggestions_file\nr1,review/HUMAN_REVIEW_SUGGESTIONS_r1.md\n"
                                                     "r2,review/HUMAN_REVIEW_SUGGESTIONS_r2.md\n")
        prompt = ask()
        self.assertIn("Suggestions-Only Task", prompt)
        self.assertIn("Write ONLY to `review/HUMAN_REVIEW_SUGGESTIONS_r2.md`", prompt)
        self.assertIn("Note from the researcher.", prompt)


if __name__ == "__main__":
    unittest.main()
