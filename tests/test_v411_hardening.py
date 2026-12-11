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
            (root / "PROPOSAL.md").write_text("This observational study is not an RCT and uses no causal inference.\n", encoding="utf-8")
            self.assertFalse(roslang._is_causal_design(root))
            (root / "PROPOSAL.md").write_text("We run a randomized controlled trial across 12 farms.\n", encoding="utf-8")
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
        (self.dir / "rules.json").write_text("{broken", encoding="utf-8")
        with self.assertRaises(ValueError):
            roshermes._save_rules_store({"version": 1, "rules": {}}, self.env)
        self.assertEqual((self.dir / "rules.json").read_text(encoding="utf-8"), "{broken")

    def test_corrupt_proposals_store_is_never_overwritten(self):
        (self.dir / "proposals.json").write_text("[1, 2", encoding="utf-8")
        with self.assertRaises(ValueError):
            roshermes._save_proposals({}, self.env)
        self.assertEqual((self.dir / "proposals.json").read_text(encoding="utf-8"), "[1, 2")

    def test_tampered_pin_gives_no_lessons_not_unpinned_ones(self):
        root = Path(self.tmp.name) / "proj"
        (root / ".ros").mkdir(parents=True)
        (root / roshermes.PIN_REL).write_text('{"rules": []}', encoding="utf-8")  # no hermes-pin entry in the manifest: untrusted
        (self.dir / "rules.json").write_text(json.dumps(
            {"version": 1, "rules": {"R1": {"id": "R1", "guidance": "global rule", "stage": "*"}}}), encoding="utf-8")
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
        json.loads((self.proj / ".ros/state.json").read_text(encoding="utf-8"))
        self.assertEqual(list((self.proj / ".ros").glob("*.tmp")), [])

    def test_windows_busy_target_is_retried_not_fatal(self):
        from unittest import mock
        real = os.replace
        calls = []

        def busy_twice(src, dst):  # what Windows does while another process has state.json open
            calls.append(src)
            if len(calls) <= 2:
                raise PermissionError(13, "Access is denied")
            real(src, dst)

        with mock.patch.object(rosbase.os, "replace", busy_twice), mock.patch.object(rosbase.time, "sleep"):
            rosbase.save_state(self.proj, {"k": 1})
        self.assertEqual(len(calls), 3)
        self.assertEqual(json.loads((self.proj / ".ros/state.json").read_text(encoding="utf-8")), {"k": 1})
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
        outside.write_text("v\n1.5\n", encoding="utf-8")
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
        (vault / ".obsidian/workspace.json").write_text("{}", encoding="utf-8")
        rep = rosgraph.check_graph_sync(self.proj)
        self.assertNotIn("workspace.json", text(rep))
        self.assertNotIn("missing .obsidian-manifest", text(rep))
        (vault / "stray.md").write_text("note", encoding="utf-8")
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


class TestMetadataAndCli(unittest.TestCase):
    def test_eval_scenarios_cite_the_controls_that_enforce_them(self):
        import csv
        import roseval
        with (rosctl.FRAMEWORK_ROOT / "core/CONTROLS.csv").open(encoding="utf-8") as fh:
            controls = {r["control_id"]: r for r in csv.DictReader(fh)}
        by_id = {s["id"]: s["controls"] for s in roseval.SCENARIOS}
        for sid, cids in by_id.items():
            for c in cids:
                self.assertIn(c, controls, f"{sid} cites unknown control {c}")
        self.assertIn("C04", by_id["S02_retracted_citation"])  # retraction flag, not year/author match
        self.assertIn("C39", by_id["S03_untraced_number"])  # number provenance, not grey literature
        self.assertIn("C53", by_id["S07_self_approval_refusal"])  # approval refusal in agent sessions

    def test_error_matrix_secondary_controls_fit_the_failure(self):
        import csv
        with (rosctl.FRAMEWORK_ROOT / "core/ERROR_CONTROLS.csv").open(encoding="utf-8") as fh:
            rows = {r["error_id"]: r["controls"].split(";") for r in csv.DictReader(fh)}
        self.assertNotIn("C06", rows["151"] + rows["158"])  # URL reachability is unrelated to PRISMA / quick leaks
        self.assertNotIn("C12", rows["153"])
        self.assertNotIn("C40", rows["154"])
        self.assertIn("C38", rows["154"])

    def test_run_keeps_json_flag_for_the_user_script(self):
        captured = {}
        orig = rosctl.cmd_run
        rosctl.cmd_run = lambda args: captured.setdefault("cmd", args.command) and 0
        try:
            rosctl.main(["run", "python3", "fit.py", "--json"])
        finally:
            rosctl.cmd_run = orig
        self.assertIn("--json", captured["cmd"])

    def test_opencode_session_is_an_agent_and_ledgers_are_denied(self):
        self.assertIn("OPENCODE", rosbase.AGENT_ENV_MARKERS)
        for rule in ("Write(/ledgers/REFERENCE_VERIFICATION.csv)", "Edit(/ledgers/CHECKLIST_OVERRIDES.csv)"):
            self.assertIn(rule, rosbase.CLAUDE_REQUIRED_DENY)
        cff = (rosctl.FRAMEWORK_ROOT / "CITATION.cff").read_text(encoding="utf-8")
        self.assertIn(f"version: {rosbase.VERSION}", cff)


class TestContextManifestScope(ProjectCase):
    def manifest(self, stage):
        import roscontext
        return roscontext.build_reading_manifest(self.proj, stage)

    def test_review_manifest_is_blind_and_carries_the_page_and_rubric(self):
        self.write("manuscript/manuscript.md", "# Title\n\nText.\n")
        paths = [f["path"] for f in self.manifest("review")["files"]]
        self.assertNotIn("PROPOSAL.md", paths)
        self.assertIn("manuscript/manuscript.md", paths)
        self.assertIn(".ros/core/Q1_RUBRIC.md", paths)

    def test_protocol_and_human_review_do_not_force_full_paper_texts(self):
        self.write("literature/text/k1.txt", "full text " * 2000)
        for stage in ("protocol", "human_review", "submission"):
            roles = [f["role"] for f in self.manifest(stage)["files"]]
            self.assertNotIn("literature_text", roles, stage)

    def test_domain_pack_files_are_scoped_by_stage(self):
        figs = [f["path"] for f in self.manifest("figures")["files"] if f["role"] == "domain_pack"]
        self.assertTrue(figs)
        self.assertTrue(all(p.endswith("REPORTING.md") for p in figs), figs)


class TestRecoveryHints(unittest.TestCase):
    def test_every_v4_control_has_an_exact_recovery_hint(self):
        import csv
        with (rosctl.FRAMEWORK_ROOT / "core/CONTROLS.csv").open(encoding="utf-8") as fh:
            v4 = [r["control_id"] for r in csv.DictReader(fh)
                  if r["kind"] == "auto" and (int(r["control_id"][1:]) >= 120 or r["control_id"] in {"C94", "C97", "C116", "C117"})]
        for cid in v4:
            hint = next((h for needle, h in rosctl.NEXT_HINTS if needle in f"something failed [{cid}, E1]"), "")
            self.assertTrue(hint.startswith("rosctl") or "rosctl " in hint, f"{cid} has no rosctl recovery hint")


class TestDoubleBlindNegation(ProjectCase):
    def test_negated_single_blind_still_counts_as_double_blind(self):
        import roslatex
        self.write("submission/JOURNAL_PROFILE.md", "Peer review: double-blind, not single-blind.\n")
        self.assertTrue(roslatex.is_double_blind(self.proj))
        self.write("submission/JOURNAL_PROFILE.md", "Peer review: single-blind.\n")
        self.assertFalse(roslatex.is_double_blind(self.proj))


class TestPdfToolFailures(unittest.TestCase):
    def test_hanging_pdftotext_is_reported_as_unreadable_not_a_crash(self):
        import subprocess as sp
        from unittest import mock
        import rosaccess
        with mock.patch.object(rosaccess.shutil, "which", return_value="/usr/bin/pdftotext"), \
                mock.patch.object(rosaccess.subprocess, "run", side_effect=sp.TimeoutExpired("pdftotext", 300)):
            self.assertEqual(rosaccess.pdf_to_text(b"%PDF-1.4"), "")


class TestMetricSplit(ProjectCase):
    HEAD = "number_id,value,manuscript_location,results_file,locator,script,notes\n"

    def test_held_out_metrics_in_train_test_files_are_not_blocked(self):
        import rosstages
        self.write("manuscript/manuscript.md", "# R\n\nHeld-out RMSE was 0.42.\n")
        self.write("ledgers/NUMBER_PROVENANCE.csv", self.HEAD +
                   "n1,0.42,manuscript/manuscript.md:3,results/train_test_eval.csv,test_rmse,analysis/a.py,after training\n")
        self.assertEqual(rosstages.check_metric_split(self.proj).blockers, [])

    def test_training_metric_bound_to_its_line_still_blocks(self):
        import rosstages
        self.write("manuscript/manuscript.md", "# R\n\nRMSE was 0.42.\n\nThe held-out RMSE was 0.42 too.\n")
        self.write("ledgers/NUMBER_PROVENANCE.csv", self.HEAD +
                   "n1,0.42,manuscript/manuscript.md:3,results/fit.csv,train_rmse,analysis/a.py,training set\n"
                   "n2,0.42,manuscript/manuscript.md:5,results/eval.csv,test_rmse,analysis/a.py,held-out\n")
        blockers = rosstages.check_metric_split(self.proj).blockers
        self.assertEqual(len(blockers), 1, blockers)
        self.assertIn("manuscript/manuscript.md:3", blockers[0])


class TestCiAndGrim(unittest.TestCase):
    def kinds(self, line):
        return [f.kind for f in rosstats.check_math_consistency(line)]

    def test_lancet_style_and_leading_dot_cis_are_checked(self):
        self.assertEqual(self.kinds("OR = 5.00 (95% CI 1.10–2.40)"), ["ci_containment"])
        self.assertEqual(self.kinds("OR = 1.80 (95% CI 1.10–2.40)"), [])
        self.assertEqual(self.kinds("r = .82, 95% CI [.10, .45]"), ["ci_containment"])
        self.assertEqual(self.kinds("r = .32, 95% CI [.10, .45]"), [])

    def test_standard_error_before_ci_is_not_read_as_the_estimate(self):
        self.assertEqual(self.kinds("beta = 1.45, SE = 0.20, 95% CI [1.06, 1.84]"), [])

    def test_grim_skips_continuous_scores_and_counts_items(self):
        self.assertEqual(self.kinds("mean propensity score M = 0.53, N = 7"), [])
        self.assertEqual(self.kinds("Likert score M = 3.47, N = 10"), ["grim"])
        self.assertEqual(self.kinds("Likert score averaged across 3 items, M = 3.47, N = 10"), [])


class TestProsePrecisionAndProof(unittest.TestCase):
    def blockers(self, text):
        import rosqa
        return rosqa.check_language("m", text)[0]

    def test_small_p_values_are_not_false_precision(self):
        self.assertEqual(self.blockers("The effect was tiny (p = 0.00001)."), [])
        self.assertTrue(self.blockers("The slope was 3.141593."))

    def test_negated_or_mathematical_proof_is_allowed(self):
        self.assertEqual(self.blockers("These data do not prove causation."), [])
        self.assertEqual(self.blockers("Theorem 2 gives a proof that the estimator is unbiased."), [])
        self.assertTrue(self.blockers("These data prove that the method works."))


class TestMigrateRefresh(ProjectCase):
    def test_same_schema_migrate_refreshes_managed_files_and_ledger_columns(self):
        state = rosbase.load_state(self.proj)
        state["framework_version"] = "4.0.0"
        rosbase.save_state(self.proj, state)
        (self.proj / ".ros/core/CONTROLS.csv").write_text("stale\n", encoding="utf-8")
        self.write("ledgers/REFERENCE_VERIFICATION.csv", "citekey,doi,status\nk1,10.1/x,verified\n")
        code, out = quiet(rosctl.main, ["migrate"])
        self.assertEqual(code, 0, out)
        self.assertNotEqual((self.proj / ".ros/core/CONTROLS.csv").read_text(encoding="utf-8"), "stale\n")
        self.assertEqual(rosbase.load_state(self.proj)["framework_version"], rosbase.VERSION)
        header = (self.proj / "ledgers/REFERENCE_VERIFICATION.csv").read_text(encoding="utf-8").splitlines()[0]
        self.assertTrue(header.endswith("published_doi,venue_status") or "venue_status" in header, header)
        self.assertIn("k1,10.1/x,verified", (self.proj / "ledgers/REFERENCE_VERIFICATION.csv").read_text(encoding="utf-8"))

    def test_template_reference_ledger_has_every_column(self):
        head = (rosctl.FRAMEWORK_ROOT / "templates/project/ledgers/REFERENCE_VERIFICATION.csv").read_text(encoding="utf-8").splitlines()[0]
        self.assertEqual(head.split(","), rosctl.rosrefs.COLUMNS)


class TestMaintainerStub(unittest.TestCase):
    def test_untrusted_cluster_fields_cannot_inject_code(self):
        import ast
        import rosapps
        evil = {"signature": "abc", "count": 1, "codes": ["C1\n    import os"], "stage": "x(self):\n os.system('x')#",
                "example": '"""\nimport os; os.system("boom")\n"""', "versions": ['"""']}
        tree = ast.parse(rosapps.test_stub(evil))
        calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and getattr(n.func, "attr", "") == "system"]
        self.assertEqual(calls, [])
        self.assertEqual(len([n for n in tree.body if isinstance(n, ast.ClassDef)]), 1)


class TestGateMemoAndRevision(ProjectCase):
    def test_memoized_check_hands_each_caller_its_own_report(self):
        import rosstages
        token = rosstages._MEMO.set({})
        try:
            first = rosstages.check_captions(self.proj)
            first.block("caller-added blocker")
            second = rosstages.check_captions(self.proj)
        finally:
            rosstages._MEMO.reset(token)
        self.assertNotIn("caller-added blocker", second.blockers)

    def test_revision_gate_enforces_accepted_hermes_rules(self):
        from unittest import mock
        import rosstages
        fake = rosbase.Report("hermes learned rules")
        fake.block("lesson violated [C125]")
        self.write("review/RESPONSE_TO_REVIEWERS.md", "**Comment 1** x\n\n**Response** y\n" * 10)
        with mock.patch.object(rosstages, "check_hermes_rules", return_value=fake) as m:
            rep = rosstages.stage_revision(self.proj, rosbase.load_state(self.proj))
        m.assert_called_with(self.proj, stage="revision")
        self.assertIn("lesson violated", " ".join(rep.blockers))


class TestWindowsAncestry(unittest.TestCase):
    def test_windows_process_table_is_walked_and_agent_found(self):
        table = ('"ProcessId","ParentProcessId","Name"\n"1","0","System"\n"40","1","explorer.exe"\n'
                 '"50","40","Claude.exe"\n"60","50","pwsh.exe"\n"70","60","python.exe"\n')
        names = rosctl._windows_ancestry(table, 60)
        self.assertEqual(names[:2], ["pwsh", "claude"])
        self.assertIn("agent process (claude)", rosctl.approval_refusal({}, names, True))


def _tiny_pdf(pages):
    objs=["<< /Type /Catalog /Pages 2 0 R >>",None,"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    kids=[]
    for t in pages:
        stream=f"BT /F1 24 Tf 72 700 Td ({t}) Tj ET"
        objs.append(f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream")
        cid=len(objs); objs.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 3 0 R >> >> /Contents {cid} 0 R >>"); kids.append(len(objs))
    objs[1]=f"<< /Type /Pages /Kids [{' '.join(f'{k} 0 R' for k in kids)}] /Count {len(kids)} >>"
    out=b"%PDF-1.4\n"; offs=[]
    for i,o in enumerate(objs,1):
        offs.append(len(out)); out+=f"{i} 0 obj\n{o}\nendobj\n".encode()
    x=len(out); out+=f"xref\n0 {len(objs)+1}\n0000000000 65535 f \n".encode()+b"".join(f"{o:010d} 00000 n \n".encode() for o in offs)
    out+=f"trailer << /Size {len(objs)+1} /Root 1 0 R >>\nstartxref\n{x}\n%%EOF\n".encode(); return out


@unittest.skipUnless(__import__("shutil").which("pdftotext") and __import__("shutil").which("pdftoppm"), "poppler missing")
class TestRenderSinglePdftotext(unittest.TestCase):
    def test_one_pdftotext_call_keeps_page_attribution(self):
        import rosrender
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "a.pdf"
            f.write_bytes(_tiny_pdf(["Page one", "Page two ??"]))
            pages, text = rosrender.analyse(f, Path(d) / "prev")
        self.assertEqual([p["issues"] for p in pages], [[], ["unresolved cross-reference '??'"]])
        self.assertIn("Page one", text)


class TestScreeningIndex(unittest.TestCase):
    def test_indexed_dedup_still_finds_doi_and_title_duplicates_across_sources(self):
        import csv
        import rosscreen
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "ledgers").mkdir()
            (root / "literature").mkdir()
            with (root / "ledgers/SNOWBALL_CANDIDATES.csv").open("w", newline="", encoding="utf-8") as fh:
                w = csv.writer(fh)
                w.writerow(["title", "doi", "year", "source_api"])
                w.writerow(["Release drift in crop models", "10.1000/a", "2020", "openalex"])
                w.writerow(["Release drift in crop models", "10.1000/a", "2020", "crossref"])  # same DOI, other source
                w.writerow(["Release Drift in Crop Models.", "", "2021", "s2"])  # same title, year within 1
                w.writerow(["Something else entirely", "10.1000/b", "2020", "openalex"])
            r = rosscreen.import_candidates(root)
        self.assertEqual((r["added_unique"], r["added_duplicates"]), (2, 2))


if __name__ == "__main__":
    unittest.main()
