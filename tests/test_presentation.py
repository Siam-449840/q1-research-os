"""P5: presentation. Figures are measured against the journal's column widths and font minimum and must use a
colour-blind-safe palette in their script (C92); every figure and table has a caption and every display equation is
well formed (C93); the submission PDF is rendered page by page with a compliance matrix and a check of every page (C94).
"""

from __future__ import annotations

import shutil
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_journal_style import PROFILE  # noqa: E402
from test_rosctl import ProjectCase, quiet, rosctl  # noqa: E402

rosjournal = rosctl.rosjournal
rosrender = rosctl.rosrender
HAS_POPPLER = all(shutil.which(t) for t in rosrender.POPPLER)
MANIFEST = "figure_file,script,data_inputs,message,colorblind_safe,dpi,error_bars\n"
SAFE_SCRIPT = "import matplotlib.pyplot as plt\nplt.bar([1, 2], [3, 4], color=['#0072B2', '#E69F00'])\n"
CAPTION = "Figure 1. Root mean square error of the model under random and leave-site-out validation."


def png(width_px: int, dpi: float) -> bytes:
    """Header-only PNG (IHDR + pHYs + IEND): enough for the size reader, which stops at the image data."""
    def chunk(kind: bytes, body: bytes) -> bytes:
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
    ppm = round(dpi / 0.0254)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width_px, 100, 8, 0, 0, 0, 0))
            + chunk(b"pHYs", struct.pack(">IIB", ppm, ppm, 1)) + chunk(b"IEND", b""))


def make_pdf(path: Path, pages) -> None:
    """A minimal valid PDF: each page is a list of (x_pt, y_pt, text) lines in Helvetica; [] is a blank page."""
    objs = ["<< /Type /Catalog /Pages 2 0 R >>", None, "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    kids = []
    for lines in pages:
        esc = lambda s: s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")  # noqa: E731
        stream = "".join(f"BT /F1 11 Tf {x} {y} Td ({esc(t)}) Tj ET\n" for x, y, t in lines)
        objs.append(f"<< /Length {len(stream)} >>\nstream\n{stream}endstream")
        objs.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents {len(objs)} 0 R "
                    "/Resources << /Font << /F1 3 0 R >> >> >>")
        kids.append(f"{len(objs)} 0 R")
    objs[1] = f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(kids)} >>"
    out, offsets = b"%PDF-1.4\n", []
    for i, body in enumerate(objs, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n{body}\nendobj\n".encode()
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    path.write_bytes(out)


def body_lines(texts, top=760):
    return [(72, top - 16 * i, t) for i, t in enumerate(texts)]


class PresentationCase(ProjectCase):
    def setUp(self):
        super().setUp()
        self.write("submission/JOURNAL_PROFILE.md", PROFILE)  # figure widths 90; 140; 190 mm, minimum font 7 pt
        self.write("analysis/fig1.py", SAFE_SCRIPT)
        (self.proj / "manuscript/figures").mkdir(parents=True, exist_ok=True)

    def figure(self, name, data, script=SAFE_SCRIPT):
        self.write("analysis/fig1.py", script)
        for old in (self.proj / "manuscript/figures").glob("*"):
            old.unlink()
        (self.proj / "manuscript/figures" / name).write_bytes(data)
        self.write("ledgers/FIGURE_MANIFEST.csv", MANIFEST + f"manuscript/figures/{name},analysis/fig1.py,r.json,gap,yes,,none\n")
        return " | ".join(rosctl.stage_figures(self.proj, {}).blockers)


class TestFigures(PresentationCase):
    def test_figure_width_is_measured_from_the_file_and_must_match_a_journal_width(self):
        self.assertEqual(self.figure("f.png", png(1063, 300)), "")  # 1063 px at 300 dpi = 90 mm
        self.assertIn("printed width is 180 mm", self.figure("f.png", png(2126, 300)))
        self.assertIn("measured 150 dpi", self.figure("f.png", png(1063, 150)))  # low dpi still fails (C79)
        self.assertEqual(self.figure("f.svg", b'<svg xmlns="http://www.w3.org/2000/svg" width="140mm" height="9cm"/>'), "")
        self.assertIn("printed width is 79 mm", self.figure("f.svg", b'<svg width="300" height="200"/>'))  # CSS px
        self.assertIn("records no physical width", self.figure("f.svg", b'<svg width="100%" height="50%"/>'))
        self.assertEqual(self.figure("f.pdf", b"%PDF-1.4\n<< /MediaBox [0 0 538.6 300] >>\n"), "")  # 190 mm
        self.assertIn("printed width is 210 mm", self.figure("f.eps", b"%!PS\n%%BoundingBox: 0 0 595 300\n"))

    def test_no_width_rule_when_the_journal_states_none(self):
        self.write("submission/JOURNAL_PROFILE.md", PROFILE.replace("Figure widths (mm): 90; 140; 190",
                                                                     "Figure widths (mm): none stated"))
        self.assertEqual(self.figure("f.png", png(2126, 300)), "")

    def test_palette_comes_from_the_script_not_the_ledger(self):
        self.assertIn("jet", self.figure("f.png", png(1063, 300), "plt.imshow(z, cmap='jet')\n"))
        self.assertIn("#ff0000", self.figure("f.png", png(1063, 300), "plt.plot(x, color='#FF0000')\n"))
        self.assertIn("names no colour-blind-safe palette", self.figure("f.png", png(1063, 300), "plt.plot(x)\n"))
        self.assertEqual(self.figure("f.png", png(1063, 300), "plt.imshow(z, cmap='cividis')\nc = '#777777'\n"), "")

    def test_fonts_below_the_journal_minimum_are_blocked(self):
        out = self.figure("f.png", png(1063, 300), SAFE_SCRIPT + "plt.xlabel('x', fontsize=5)\nplt.rcParams['font.size'] = 8\n")
        self.assertIn("font size(s) 5 pt; the journal's minimum is 7 pt", out)
        self.assertEqual(self.figure("f.png", png(1063, 300), SAFE_SCRIPT + "theme(text = element_text(size = 8))\n"), "")
        self.assertIn("6 pt", self.figure("f.png", png(1063, 300), SAFE_SCRIPT + "theme(text = element_text(face = 'bold', size = 6))\n"))

    def test_profile_figure_rules_must_be_numbers(self):
        for key, bad in (("Figure widths (mm): 90; 140; 190", "Figure widths (mm): single column"),
                         ("Figure widths (mm): 90; 140; 190", "Figure widths (mm): at least 80"),  # not a width to draw at
                         ("Minimum font size (pt): 7", "Minimum font size (pt): small")):
            with self.subTest(bad):
                blockers = rosjournal.check_profile(PROFILE.replace(key, bad), "", True)[0]
                self.assertTrue(any("must be numbers like" in b for b in blockers), blockers)
                self.write("submission/JOURNAL_PROFILE.md", PROFILE.replace(key, bad))
                self.assertIn("unreadable figure rule", self.figure("f.png", png(1063, 300)))
                missing = rosjournal.check_profile(PROFILE.replace(f"- {key}\n", ""), "", True)[0]
                self.assertTrue(any(f"'{key.split(':')[0]}:' is missing" in b for b in missing), missing)


class TestCaptionsTablesEquations(PresentationCase):
    def check(self, body, figures=("manuscript/figures/fig1.png",)):
        self.write("manuscript/manuscript.md", "# T\n## Results\n" + body)
        (self.proj / "manuscript/figures/fig1.png").write_bytes(png(1063, 300))
        self.write("ledgers/FIGURE_MANIFEST.csv", MANIFEST + "".join(f"{f},analysis/fig1.py,r.json,gap,yes,,none\n" for f in figures))
        return " | ".join(rosctl.check_presentation(self.proj).blockers)

    def test_every_figure_needs_an_embedded_caption(self):
        self.assertEqual(self.check(f"![{CAPTION}](figures/fig1.png)\n"), "")
        self.assertIn("is not embedded", self.check("Figure 1 shows the gap.\n"))
        self.assertIn("caption has 2 words", self.check("![Figure 1.](figures/fig1.png)\n"))
        self.assertIn("'figures/fig9.png' does not exist", self.check(f"![{CAPTION}](figures/fig1.png)\n![{CAPTION}](figures/fig9.png)\n"))

    def test_every_table_needs_a_caption(self):
        table = "| Design | RMSE |\n|---|---:|\n| random | 0.41 |\n"
        fig = f"![{CAPTION}](figures/fig1.png)\n\n"
        self.assertIn("table 1 (line", self.check(fig + table))
        self.assertIn("table 1 (line", self.check(fig + "Table: RMSE.\n\n" + table))  # too short to say what it is
        self.assertEqual(self.check(fig + "Table: RMSE by validation design and fold.\n\n" + table), "")
        self.assertEqual(self.check(fig + table + "\n: RMSE by validation design and fold.\n"), "")

    def test_display_equations_must_be_well_formed(self):
        fig = f"![{CAPTION}](figures/fig1.png)\n\n"
        self.assertEqual(self.check(fig + "$$ \\mathrm{RMSE} = \\sqrt{\\frac{1}{n}\\sum_i (y_i - \\hat y_i)^2} $$\n"), "")
        self.assertIn("unpaired '$$'", self.check(fig + "$$ x = 1\n"))
        self.assertIn("unbalanced braces", self.check(fig + "$$ \\frac{1}{n $$\n"))
        self.assertIn("unmatched \\left/\\right", self.check(fig + "$$ \\left( x $$\n"))
        self.assertIn("unmatched \\begin/\\end", self.check(fig + "$$ \\begin{aligned} x \\end{array} $$\n"))

    def test_presentation_runs_in_the_manuscript_gate(self):
        self.check("Figure 1 shows the gap.\n")
        self.assertTrue(any("is not embedded" in b for b in rosctl.stage_manuscript(self.proj, {}).blockers))


class TestRenderReport(PresentationCase):
    def setUp(self):
        super().setUp()
        self.write("manuscript/manuscript.md", "# T\n## Introduction\nText.\n## Results\nMore text.\n")
        self.pdf = self.proj / "submission/out/manuscript.pdf"
        self.pdf.parent.mkdir(parents=True, exist_ok=True)
        self.pdf.write_bytes(b"%PDF-1.4 stand-in\n")

    def report(self, pages=None, text="Introduction\nResults\n"):
        pages = pages if pages is not None else [{"page": 1, "ink": 0.05, "issues": []}, {"page": 2, "ink": 0.03, "issues": []}]
        return rosctl.write_render_report(self.proj, self.pdf, pages, text)

    def blockers(self):
        return " | ".join(rosctl.check_render_report(self.proj).blockers)

    def test_report_has_a_compliance_matrix_and_every_page(self):
        self.report()
        text = (self.proj / rosctl.RENDER_REPORT).read_text(encoding="utf-8")
        for req in ("Main text words", "Abstract (length, format)", "Section order", "Keywords and highlights", "References",
                    "Display items", "Figures (dpi, width, fonts, palette)", "Captions, tables, equations",
                    "PDF matches the manuscript"):
            self.assertIn(f"| {req} |", text)
        self.assertIn("| 1 | 5.0 | - | OK |", text)
        self.assertIn("| 2 | 3.0 | - | OK |", text)

    def test_submission_gate_needs_a_fresh_complete_clean_report(self):
        self.assertIn("RENDER_REPORT.md missing", self.blockers())
        self.report()
        self.assertEqual([b for b in rosctl.check_render_report(self.proj).blockers if "compliance matrix" not in b], [])
        self.write("manuscript/manuscript.md", "# T\n## Introduction\nText changed.\n## Results\nMore text.\n")
        self.assertIn("changed after the render", self.blockers())
        self.report()
        self.pdf.write_bytes(b"%PDF-1.4 another file\n")
        self.assertIn("changed after it was rendered", self.blockers())
        self.report()
        path = self.proj / rosctl.RENDER_REPORT
        path.write_text(path.read_text(encoding="utf-8").replace("| 2 | 3.0 | - | OK |\n", ""), encoding="utf-8")
        self.assertIn("does not list every page 1..2", self.blockers())

    def test_flagged_pages_and_failed_requirements_block(self):
        _, flagged = self.report([{"page": 1, "ink": 0.05, "issues": []}, {"page": 2, "ink": 0.0, "issues": ["blank page"]}])
        self.assertEqual(flagged, 1)
        self.assertIn("rendered page 2: blank page", self.blockers())
        failed, _ = self.report(text="Introduction only\n")
        self.assertGreaterEqual(failed, 1)
        self.assertIn("compliance matrix: PDF matches the manuscript fails: heading 'Results' is not in the PDF", self.blockers())

    def test_render_runs_in_the_submission_gate_and_is_a_stage_input(self):
        self.assertTrue(any("RENDER_REPORT.md missing" in b for b in rosctl.stage_submission(self.proj, {}).blockers))
        self.assertIn(rosctl.RENDER_REPORT, rosctl.STAGE_INPUTS["submission"])

    def test_render_without_libreoffice_is_blocked_with_an_install_hint(self):
        (self.proj / "submission/out/manuscript.docx").write_bytes(b"PK stand-in")
        with mock.patch.object(rosrender, "soffice", return_value=None), \
                mock.patch.object(rosrender, "missing_tools", return_value=[]):
            code, out = quiet(rosctl.main, ["render"])
        self.assertEqual(code, 2)
        self.assertIn("BLOCKED", out)
        self.assertIn("rosctl render --pdf", out)


class TestPageAnalysis(unittest.TestCase):
    def test_pgm_reader_and_image_checks(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "a.pgm"
            w, h = 100, 100
            clean = bytearray([255] * (w * h))
            for r in range(40, 60):
                clean[r * w + 30:r * w + 70] = bytes([0] * 40)
            p.write_bytes(b"P5\n# comment\n100 100\n255\n" + bytes(clean))
            ink, issues = rosrender.image_problems(*rosrender.read_pgm(p))
            self.assertEqual(issues, [])
            self.assertAlmostEqual(ink, 0.08)
            self.assertEqual(rosrender.image_problems(w, h, bytes([255] * (w * h)))[1], ["blank page"])
            overflow = bytearray(clean)
            overflow[50 * w + 99] = 0
            self.assertIn("ink reaches the page edge", rosrender.image_problems(w, h, bytes(overflow))[1][0])

    def test_text_checks(self):
        self.assertEqual(rosrender.text_problems("Yield fell (Smith, 2020); see Figure 2. Mail a@b.org"), [])
        found = " | ".join(rosrender.text_problems("see Figure ?? and [@smith2020] or @jones2021. [Source: r.csv] TODO"))
        for msg in ("'??'", "raw citation key", "[Source:", "placeholder"):
            self.assertIn(msg, found)


@unittest.skipUnless(HAS_POPPLER, "poppler not installed")
class TestRealRender(ProjectCase):
    def test_every_page_is_rendered_and_problem_pages_are_flagged(self):
        pdf = self.proj / "submission/out/test.pdf"
        pdf.parent.mkdir(parents=True, exist_ok=True)
        make_pdf(pdf, [body_lines(["Introduction", "Clean text on a clean page."]), [],
                       [(1, 400, "Text that runs into the left page edge")], body_lines(["Results", "See Figure ??."])])
        pages, text = rosrender.analyse(pdf, self.proj / "submission/out/pages")
        self.assertEqual([p["page"] for p in pages], [1, 2, 3, 4])
        self.assertEqual(pages[0]["issues"], [])
        self.assertEqual(pages[1]["issues"], ["blank page"])
        self.assertIn("page edge", pages[2]["issues"][0])
        self.assertIn("unresolved cross-reference '??'", pages[3]["issues"])
        self.assertIn("Clean text on a clean page.", text)
        self.assertEqual(len(list((self.proj / "submission/out/pages").glob("page-*.png"))), 4)

    def test_render_command_with_a_word_pdf_writes_the_report(self):
        self.write("manuscript/manuscript.md", "# T\n## Introduction\nText.\n## Results\nMore.\n")
        with tempfile.TemporaryDirectory() as d:
            word_pdf = Path(d) / "from_word.pdf"
            make_pdf(word_pdf, [body_lines(["Introduction", "Text."]), body_lines(["Results", "More."])])
            code, out = quiet(rosctl.main, ["render", "--pdf", str(word_pdf)])
        self.assertIn("2 page(s) checked, 0 flagged", out)
        self.assertEqual(code, 1, out)  # the bare test project fails journal requirements; pages themselves are clean
        self.assertTrue((self.proj / "submission/out/manuscript_from_word.pdf").is_file())  # copied into the project
        report = (self.proj / rosctl.RENDER_REPORT).read_text(encoding="utf-8")
        self.assertIn("- PDF: submission/out/manuscript_from_word.pdf", report)
        self.assertIn("| PDF matches the manuscript | every ## heading in the PDF | 0 missing | PASS |", report)


if __name__ == "__main__":
    unittest.main()
