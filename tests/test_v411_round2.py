"""v4.1.1 round 2: regression tests (each fails on 4e1b222) for the final-closure directive."""
import json
import sys
import threading
import unittest
from pathlib import Path

FW = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FW / "bin"))
sys.path.insert(0, str(FW / "tests"))
import rosbase  # noqa: E402
import rosctl  # noqa: E402
import rosstages  # noqa: E402
from test_rosctl import ProjectCase, quiet  # noqa: E402,F401


class TestCanonicalTags(unittest.TestCase):
    def test_leading_codes_move_to_the_end_and_parse(self):
        r = rosbase.Report("x")
        r.block("[C139, E159] untraced PNG a.png")
        r.warn("[C138] foo [E158]")
        self.assertEqual(r.blockers, ["untraced PNG a.png [C139, E159]"])
        self.assertEqual(r.warnings, ["foo [C138, E158]"])
        item = rosctl.plain_item("[gate x] [extracted figures] [C139, E159] untraced PNG a.png")
        self.assertEqual((item["codes"], item["check"], item["text"]), (["C139", "E159"], "extracted figures",
                                                                       "untraced PNG a.png"))
        self.assertIn("extract-figures", item["fix"])


class TestThreadSafety(ProjectCase):
    def test_gate_memo_is_per_thread(self):
        seen = []
        token = rosstages._MEMO.set({})
        try:
            t = threading.Thread(target=lambda: seen.append(rosstages._MEMO.get()))
            t.start()
            t.join()
        finally:
            rosstages._MEMO.reset(token)
        self.assertEqual(seen, [None])  # another request thread never sees this run's cached Reports

    def test_concurrent_appends_keep_one_valid_hash_chain(self):
        before = len(rosstages.read_manifest(self.proj)[0])
        errors = []

        def worker(i):
            try:
                rosstages.append_manifest(self.proj, "note", "intake", detail=f"w{i}")
            except BaseException as exc:  # noqa: BLE001 - surface any failure in the main thread
                errors.append(exc)

        threads = [threading.Thread(target=worker, args=(i,)) for i in range(12)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        entries, problems = rosstages.read_manifest(self.proj)
        self.assertEqual((errors, problems, len(entries)), ([], [], before + 12))

    def test_read_manifest_returns_deep_copies(self):
        rosstages.append_manifest(self.proj, "note", "intake", inputs={"a.md": "x"})
        first, _ = rosstages.read_manifest(self.proj)
        first[-1]["inputs"]["a.md"] = "tampered"
        again, _ = rosstages.read_manifest(self.proj)
        self.assertEqual(again[-1]["inputs"]["a.md"], "x")
        again[-1]["inputs"]["a.md"] = "tampered"  # a cache hit must hand out a copy too
        third, _ = rosstages.read_manifest(self.proj)
        self.assertEqual(third[-1]["inputs"]["a.md"], "x")


# --------------------------------------------------------------------------- Gate 2, showstopper 3 (double-blind)
import os  # noqa: E402
import time  # noqa: E402
import zipfile  # noqa: E402
from unittest import mock  # noqa: E402

import roslatex  # noqa: E402
import rospacket  # noqa: E402
import rosqa  # noqa: E402
import rosreq  # noqa: E402
import test_v4_latex  # noqa: E402

DB_PROFILE = "- Peer review: double-blind\n"
CORE_XML = ('<?xml version="1.0" encoding="UTF-8"?><cp:coreProperties '
            'xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
            'xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:creator>Jane Researcher</dc:creator>'
            '<cp:lastModifiedBy>Jane Researcher</cp:lastModifiedBy></cp:coreProperties>')
DOC_XML = ('<?xml version="1.0" encoding="UTF-8"?><w:document '
           'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
           '<w:p><w:r><w:t>Body.</w:t></w:r></w:p><w:sectPr/></w:body></w:document>')


class TestDoubleBlindExport(test_v4_latex.TestLatexSubmission):
    """Reuses the LaTeX-journal fixture; the inherited tests are switched off below."""

    def setUp(self):
        super().setUp()
        p = self.proj / "submission/JOURNAL_PROFILE.md"
        p.write_text(p.read_text(encoding="utf-8") + DB_PROFILE, encoding="utf-8")

    def test_export_latex_omits_authors_and_affiliations(self):
        self.assertTrue(roslatex.is_double_blind(self.proj))
        info = roslatex.export_latex(self.proj, template_id="elsarticle")
        tex = (self.proj / info["tex"]).read_text(encoding="utf-8")
        self.assertNotIn("Jane Researcher", tex)
        self.assertNotIn("Example University", tex)
        self.assertIn("Anonymous (double-blind review)", tex)
        self.assertFalse([b for b in roslatex.check_blind_review(self.proj).blockers if ".tex" in b])


for _name in [n for n in vars(test_v4_latex.TestLatexSubmission) if n.startswith("test")]:
    setattr(TestDoubleBlindExport, _name, None)  # run only this class's own test


class TestDoubleBlindChecks(ProjectCase):
    def blind(self):
        self.write("submission/JOURNAL_PROFILE.md", "- Journal: X\n" + DB_PROFILE)
        self.write("submission/TITLE_PAGE.md", "# Title\n\nAuthors: Alice Smith, Bob Jones\nState University\n")

    def test_polish_docx_blinds_core_metadata_only_when_asked(self):
        docx = self.proj / "submission/out/m.docx"
        docx.parent.mkdir(parents=True, exist_ok=True)
        for blind, expect in ((False, "Jane Researcher"), (True, "Anonymous")):
            with zipfile.ZipFile(docx, "w") as zf:
                zf.writestr("docProps/core.xml", CORE_XML)
                zf.writestr("word/document.xml", DOC_XML)
            self.assertTrue(roslatex.polish_docx(docx, blind=blind))
            with zipfile.ZipFile(docx) as zf:
                core = zf.read("docProps/core.xml").decode("utf-8")
            self.assertIn(f"<dc:creator>{expect}</dc:creator>", core)
            self.assertIn(f"<cp:lastModifiedBy>{expect}</cp:lastModifiedBy>", core)

    def test_polish_docx_reports_corrupt_xml_and_keeps_the_file(self):
        docx = self.proj / "submission/out/m.docx"
        docx.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(docx, "w") as zf:
            zf.writestr("word/document.xml", "<w:document><w:body><w:p>")
        before = docx.read_bytes()
        self.assertFalse(roslatex.polish_docx(docx))
        self.assertEqual(docx.read_bytes(), before)
        self.assertEqual([p.name for p in docx.parent.iterdir()], ["m.docx"])  # no temp file left behind

    def test_c108_accepts_a_redaction_backed_by_the_title_page(self):
        rows = [{"element": "author-contributions", "status": "required", "rule_id": "R1"}]
        el = rosreq.load_elements()
        ms = "# P\n\n## Author contributions\n[Redacted for double-blind review; full CRediT statement in TITLE_PAGE.md]\n"
        good_tp = "# T\n\n## Author contributions\nAlice Smith: Conceptualization, Writing - original draft\n"
        self.assertTrue(rosreq.check_declarations(rows, ms, el))  # single-blind: a redaction is no statement
        self.assertEqual(rosreq.check_declarations(rows, ms, el, good_tp), [])
        self.assertIn("no full", " ".join(rosreq.check_declarations(rows, ms, el, "# T\n")))
        self.assertIn("no full", " ".join(rosreq.check_declarations(rows, ms, el, "# T\n\n## Author contributions\n"
                                                                   "[Redacted for review]\n")))
        self.assertIn("no full", " ".join(rosreq.check_declarations(rows, ms, el, "# T\n\n## Author contributions\n\n"
                                                                   "## Funding\nNone.\n")))
        bad_roles = rosreq.check_declarations(rows, ms, el, "# T\n\n## Author contributions\nAlice Smith: typing\n")
        self.assertIn("TITLE_PAGE.md: 'typing' is not a CRediT role", " ".join(bad_roles))

    def test_c108_gate_reads_the_title_page_only_for_double_blind(self):
        self.write("submission/REQUIREMENTS.csv", "element,status,requirement,quote,source_page,rule_id\n"
                   "author-contributions,required,CRediT statement,Include a CRediT statement,guide.html,R1\n")
        self.write("manuscript/manuscript.md", "# P\n\n## Author contributions\n[Redacted for double-blind review]\n")
        self.write("submission/TITLE_PAGE.md", "# T\n\n## Author contributions\nAlice Smith: Conceptualization\n")
        self.assertFalse(rosstages.check_journal_declarations(self.proj).ok)
        self.write("submission/JOURNAL_PROFILE.md", "- Journal: X\n" + DB_PROFILE)
        self.assertTrue(rosstages.check_journal_declarations(self.proj).ok)

    def test_c137_reads_authors_lines_and_skips_template_comments(self):
        self.blind()
        self.assertEqual(roslatex._title_page_authors(self.proj), ["Alice Smith", "Bob Jones"])
        self.write("submission/TITLE_PAGE.md", "# T\n\n<!-- Write names on the next line like Jane Doe -->\n\nAlice Smith\n")
        self.assertEqual(roslatex._title_page_authors(self.proj), ["Alice Smith"])

    def test_c137_authors_are_read_beside_their_affiliation_and_unknown_authors_block(self):
        self.write("submission/JOURNAL_PROFILE.md", "- Review model: double-blind\n")
        self.write("manuscript/manuscript.md", "# T\nA. Smith did the fieldwork.\n")
        for line in ("A. Smith, Example University", "A. Smith and B. Jones, Department of Soil Science, New Delhi", "A. Smith (a@example.org)"):
            self.write("submission/TITLE_PAGE.md", f"# T\n\n{line}\n")
            self.assertIn("exposes author name 'A. Smith'", " ".join(roslatex.check_blind_review(self.proj).blockers), line)
        self.write("submission/TITLE_PAGE.md", "# T\n\nDepartment of Soil Science, New Delhi\nA. Smith\n")
        self.assertEqual(roslatex._title_page_authors(self.proj), ["A. Smith"])
        for page in ("# T\n", "# T\n\nExample University\n"):
            self.write("submission/TITLE_PAGE.md", page)
            self.assertIn("no author name could be read", " ".join(roslatex.check_blind_review(self.proj).blockers))

    def test_c137_scans_latex_acknowledgements(self):
        self.blind()
        out = self.proj / "submission/out"
        out.mkdir(parents=True, exist_ok=True)
        (out / "manuscript.tex").write_text("\\section*{Acknowledgements}\nWe thank the farm team.\n\\end{document}\n",
                                            encoding="utf-8")
        self.assertIn("manuscript.tex: unblinded", " ".join(roslatex.check_blind_review(self.proj).blockers))
        (out / "manuscript.tex").write_text("\\section*{Acknowledgements}\n[Redacted for peer review]\n\\end{document}\n",
                                            encoding="utf-8")
        self.assertFalse([b for b in roslatex.check_blind_review(self.proj).blockers if ".tex: unblinded" in b])

    def test_c137_reads_utf16_hex_and_xmp_pdf_authors(self):
        raw = (b"%PDF-1.4\n1 0 obj << /Author <FEFF0041002E00200053006D006900740068> >> endobj\n"
               b"<dc:creator><rdf:Seq><rdf:li>Bea Jones</rdf:li></rdf:Seq></dc:creator>\n"
               b"2 0 obj << /Author (Anonymous) >> endobj\n")
        self.assertEqual(roslatex.pdf_author_values(raw), ["A. Smith", "Bea Jones"])
        self.blind()
        pdf = self.proj / "submission/out/manuscript.pdf"
        pdf.parent.mkdir(parents=True, exist_ok=True)
        pdf.write_bytes(raw)
        with mock.patch.object(roslatex.shutil, "which", return_value=None):
            joined = " ".join(roslatex.check_blind_review(self.proj).blockers)
        self.assertIn("'A. Smith'", joined)
        self.assertIn("'Bea Jones'", joined)

    def test_c137_fails_closed_on_an_unreadable_pdf(self):
        self.blind()
        pdf = self.proj / "submission/out/manuscript.pdf"
        pdf.parent.mkdir(parents=True, exist_ok=True)
        pdf.write_bytes(b"%PDF")
        real = Path.read_bytes
        with mock.patch.object(Path, "read_bytes", lambda p: (_ for _ in ()).throw(OSError("denied"))
                               if p.name == "manuscript.pdf" else real(p)):
            self.assertIn("cannot be read", " ".join(roslatex.check_blind_review(self.proj).blockers))


# --------------------------------------------------------------------------- Gate 2, showstopper 4 (LaTeX-first)
LATEX_REQ = ("element,required,requirement,quote,source_page\n"
             "file-format,yes,LaTeX (elsarticle) or Word accepted,Submit LaTeX source files using elsarticle,guide.html\n")


class TestLatexFirstRender(ProjectCase):
    def setUp(self):
        super().setUp()
        self.write("submission/REQUIREMENTS.csv", LATEX_REQ)

    def render(self):
        with mock.patch.object(rosctl.rosrender, "missing_tools", return_value=[]), \
                mock.patch.object(rosctl.rosrender, "soffice", side_effect=AssertionError("LibreOffice must not run")), \
                mock.patch.object(rosctl.rosrender, "analyse", return_value=([{"page": 1, "ink": 0.05, "issues": []}], "x")):
            return quiet(rosctl.main, ["render"])

    def test_render_uses_the_latex_pdf_and_never_libreoffice(self):
        code, out = self.render()
        self.assertEqual(code, 1)
        self.assertIn("export-latex --compile", out)
        out_dir = self.proj / "submission/out"
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "manuscript.tex").write_text("\\documentclass{article}\n", encoding="utf-8")
        (out_dir / "manuscript.pdf").write_bytes(b"%PDF-1.4 latex build\n")
        self.render()
        self.assertIn("PDF: submission/out/manuscript.pdf", (self.proj / rosctl.RENDER_REPORT).read_text(encoding="utf-8"))
        os.utime(out_dir / "manuscript.pdf", (time.time() - 100, time.time() - 100))  # PDF older than the .tex
        code, out = self.render()
        self.assertEqual(code, 1)
        self.assertIn("export-latex --compile", out)

    def test_render_report_hints_follow_the_journal_format(self):
        self.assertIn("export-latex --compile", " ".join(rosstages.check_render_report(self.proj).blockers))
        self.write("submission/REQUIREMENTS.csv", "element,required,requirement,quote,source_page\n"
                   "file-format,yes,Word only,Word only; LaTeX is not accepted,guide.html\n")
        self.assertIn("rosctl export-docx", " ".join(rosstages.check_render_report(self.proj).blockers))

    def test_latex_pack_has_no_word_files(self):
        out_dir = self.proj / "submission/out"
        out_dir.mkdir(parents=True, exist_ok=True)
        for name in ("manuscript.tex", "manuscript.pdf", "manuscript.docx", "manuscript_from_word.pdf"):
            (out_dir / name).write_bytes(b"x")
        info = roslatex.build_submission_pack(self.proj)
        names = sorted(p.name for p in (out_dir / "pack").iterdir())
        self.assertIn("manuscript.tex", names)
        self.assertNotIn("manuscript.docx", names)
        self.assertNotIn("manuscript_from_word.pdf", names)
        self.assertTrue(info)


# --------------------------------------------------------------------------- Gate 2, showstopper 5
class TestStageFriction(ProjectCase):
    def test_failed_fetch_or_add_data_is_not_the_last_analysis_run(self):
        hdr = "timestamp_utc,command,git_commit,exit_code,duration_s,notes\n"
        self.write("ledgers/RUN_LOG.csv", hdr + "2099-01-01T00:00:00Z,python -m pytest analysis/tests,abc,0,1,\n"
                   "2099-01-02T00:00:00Z,rosctl fetch https://x.org/d.csv --id D2,abc,1,1,data download\n"
                   "2099-01-03T00:00:00Z,rosctl add-data d.csv --id D3,abc,1,1,local data\n")
        joined = " ".join(rosstages.stage_analysis(self.proj, {}).blockers)
        self.assertNotIn("last logged run FAILED", joined)
        self.assertNotIn("no successful `rosctl run`", joined)
        self.write("ledgers/RUN_LOG.csv", hdr + "2099-01-02T00:00:00Z,rosctl fetch https://x.org/d.csv --id D2,abc,0,1,\n")
        self.assertIn("no successful `rosctl run`", " ".join(rosstages.stage_analysis(self.proj, {}).blockers))

    def test_reviewer_diversity_accepts_bold_and_bullet_reviewer_lines(self):
        for line in ("**Reviewer:** human: Dr. Rahman", "- Reviewer: gemini-3-pro", "**Reviewer**: o4"):
            self.write("review/REVIEW_methods.md", f"# Review\n\n{line}\n\nFine.\n")
            self.assertFalse([b for b in rosstages.check_reviewer_diversity(self.proj).blockers if "must state" in b], line)

    def test_review_of_a_draft_is_not_authoring(self):
        self.write("ledgers/AI_USAGE_LOG.csv", "date,model,purpose\n2026-01-01,gemini,independent review and analysis of draft\n"
                   "2026-01-02,claude,independent review; drafted the introduction\n")
        rows = rosstages._authoring_ai_rows(self.proj)
        self.assertEqual([r["model"] for r in rows], ["claude"])

    def test_flowchart_caption_passes_c120(self):
        import rosv4
        spec = rosctl.rosmanu.default_flow_spec()
        lanes = [ln["label"].lower() for ln in spec["lanes"]]
        cap = (f"Study flowchart (schematic, unitless) across {len(lanes)} lanes: "
               f"{', '.join(lanes[:-1])} and {lanes[-1]}.")
        self.assertEqual(rosv4._caption_completeness_issues("f.svg", cap, "none", ""), [])
        self.assertIn('flow_cap = (f"Study flowchart (schematic, unitless) across {len(lanes)} lanes: "',
                      (FW / "bin/rosctl.py").read_text(encoding="utf-8"))

    def test_scaffolds_exist_with_the_headers_the_gates_need(self):
        tpl = FW / "templates/project"
        for rel in ("literature/SEARCH_PROTOCOL.md", "literature/NOVELTY_VERDICT.md", "data/ETHICS.md",
                    "submission/COVER_LETTER.md", "submission/TITLE_PAGE.md", "submission/guide/.gitkeep",
                    "submission/exemplars/.gitkeep", "review/DECISION_LETTER.md", "review/RESPONSE_TO_REVIEWERS.md"):
            self.assertTrue((self.proj / rel).is_file(), rel)  # `rosctl init` copied it
        import rosloop
        self.assertEqual((tpl / "proposal/SUGGESTIONS.csv").read_text(encoding="utf-8").strip(),
                         ",".join(rosloop.SUGGESTION_HEADER))
        verdict = (tpl / "literature/NOVELTY_VERDICT.md").read_text(encoding="utf-8")
        for need in ("contrary evidence", "search limitation"):
            self.assertIn(need, verdict.lower())
        self.assertIn("## Grey literature", (tpl / "literature/SEARCH_PROTOCOL.md").read_text(encoding="utf-8"))
        self.assertIn("## Consent", (tpl / "data/ETHICS.md").read_text(encoding="utf-8"))  # C80 asks for consent
        # an unfilled scaffold never passes a gate: every template still holds <placeholders>
        for rel in ("review/DECISION_LETTER.md", "data/ETHICS.md", "submission/TITLE_PAGE.md"):
            self.assertTrue(rosbase.placeholders((tpl / rel).read_text(encoding="utf-8")), rel)

    def test_scaffolded_ethics_template_does_not_govern_personal_data(self):
        self.write("data/raw/people.csv", "name,email\nA,a@uni.edu\n")
        self.assertTrue((self.proj / "data/ETHICS.md").is_file())  # the unfilled template
        self.assertIn("write data/ETHICS.md", " ".join(rosqa.check_pii(self.proj)[0]))
        long_but_unfilled = "Ethics statement. " * 50 + "\n## Consent\n<how consent was obtained>\n"
        self.write("data/ETHICS.md", long_but_unfilled)  # long enough, still a template
        self.assertIn("write data/ETHICS.md", " ".join(rosqa.check_pii(self.proj)[0]))
        self.write("data/ETHICS.md", long_but_unfilled.replace("<how consent was obtained>", "Written consent, IRB-7."))
        self.assertEqual(rosqa.check_pii(self.proj)[0], [])

    def test_unfilled_title_page_blocks_submission(self):
        self.assertIn("submission/TITLE_PAGE.md: placeholder",
                      " ".join(rosstages.stage_submission(self.proj, rosctl.load_state(self.proj)).blockers))


# --------------------------------------------------------------------------- Gate 2: STAGES / CONTROLS / final audit
class TestAlignment(ProjectCase):
    def test_v4_artifacts_are_stage_inputs(self):
        inputs = {r["id"]: r["inputs"].split(";") for r in rosbase.read_csv(FW / "core/STAGES.csv")}
        # refs.bib grows while the manuscript is written: binding it to literature made that approval stale on the
        # real P2 pilot for every added reference (v4.1.3); the manuscript stage owns it
        self.assertNotIn("refs/refs.bib", inputs["literature"])
        self.assertIn("refs/refs.bib", inputs["manuscript"])
        self.assertIn("ledgers/SCREENING_LOG.csv", inputs["literature"])
        self.assertIn("ledgers/DATA_CLEANING_LOG.csv", inputs["data"])
        self.assertIn("manuscript/flowchart.json", inputs["manuscript"])
        self.assertIn("submission/TITLE_PAGE.md", inputs["submission"])
        self.assertIn("review/DECISION_LETTER.md", inputs["revision"])
        controls = {r["control_id"]: r for r in rosbase.read_csv(FW / "core/CONTROLS.csv")}
        self.assertEqual(controls["C65"]["stage"], "analysis")  # check_outputs runs in stage_analysis
        self.assertEqual(controls["C85"]["stage"], "literature")  # check_gap_grounded runs in stage_literature

    def test_final_audit_covers_v4_gates_and_reuses_the_gate_run(self):
        state = rosctl.load_state(self.proj)
        with rosstages.gate_memo():
            memo = rosstages._MEMO.get()
            rospacket.final_audit(self.proj, state)
            keys = set(memo)
            rospacket.final_audit(self.proj, state)
            self.assertEqual(set(memo), keys)  # the second audit ran nothing new
        for name in ("check_stats_math", "check_stats_rigor", "check_analysis_hygiene", "check_cleaning_truth",
                     "check_blind_review", "check_academic_language", "check_quick_leak", "check_eval_integrity"):
            self.assertTrue(any(k[0] == name for k in keys), name)
        self.assertIsNone(rosstages._MEMO.get())  # the memo never outlives the run
        names = [n for n, _ in rospacket.final_audit(self.proj, state)]
        self.assertEqual(names, ["methodology", "statistics", "ethics", "originality", "reviewer"])


class TestStudioDispatch(ProjectCase):
    def test_human_review_dispatch_never_arms_c128_and_root_switch_clears_the_cache(self):
        studio = rosctl.rosstudio.Studio(rosctl, self.proj)
        code, task = studio.agent_task({}, {"stage": "intake"})  # a preview, as when browsing the stage list
        self.assertEqual((code, task["context_manifest"]), (200, ".ros/context/intake_manifest.json"))
        self.assertTrue(task["manifest_files"])
        studio._dispatch_context(self.proj, "human_review", "edit the manuscript")
        studio._dispatch_context(self.proj, "intake", "   ")
        self.assertFalse(list((self.proj / ".ros/context").glob("*_manifest.json")))
        studio._dispatch_context(self.proj, "intake", "do the intake")
        self.assertTrue((self.proj / ".ros/context/intake_manifest.json").is_file())
        studio._stale = {"x": 1}
        studio.root = self.proj
        self.assertIsNone(studio._stale)  # a project switch never serves the previous project's staleness


if __name__ == "__main__":
    unittest.main()
