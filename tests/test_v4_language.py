"""Tests for C130: Stage 0 writing_profile, journal-change re-check, human-only post-approval
updates, and academic language linter (English & Bangla; blockers & warnings; never silent rewrite)."""

from __future__ import annotations

import json
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_rosctl import EXAMPLE, ProjectCase, quiet, rosctl  # noqa: E402


class TestAcademicLanguageC130(ProjectCase):
    def _set_profile(self, **kw):
        st = rosctl.load_state(self.proj)
        base = {
            "author_count": "multiple (2)",
            "manuscript_language": "English",
            "english_variant": "US",
            "discipline_style": "STEM (Elsevier)",
            "voice_preference": "journal default",
            "journal": "Field Crops Research",
        }
        base.update(kw)
        st["writing_profile"] = base
        rosctl.save_state(self.proj, st)

    def test_c130_academic_language_blocks_you_single_we_contractions_us_uk_anthro_causal_boost_stance_and_bangla_mixing(self):
        # 1. Clean English US multiple-author manuscript passes with 0 blockers
        self.write("PROPOSAL.md", EXAMPLE.read_text(encoding="utf-8"))
        self._set_profile(author_count="multiple (2)", english_variant="US")
        self.write(
            "manuscript/manuscript.md",
            "# Yield study\n\n## Methods\nWe evaluated sensitivity analyses across five zones using an established protocol [@work00].\n"
            "Data leakage leads to inflated accuracy in random splits, and drought-induced stress varies by site.\n\n"
            "## Results\nFigure 1 shows the color distribution and model behavior. "
            "Rainfall is associated with higher yield (r = 0.42, 95% CI [0.20, 0.61]).\n"
            "Prior work suggested spatial bias [@work00].\n",
        )
        self.write(
            "ledgers/CLAIM_SUPPORT.csv",
            "claim_id,manuscript_location,claim_text,citekey,evidence_location,evidence_quote,support_level,checked_by\n"
            'c1,Results,bias,work00,p. 2,"results may suggest spatial bias",partially_supports,agent\n',
        )
        rep_clean = rosctl.check_academic_language(self.proj)
        self.assertEqual(rep_clean.blockers, [])

        # a partial source for one claim does not weaken another claim that has its own full support, and never the reverse
        strong = "# Yield study\n\n## Methods\nRoberts demonstrated spatial bias [@work00].\n\nPrior work hints at drift [@work00].\n"
        rows = ("claim_id,manuscript_location,claim_text,citekey,evidence_location,evidence_quote,support_level,checked_by\n"
                'c1,manuscript/manuscript.md:4,bias,work00,p. 2,"we demonstrate spatial bias",{},a\n'
                'c2,manuscript/manuscript.md:6,drift,work00,p. 3,"drift was seen once",{},a\n')
        before = {f: rosctl.read_text(self.proj / f) for f in ("manuscript/manuscript.md", "ledgers/CLAIM_SUPPORT.csv")}
        self.write("manuscript/manuscript.md", strong)
        for levels, blocks in ((("supports", "partially_supports"), 0), (("partially_supports", "supports"), 1)):
            self.write("ledgers/CLAIM_SUPPORT.csv", rows.format(*levels))
            self.assertEqual(sum("E149" in b for b in rosctl.check_academic_language(self.proj).blockers), blocks, levels)
        for f, text in before.items():
            self.write(f, text)

        # 2. Single-author text with "we" blocks
        self._set_profile(author_count="single (1)", english_variant="US")
        rep_single = rosctl.check_academic_language(self.proj)
        self.assertTrue(any("author_count=single" in b for b in rep_single.blockers), rep_single.blockers)

        # 3. "you", contractions, US/UK mixing, anthropomorphism, causal verb on non-causal design,
        #    boosted claim over weak evidence, and reporting-verb stance upgrade all block with file:line
        self._set_profile(author_count="multiple (2)", english_variant="US")
        bad_en = (
            "# Yield study\n\n## Methods\nWe will evaluate plots to find out very huge effects.\n"
            "You can see that models don't analyze colour consistently.\n"
            "The paper believes that rainfall causes higher yield.\n"
            "Prior authors demonstrated spatial bias [@work00] and this confirms a non-significant effect (p = 0.24).\n"
            "## Results\nFigure 1 showed we must make a decision about the disabled.\n"
        )
        ms = self.write("manuscript/manuscript.md", bad_en)
        rep_bad = rosctl.check_academic_language(self.proj)
        joined = " | ".join(rep_bad.blockers)
        self.assertIn("second-person 'You'", joined)
        self.assertIn("contraction", joined)
        self.assertIn("mixed US ('analyze') and UK ('colour')", joined)
        self.assertIn("anthropomorphism", joined)
        self.assertIn("causal verb 'causes'", joined)
        self.assertIn("boosted claim verb", joined)
        self.assertIn("strong reporting verb 'demonstrated'", joined)
        # Warnings also surfaced (phrasal verbs, intensifiers, Methods future tense, Fig past tense, zombie nouns, bias-free)
        warns = " | ".join(rep_bad.warnings)
        self.assertIn("find out", warns)
        self.assertIn("very", warns)
        self.assertIn("future tense in Methods", warns)
        self.assertIn("past tense on figure/table pointer", warns)
        self.assertIn("make a decision", warns)
        self.assertIn("the disabled", warns)
        # Never rewrites manuscript silently!
        self.assertEqual(ms.read_text(encoding="utf-8"), bad_en)

        # 4. Causal verb is ALLOWED when protocol/proposal declares an RCT / causal design
        self.write("protocol/PROTOCOL.md", "# Protocol\nA randomized controlled trial of irrigation.\n")
        self.write("manuscript/manuscript.md", "# Study\n## Results\nIrrigation causes higher yield.\n")
        self.assertEqual(rosctl.check_academic_language(self.proj).blockers, [])

        # 5. Bangla সাধু/চলিত mixing (গুরুচণ্ডালী), "আমি দেখেছি", and newspaper idioms block; clean চলিত passes
        self._set_profile(
            author_count="single (1)",
            manuscript_language="Bangla",
            english_variant="not applicable",
            discipline_style="Social science (APA 7)",
            voice_preference="mostly passive",
        )
        self.write(
            "manuscript/manuscript.md",
            "# ধান উৎপাদন বিশ্লেষণ\n\n## ফলাফল\n"
            "আমি দেখেছি যে ফলন বাড়িয়াছে কিন্তু এখন ফলন বাড়ে না।\n"
            "বলার অপেক্ষা রাখে না এটি অকল্পনীয় সাফল্য।\n",
        )
        rep_bn_bad = rosctl.check_academic_language(self.proj)
        bn_joined = " | ".join(rep_bn_bad.blockers)
        self.assertIn("গুরুচণ্ডালী", bn_joined)
        self.assertIn("আমি দেখেছি", bn_joined)
        self.assertIn("বলার অপেক্ষা রাখে না", bn_joined)
        self.assertIn("অকল্পনীয় সাফল্য", bn_joined)

        self.write(
            "manuscript/manuscript.md",
            "# ধান উৎপাদন বিশ্লেষণ\n\n## ফলাফল\n"
            "বর্তমান গবেষণায় পর্যবেক্ষণ করা হয়েছে যে সেচ-ভিত্তিক জমিতে ফলন বেড়েছে।\n",
        )
        self.assertEqual(rosctl.check_academic_language(self.proj).blockers, [])

    def test_c130_writing_profile_stage0_lock_journal_change_human_edit_and_migrate(self):
        # 1. Missing writing_profile in PROPOSAL.md blocks Stage 0 lint
        text = EXAMPLE.read_text(encoding="utf-8")
        no_wp = text.split("### Writing Profile")[0] + text.split("## 1. Contribution Statement")[1]
        no_wp = text.split("### Writing Profile")[0] + "\n## 1. Contribution Statement" + text.split("## 1. Contribution Statement")[1]
        p = self.write("PROPOSAL.md", no_wp)
        self.assertTrue(any("writing_profile" in b for b in rosctl.lint_proposal(p).blockers))

        # 2. Full example proposal passes lint and saves writing_profile
        self.write("PROPOSAL.md", text)
        self.assertEqual(rosctl.lint_proposal(self.proj / "PROPOSAL.md").blockers, [])
        code, out = quiet(rosctl.main, ["writing-profile", "check", "--strict-guide"])
        self.assertEqual(code, 0, out)

        # 3. Pre-approval `writing-profile set` saves to state & logs in STAGE_MANIFEST
        code, out = quiet(rosctl.main, [
            "writing-profile", "set", "--author-count", "multiple (2)", "--language", "English",
            "--english-variant", "UK", "--discipline-style", "STEM (Elsevier)",
            "--voice", "journal default", "--journal", "Field Crops Research",
        ])
        self.assertEqual(code, 0, out)
        self.assertEqual(rosctl.load_state(self.proj)["writing_profile"]["english_variant"], "UK")

        # 4. After proposal approval, agent edits to writing-profile are REFUSED (exit 3), human edit succeeds & logs
        st = rosctl.load_state(self.proj)
        st["proposal_approval"] = {"round": 1, "sha256": "abc"}
        rosctl.save_state(self.proj, st)
        with mock.patch.dict(os.environ, {"CLAUDECODE": "1"}):
            code_ref, out_ref = quiet(rosctl.main, [
                "writing-profile", "set", "--english-variant", "US", "--reason", "agent attempt",
            ])
        self.assertEqual(code_ref, 3, out_ref)
        with mock.patch.object(rosctl, "approval_refusal", return_value=""):
            code_ok, out_ok = quiet(rosctl.main, [
                "writing-profile", "set", "--english-variant", "US", "--reason", "researcher switched to US journal",
            ])
        self.assertEqual(code_ok, 0, out_ok)
        self.assertEqual(rosctl.load_state(self.proj)["writing_profile"]["english_variant"], "US")
        entries = rosctl.read_manifest(self.proj)[0]
        self.assertTrue(any(e.get("event") == "writing-profile" for e in entries))

        # 5. Changing target journal in JOURNAL_PROFILE.md triggers writing_profile re-check blocker
        self.write("submission/JOURNAL_PROFILE.md", "# Journal profile\n- **Journal:** Nature Climate Change\n")
        rep_jc = rosctl.check_writing_profile(self.proj)
        self.assertFalse(rep_jc.ok)
        self.assertTrue(any("target journal changed" in b for b in rep_jc.blockers), rep_jc.blockers)

        # 5b. Human `writing-profile set` without --journal auto-syncs to new journal and clears deadlock (High #5)
        with mock.patch.object(rosctl, "approval_refusal", return_value=""):
            code_sync, out_sync = quiet(rosctl.main, [
                "writing-profile", "set", "--english-variant", "UK", "--reason", "re-checked for Nature Climate Change",
            ])
        self.assertEqual(code_sync, 0, out_sync)
        self.assertEqual(rosctl.load_state(self.proj)["writing_profile"]["journal"], "Nature Climate Change")
        self.assertTrue(rosctl.check_writing_profile(self.proj).ok)

        # 5c. Hand-editing state.json writing_profile after approval is detected via STAGE_MANIFEST (High #5)
        tampered = rosctl.load_state(self.proj)
        tampered["writing_profile"]["english_variant"] = "US"
        rosctl.save_state(self.proj, tampered)
        rep_tamp = rosctl.check_writing_profile(self.proj)
        self.assertFalse(rep_tamp.ok)
        self.assertTrue(any("STAGE_MANIFEST.jsonl" in b for b in rep_tamp.blockers), rep_tamp.blockers)

        # 6. `rosctl migrate` backfills writing_profile from PROPOSAL.md on legacy v2 state
        st_path = self.proj / ".ros/state.json"
        st_path.write_text(json.dumps({"version": 2, "domain": "agriculture", "passed": {}, "approvals": {}}), encoding="utf-8")
        code_m, out_m = quiet(rosctl.main, ["migrate"])
        self.assertEqual(code_m, 0, out_m)
        migrated = rosctl.load_state(self.proj)
        self.assertEqual(migrated["writing_profile"]["english_variant"], "UK")
        self.assertEqual(migrated["writing_profile"]["author_count"], "multiple (2)")


if __name__ == "__main__":
    unittest.main()
