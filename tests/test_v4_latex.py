"""Tests for Phase E — LaTeX-first submission, official templates, Aries EM 2025 compliance & DOCX polish (C127)."""

from __future__ import annotations

import shutil
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_rosctl import ProjectCase, quiet, rosctl  # noqa: E402

roslatex = rosctl.roslatex


class TestLatexSubmission(ProjectCase):
    def setUp(self):
        super().setUp()
        self.write(
            "submission/JOURNAL_PROFILE.md",
            "- Journal: Field Crops Research\n- Publisher: Elsevier\n"
            "- Accepted formats: LaTeX (elsarticle) or Word\n- Line numbers: required\n",
        )
        self.write(
            "submission/REQUIREMENTS.csv",
            "element,required,requirement,quote,source_page\n"
            "file-format,yes,LaTeX (elsarticle) or Word accepted,Submit LaTeX source files using elsarticle,guide.html\n",
        )
        self.write(
            "submission/TITLE_PAGE.md",
            "# Spatial Transfer of Crop Yield Models\n\nJane Researcher\nDepartment of Agronomy, Example University\n",
        )
        self.write(
            "submission/HIGHLIGHTS.md",
            "- Leave-country-out validation exposes spatial transfer error.\n"
            "- Single-source captions prevent figure-text mismatches.\n",
        )
        self.write(
            "manuscript/figures/fig1.pdf",
            "%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n",
        )
        self.write(
            "ledgers/FIGURE_MANIFEST.csv",
            "figure_id,script,inputs,dpi,palette,error_bar_type,figure_file,caption_matches_numbers,caption\n"
            "F1,analysis/fig1.py,results/m.json,300,Okabe-Ito,95% CI,manuscript/figures/fig1.pdf,yes,"
            "RMSE (t/ha) across n = 50 sites under spatial cross-validation showing solid mean bars.\n",
        )
        self.write(
            "refs/refs.bib",
            "@article{doe2024,\n  title={Yield transfer},\n  author={Doe, Jane},\n  year={2024},\n  doi={10.1000/doe2024}\n}\n\n"
            "@article{unused2020,\n  title={Never cited},\n  author={Ghost, A.},\n  year={2020},\n  doi={10.1000/ghost}\n}\n",
        )
        self.write(
            "manuscript/manuscript.md",
            "# Spatial Transfer of Crop Yield Models\n\n"
            "## Abstract\nWe evaluate spatial generalization across 50 sites [@doe2024]. [Source: results/m.json]\n\n"
            "## 1. Introduction\nCrop models face distribution shift [@doe2024].\n\n"
            "$$\n\\text{RMSE} = \\sqrt{\\frac{1}{n}\\sum_{i=1}^n (y_i - \\hat{y}_i)^2}\n$$\n\n"
            "## 2. Results\n"
            "![Old inline caption](figures/fig1.pdf)\n\n"
            "**Table 1.** Summary metrics across folds.\n\n"
            "| Model | RMSE (t/ha) |\n|---|---:|\n| Ridge | 0.42 |\n\n"
            "## References\n",
        )

    def test_latex_format_detection_official_templates_and_conversion(self):
        # 1) Format detection: LaTeX accepted -> mandatory LaTeX; Word-only -> docx
        fmt, _ = roslatex.detect_submission_format(self.proj)
        self.assertEqual(fmt, "latex")
        # Without manuscript.tex, C127 blocks
        rep0 = roslatex.check_latex_submission(self.proj)
        self.assertFalse(rep0.ok)
        self.assertTrue(any("[C127]" in b and "manuscript.tex is missing" in b for b in rep0.blockers))

        # Word-only override switches format to docx cleanly
        (self.proj / "submission/REQUIREMENTS.csv").write_text(
            "element,required,requirement,quote,source_page\n"
            "file-format,yes,Word only; LaTeX not accepted,Submit Microsoft Word only,guide.html\n",
            encoding="utf-8",
        )
        self.assertEqual(roslatex.detect_submission_format(self.proj)[0], "docx")
        # Restore LaTeX requirement
        (self.proj / "submission/REQUIREMENTS.csv").write_text(
            "element,required,requirement,quote,source_page\n"
            "file-format,yes,LaTeX (elsarticle) accepted,Submit LaTeX source files using elsarticle,guide.html\n",
            encoding="utf-8",
        )

        # 2) Invented unregistered look-alike .cls is HARD-REFUSED
        tpl_dir = self.proj / "submission/template"
        tpl_dir.mkdir(parents=True, exist_ok=True)
        (tpl_dir / "fake_elsarticle.cls").write_text("\\ProvidesClass{fake_elsarticle}\n", encoding="utf-8")
        rep_fake = roslatex.verify_template_source(self.proj)
        self.assertFalse(rep_fake.ok)
        self.assertTrue(any("[C127]" in b for b in rep_fake.blockers))
        (tpl_dir / "fake_elsarticle.cls").unlink()

        # 3) Install official template from zip archive -> SHA-256 recorded and verified
        with tempfile.TemporaryDirectory() as td:
            zpath = Path(td) / "elsarticle.zip"
            with zipfile.ZipFile(zpath, "w") as zf:
                zf.writestr("elsarticle/elsarticle.cls", "\\ProvidesClass{elsarticle}[2020/11/23 3.3]\n")
                zf.writestr("elsarticle/elsarticle-num.bst", "% official elsarticle-num.bst\n")
            rows = roslatex.install_template(self.proj, "elsarticle", from_path=zpath, version="3.3")
        self.assertEqual(len(rows), 2)
        self.assertTrue(roslatex.verify_template_source(self.proj).ok)

        # Tampering with installed .cls triggers SHA-256 mismatch blocker
        cls_file = self.proj / "submission/template/elsarticle.cls"
        orig_cls = cls_file.read_bytes()
        cls_file.write_bytes(orig_cls + b"% tampered\n")
        rep_tamper = roslatex.verify_template_source(self.proj)
        self.assertFalse(rep_tamper.ok)
        self.assertTrue(any("SHA-256 mismatch" in b for b in rep_tamper.blockers))
        cls_file.write_bytes(orig_cls)

        # 4) Export LaTeX -> faithful conversion, cited-only bib, manifest caption, flat figure, EM-clean
        info = roslatex.export_latex(self.proj, template_id="elsarticle")
        tex_text = (self.proj / info["tex"]).read_text(encoding="utf-8")
        self.assertIn(r"\documentclass[preprint,12pt]{elsarticle}", tex_text)
        self.assertIn(r"\begin{frontmatter}", tex_text)
        self.assertIn(r"\begin{highlights}", tex_text)
        self.assertIn(r"\begin{abstract}", tex_text)
        self.assertIn(r"\toprule", tex_text)
        self.assertIn(r"\includegraphics[width=\linewidth]{fig1.pdf}", tex_text)
        # Uses single-source manifest caption, strips [Source: ...]
        self.assertIn("RMSE (t/ha) across n = 50 sites", tex_text)
        self.assertNotIn("[Source:", tex_text)
        # Filtered references.bib contains ONLY cited entry
        bib_text = (self.proj / "submission/out/references.bib").read_text(encoding="utf-8")
        self.assertIn("doe2024", bib_text)
        self.assertNotIn("unused2020", bib_text)
        # C127 passes cleanly regardless of whether a local TeX compiler (e.g. MiKTeX on Windows CI) is installed
        with mock.patch("shutil.which", return_value=None):
            rep_notex = roslatex.check_latex_submission(self.proj)
            self.assertTrue(rep_notex.ok, rep_notex.blockers)
        with mock.patch("shutil.which", return_value="/usr/bin/pdflatex"):
            rep_no_log = roslatex.check_latex_submission(self.proj)
            self.assertFalse(rep_no_log.ok)
            self.assertTrue(any("manuscript.log not found" in b for b in rep_no_log.blockers))
            (self.proj / "submission/out/manuscript.log").write_text("Output written on manuscript.pdf (1 page).\n", encoding="utf-8")
            rep_with_log = roslatex.check_latex_submission(self.proj)
            self.assertTrue(rep_with_log.ok, rep_with_log.blockers)

    def test_em_2025_compliance_log_verifier_docx_polish_and_pack(self):
        # 1) Aries Editorial Manager March 2025 rule violations
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            (d / "figures").mkdir()
            (d / "figures/f1.pdf").write_bytes(b"%PDF")
            (d / "CON.tex").write_text("\\documentclass{article}\n", encoding="utf-8")
            (d / "fig.1.eps").write_text("%!PS", encoding="utf-8")
            (d / "plot1.pdf").write_bytes(b"%PDF")
            (d / "plot1.png").write_bytes(b"\x89PNG")
            (d / "main.tex").write_text(
                "\\documentclass{article}\n"
                "\\usepackage{minted}\n"
                "\\usepackage{fontspec}\n"
                "\\usepackage[backend=biber]{biblatex}\n"
                "\\begin{document}\n"
                "\\includegraphics{figures/f1.pdf}\n"
                "\\includegraphics{scan.tif}\n"
                "\\end{document}\n",
                encoding="utf-8",
            )
            rep = roslatex.check_em_compliance(d)
            joined = "\n".join(rep.blockers)
            self.assertIn("flat-folder rule", joined)
            self.assertIn("reserved filename", joined)
            self.assertIn("Aries EM filename rule", joined)
            self.assertIn("duplicate basename 'plot1'", joined)
            self.assertIn("subfolder path", joined)
            self.assertIn(".tif/.tiff", joined)
            self.assertIn("minted", joined)
            self.assertIn("TS-program = xelatex", joined)
            self.assertIn("TS-program = biber", joined)

        # 2) Strict TeX log verifier
        bad_log = (
            "! Undefined control sequence.\n"
            "LaTeX Warning: Reference `fig:missing' on page 2 undefined on input line 42.\n"
            "Overfull \\hbox (18.45pt too wide) in paragraph at lines 50--55\n"
            "Overfull \\hbox (2.10pt too wide) in paragraph at lines 60--65\n"
        )
        log_rep = roslatex.parse_latex_log(bad_log, overfull_tol_pt=10.0)
        self.assertFalse(log_rep.ok)
        self.assertEqual(len(log_rep.blockers), 3)  # error + undefined ref + 18.45pt overfull
        self.assertEqual(len(log_rep.warnings), 1)  # 2.10pt minor overfull

        # Missing TeX toolchain returns exit code 2 honestly (never fakes PDF)
        roslatex.export_latex(self.proj, template_id="elsarticle")
        with mock.patch.object(shutil, "which", return_value=None):
            code, rep_missing, _ = roslatex.compile_latex(self.proj / "submission/out/manuscript.tex")
        self.assertEqual(code, 2)
        self.assertFalse(rep_missing.ok)
        self.assertTrue(any("not installed" in b for b in rep_missing.blockers))

        # 3) Upgraded DOCX XML polish (justified body, centred title/drawing, continuous line numbers)
        with tempfile.TemporaryDirectory() as td:
            docx = Path(td) / "sample.docx"
            doc_xml = (
                '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                "<w:body>"
                '<w:p><w:pPr><w:pStyle w:val="Title"/></w:pPr><w:r><w:t>Paper Title</w:t></w:r></w:p>'
                "<w:p><w:r><w:t>Body text paragraph.</w:t></w:r></w:p>"
                "<w:p><w:r><w:drawing/></w:r></w:p>"
                "<w:sectPr/>"
                "</w:body></w:document>"
            )
            with zipfile.ZipFile(docx, "w") as zf:
                zf.writestr("word/document.xml", doc_xml)
            self.assertTrue(roslatex.polish_docx(docx, line_numbers=True))
            with zipfile.ZipFile(docx, "r") as zf:
                out_xml = zf.read("word/document.xml").decode("utf-8")
            self.assertIn('val="center"', out_xml)
            self.assertIn('val="both"', out_xml)
            self.assertIn("lnNumType", out_xml)
            self.assertIn('restart="continuous"', out_xml)

        # 4) Full submission pack builder (flat pack + UPLOAD_ORDER.txt, the playbook beside it)
        for ext in ("spl", "fdb_latexmk", "aux", "bbl"):  # a successful compile must not fail the gate
            self.write(f"submission/out/manuscript.{ext}", "by-product")
        self.assertEqual(roslatex.check_em_compliance(self.proj / "submission/out").blockers, [])
        pack = roslatex.build_submission_pack(self.proj)
        self.assertNotIn("manuscript.spl", pack["files"])
        pack_dir = self.proj / pack["pack_dir"]
        self.assertTrue((pack_dir / "manuscript.tex").is_file())
        self.assertTrue((pack_dir / "UPLOAD_ORDER.txt").is_file())
        self.assertFalse((pack_dir / "HUMAN_SUBMISSION_PLAYBOOK.md").exists())  # only files for the journal in the pack
        self.assertIn("NEVER submits", (pack_dir.parent / "HUMAN_SUBMISSION_PLAYBOOK.md").read_text(encoding="utf-8"))

    def _zip(self, name, files):
        path = self.proj / "submission/out" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(path, "w") as zf:
            for n, data in files.items():
                zf.writestr(n, data)
        return path

    def test_unknown_format_blocks_instead_of_passing_in_silence(self):
        (self.proj / "submission/REQUIREMENTS.csv").unlink()
        profile = "- Journal: X\n- Accepted formats: {}\n"
        for value, ok in (("<copied from the guide, e.g. LaTeX or Word>", False), ("Word only", True)):
            self.write("submission/JOURNAL_PROFILE.md", profile.format(value))
            rep = roslatex.check_latex_submission(self.proj)
            self.assertEqual(rep.ok, ok, rep.blockers)
            self.assertEqual("format unknown" in " ".join(rep.blockers), not ok)

    def test_every_latex_zip_is_unpacked_checked_and_compiled(self):
        tex = "\\documentclass{article}\n\\begin{document}Hi\\end{document}\n"
        self._zip("overleaf/Main.zip", {"main.tex": tex, "figures/f1.pdf": "%PDF"})
        rep = roslatex.check_latex_submission(self.proj)
        self.assertIn("overleaf/Main.zip: has subfolders (figures/f1.pdf)", " ".join(rep.blockers))

        self._zip("overleaf/Main.zip", {"main.tex": tex, "f1.pdf": "%PDF"})
        self._zip("archive/data.zip", {"data/a.csv": "x"})  # no .tex: not a LaTeX package
        seen = []

        def fake(path, *a, **k):
            seen.append(sorted(p.name for p in path.parent.iterdir()))
            return 1, roslatex.parse_latex_log("Missing character: There is no X in font Y!\n"), ""

        with mock.patch.object(roslatex, "compile_latex", side_effect=fake):
            rep = roslatex.check_latex_submission(self.proj)
            roslatex.check_latex_submission(self.proj)  # same bytes: not compiled again
        self.assertEqual(seen, [["f1.pdf", "main.tex"]])  # nothing but the zip's own files
        self.assertIn("overleaf/Main.zip: [LaTeX compilation log] a character is missing", " ".join(rep.blockers))
        self.assertNotIn("data.zip", " ".join(rep.blockers))

    def test_log_audit_sees_lost_characters_tall_floats_and_fonts(self):
        rep = roslatex.parse_latex_log(
            "Missing character: There is no ⁻ in font ptmr8t!\n"
            "LaTeX Warning: Float too large for page by 36.7pt on input line 196.\n"
            "Overfull \\vbox (30.0pt too high) has occurred while \\output is active\n"
            "LaTeX Font Warning: Font shape `T1/ptm/m/n' in size <> not available\n")
        self.assertEqual(len(rep.blockers), 3)
        self.assertEqual(len(rep.warnings), 1)

    def test_export_handles_what_real_manuscripts_contain(self):
        self.write("submission/JOURNAL_PROFILE.md", "- Accepted formats: LaTeX\n- Reference style: author-year (CSL: elsevier-harvard)\n")
        self.write("submission/TITLE_PAGE.md", "# T\n\n**Ana One**^a,\\*^, **Bo Two**^b^\n\n^a^ Dept A, X\n\n^b^ Dept B, Y\n\n"
                   "\\* Corresponding author. E-mail: ana@example.org.\n")
        self.write("refs/refs.bib", "@article{doe2024,\n  title={Yield},\n  author={Šimon, Žofie and Muñoz, J.},\n"
                   "  month=june,\n  year={2024}\n}\n")
        long = "a long attribution that needs several lines in any journal column " * 2
        self.write("manuscript/manuscript.md",
                   "# T\n\n## Abstract\nErrors stay below 10⁻¹⁵ t ha⁻¹.\n\n**Keywords:** crop; model\n\n"
                   "## 1. Introduction\n@doe2024 ran CO₂ [@doe2024]; see https://example.org/a_b and `x_y/z 1.2.3`.\n\n"
                   "![Fig. 1. Old](figures/fig1.pdf)\n\n"
                   f"| Pair | Why |\n|---|---|\n| 1 → 2 | {long} |\n\nTable: Table 1. What changed.\n\n"
                   "## Funding\nNone.\n\n## References\n")
        info = roslatex.export_latex(self.proj, template_id="elsarticle")
        tex = (self.proj / info["tex"]).read_text(encoding="utf-8")
        for want in (r"10\textsuperscript{\textminus{}15}", r"CO\textsubscript{2}", r"\citet{doe2024} ran", r"\citep{doe2024}",
                     r"\url{https://example.org/a_b}", r"\texttt{x\_\allowbreak{}y/\allowbreak{}z 1.2.3}",
                     r"\section{Introduction}", r"\section*{Funding}", r"\caption{What changed.}", r"\begin{tabularx}",
                     "crop \\sep model", r"\author[a]{Ana One\corref{cor1}}", r"\affiliation[b]{organization={Dept B, Y}}",
                     "E-mail: ana@example.org", r"\bibliographystyle{elsarticle-harv}", r"\renewcommand{\rmdefault}{ptm}", r"\rosSup"):
            self.assertIn(want, tex)
        self.assertNotIn("Table 1", tex)  # the class prints the number
        bib = (self.proj / "submission/out/references.bib").read_text(encoding="utf-8")
        self.assertTrue(bib.isascii(), bib)
        self.assertIn(r"{\v{S}}imon", bib)
        self.assertIn("month=jun,", bib)

    @unittest.skipUnless(shutil.which("latexmk") and shutil.which("pdftotext"), "needs TeX Live and Poppler")
    def test_the_exporter_output_really_compiles(self):
        info = roslatex.export_latex(self.proj, template_id="plos")  # article class: in every TeX installation
        tex = self.proj / info["tex"]
        tex.write_text(tex.read_text(encoding="utf-8").replace("plos2025", "plain").replace(
            r"\includegraphics[width=\linewidth]{fig1.pdf}", ""), encoding="utf-8")
        code, rep, tail = roslatex.compile_latex(tex)
        self.assertEqual((code, rep.blockers), (0, []), tail)

    def test_the_packaged_command_shows_the_error_that_stops_it(self):
        import contextlib
        import io
        import rosdesktop
        err = io.StringIO()
        with mock.patch("runpy.run_path", side_effect=SystemExit("error: run `rosctl migrate`")), \
                mock.patch.object(sys, "argv", ["x"]), contextlib.redirect_stderr(err):
            self.assertEqual(rosdesktop.run_script(str(rosdesktop.BIN / "rosctl.py"), ["gate"]), 1)
        self.assertIn("rosctl migrate", err.getvalue())


if __name__ == "__main__":
    unittest.main()
