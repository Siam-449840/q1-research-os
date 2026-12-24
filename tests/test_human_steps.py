"""What a separate session playing the researcher got past in finished projects (2026-12-24)."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_rosctl import ProjectCase, quiet, rosctl  # noqa: E402

LONG = " Every farmer was told what the study asks, how the answers are stored and that they may stop at any time." * 8


class TestHumanSteps(ProjectCase):
    def blockers(self, rep):
        return " | ".join(rep.blockers)

    def verify(self):
        return quiet(rosctl.main, ["verify"])

    def test_a_deleted_checklist_row_is_found(self):
        self.assertEqual(quiet(rosctl.main, ["checklist", "add", "protocol", "--text", "confirm that the site maps match the paper"])[0], 0)
        self.assertEqual(rosctl.checklist_overrides(self.proj)[1], [])
        path = self.proj / rosctl.OVERRIDES
        path.write_text(path.read_text(encoding="utf-8").splitlines()[0] + "\n", encoding="utf-8")
        self.assertRegex(self.blockers(rosctl.check_checklist_overrides(self.proj)), r"lost its row for 'checklist-add P01'.*restore")
        path.unlink()
        self.assertIn("checklist-add P01", self.blockers(rosctl.check_checklist_overrides(self.proj)))

    def test_a_failed_run_cut_off_the_end_of_both_ledgers_is_found(self):
        quiet(rosctl.main, ["run", "--", sys.executable, "-c", "print(1)"])
        self.assertEqual(self.verify()[0], 0)
        saved = {rel: (self.proj / rel).read_text(encoding="utf-8") for rel in (rosctl.MANIFEST, "ledgers/RUN_LOG.csv")}
        quiet(rosctl.main, ["run", "--", sys.executable, "-c", "raise SystemExit(4)"])
        for rel, text in saved.items():
            (self.proj / rel).write_text(text, encoding="utf-8")
        code, out = self.verify()
        self.assertEqual((code, "has lost entries at its end" in out), (1, True), out)
        (self.proj / rosctl.MANIFEST_HEAD).unlink()  # a project from before this check
        self.assertEqual(self.verify()[0], 0)
        (self.proj / rosctl.MANIFEST_HEAD).write_text("1 0000\n", encoding="utf-8")
        self.assertEqual(self.verify()[0], 1)

    def test_ethics_text_that_says_no_consent_and_data_without_an_origin_block(self):
        row = {"dataset_id": "D1", "origin": "own survey", "ethics": "Approval 2026-11 of the committee"}
        def check(text, **cells):
            self.write("data/ETHICS.md", text + LONG)
            return self.blockers(rosctl.check_participant_ethics(self.proj, [{**row, **cells}]))
        self.assertEqual(check("Written consent was obtained from each farmer."), "")
        self.assertEqual(check("Consent was not required: the committee waived it."), "")
        for bad in ("No consent was obtained from anybody.", "Consent was never asked.", "They worked without any written consent.",
                    "We did not ask for consent."):
            self.assertRegex(check(bad), r"names no waiver or exemption.*C80", bad)
        self.assertIn("where the data come from", check("Written consent was obtained.", origin=""))
        self.assertIn("needs an ethics approval", check("Written consent was obtained.", ethics=""))

    def test_the_protocol_stage_says_to_get_the_approval_before_collecting(self):
        state = rosctl.load_state(self.proj)
        self.assertNotIn("BEFORE you collect", " ".join(rosctl.stage_protocol(self.proj, state).warnings))
        state["modes"] = ["primary-data"]
        self.assertIn("BEFORE you collect", " ".join(rosctl.stage_protocol(self.proj, state).warnings))

    def test_a_manuscript_in_another_language_than_the_profile_says_blocks(self):
        profile = {"author_count": "single", "manuscript_language": "English", "english_variant": "UK", "discipline_style": "STEM",
                   "voice_preference": "mostly passive"}
        english, bangla = "The yield was measured in every plot. " * 30, "প্রতিটি জমির ফলন মাপা হয়েছে। " * 40
        def check(language, text):
            self.write("manuscript/manuscript.md", text)
            with mock.patch.object(rosctl.roslang, "effective_writing_profile", return_value={**profile, "manuscript_language": language}):
                return rosctl.check_writing_profile(self.proj, {})
        self.assertNotIn("most of it is in", self.blockers(check("English", english)))
        self.assertNotIn("most of it is in", self.blockers(check("Bangla", bangla)))
        self.assertIn("most of it is in English", self.blockers(check("Bangla", english)))
        self.assertIn("most of it is in Bangla", self.blockers(check("English", bangla)))
        self.assertIn("a person has to check the language", " ".join(check("Klingon", english).warnings))


if __name__ == "__main__":
    unittest.main()
