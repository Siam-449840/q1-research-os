"""P9 final acceptance (C99). A finished sample project takes four faults one at a time: an interrupted run, wrong data
with honest provenance, a fake citation and a requirement change. Each must be caught at its own gate with its own
message, and the project must recover without skipping a stage. Then the final audit (methodology, statistics, ethics,
originality, reviewer) must guard the final Word file, and `rosctl report` must list passed, failed, unverified and
human-action items, including every checklist override."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_e2e import EXAMPLE, PROSE, TestEndToEnd, doi_of, quiet, rosctl  # noqa: E402
from test_hardening import fake_fetch  # noqa: E402

LATER = ["analysis", "recompute", "figures", "manuscript", "review", "submission", "revision"]


class TestAcceptance(TestEndToEnd):
    def setUp(self):
        super().setUp()
        self.write("PROPOSAL.md", EXAMPLE.read_text(encoding="utf-8"))
        self.assert_gate("intake")
        self.s_understanding(); self.approve("understanding")
        self.s1_literature(); self.approve("literature")
        self.s2_protocol(); self.approve("protocol")
        self.s3_data(); self.assert_gate("data")
        self.s4_analysis(); self.assert_gate("analysis")
        self.s5_recompute(); self.assert_gate("recompute")
        self.s6_figures(); self.assert_gate("figures")
        self.s7_manuscript(); self.assert_gate("manuscript")
        self.s8_review(); self.approve("review")
        self.s10_declaration(); quiet(rosctl.main, ["human-review", "analyse"]); self.approve("human_review")
        self.s9_submission(); self.approve("submission")
        self.write("review/DECISION_LETTER.md", "Dear author, Reviewer 1 asks for the uncertainty of every RMSE and "
                   "a paired test; please revise and resubmit within sixty days.\n")
        self.write("review/RESPONSE_TO_REVIEWERS.md", "**Comment R1.1:** add uncertainty\n**Response:** Added; see Results.\n"
                   "**Change:** Results now state \"Leave-site-out RMSE was\" with the paired test.\n\n" + PROSE * 3)
        self.assert_gate("revision")

    def test_full_pipeline_s0_to_s10_then_fault_injection(self):
        """Inherited e2e test; already covered by test_e2e."""

    def report(self):
        code, out = quiet(rosctl.main, ["report"])
        text = (self.proj / rosctl.FINAL_REPORT).read_text(encoding="utf-8")
        return code, out, {title: body for title, body in
                           (part.split("\n", 1) for part in text.split("\n## ")[1:])}

    def test_finished_project_report_lists_passed_unverified_and_human_action(self):
        code, out, sections = self.report()
        self.assertEqual(code, 0, out)
        self.assertIn("0 failed", out)
        passed = sections["Passed (20)"]
        for st in rosctl.STAGES:
            self.assertIn(f"stage `{st}`: gate passed", passed)
        self.assertIn("approved by", passed)
        for dim in ("methodology", "statistics", "ethics", "originality", "reviewer"):
            self.assertIn(f"final audit `{dim}`: no blockers", passed)
        self.assertIn("render: every page of the final PDF was checked", passed)
        self.assertIn("evidence chain: intact", passed)
        self.assertIn("- None.", sections["Failed (0)"])
        unverified = next(v for k, v in sections.items() if k.startswith("Unverified"))
        self.assertIn("open gap-hunt item: GAP_HUNT_review.md: Irrigation access differs", unverified)
        human = next(v for k, v in sections.items() if k.startswith("Human action"))
        self.assertIn("submit the paper yourself", human)
        self.assertNotIn("approve `", human)  # every approval is done

        self.assertEqual(quiet(rosctl.main, ["checklist", "add", "review", "--text",
                                             "confirm the field site maps match the published coordinates"])[0], 0)
        code, out, sections = self.report()
        human = next(v for k, v in sections.items() if k.startswith("Human action"))
        self.assertIn("checklist override (your decision, keep it justified):", human)
        self.assertIn("ADD P01 (review)", human)
        self.assertIn("approve `review`", human)  # the new item makes the review approval need the owner again

    def test_report_shows_audit_render_and_chain_failures_and_every_gate_warning(self):
        unverified = next(v for k, v in self.report()[2].items() if k.startswith("Unverified"))
        self.assertIn("refs.bib entry 'work02' is never cited", unverified)  # gate warnings are not hidden

        (self.proj / "review/REVIEW_methods_v1.md").unlink()
        (self.proj / "submission/out/manuscript.pdf").unlink()
        manifest = self.proj / "ledgers/STAGE_MANIFEST.jsonl"
        manifest.write_text(manifest.read_text(encoding="utf-8") + "not a manifest entry\n", encoding="utf-8")
        code, out, sections = self.report()
        self.assertEqual(code, 1, out)
        failed = next(v for k, v in sections.items() if k.startswith("Failed"))
        passed = next(v for k, v in sections.items() if k.startswith("Passed"))
        self.assertIn("final audit `reviewer`:", failed)
        self.assertIn("render: submission/RENDER_REPORT.md: rendered PDF", failed)
        self.assertIn("evidence chain:", failed)
        self.assertNotIn("render: every page", passed)
        self.assertNotIn("evidence chain: intact", passed)
        self.assertNotIn("final audit `reviewer`: no blockers", passed)

    def test_interrupted_run_is_caught_at_analysis_and_resumes_without_skipping(self):
        code, out = quiet(rosctl.main, ["run", "--", sys.executable, "-c", "raise SystemExit(130)"])  # Ctrl-C mid-run
        self.assertEqual(code, 130, out)
        code, out = self.gate("revision")
        self.assertEqual(code, 1)
        self.assertIn("last logged run FAILED", out)
        self.assertEqual(rosctl.load_state(self.proj)["blocked"]["stage"], "revision")
        self.assertIn("Resume: fix these", quiet(rosctl.main, ["status"])[1])
        code, out, sections = self.report()
        self.assertEqual(code, 1)
        self.assertIn("last logged run FAILED", next(v for k, v in sections.items() if k.startswith("Failed")))

        self.run_logged("-m", "unittest", "discover", "-s", "analysis/tests")  # resume: re-run the interrupted step
        for st in LATER:  # nothing is skipped: every later gate is checked again in order
            self.assert_gate(st)
        self.assertNotIn("blocked", rosctl.load_state(self.proj))
        self.assertEqual(self.report()[0], 0)

    def test_wrong_data_with_honest_provenance_is_caught_at_data(self):
        raw = self.proj / "data/raw/d1/plots.csv"
        ledger = self.proj / "ledgers/DATA_PROVENANCE.csv"
        original, rows = raw.read_text(encoding="utf-8"), ledger.read_text(encoding="utf-8")
        lines = original.splitlines()
        site, x, _ = lines[5].split(",")
        lines[5] = f"{site},{x},999.000"  # a yield of 999 t/ha: outside the declared range
        raw.write_text("\n".join(lines) + "\n", encoding="utf-8")
        header, row = rows.splitlines()[:2]
        cells = row.split(",")
        cells[6], cells[7] = rosctl.sha256_file(raw), str(raw.stat().st_size)  # provenance re-recorded honestly
        ledger.write_text(f"{header}\n{','.join(cells)}\n", encoding="utf-8")
        code, out = self.gate("data")
        self.assertEqual(code, 1)
        self.assertNotIn("sha256 mismatch", out)  # the hash is honest; the values are wrong
        self.assertIn("column 'y'", out)
        raw.write_text(original, encoding="utf-8")
        ledger.write_text(rows, encoding="utf-8")
        self.assert_gate("data")

    def test_fake_citation_is_caught_at_literature_and_manuscript(self):
        bib = self.proj / "refs/refs.bib"
        good_bib = bib.read_text(encoding="utf-8")
        bib.write_text(good_bib + "@article{ghost2025,\n title={A paper that does not exist},\n doi={10.5555/ghost2025},\n"
                                  " year={2025}\n}\n", encoding="utf-8")
        keys = [f"work{i:02d}" for i in range(10)]
        registry = {f"doi.org/{doi_of(k)}": (200, '{"title": "Title of %s", "issued": {"date-parts": [[2020]]}}' % k)
                    for k in keys}
        registry["openalex"] = (200, '{"is_retracted": false}')
        rows = rosctl.rosrefs.verify_bib(rosctl.parse_bib(bib), fetch=fake_fetch(registry), pause_s=0)
        with rosctl.sealed(self.proj, rosctl.rosrefs.LEDGER.as_posix(), rewrite=True):  # as `rosctl verify-refs` does
            rosctl.rosrefs.write_ledger(self.proj, rows)
        code, out = self.gate("literature")
        self.assertEqual(code, 1)
        self.assertIn("'ghost2025' failed registry verification", out)
        bib.write_text(good_bib, encoding="utf-8")
        with rosctl.sealed(self.proj, rosctl.rosrefs.LEDGER.as_posix(), rewrite=True):  # as `rosctl verify-refs` does
            rosctl.rosrefs.write_ledger(self.proj, rosctl.rosrefs.verify_bib(rosctl.parse_bib(bib), fetch=fake_fetch(registry),
                                                                             pause_s=0))

        ms = self.proj / "manuscript/manuscript.md"
        good = ms.read_text(encoding="utf-8")
        ms.write_text(good.replace("Validation design matters.", "Validation design matters [@smith2019].", 1), encoding="utf-8")
        code, out = self.gate("manuscript")
        self.assertEqual(code, 1)
        self.assertIn("cites @smith2019 which is not in refs/refs.bib", out)
        ms.write_text(good, encoding="utf-8")
        for st in ["literature", *LATER]:
            self.assert_gate(st)

    def test_requirement_change_resets_from_manuscript_and_the_report_asks_for_the_approvals(self):
        profile = self.proj / "submission/JOURNAL_PROFILE.md"
        profile.write_text(profile.read_text(encoding="utf-8") + "\nNote: guide re-read for the new target journal.\n", encoding="utf-8")
        code, out = self.gate("submission")
        self.assertEqual(code, 1)
        self.assertIn("review approval is stale", out)
        code, out, sections = self.report()
        self.assertEqual(code, 1)
        self.assertIn("its inputs changed after it passed", next(v for k, v in sections.items() if k.startswith("Failed")))

        code, out = quiet(rosctl.main, ["change", "--reason", "target journal switched after desk rejection"])
        self.assertEqual(code, 0, out)
        self.assertIn("Redo from: manuscript", out)
        code, out, sections = self.report()
        self.assertEqual(code, 0, out)
        human = next(v for k, v in sections.items() if k.startswith("Human action"))
        self.assertIn("approve `review`", human)
        self.assertIn("approve `submission`", human)
        self.assertIn("Current stage: manuscript", (self.proj / rosctl.FINAL_REPORT).read_text(encoding="utf-8"))

    def test_final_word_file_needs_the_final_audit(self):
        (self.proj / "review/REVIEW_methods_v1.md").unlink()  # the manuscript gate still passes; the reviewer audit does not
        self.assert_gate("manuscript")
        audit = dict(rosctl.final_audit(self.proj, rosctl.load_state(self.proj)))
        self.assertFalse(audit["reviewer"].ok)
        self.assertTrue(all(audit[d].ok for d in ("methodology", "statistics", "ethics", "originality")))
        with mock.patch.object(rosctl.shutil, "which", return_value="/usr/bin/pandoc"):
            code, out = quiet(rosctl.main, ["export-docx"])
        self.assertEqual(code, 1)
        self.assertIn("final audit reviewer:", out)
        self.assertIn("refusing to export: the final audit fails on reviewer", out)
        self.assertFalse((self.proj / "submission/out/manuscript.docx").exists())

    def test_each_audit_dimension_catches_its_own_fault(self):
        faults = {"methodology": "ledgers/PROTOCOL_EXECUTION.csv",  # pre-registered analyses not shown as executed
                  "statistics": "ledgers/RECOMPUTATION_AUDIT.csv",  # no independent re-computation
                  "ethics": "ledgers/AI_USAGE_LOG.csv",  # AI use not disclosed
                  "originality": "ledgers/REFERENCE_VERIFICATION.csv",  # references never checked against a registry
                  "reviewer": "review/REVIEW_methods_v1.md"}  # a reviewer report missing
        for dim, rel in faults.items():
            path = self.proj / rel
            saved = path.read_bytes()
            path.unlink()
            audit = dict(rosctl.final_audit(self.proj, rosctl.load_state(self.proj)))
            self.assertEqual([d for d, r in audit.items() if not r.ok], [dim], rel)
            if dim == "originality":  # the bibliography check itself, not only the citation check, must fire
                self.assertTrue(any("not verified against a registry" in b for b in audit[dim].blockers),
                                audit[dim].blockers)
            path.write_bytes(saved)
        ms = self.proj / "manuscript/manuscript.md"
        saved = ms.read_text(encoding="utf-8")
        ms.write_text("These results prove that spatial validation is needed.\n\n" + saved, encoding="utf-8")  # body text, not references
        audit = dict(rosctl.final_audit(self.proj, rosctl.load_state(self.proj)))
        self.assertTrue(any("do not 'prove'" in b for b in audit["originality"].blockers), audit["originality"].blockers)
        ms.write_text(saved, encoding="utf-8")

    def test_ethics_audit_needs_licence_participant_ethics_and_ai_disclosure(self):
        ledger = self.proj / "ledgers/DATA_PROVENANCE.csv"
        ledger.write_text(ledger.read_text(encoding="utf-8").replace("CC-BY-4.0", ""), encoding="utf-8")
        audit = dict(rosctl.final_audit(self.proj, rosctl.load_state(self.proj)))
        self.assertFalse(audit["ethics"].ok)
        self.assertTrue(any("licen" in b.lower() for b in audit["ethics"].blockers), audit["ethics"].blockers)
        state = rosctl.load_state(self.proj)
        state["modes"] = list(rosctl.project_modes(state)) + ["primary-data"]
        self.assertTrue(any("ETHICS.md" in b for b in rosctl.ethics_audit(self.proj, state).blockers))
        with mock.patch("rosstages.ai_declaration_text", return_value=""):  # the researcher has not written it yet
            self.assertTrue(any("[C117]" in b for b in rosctl.ethics_audit(self.proj, state).blockers))


if __name__ == "__main__":
    unittest.main()
