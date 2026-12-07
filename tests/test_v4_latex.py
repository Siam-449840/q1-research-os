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

        # 4) Full submission pack builder (flat pack + UPLOAD_ORDER.txt + HUMAN_SUBMISSION_PLAYBOOK.md)
        pack = roslatex.build_submission_pack(self.proj)
        pack_dir = self.proj / pack["pack_dir"]
        self.assertTrue((pack_dir / "manuscript.tex").is_file())
        self.assertTrue((pack_dir / "UPLOAD_ORDER.txt").is_file())
        self.assertTrue((pack_dir / "HUMAN_SUBMISSION_PLAYBOOK.md").is_file())
        self.assertIn("NEVER submits", (pack_dir / "HUMAN_SUBMISSION_PLAYBOOK.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
