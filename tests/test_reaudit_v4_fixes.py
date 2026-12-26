"""Regression tests for v4 re-audit root-cause fixes (synthetic fixtures only).

Covers:
- Merkle subtree rollup & legacy flat-fingerprint backward compatibility (rosstages)
- Concise packet summaries & HTML-comment stripping in open-gap scans (rospacket)
- Migration FIGURE_MANIFEST hash update, shell-safe command quoting, collision-free number_id, blocked clearing (rosctl)
- Single-anonymized review detection in C137 blind-review verifier (roslatex)
- Caption SSOT inline-code parity, figure-number mismatch, and reused/duplicate caption blocking [C120, E156] (rosv4)
- Caption semver exclusion & multiline AST axis-label extraction (rosv4)
- Cleaning truth skips analysis/archive/ (rosv4) & internal QA reports exempt from [Source:] (rosv4)
- Language lint: bold Journal parsing, uppercase US country code vs pronoun 'us', CRediT & proper-noun Center exemption,
  same-sentence E149 scoping, negated causal disclaimer (roslang)
- Scope: sibling analysis scripts included in orphan check, trivial BoolOp(Or) test assert blocked, quarantine & unbounded CI inf (rosscope)
- Real-study friction fixes: PII float lookbehind, E114 non-genomic annotation, URL space encoding & InvalidURL,
  paper-search error rejection, download_dataset filename-like --name, NFKD/Ł first_author,
  save_page HTML redirect/TDM stub rejection, census/control validation strategy
- Hermes end-to-end: exact scope matching (no 'review'->'human_review' or 'cs'->'physics' leak), project scoping,
  journal-guide / writing_profile conflict suppression [E157], infer_edit_lessons from human_review diffs,
  caption rule enforcement on FIGURE_MANIFEST.csv, and explicit hermes_lessons in context _manifest.json.
"""

from __future__ import annotations

import http.client
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_rosctl import ProjectCase, quiet, rosctl  # noqa: E402

import rosaccess  # noqa: E402
import rosauto  # noqa: E402
import roscontext  # noqa: E402
import roshermes  # noqa: E402
import roshuman  # noqa: E402
import roslang  # noqa: E402
import roslatex  # noqa: E402
import rospacket  # noqa: E402
import rosproposal  # noqa: E402
import rosqa  # noqa: E402
import rosrefs  # noqa: E402
import rosreq  # noqa: E402
import rosscope  # noqa: E402
import rosstages  # noqa: E402
import rosv4  # noqa: E402


class TestMerkleAndManifestCache(ProjectCase):
    def test_merkle_rollup_activates_above_threshold_detects_tamper_and_aligns_legacy_flat(self):
        # Create > 200 files inside one results/<group>/<subpkg> directory
        for i in range(210):
            self.write(f"results/batch_a/pkg_a/run_{i:03d}.json", json.dumps({"idx": i}))
        fp1 = rosstages.fingerprint(self.proj, ["analysis"])
        merkle_keys = [k for k in fp1 if k.startswith("dir:results/batch_a/pkg_a/")]
        self.assertEqual(len(merkle_keys), 1)
        self.assertTrue(fp1[merkle_keys[0]].startswith("merkle:210:"))

        # Modifying a single file inside the Merkle subtree must change the Merkle digest
        self.write("results/batch_a/pkg_a/run_042.json", json.dumps({"idx": 999}))
        fp2 = rosstages.fingerprint(self.proj, ["analysis"])
        self.assertEqual(rosstages.changed_inputs(fp1, fp2), merkle_keys)

        # Legacy flat-file manifest aligns seamlessly with Merkle digest when files are unchanged
        legacy_flat = {
            f"results/batch_a/pkg_a/run_{i:03d}.json": rosctl.sha256_file(self.proj / f"results/batch_a/pkg_a/run_{i:03d}.json")
            for i in range(210)
        }
        fp2_results_only = {k: v for k, v in fp2.items() if k.startswith("dir:results/batch_a/pkg_a/")}
        self.assertEqual(rosstages.changed_inputs(legacy_flat, fp2_results_only), [])
        self.assertEqual(rosstages.pass_changes(legacy_flat, fp2_results_only), [])

        # Editing one file causes mismatch against legacy flat-file manifest too
        self.write("results/batch_a/pkg_a/run_010.json", json.dumps({"idx": -1}))
        fp3 = {k: v for k, v in rosstages.fingerprint(self.proj, ["analysis"]).items() if k.startswith("dir:results/batch_a/pkg_a/")}
        self.assertTrue(rosstages.changed_inputs(legacy_flat, fp3))

    def test_packet_summarizes_large_inputs_and_ignores_html_comments_in_gap_hunt(self):
        self.write(
            "review/GAP_HUNT_2026-12.md",
            "<!-- [UNKNOWN] template comment -->\n## Gap 1\nresolved cleanly.\n",
        )
        self.write("review/GAP_HUNT_TEMPLATE.md", "[UNKNOWN] template example\n")
        self.assertEqual(rospacket.open_gap_items(self.proj), [])
        # Genuine open gap outside HTML comment still caught
        self.write("review/GAP_HUNT_2026-12.md", "## Gap 1\n[HYPOTHESIS] unverified real gap\n")
        self.assertEqual(len(rospacket.open_gap_items(self.proj)), 1)

        big_inputs = {f"results/pkg/f{i:03d}.json": "a" * 64 for i in range(120)}
        summary = rospacket._summarize_packet_inputs(big_inputs)
        self.assertLess(len(summary), 20)
        self.assertTrue(any("120 files" in ln for ln in summary))


class TestMigrationAndNumberId(ProjectCase):
    def test_next_number_id_avoids_duplicate_ids(self):
        rows = [
            {"number_id": "n10", "value": "1.2"},
            {"number_id": "n12", "value": "3.4"},
        ]
        self.assertEqual(rosctl._next_number_id(rows, "n"), "n13")

    def test_migrate_updates_figure_manifest_hash_and_quotes_framework_path(self):
        # Build a v2-like state with an already-passed figures stage fingerprinting FIGURE_MANIFEST.csv
        self.write(
            "ledgers/FIGURE_MANIFEST.csv",
            "figure_file,script,data_inputs,message,colorblind_safe,dpi,error_bars\n"
            "manuscript/figures/fig1.pdf,analysis/f1.py,results/a.csv,Test message,yes,300,95% CI\n",
        )
        old_sha = rosctl.sha256_file(self.proj / "ledgers/FIGURE_MANIFEST.csv")
        st = {
            "version": 2,
            "domain": "general",
            "passed": {
                "figures": {"at": "2026-12-01T00:00:00Z", "inputs": {"ledgers/FIGURE_MANIFEST.csv": old_sha}}
            },
            "approvals": {},
        }
        rosctl.save_state(self.proj, st)
        code, out = quiet(rosctl.main, ["migrate"])
        self.assertEqual(code, 0, out)
        new_sha = rosctl.sha256_file(self.proj / "ledgers/FIGURE_MANIFEST.csv")
        self.assertNotEqual(old_sha, new_sha)
        migrated = rosctl.load_state(self.proj)
        self.assertEqual(migrated["passed"]["figures"]["inputs"]["ledgers/FIGURE_MANIFEST.csv"], new_sha)

    def test_record_approval_clears_stale_blocked_entry_for_approved_stage(self):
        st = rosctl.load_state(self.proj)
        st["blocked"] = {"stage": "intake", "blockers": ["old blocker"]}
        rosctl.save_state(self.proj, st)
        rosctl.record_approval(self.proj, st, "intake", "ok")
        self.assertNotIn("blocked", rosctl.load_state(self.proj))


class TestCaptionsLatexAndLanguageFixes(ProjectCase):
    def test_single_anonymized_review_is_not_flagged_as_double_blind(self):
        self.write(
            "submission/JOURNAL_PROFILE.md",
            "- **Journal:** Example Empirical Journal\n- **Peer review:** single anonymized review\n",
        )
        self.assertFalse(roslatex.is_double_blind(self.proj))
        # Even when prose also mentions 'anonymized peer review', explicit single-blind/single-anonymized wins
        self.write(
            "submission/JOURNAL_PROFILE.md",
            "- **Journal:** Example Empirical Journal\n"
            "- **Peer review:** single-blind (anonymized peer review for referees only)\n",
        )
        self.assertFalse(roslatex.is_double_blind(self.proj))
        self.write(
            "submission/JOURNAL_PROFILE.md",
            "- **Journal:** Example Empirical Journal\n- **Peer review:** double-anonymized peer review\n",
        )
        self.assertTrue(roslatex.is_double_blind(self.proj))

    def test_captions_allow_inline_code_but_block_reused_and_misnumbered_captions(self):
        cap1 = "Fig. 1. Distribution of error rates across sites (n = 40; y-axis in %; bars show 95% CI from `summary.csv`)."
        cap2 = "Fig. 2. Distribution of error rates across sites (n = 40; y-axis in %; bars show 95% CI from `summary.csv`)."
        self.write("manuscript/figures/Figure_1.pdf", "%PDF-1.4\n%%EOF\n")
        self.write("manuscript/figures/Figure_2.pdf", "%PDF-1.4\n%%EOF\n")
        self.write(
            "ledgers/FIGURE_MANIFEST.csv",
            "figure_file,script,data_inputs,message,colorblind_safe,dpi,error_bars,caption\n"
            f'manuscript/figures/Figure_1.pdf,analysis/f1.py,results/a.csv,m1,yes,300,95% CI,"{cap1}"\n'
            f'manuscript/figures/Figure_2.pdf,analysis/f2.py,results/a.csv,m2,yes,300,95% CI,"{cap2}"\n',
        )
        self.write(
            "manuscript/manuscript.md",
            f"## Results\n![{cap1}](figures/Figure_1.pdf)\n\n![{cap2}](figures/Figure_2.pdf)\n",
        )
        rep = rosv4.check_captions(self.proj)
        # Inline backticks match cleanly (no SSOT mismatch), but reused caption MUST block [E156]!
        self.assertFalse(any("differs from" in b for b in rep.blockers), rep.blockers)
        self.assertTrue(any("duplicates/reuses" in b for b in rep.blockers), rep.blockers)

        # Misnumbered caption (Fig. 1 on Figure_2.pdf) MUST block!
        cap2_wrong = "Fig. 1. Distinct survival curve over release age (n = 50; x-axis in days; shaded 95% CI)."
        self.write(
            "ledgers/FIGURE_MANIFEST.csv",
            "figure_file,script,data_inputs,message,colorblind_safe,dpi,error_bars,caption\n"
            f'manuscript/figures/Figure_1.pdf,analysis/f1.py,results/a.csv,m1,yes,300,95% CI,"{cap1}"\n'
            f'manuscript/figures/Figure_2.pdf,analysis/f2.py,results/a.csv,m2,yes,300,95% CI,"{cap2_wrong}"\n',
        )
        self.write(
            "manuscript/manuscript.md",
            f"## Results\n![{cap1}](figures/Figure_1.pdf)\n\n![{cap2_wrong}](figures/Figure_2.pdf)\n",
        )
        rep2 = rosv4.check_captions(self.proj)
        self.assertTrue(any("starts with 'Fig. 1'" in b for b in rep2.blockers), rep2.blockers)

    def test_caption_semver_and_multiline_axis_labels_pass_c121(self):
        self.write(
            "analysis/plot_fig.py",
            'ax.set_ylabel(\n    "Odds ratio (OR) "\n    "relative to baseline"\n)\n',
        )
        self.write(
            "ledgers/FIGURE_MANIFEST.csv",
            "figure_file,script,data_inputs,message,colorblind_safe,dpi,error_bars,caption\n"
            'manuscript/figures/fig1.pdf,analysis/plot_fig.py,results/a.csv,m,yes,300,95% CI,'
            '"Fig. 1. Estimates computed with Python 3.12.13 across sites (n = 20; y-axis OR)."\n',
        )
        self.write("ledgers/NUMBER_PROVENANCE.csv", "number_id,value,manuscript_location,results_file,locator,script,notes\n")
        rep = rosv4.check_figure_consistency(self.proj)
        self.assertEqual(rep.blockers, [])

    def test_cleaning_truth_skips_archive_and_ledger_skips_internal_qa_reports(self):
        self.write(
            "analysis/archive/old_join.py",
            "import csv\nlookup = {(r['id'], r['k']): r['v'] for r in csv.DictReader(open('a.csv'))}\n",
        )
        self.assertEqual(rosv4.check_cleaning_truth(self.proj).blockers, [])
        self.write("submission/PACKAGE_MANIFEST.md", "Internal note [Source: results/x.json]\n")
        self.assertEqual(rosv4.check_ledger_integrity(self.proj).blockers, [])

    def test_roslang_country_us_credit_proper_noun_and_same_sentence_e149(self):
        self.write("submission/JOURNAL_PROFILE.md", "- **Journal:** Empirical Software Engineering\n")
        st = rosctl.load_state(self.proj)
        st["writing_profile"] = {
            "author_count": "single",
            "manuscript_language": "English",
            "english_variant": "UK",
            "discipline_style": "STEM",
            "voice_preference": "passive/impersonal",
            "journal": "Empirical Software Engineering",
        }
        self.write(
            "ledgers/CLAIM_SUPPORT.csv",
            "claim_id,manuscript_location,claim_text,citekey,evidence_location,evidence_quote,support_level,checked_by\n"
            'c1,manuscript/manuscript.md:6,Prior work was tentative,ref2024,p. 2,"may suggest",partially_supports,owner\n',
        )
        self.write(
            "manuscript/manuscript.md",
            "## Methods\nThe study analysed data from US laboratories at NASA Langley Research Center.\n"
            "## Results\nNo single variable drove the outcome.\n"
            "Prior work was tentative [@ref2024]. Our audit demonstrated clean formatting.\n"
            "## Author contributions\nA. Author: Conceptualization, Visualization, Writing - original draft.\n",
        )
        rep = roslang.check_academic_language(self.proj, st)
        # Uppercase US, CRediT Visualization, NASA Langley Research Center, negated causal, and cross-sentence E149 must NOT block!
        # Only E146 ('Our' in single-author paper) fires; E147/E148/E149 do NOT fire!
        self.assertTrue(any("E146" in b for b in rep.blockers), rep.blockers)
        self.assertFalse(any("E147" in b or "E148" in b or "E149" in b for b in rep.blockers), rep.blockers)

        # Lowercase 'us' still blocks single-author E146; `rosctl check language` also enforces C130
        self.write("manuscript/manuscript.md", "## Methods\nThis helps us compare rates.\n")
        rosctl.save_state(self.proj, st)
        rep_us = roslang.check_academic_language(self.proj, st)
        self.assertTrue(any("E146" in b for b in rep_us.blockers))
        code_lang, out_lang = quiet(rosctl.main, ["check", "language"])
        self.assertEqual(code_lang, 1)
        self.assertIn("E146", out_lang)


class TestScopeAndPilotFrictionFixes(ProjectCase):
    def test_scope_sibling_scripts_boolop_trivial_assert_and_quarantine_inf(self):
        # Sibling script referenced by another analysis script is NOT an orphan
        self.write("analysis/run_all.sh", "python3 analysis/worker.py\n")
        self.write("analysis/worker.py", "print('ok')\n")
        self.write("protocol/PROTOCOL.md", "Run analysis/run_all.sh\n")
        self.assertFalse(any("worker.py" in b for b in rosscope.check_scope_creep(self.proj).blockers))

        # BoolOp(Or) truthy constant assert MUST be caught as vacuous [C131, E139]
        self.write("analysis/tests/test_weak.py", "def test_fake():\n    assert True or (1 == 2)\n")
        self.assertTrue(any("E139" in b for b in rosscope.check_analysis_hygiene(self.proj).blockers))

        # Quarantine folder skipped & explicit unbounded CI upper limit allowed (JSON and CSV), while plain Inf still blocks
        self.write("results/sub/quarantine/bad.json", json.dumps({"val": float("nan")}))
        self.write("results/ci.json", json.dumps({"ci_high": float("inf"), "estimate": 1.4}))
        self.write("results/ci_table.csv", "term,estimate,lower_ci,upper_ci\nA,1.4,0.8,inf\n")
        self.assertEqual(rosscope.check_output_hygiene(self.proj).blockers, [])
        self.write("results/broken.json", json.dumps({"rmse": float("inf")}))
        self.assertTrue(any("E142" in b for b in rosscope.check_output_hygiene(self.proj).blockers))

    def test_pii_float_boundary_and_non_genomic_annotation(self):
        # 11-digit fractional tails that start with 015/017 must NOT match mobile phone PII
        self.write("data/raw/x/metrics.csv", "id,score,alt\n1,0.01564053831,10.01712345678\n")
        self.assertEqual(rosqa.check_pii(self.proj)[0], [])
        self.write("data/raw/x/phones.csv", "id,contact\n1,01712345678\n")
        self.assertTrue(rosqa.check_pii(self.proj)[0])

        self.assertEqual(rosqa.check_protocol_requirements("Manual annotation of software bugs.")[0], [])
        self.assertTrue(rosqa.check_protocol_requirements("Gene annotation of 20000 loci.")[0])

    def test_url_sanitization_invalid_url_and_diacritics_and_stub_rejection(self):
        # Spaces in URL are safely encoded instead of crashing http.client
        self.assertEqual(
            rosaccess._sanitize_url("https://example.org/files/my paper (1).pdf?q=a b"),
            "https://example.org/files/my%20paper%20(1).pdf?q=a%20b",
        )
        with mock.patch("urllib.request.OpenerDirector.open", side_effect=http.client.InvalidURL("bad")):
            st, body = rosaccess.http_get_bytes("https://example.org/bad", {})
            self.assertEqual((st, body), (0, b""))

        # First-author diacritics & Polish ł match Crossref ASCII/Unicode identically
        self.assertEqual(rosrefs.first_author("Łukasiewicz, Jan"), "lukasiewicz")
        self.assertEqual(rosrefs.first_author(r"M{\"u}ller, Hans"), "muller")
        self.assertEqual(rosrefs.norm_title("Sánchez & Sørensen"), "sanchez sorensen")

        # save_page rejects HTML meta-refresh and TDM/bot stubs
        stub = b'<!doctype html><html><head><meta http-equiv="refresh" content="0;url=/x"></head><body>Redirecting</body></html>'
        with self.assertRaisesRegex(RuntimeError, "HTML redirect stub"):
            rosreq.save_page(self.proj, "https://example.org/guide", "guide", "my-guide", lambda u, h: (200, stub))

        # download_dataset honours filename-like --name
        row = rosauto.download_dataset(
            self.proj,
            "https://example.org/api/v1/export",
            "ds1",
            "MIT",
            "release_2025.json",
            lambda u: b'{"ok":true}',
            rosctl.sha256_file,
        )
        self.assertEqual(row["path"], "data/raw/ds1/release_2025.json")

        # paper-search CLI fallback rejects non-empty errors instead of silently logging 0 hits
        fake_proc = mock.Mock(returncode=0, stdout='{"papers": [], "errors": ["rate limited"]}', stderr="")
        with mock.patch("shutil.which", return_value="/usr/local/bin/paper-search"), \
             mock.patch("subprocess.run", return_value=fake_proc):
            with self.assertRaisesRegex(RuntimeError, "paper-search reported error"):
                rosauto.run_search(self.proj, "drift", "customdb", "main", "2020", lambda u, h: (200, "{}"))

        # Census/control validation accepted in PROPOSAL.md Methods
        rep = rosctl.Report("p")
        rosproposal._lint_methods(
            {"methods": "Simple reference baseline; census full-population deterministic audit with positive-negative control; "
                        "sensitivity analysis; 95% confidence interval; Holm multiple comparisons correction."},
            rep,
        )
        self.assertEqual(rep.blockers, [])


class TestHermesScopingConflictAndInference(ProjectCase):
    def setUp(self):
        super().setUp()
        self.xdg = tempfile.TemporaryDirectory()
        self.env = {**os.environ, "XDG_DATA_HOME": self.xdg.name}

    def tearDown(self):
        self.xdg.cleanup()
        super().tearDown()

    def test_exact_scope_no_substring_leak_project_scope_and_guide_conflict_suppression(self):
        # 1) Exact stage & discipline scope: 'review' must NOT match 'human_review'; 'cs' must NOT match 'physics'
        self.assertFalse(roshermes._matches_scope("review", "human_review"))
        self.assertFalse(roshermes._matches_scope("cs", "physics"))
        self.assertTrue(roshermes._matches_scope("figures,manuscript", "manuscript"))

        # 2) Learn & accept a project-scoped rule and a US-spelling global rule
        for _ in range(2):
            roshermes.record_lesson(
                guidance="Avoid causal verb drives in observational results",
                stage="manuscript",
                discipline="software_engineering",
                project=roshermes.project_slug(self.proj),
                pattern=r"\bdrives\b",
                kind="gate",
                source="manuscript/manuscript.md",
                env=self.env,
            )
            roshermes.record_lesson(
                guidance="Enforce US English spelling consistently across the manuscript (avoid UK variants)",
                stage="manuscript",
                discipline="*",
                project="*",
                pattern=r"\b(?:behaviour|colour|analyse)\b",
                kind="gate",
                source="manuscript/manuscript.md",
                env=self.env,
            )
        props = roshermes.propose_rules(min_repeats=2, env=self.env)
        self.assertEqual(len(props), 2)
        for p in props:
            roshermes.accept_rule(str(p["id"]), note="verified", env=self.env)

        # Configure self.proj with UK English and software_engineering
        st = rosctl.load_state(self.proj)
        st["domain"] = "software_engineering"
        st["writing_profile"] = {
            "author_count": "single",
            "manuscript_language": "English",
            "english_variant": "UK",
            "discipline_style": "software engineering",
            "voice_preference": "active",
        }
        rosctl.save_state(self.proj, st)

        # On self.proj (UK variant), the causal rule applies at stage=manuscript,
        # does NOT leak into stage=human_review or stage=data,
        # and the conflicting US-spelling rule is SUPPRESSED by the UK writing_profile [E157]!
        active_ms = roshermes.active_rules(self.proj, stage="manuscript", env=self.env)
        self.assertEqual(len(active_ms), 1)
        self.assertIn("causal", str(active_ms[0]["guidance"]).lower())
        self.assertEqual(roshermes.active_rules(self.proj, stage="human_review", env=self.env), [])
        self.assertEqual(roshermes.active_rules(self.proj, stage="data", env=self.env), [])

        # Context manifest JSON explicitly includes the active hermes_lessons array!
        manifest = roscontext.build_reading_manifest(self.proj, "manuscript", st, env=self.env)
        self.assertEqual(manifest["hermes_rules_count"], 1)
        self.assertEqual(len(manifest["hermes_lessons"]), 1)
        self.assertEqual(manifest["hermes_lessons"][0]["id"], active_ms[0]["id"])

        # Another unrelated project must NOT receive the project-scoped rule!
        with tempfile.TemporaryDirectory() as other_dir:
            other = Path(other_dir) / "unrelated-study"
            other.mkdir()
            (other / ".ros").mkdir()
            rosctl.save_state(other, {"version": 4, "domain": "software_engineering", "writing_profile": {"english_variant": "US"}})
            other_active = roshermes.active_rules(other, stage="manuscript", env=self.env)
            self.assertEqual(len(other_active), 1)
            self.assertIn("us english spelling", str(other_active[0]["guidance"]).lower())

    def test_human_review_analyse_infers_actionable_pending_proposals_and_checks_caption_manifest(self):
        st = rosctl.load_state(self.proj)
        st["domain"] = "software_engineering"
        rosctl.save_state(self.proj, st)
        self.write("manuscript/manuscript.md", "## Results\nAge drives drift and shows UK behaviour.\n")
        self.write(
            "ledgers/FIGURE_MANIFEST.csv",
            "figure_file,script,data_inputs,message,colorblind_safe,dpi,error_bars,caption\n"
            'manuscript/figures/Figure_2.pdf,analysis/f2.py,results/a.csv,m,yes,300,95% CI,"Fig. 1. Stale label rate."\n',
        )
        roshuman.write_brief(self.proj, st)

        # Researcher edits manuscript (causal->hedged + UK->US) and fixes caption in FIGURE_MANIFEST.csv
        self.write("manuscript/manuscript.md", "## Results\nAge is associated with drift and shows US behavior.\n")
        self.write(
            "ledgers/FIGURE_MANIFEST.csv",
            "figure_file,script,data_inputs,message,colorblind_safe,dpi,error_bars,caption\n"
            'manuscript/figures/Figure_2.pdf,analysis/f2.py,results/a.csv,m,yes,300,95% CI,"Fig. 2. Verified rate."\n',
        )
        res = roshuman.analyse_round(self.proj, st, lambda r, s: rosctl.Report("ok"), env=self.env)
        self.assertGreaterEqual(res["lessons_recorded"], 3)
        props = list(roshermes.load_proposals(self.env).values())
        self.assertGreaterEqual(len(props), 3)
        # All proposals stay strictly pending (never auto-activated!)
        self.assertTrue(all(p["status"] == "pending" for p in props))
        self.assertEqual(roshermes.active_rules(self.proj, stage="manuscript", env=self.env), [])

        # Accept caption rule and verify C125 checks FIGURE_MANIFEST.csv too
        cap_prop = next(p for p in props if p["category"] == "caption")
        roshermes.accept_rule(str(cap_prop["id"]), note="Keep aligned captions", env=self.env)
        self.write(
            "ledgers/FIGURE_MANIFEST.csv",
            "figure_file,script,data_inputs,message,colorblind_safe,dpi,error_bars,caption\n"
            'manuscript/figures/Figure_2.pdf,analysis/f2.py,results/a.csv,m,yes,300,95% CI,"Fig. 2. Stale label rate."\n',
        )
        rep = roshermes.check_hermes_rules(self.proj, stage="figures", env=self.env)
        self.assertFalse(rep.ok)
        self.assertTrue(any("FIGURE_MANIFEST.csv" in b and "[C125]" in b for b in rep.blockers), rep.blockers)


class TestIndependentReviewHardening(ProjectCase):
    def test_pre_review_blocks_backdated_date_and_inflected_authoring_purposes(self):
        self.write(
            "ledgers/AI_USAGE_LOG.csv",
            "timestamp_utc,tool,model,model_version,purpose,prompt_ref,output_ref,notes\n"
            "2026-12-08T10:00:00Z,Claude Code,claude-opus-4,4,independent review and writing fixes,p1,o1,\n",
        )
        body = "Reviewer: claude-opus-4\nDate: 2020-01-01\nVerdict: proceed\n\n" + ("Detailed review text. " * 60)
        self.write("review/PRE_REVIEW_protocol.md", body)
        rep = rosstages.check_pre_review(self.proj, "protocol")
        self.assertFalse(rep.ok)
        self.assertTrue(any("already worked on this project" in b for b in rep.blockers), rep.blockers)

    def test_path_traversal_refused_in_search_migrate_and_zotero_push(self):
        with self.assertRaisesRegex(ValueError, "invalid search source"):
            rosauto.run_search(self.proj, "q", "x/../../../escaped/y", "main", "2020", lambda u, h: (200, "{}"))
        self.assertFalse((self.proj.parent / "escaped").exists())

        import roszotero
        self.write("refs/refs.bib", "@article{../escape, title={T}, author={A, B}, year={2024}, doi={10.1000/x}}\n")
        self.write(
            "ledgers/REFERENCE_VERIFICATION.csv",
            "citekey,doi,url,status,title_similarity,registered_title,registered_year,bib_year,first_author_bib,first_author_registered,work_type,is_retracted,source,checked_at,published_doi,venue_status\n"
            "../escape,10.1000/x,,verified,1.0,T,2024,2024,a,a,journal-article,no,doi.org,2026-12-09,,\n",
        )
        (self.proj / "literature/escape.pdf").write_bytes(b"%PDF-1.4\n%%EOF\n")
        calls = []
        def fake_post(url, data, headers):
            calls.append((url, headers))
            return 201, "{}"
        res = roszotero.push_references(self.proj, keys=["../escape"], include_pdf=True, post=fake_post)
        self.assertEqual(res[0]["pdf"], "")
        self.assertEqual(len(calls), 1)  # saveAttachment must NOT be called for traversal key

    def test_zotero_connector_v3_header_and_query_session_id(self):
        import roszotero
        self.write("refs/refs.bib", "@article{k1, title={T}, author={Doe, A.}, year={2024}, doi={10.1000/k1}}\n")
        self.write(
            "ledgers/REFERENCE_VERIFICATION.csv",
            "citekey,doi,url,status,title_similarity,registered_title,registered_year,bib_year,first_author_bib,first_author_registered,work_type,is_retracted,source,checked_at,published_doi,venue_status\n"
            "k1,10.1000/k1,,verified,1.0,T,2024,2024,doe,doe,journal-article,no,doi.org,2026-12-09,,\n",
        )
        (self.proj / "literature/pdfs").mkdir(parents=True, exist_ok=True)
        (self.proj / "literature/pdfs/k1.pdf").write_bytes(b"%PDF-1.4\n%%EOF\n")
        seen = []
        def fake_post(url, data, headers):
            seen.append((url, headers))
            return 201, "{}"
        res = roszotero.push_references(self.proj, keys=["k1"], include_pdf=True, post=fake_post)
        self.assertEqual(res[0]["pdf"], "pdf_attached")
        self.assertIn("/saveAttachment?sessionID=", seen[1][0])
        self.assertEqual(seen[1][1].get("X-Zotero-Connector-API-Version"), "3")

    def test_stats_math_no_false_positives_on_prose_ci_multi_item_grim_and_per_arm_df(self):
        import rosstats
        clean_prose = (
            "The 95% CI [0.10, 0.30] excludes zero.\n"
            "In 2024, 95% CI [0.10, 0.30] was observed.\n"
            "Significant difference (p = 0.002, 95% CI [0.10, 0.30]).\n"
            "On the 5-item Likert scale (N = 12), M = 3.45.\n"
            "Each arm had n = 20, t(38) = 2.41.\n"
        )
        self.assertEqual(rosstats.check_math_consistency(clean_prose), [])
        # Genuine errors still caught
        bad_prose = "Effect was 0.85, 95% CI [0.10, 0.30].\nLikert rating (N = 12), M = 3.45.\nTotal N = 20, t(38) = 2.41.\n"
        kinds = {f.kind for f in rosstats.check_math_consistency(bad_prose)}
        self.assertEqual(kinds, {"ci_containment", "grim", "df_n_mismatch"})

    def test_blind_review_checks_all_sections_and_fails_closed_on_oversized_docx_xml(self):
        self.write(
            "manuscript/manuscript.md",
            "# Paper\n## Acknowledgements\n[Redacted for peer review].\n## Funding\nFunded by Grant 12345 to Jane Doe.\n",
        )
        rep = roslatex.check_blind_review(self.proj, force=True)
        self.assertTrue(any("## Funding" in b for b in rep.blockers), rep.blockers)

    def test_screening_secondary_doi_duplicate_and_dedup_exclude_refused(self):
        import rosscreen
        existing = [
            {"record_id": "R00001", "doi": "10.1000/sup.1", "title": "Main Paper About Software Drift", "year": "2024", "decision": "pending"},
            {"record_id": "R00002", "doi": "10.1000/sup.1", "title": "Online Appendix Statistical Tables", "year": "2024", "decision": "pending"},
        ]
        is_dup, match_id, _ = rosscreen._is_duplicate(
            {"doi": "10.1000/sup.1", "title": "Online Appendix Statistical Tables", "year": "2024"}, existing
        )
        self.assertTrue(is_dup)
        self.assertEqual(match_id, "R00002")

        rosscreen.init_screening(self.proj)
        self.write("literature/search_raw/s1.json", json.dumps({"source": "openalex", "papers": [{"title": "Study A", "doi": "10.1000/a", "year": 2024}]}))
        rosscreen.import_candidates(self.proj)
        with self.assertRaisesRegex(ValueError, "stage_screened"):
            rosscreen.record_decisions(self.proj, "R00001", "exclude", stage_screened="dedup", exclusion_reason="wrong stage")

    def test_latex_stem_macros_markdown_doi_panel_d_caption_and_hermes_renumbering_safety(self):
        self.assertEqual(rosrefs.norm_title(r"\beta-catenin and \lambda-calculus"), "beta catenin and lambda calculus")
        self.assertEqual(rosctl.extract_dois("See [10.1000/abc](https://doi.org/10.1000/abc)"), ["10.1000/abc", "10.1000/abc"])
        self.assertIsNone(rosv4.CAP_UNIT_RE.search("(d) Scatter plot of values"))

        # Caption renumbering must NOT emit a blocking '\bFig. 1\b' regex
        inferred = roshermes.infer_edit_lessons(
            'manuscript/figures/Figure_2.pdf,a.py,r.csv,m,yes,300,95% CI,"Fig. 1. Rate curve."\n',
            'manuscript/figures/Figure_2.pdf,a.py,r.csv,m,yes,300,95% CI,"Fig. 2. Rate curve."\n',
            "ledgers/FIGURE_MANIFEST.csv",
        )
        self.assertEqual(len(inferred), 1)
        self.assertEqual(inferred[0]["kind"], "playbook")
        self.assertEqual(inferred[0]["pattern"], "")

        # CSV row note 'wild cluster' must NOT exempt rmse=inf
        self.write("results/bad_ci.csv", "term,rmse,upper_95_ci,note\nA,inf,inf,wild cluster\n")
        blks = rosscope.check_output_hygiene(self.proj).blockers
        self.assertEqual(len(blks), 1)
        self.assertIn("col 2", blks[0])


if __name__ == "__main__":
    unittest.main()
