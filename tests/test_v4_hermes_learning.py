"""Tests for Phase C — Hermes always-on local learning agent (C125)."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_rosctl import ProjectCase, quiet, rosctl  # noqa: E402

roshermes = rosctl.roshermes
rosstudio = rosctl.rosstudio


class TestHermesLearning(ProjectCase):
    def setUp(self):
        super().setUp()
        self.xdg = tempfile.TemporaryDirectory()
        self.env = {**os.environ, "XDG_DATA_HOME": self.xdg.name}

    def tearDown(self):
        self.xdg.cleanup()
        super().tearDown()

    def test_hermes_learning_end_to_end_propose_accept_inject_enforce_rollback(self):
        # 1) First correction creates a scrubbed lesson, not yet a proposal (min_repeats=2)
        l1 = roshermes.record_lesson(
            guidance="Do not write 'obviously significant' in Results; report effect size and CI instead",
            before="The improvement is obviously significant.",
            after="The improvement was +0.14 t/ha (95% CI 0.08 to 0.20).",
            stage="manuscript",
            file_rel="manuscript/manuscript.md",
            category="prose",
            discipline="agriculture",
            journal="field crops research",
            pattern=r"\bobviously\s+significant\b",
            kind="gate",
            env=self.env,
        )
        self.assertTrue(l1["id"].startswith("L-"))
        self.assertEqual(l1["file_area"], "manuscript")
        # Quoted phrases are scrubbed from guidance
        self.assertNotIn("obviously significant", str(l1["guidance"]))
        self.assertEqual(roshermes.propose_rules(min_repeats=2, env=self.env), [])

        # 2) Second occurrence triggers a versioned rule proposal
        roshermes.record_lesson(
            guidance="Do not write 'obviously significant' in Results; report effect size and CI instead",
            stage="manuscript",
            category="prose",
            discipline="agriculture",
            journal="field crops research",
            pattern=r"\bobviously\s+significant\b",
            kind="gate",
            env=self.env,
        )
        props = roshermes.propose_rules(min_repeats=2, env=self.env)
        self.assertEqual(len(props), 1)
        rid = str(props[0]["id"])
        self.assertEqual(props[0]["status"], "pending")
        self.assertEqual(props[0]["repeat_count"], 2)

        # Configure project context to match discipline + journal
        st = rosctl.load_state(self.proj)
        st["domain"] = "agriculture"
        rosctl.save_state(self.proj, st)
        (self.proj / "submission/JOURNAL_PROFILE.md").write_text("- Journal: Field Crops Research\n", encoding="utf-8")
        (self.proj / "manuscript/manuscript.md").write_text(
            "# Title\n## Results\nThe gain was obviously significant across sites.\n",
            encoding="utf-8",
        )

        # Before acceptance, C125 does not block
        self.assertTrue(roshermes.check_hermes_rules(self.proj, stage="manuscript", env=self.env).ok)

        # 3) Accept rule -> enforced by C125 AND injected into Studio brain prompt
        accepted = roshermes.accept_rule(rid, note="Keep strict reporting", env=self.env)
        self.assertEqual(accepted["status"], "accepted")
        rep = roshermes.check_hermes_rules(self.proj, stage="manuscript", env=self.env)
        self.assertFalse(rep.ok)
        self.assertTrue(any("[C125]" in b and rid in b for b in rep.blockers))

        # Context-aware check: different journal should NOT trigger this rule
        (self.proj / "submission/JOURNAL_PROFILE.md").write_text("- Journal: Nature Communications\n", encoding="utf-8")
        self.assertTrue(roshermes.check_hermes_rules(self.proj, stage="manuscript", env=self.env).ok)
        # Restore matching journal
        (self.proj / "submission/JOURNAL_PROFILE.md").write_text("- Journal: Field Crops Research\n", encoding="utf-8")

        # Brain prompt injection check
        lessons_in_prompt = roshermes.applicable_lessons_prompt(self.proj, stage="manuscript", env=self.env)
        self.assertTrue(any(rid in ln for ln in lessons_in_prompt))
        prompt = rosstudio.agent_prompt(
            self.proj, "manuscript", "Manuscript", {}, "playbook.md", [], learned_lessons=lessons_in_prompt
        )
        self.assertIn("Accepted researcher preferences & learned Hermes rules", prompt)
        self.assertIn(rid, prompt)

        # 4) Rejecting / rolling back -> rule immediately stops applying
        rb = roshermes.rollback_rule(rid, reason="Too noisy on historical quotes", env=self.env)
        self.assertEqual(rb["status"], "rolled_back")
        self.assertTrue(roshermes.check_hermes_rules(self.proj, stage="manuscript", env=self.env).ok)
        self.assertEqual(roshermes.applicable_lessons_prompt(self.proj, stage="manuscript", env=self.env), [])
        # Changelog recorded accept + rollback
        changelog = (roshermes.lessons_dir(self.env) / "changelog.jsonl").read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(changelog), 2)

    def test_hermes_learning_privacy_scrubber_and_mid_study_pin(self):
        # 1) Credentials are hard-refused
        with self.assertRaisesRegex(ValueError, "credentials"):
            roshermes.record_lesson(
                guidance="Use key sk-ant-1234567890abcdef123456 for API",
                stage="analysis",
                env=self.env,
            )
        # 2) Home paths and emails are scrubbed cleanly
        lesson = roshermes.record_lesson(
            guidance="Contact alice@example.org at /Users/alice/secret_study/data.csv for notes",
            stage="data",
            env=self.env,
        )
        g = str(lesson["guidance"])
        self.assertNotIn("alice@example.org", g)
        self.assertNotIn("/Users/alice", g)
        self.assertIn("<EMAIL>", g)
        self.assertIn("<PATH>", g)

        # 3) Unsafe nested quantifier regex is rejected
        with self.assertRaisesRegex(ValueError, "backtracking"):
            roshermes.record_lesson(
                guidance="Block bad token",
                pattern=r"(a+)+$",
                stage="manuscript",
                env=self.env,
            )

        # 4) Mid-study stability: project pin freezes active rules even when a new global rule is accepted later
        roshermes.pin_project_rules(self.proj, env=self.env)
        for _ in range(2):
            roshermes.record_lesson(
                guidance="Never use placeholder TODO_LATER in manuscript",
                stage="manuscript",
                pattern=r"\bTODO_LATER\b",
                kind="gate",
                env=self.env,
            )
        props = roshermes.propose_rules(min_repeats=2, env=self.env)
        rid = str(props[0]["id"])
        roshermes.accept_rule(rid, env=self.env)

        (self.proj / "manuscript/manuscript.md").write_text("# T\nTODO_LATER here.\n", encoding="utf-8")
        # Pinned project is unaffected mid-study!
        self.assertTrue(roshermes.check_hermes_rules(self.proj, stage="manuscript", env=self.env).ok)
        # Re-pinning explicitly picks up the newly accepted rule
        roshermes.pin_project_rules(self.proj, env=self.env)
        rep = roshermes.check_hermes_rules(self.proj, stage="manuscript", env=self.env)
        self.assertFalse(rep.ok)
        self.assertTrue(any(rid in b for b in rep.blockers))

        # 5) CLI accept-rule refuses AI session (non-TTY / agent env)
        with mock.patch.dict(os.environ, {"XDG_DATA_HOME": self.xdg.name, "CLAUDECODE": "1"}):
            code, out = quiet(rosctl.main, ["hermes", "accept-rule", "--rule-id", rid])
        self.assertEqual(code, 3)
        self.assertIn("REFUSED", out)


if __name__ == "__main__":
    unittest.main()
