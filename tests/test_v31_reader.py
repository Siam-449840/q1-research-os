"""v3.1-a: reader-facing checks found missing in the p2 pilot (2026-12-05).

Every gate passed while the upload package had ~100 protocol IDs in the prose, "pre-registered" with no registry,
"after the second review", 13,550 words of main text, "5 by owner" drawn in a figure and A-codes as figure labels.
The fixtures below are short frozen excerpts of that kind of text, never the live pilot.
"""

from __future__ import annotations

import json
import os
import shutil
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_presentation import make_pdf  # noqa: E402
from test_rosctl import ProjectCase, quiet, rosctl  # noqa: E402

rosqa = rosctl.rosqa
HAS_PDFTOTEXT = bool(shutil.which("pdftotext"))

JARGON = ("We ran A1 on every release and A6 on the pairs; NC1 and PC-INSTALL passed, A7 failed (Deviation 21), "
          "and S14 and S03 were rerun with env_noise. ") * 6
PLAIN = ("We installed every release, ran the reference scenarios and compared each consecutive pair of releases "
         "against the environment noise floor. ") * 6


class TestInternalIds(unittest.TestCase):
    def test_internal_ids_found_but_table_and_figure_labels_are_not(self):
        ids = rosqa.internal_ids("Ran A1 and S01 (Tables S10 and S14; Figs. 2-4); NC1 and not_ok_asis; Deviation 5.")
        self.assertEqual(ids, ["A1", "S01", "NC1", "not_ok_asis", "Deviation 5"])

    def test_dense_internal_ids_block_the_main_text(self):
        blockers, _ = rosqa.check_readability("m.md", JARGON, None)
        self.assertTrue(any("[C109]" in b and "internal IDs" in b for b in blockers), blockers)

    def test_plain_names_pass(self):
        blockers, warnings = rosqa.check_readability("m.md", PLAIN, None)
        self.assertEqual(blockers, [])
        self.assertFalse(any("C109" in w for w in warnings))


class TestLength(unittest.TestCase):
    def test_long_paragraph_is_advice_never_a_word_cap(self):
        long_para = " ".join(["word"] * 360)
        mid_para = " ".join(["word"] * 230)
        blockers, warnings = rosqa.check_readability("m.md", f"{long_para}\n\n{mid_para}\n", None)
        self.assertFalse(any("words" in b and "paragraph" in b for b in blockers), blockers)  # no mechanical cap
        self.assertTrue(any("360 words" in w and "one idea" in w for w in warnings), warnings)
        self.assertFalse(any("230 words" in w for w in warnings), warnings)

    def test_long_caption_warns(self):
        cap = "![Fig. 1. " + " ".join(["detail"] * 90) + "](figures/Figure_1.pdf)"
        _, warnings = rosqa.check_readability("m.md", cap, None)
        self.assertTrue(any("caption has" in w for w in warnings), warnings)

    def test_soft_budget_only_when_the_journal_states_no_limit(self):
        text = "\n\n".join([" ".join(["word"] * 200)] * 45)  # 9,000 words
        _, warnings = rosqa.check_readability("m.md", text, None)
        self.assertTrue(any("states no limit" in w for w in warnings))
        _, warnings = rosqa.check_readability("m.md", text, 10000)
        self.assertFalse(any("states no limit" in w for w in warnings))


class TestLeaks(unittest.TestCase):
    def test_preregistered_without_registry_is_blocked(self):
        blockers, _ = rosqa.check_leaks("m.md", "The pre-registered protocol was frozen before the runs.")
        self.assertTrue(any("[C110]" in b for b in blockers))

    def test_preregistered_with_a_registry_entry_passes(self):
        blockers, _ = rosqa.check_leaks("m.md", "The protocol was pre-registered at OSF (https://osf.io/abcd1).")
        self.assertEqual(blockers, [])

    def test_workflow_words_block_and_nth_review_warns(self):
        blockers, warnings = rosqa.check_leaks(
            "m.md", "Five records were excluded by owner.\nThe threshold was changed after the second review.")
        self.assertTrue(any("by owner" in b and "[C111]" in b for b in blockers), blockers)
        self.assertTrue(any("second review" in w for w in warnings), warnings)

    def test_owner_placeholder_blocks(self):
        blockers, _ = rosqa.check_leaks("cover.md", "Dear Editor, [OWNER: name of the editor]")
        self.assertTrue(any("[OWNER" in b for b in blockers), blockers)


class TestGateWiring(ProjectCase):
    def test_manuscript_gate_runs_the_readability_check(self):
        self.write("manuscript/manuscript.md", "# Title\n\n## Methods\n\n" + JARGON + "\n\nThe pre-registered plan.\n")
        rep = rosctl.check_readability(self.proj)
        text = " ".join(rep.blockers)
        self.assertIn("[C109]", text)
        self.assertIn("[C110]", text)
        self.assertIn("readability", rosctl.CHECKS)

    def test_supplement_keeps_codes_but_not_leak_words(self):
        self.write("manuscript/manuscript.md", "# Title\n\n## Methods\n\n" + PLAIN + "\n")
        self.write("manuscript/supplementary_material.md", "# Appendix B\n\n" + JARGON + "\n")
        rep = rosctl.check_readability(self.proj)
        self.assertEqual(rep.blockers, [])
        self.write("manuscript/supplementary_material.md", "# Appendix B\n\nThe pre-registered plan.\n")
        rep = rosctl.check_readability(self.proj)
        self.assertTrue(any("supplementary_material.md" in b and "C110" in b for b in rep.blockers))

    @unittest.skipUnless(HAS_PDFTOTEXT, "pdftotext not installed")
    def test_figure_text_scan_finds_codes_and_workflow_words(self):
        fig = self.proj / "manuscript/figures/Figure_2.pdf"
        fig.parent.mkdir(parents=True, exist_ok=True)
        make_pdf(fig, [[(50, 700, "A1 install"), (50, 680, "A18 drift"), (50, 660, "5 by owner")]])
        rep = rosctl.check_figure_text(self.proj)
        text = " ".join(rep.blockers)
        self.assertIn("A18", text)
        self.assertIn("by owner", text)

    @unittest.skipUnless(HAS_PDFTOTEXT, "pdftotext not installed")
    def test_supplementary_figure_codes_only_warn(self):
        fig = self.proj / "manuscript/figures/Figure_S1.pdf"
        fig.parent.mkdir(parents=True, exist_ok=True)
        make_pdf(fig, [[(50, 700, "A1 install status")]])
        rep = rosctl.check_figure_text(self.proj)
        self.assertEqual(rep.blockers, [])
        self.assertTrue(any("supplementary figure" in w for w in rep.warnings))

    def test_figure_text_warns_when_pdftotext_is_missing(self):
        fig = self.proj / "manuscript/figures/Figure_1.pdf"
        fig.parent.mkdir(parents=True, exist_ok=True)
        make_pdf(fig, [[(50, 700, "plain")]])
        with mock.patch("shutil.which", return_value=None):
            rep = rosctl.check_figure_text(self.proj)
        self.assertTrue(any("could not be read" in w for w in rep.warnings))


class TestJson(ProjectCase):
    def test_status_json_lists_every_stage(self):
        code, out = quiet(rosctl.main, ["status", "--json"])
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(data["schema"], 1)
        self.assertEqual([s["id"] for s in data["stages"]], rosctl.STAGES)
        self.assertEqual(data["current"], "intake")

    def test_next_json_splits_text_codes_and_fix(self):
        code, out = quiet(rosctl.main, ["--json", "next"])
        data = json.loads(out)
        self.assertEqual(data["command"], "next")
        self.assertFalse(data["report"]["ok"])
        item = data["report"]["blockers"][0]
        self.assertEqual(set(item), {"text", "codes", "check", "where", "fix"})
        self.assertNotRegex(item["text"], r"\[[CEH]\d+\]$")

    def test_plain_item_strips_trailing_codes(self):
        item = rosctl.plain_item("[manuscript] [readability] [manuscript/m.md] m.md:5 leaks 'by owner' [C111,C113]")
        self.assertEqual(item["codes"], ["C111", "C113"])
        self.assertEqual(item["check"], "readability")
        self.assertEqual(item["text"], "m.md:5 leaks 'by owner'")


class TestHashCache(ProjectCase):
    def setUp(self):
        super().setUp()
        os.environ["XDG_CACHE_HOME"] = str(Path(self.tmp.name) / "cache")

    def test_cache_lives_outside_the_project_and_survives_between_commands(self):
        self.write("analysis/01_fit.py", "print(1)\n")
        first = rosctl.fingerprint(self.proj, ["analysis"])
        cache = rosctl.hash_cache_file(self.proj)
        if rosctl.hash_cache_usable():
            self.assertTrue(cache.is_file())
        else:
            self.assertFalse(cache.is_file())  # Windows st_ctime is creation time: cache must stay off
        self.assertFalse(cache.resolve().is_relative_to(self.proj.resolve()))
        self.assertEqual(rosctl.fingerprint(self.proj, ["analysis"]), first)

    @unittest.skipIf(os.name == "nt", "the cache is off on Windows")
    def test_same_size_edit_with_restored_mtime_is_still_detected(self):
        self.write("analysis/01_fit.py", "print(1)\n")
        path = self.proj / "analysis/01_fit.py"
        before = rosctl.fingerprint(self.proj, ["analysis"])["analysis/01_fit.py"]
        st = path.stat()
        path.write_text("print(2)\n", encoding="utf-8")  # same size
        os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns))  # an agent hiding its edit
        after = rosctl.fingerprint(self.proj, ["analysis"])["analysis/01_fit.py"]
        self.assertNotEqual(before, after)
        self.assertEqual(after, rosctl.sha256_file(path))


if __name__ == "__main__":
    unittest.main()
