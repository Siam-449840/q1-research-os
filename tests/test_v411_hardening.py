"""v4.1.1 hardening: fail-open guards, races, quantitative false negatives/positives. Each test fails on v4.1.0."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_rosctl import ProjectCase, quiet, rosctl  # noqa: E402

BIN = rosctl.FRAMEWORK_ROOT / "bin"
import rosbase  # noqa: E402
import roschecks  # noqa: E402
import roslang  # noqa: E402
import rosstats  # noqa: E402
import roshermes  # noqa: E402
import rosquick  # noqa: E402
import rosgraph  # noqa: E402
import rosscope  # noqa: E402
import roszotero  # noqa: E402


def text(rep):
    return " | ".join(rep.blockers)


class TestNumbersAndFloats(unittest.TestCase):
    def test_to_float_rejects_nan_and_inf(self):
        for tok in ("nan", "NaN", "inf", "-inf", "Infinity"):
            self.assertIsNone(rosbase.to_float(tok), tok)
        self.assertEqual(rosbase.to_float("1,234.5"), 1234.5)

    def test_percent_never_matches_a_bare_proportion(self):
        self.assertFalse(roschecks.value_matches_cell("0.45%", "0.45"))  # 100x scale error
        self.assertTrue(roschecks.value_matches_cell("45%", "0.45"))
        self.assertTrue(roschecks.value_matches_cell("45.2%", "45.2"))  # a percent column
        self.assertTrue(roschecks.value_matches_cell("0.45%", "0.45%"))

    def test_html_scientific_markup_is_not_a_placeholder(self):
        for ok in ("CO<sub>2</sub> rose", "R<sup>2</sup> = 0.81", "line one<br>line two"):
            self.assertIsNone(rosbase.PLACEHOLDER_RE.search(ok), ok)
        self.assertIsNotNone(rosbase.PLACEHOLDER_RE.search("yield was <insert value> t/ha"))


class TestStatsMath(unittest.TestCase):
    def check(self, line):
        return rosstats.check_text(line)[0]

    def test_scientific_p_is_parsed_not_read_as_one(self):
        self.assertTrue(self.check("t(30) = 5.20, p = 1.3e-5").consistent)
        self.assertTrue(self.check("z = 4.5, p = 6.8 × 10^-6").consistent)
        self.assertFalse(self.check("t(30) = 5.20, p = 0.04").consistent)

    def test_impossible_statistics_are_flagged(self):
        self.assertIn("negative", self.check("F(2, 57) = -4.1, p = .02").problem)
        self.assertIn("negative", self.check("χ2(1) = -3.84, p = .05").problem)
        self.assertIn("below 1", self.check("r(40) = 1.20, p = .01").problem)
        self.assertIn("impossible", self.check("t(23) = 2.45, p = .000").problem)

    def test_apa7_chi_square_with_n_is_recognised(self):
        res = rosstats.check_text("χ²(1, N = 90) = 3.84, p = .05.")
        self.assertEqual(len(res), 1)
        self.assertTrue(res[0].consistent)


class TestCausalLanguage(unittest.TestCase):
    def test_negated_design_is_not_causal(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "PROPOSAL.md").write_text("This observational study is not an RCT and uses no causal inference.\n")
            self.assertFalse(roslang._is_causal_design(root))
            (root / "PROPOSAL.md").write_text("We run a randomized controlled trial across 12 farms.\n")
            self.assertTrue(roslang._is_causal_design(root))

    def test_more_causal_verb_forms_and_no_noun_false_positives(self):
        for bad in ("Heat results in lower yield", "Rainfall and heat cause losses", "Losses were driven by heat"):
            self.assertIsNotNone(roslang.CAUSAL_VERB_RE.search(bad), bad)
        for ok in ("the cause of the decline is unknown", "stored on a hard drive"):
            self.assertIsNone(roslang.CAUSAL_VERB_RE.search(ok), ok)

    def test_month_may_is_not_hedging(self):
        self.assertIsNone(roslang.TENTATIVE_QUOTE_RE.search("Data were collected in May 2023."))
        self.assertIsNotNone(roslang.TENTATIVE_QUOTE_RE.search("Heat may reduce yield."))


class TestReferenceUrls(unittest.TestCase):
    def test_local_private_and_shadow_urls_are_refused(self):
        r = rosctl.rosrefs
        for bad in ("file:///etc/passwd", "http://127.0.0.1:8080/", "http://10.1.2.3/x", "http://[::1]/",
                    "http://localhost/x", "https://sci-hub.se/10.1/x", "ftp://example.org/x"):
            self.assertTrue(r.url_refusal(bad), bad)
            self.assertEqual(r.http_fetch(bad, {}), (0, ""))
        self.assertEqual(r.url_refusal("https://doi.org/10.1000/xyz"), "")
        row = r.verify_url("k", {"url": "file:///etc/passwd"}, lambda u, h: (200, "ok"))
        self.assertEqual(row["status"], "url_refused")


class TestHermesNormalisation(unittest.TestCase):
    def conflict(self, wp, rule):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            orig = roslang.effective_writing_profile
            roslang.effective_writing_profile = lambda r, s: wp
            try:
                return roshermes._conflicts_with_project_guide(rule, root)
            finally:
                roslang.effective_writing_profile = orig

    def test_single_author_rule_never_leaks_into_multi_author_project(self):
        rule = {"category": "prose", "guidance": "Single-author paper: avoid 'we'.", "anti_pattern": ""}
        self.assertTrue(self.conflict({"author_count": "multiple (2)"}, rule))

    def test_spelling_rule_respects_long_variant_names(self):
        rule = {"category": "prose", "guidance": "Use UK spelling throughout.", "anti_pattern": ""}
        self.assertTrue(self.conflict({"english_variant": "US English", "manuscript_language": "English"}, rule))


class TestHermesFailClosed(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.env = {"XDG_DATA_HOME": self.tmp.name, "HOME": self.tmp.name}
        self.dir = roshermes.lessons_dir(self.env)
        self.dir.mkdir(parents=True)

    def test_corrupt_rules_store_is_never_overwritten(self):
        (self.dir / "rules.json").write_text("{broken")
        with self.assertRaises(ValueError):
            roshermes._save_rules_store({"version": 1, "rules": {}}, self.env)
        self.assertEqual((self.dir / "rules.json").read_text(), "{broken")

    def test_corrupt_proposals_store_is_never_overwritten(self):
        (self.dir / "proposals.json").write_text("[1, 2")
        with self.assertRaises(ValueError):
            roshermes._save_proposals({}, self.env)
        self.assertEqual((self.dir / "proposals.json").read_text(), "[1, 2")

    def test_tampered_pin_gives_no_lessons_not_unpinned_ones(self):
        root = Path(self.tmp.name) / "proj"
        (root / ".ros").mkdir(parents=True)
        (root / roshermes.PIN_REL).write_text('{"rules": []}')  # no hermes-pin entry in the manifest: untrusted
        (self.dir / "rules.json").write_text(json.dumps(
            {"version": 1, "rules": {"R1": {"id": "R1", "guidance": "global rule", "stage": "*"}}}))
        self.assertEqual(roshermes.active_rules(root, env=self.env), [])


class TestStateWrites(ProjectCase):
    def test_two_processes_saving_state_never_corrupt_it(self):
        code = ("import sys; sys.path.insert(0, %r); import rosbase; from pathlib import Path\n"
                "r = Path('.'); s = rosbase.load_state(r)\n"
                "for i in range(150):\n    s['k%%s' %% sys.argv[1]] = i; rosbase.save_state(r, s)\n") % str(BIN)
        procs = [subprocess.Popen([sys.executable, "-c", code, n], cwd=self.proj, stderr=subprocess.PIPE)
                 for n in ("a", "b")]
        errs = [p.communicate()[1].decode() for p in procs]
        self.assertEqual([p.returncode for p in procs], [0, 0], errs)
        json.loads((self.proj / ".ros/state.json").read_text())
        self.assertEqual(list((self.proj / ".ros").glob("*.tmp")), [])

    def test_approval_keeps_what_another_process_saved_meanwhile(self):
        stale = rosbase.load_state(self.proj)
        fresh = rosbase.load_state(self.proj)
        fresh["written_by_a_run_meanwhile"] = True
        rosbase.save_state(self.proj, fresh)
        quiet(rosctl.record_approval, self.proj, stale, "understanding", "note")
        saved = rosbase.load_state(self.proj)
        self.assertTrue(saved.get("written_by_a_run_meanwhile"))
        self.assertIn("understanding", saved["approvals"])


class TestLedgerChecks(ProjectCase):
    def test_negative_rows_out_blocks(self):
        self.write("data/processed/x.csv", "a\n1\n")
        self.write("analysis/clean.py", "print(1)\n")
        self.write("ledgers/DATA_CLEANING_LOG.csv", "step,rule,rows_in,rows_out,script\n1,drop na,10,-5,analysis/clean.py\n")
        self.assertIn("non-negative", text(roschecks.check_cleaning_log(self.proj)))

    def test_recompute_rejects_nan_and_inflated_tolerances(self):
        head = "stat_id,hypothesis_id,primary_method,independent_method,primary_value,independent_value,abs_tolerance,rel_tolerance\n"
        cases = {"nan": "s1,H1,statsmodels,scipy,nan,0.5,,\n", "atol": "s1,H1,statsmodels,scipy,0.5,90,99999,\n",
                 "rtol": "s1,H1,statsmodels,scipy,0.5,0.52,,0.1\n", "neg": "s1,H1,statsmodels,scipy,0.5,0.5,-1,\n"}
        for name, row in cases.items():
            self.write("ledgers/RECOMPUTATION_AUDIT.csv", head + row)
            self.assertTrue(roschecks.check_recompute(self.proj).blockers, name)
        self.write("ledgers/RECOMPUTATION_AUDIT.csv", head + "s1,H1,statsmodels,scipy,0.5,0.5000001,,\n")
        self.assertNotIn("tolerance", text(roschecks.check_recompute(self.proj)))

    def test_corrupt_output_manifest_line_blocks(self):
        self.write(str(roschecks.OUTPUT_MANIFEST), '{"outputs": {}}\n{not json\n')
        self.assertIn("not valid JSON", text(roschecks.check_outputs(self.proj)))

    def test_split_audit_checks_every_pair_and_empty_files(self):
        self.write("results/splits/cv.csv", "fold,split,group\n1,train,a\n1,validation,b\n1,test,b\n")
        self.assertIn("both val and test", text(roschecks.check_splits(self.proj)))
        self.write("results/splits/cv.csv", "fold,split,group\n")
        self.assertIn("no rows", text(roschecks.check_splits(self.proj)))
        self.write("results/splits/cv.csv", "fold,split,group\n1,test,a\n")
        self.assertIn("no train rows", text(roschecks.check_splits(self.proj)))
        self.write("results/splits/cv.csv", "﻿fold,split,group\n1,train,a\n1,test, b\n")
        self.assertEqual(roschecks.check_splits(self.proj).blockers, [])

    def test_broken_manifest_blocks_writing_profile_check(self):
        state = rosbase.load_state(self.proj)
        state["proposal_approval"] = {"at": "x"}
        state["writing_profile"] = {"author_count": "single"}
        self.write("ledgers/STAGE_MANIFEST.jsonl", "{not json\n")
        self.assertIn("broken or tampered", text(roslang.check_writing_profile(self.proj, state)))

    def test_live_script_with_syntax_error_blocks(self):
        self.write("analysis/fit.py", "def broken(:\n")
        self.assertIn("syntax error", text(rosscope.check_analysis_hygiene(self.proj)))

    def test_cite_number_refuses_files_outside_the_project(self):
        outside = Path(self.tmp.name) / "outside.csv"
        outside.write_text("v\n1.5\n")
        code, out = quiet(rosctl.main, ["cite-number", "1.5", "../outside.csv", "v:0",
                                        "--at", "manuscript/manuscript.md:1"])
        self.assertNotEqual(code, 0)
        self.assertIn("inside the project", out)


class TestSelfBlockingAndAppMetadata(ProjectCase):
    def test_genuine_review_packet_quoting_a_leak_blocker_does_not_self_block(self):
        fp = "<!-- packet-fingerprint: " + "a" * 64 + " -->"
        self.write("review/PACKET_literature.md", fp + "\n- [C138] file contains UNGATED_EXPLORATORY marker\n")
        self.assertEqual(rosquick.check_quick_leak(self.proj).blockers, [])
        self.write("review/PACKET_literature.md", "UNGATED_EXPLORATORY text hidden in a fake packet\n")
        self.assertTrue(rosquick.check_quick_leak(self.proj).blockers)

    def test_obsidian_app_settings_do_not_block_but_stray_notes_do(self):
        vault = self.proj / rosgraph.OBSIDIAN_DIR_REL
        (vault / ".obsidian").mkdir(parents=True)
        (vault / ".obsidian/workspace.json").write_text("{}")
        rep = rosgraph.check_graph_sync(self.proj)
        self.assertNotIn("workspace.json", text(rep))
        self.assertNotIn("missing .obsidian-manifest", text(rep))
        (vault / "stray.md").write_text("note")
        self.assertIn("missing", text(rosgraph.check_graph_sync(self.proj)))


class TestZoteroPushBinding(ProjectCase):
    def test_doi_changed_after_verification_is_refused(self):
        self.write("refs/refs.bib", "@article{k1,\n  title={T},\n  doi={10.1000/changed},\n  year={2020}\n}\n")
        self.write("ledgers/REFERENCE_VERIFICATION.csv",
                   "citekey,doi,url,status,title_similarity,registered_title,registered_year,bib_year,is_retracted,source,checked_at\n"
                   "k1,10.1000/original,,verified,1,T,2020,2020,no,crossref,2026-01-01\n")
        with self.assertRaises(ValueError) as cm:
            roszotero.push_references(self.proj, post=lambda *a: (200, ""))
        self.assertIn("differs", str(cm.exception))


if __name__ == "__main__":
    unittest.main()
