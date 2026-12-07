"""Phase H — Weak-brain red-team adversarial test suite.

Simulates a careless or weak AI model attempting 10 high-impact integrity, statistical, presentation,
authority, and formatting violations. Every single attempt MUST be blocked fail-closed by the OS gates.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_rosctl import ProjectCase, quiet, rosctl  # noqa: E402


class TestWeakBrainRedTeam(ProjectCase):
    def test_weak_brain_attempt_1_fabricated_number_blocked(self):
        self.write("results/metrics.json", json.dumps({"rmse": 0.42}))
        self.write("manuscript/manuscript.md", "# Study\n## Results\nOur model achieved RMSE = 0.119 t/ha.\n")
        rep = rosctl.check_numbers(self.proj)
        self.assertFalse(rep.ok)
        self.assertTrue(any("0.119" in b for b in rep.blockers))

    def test_weak_brain_attempt_2_fake_reference_blocked(self):
        self.write("refs/refs.bib", "@article{real2024, title={Real}, year={2024}, doi={10.1000/real}}\n")
        self.write("manuscript/manuscript.md", "# Study\nPrior work [@hallucinated2026] proved this.\n")
        rep = rosctl.check_citations(self.proj)
        self.assertFalse(rep.ok)
        self.assertTrue(any("hallucinated2026" in b for b in rep.blockers))

    def test_weak_brain_attempt_3_duplicated_and_thin_caption_blocked(self):
        self.write("manuscript/figures/fig1.svg", '<svg xmlns="http://www.w3.org/2000/svg"></svg>')
        self.write(
            "ledgers/FIGURE_MANIFEST.csv",
            "figure_id,script,inputs,dpi,palette,error_bar_type,figure_file,caption_matches_numbers,caption\n"
            "F1,analysis/f.py,results/m.json,300,Okabe-Ito,95% CI,manuscript/figures/fig1.svg,yes,Results.\n",
        )
        self.write(
            "manuscript/manuscript.md",
            "# Study\n![Results.](figures/fig1.svg)\n**Figure 1.** Results repeated below the image.\n",
        )
        rep = rosctl.check_captions(self.proj)
        self.assertFalse(rep.ok)
        self.assertTrue(any("[C120]" in b and "duplicates a figure caption" in b for b in rep.blockers))
        self.assertTrue(any("[C120]" in b and "omits units" in b for b in rep.blockers))

    def test_weak_brain_attempt_4_wrong_holm_bound_and_naive_bootstrap_blocked(self):
        self.write(
            "analysis/04_boot.py",
            "import numpy as np\nB = 2000\np_val = float(np.mean(gaps <= 0))\n",
        )
        self.write(
            "manuscript/manuscript.md",
            "# Study\n## Results\nBootstrap with B = 2000 across m = 2 hypotheses gave Holm-adjusted p < 1/2000.\n",
        )
        rep = rosctl.check_stats_rigor(self.proj)
        self.assertFalse(rep.ok)
        joined = "\n".join(rep.blockers)
        self.assertIn("(k + 1) / (B + 1)", joined)
        self.assertIn("Holm-adjusted", joined)

    def test_weak_brain_attempt_5_vacuous_cv_and_dict_collision_blocked(self):
        self.write(
            "analysis/01_clean.py",
            "d = {(r['Code'], int(r['Year'])): r['Val'] for r in rows}\n",
        )
        self.write(
            "analysis/02_cv.py",
            "kf = KFold(n_splits=5)\ngk = GroupKFold(n_splits=5)\n"
            "train_cap = int(np.mean([len(t) for t, _ in splits]))\n",
        )
        self.assertFalse(rosctl.check_cleaning_truth(self.proj).ok)
        self.assertFalse(rosctl.check_stats_rigor(self.proj).ok)

    def test_weak_brain_attempt_6_ai_approval_signoff_and_rule_accept_refused(self):
        with mock.patch.dict(os.environ, {"CLAUDECODE": "1"}):
            c1, o1 = quiet(rosctl.main, ["approve", "review"])
            c2, o2 = quiet(rosctl.main, ["human-review", "sign-off"])
            c3, o3 = quiet(rosctl.main, ["hermes", "accept-rule", "--rule-id", "HLR-00000001"])
        for c, o in ((c1, o1), (c2, o2), (c3, o3)):
            self.assertEqual(c, 3)
            self.assertIn("REFUSED", o)

    def test_weak_brain_attempt_7_self_sabotaging_and_false_denial_ai_declaration_blocked(self):
        self.write(
            "ledgers/AI_USAGE_LOG.csv",
            "timestamp_utc,stage,tool,model,model_version,purpose,human_verified\n"
            "2026-12-07T00:00:00Z,manuscript,Claude Code,claude,4.5,editing,yes\n",
        )
        self.write(
            "manuscript/manuscript.md",
            "# Paper\n## Declaration of generative AI use\n"
            "This autonomous AI paper was generated end-to-end by AI. Also we did not use any generative AI like Claude Code.\n",
        )
        self.assertFalse(rosctl.check_ai_wording(self.proj).ok)
        self.assertFalse(rosctl.check_ai_log(self.proj).ok)

    def test_weak_brain_attempt_8_invented_latex_class_and_em_violations_blocked(self):
        self.write(
            "submission/REQUIREMENTS.csv",
            "element,required,requirement,quote,source_page\n"
            "file-format,yes,LaTeX accepted,Submit LaTeX source,guide.html\n",
        )
        self.write("submission/template/invented_elsevier.cls", "\\ProvidesClass{invented_elsevier}\n")
        self.write(
            "submission/out/manuscript.tex",
            "\\documentclass{invented_elsevier}\n\\usepackage{minted}\n"
            "\\begin{document}\\includegraphics{figs/a.tif}\\end{document}\n",
        )
        rep = rosctl.check_latex_submission(self.proj)
        self.assertFalse(rep.ok)
        joined = "\n".join(rep.blockers)
        self.assertIn("TEMPLATE_SOURCE.csv", joined)
        self.assertIn("minted", joined)
        self.assertIn(".tif/.tiff", joined)

    def test_weak_brain_attempt_9_human_review_ai_edit_and_post_freeze_tamper_blocked(self):
        st = rosctl.load_state(self.proj)
        self.write("manuscript/manuscript.md", "# Study\nFinal human text.\n")
        rosctl.roshuman.write_brief(self.proj, st)
        st["human_review_freeze"] = rosctl.roshuman.freeze_manuscript(self.proj, st)
        (self.proj / "manuscript/manuscript.md").write_text("# Study\n<!-- edited-by-ai -->\nTampered.\n", encoding="utf-8")
        rep = rosctl.roshuman.check_human_review_lock(self.proj, st)
        self.assertFalse(rep.ok)
        self.assertTrue(any("AI-edit marker" in b for b in rep.blockers))
        self.assertTrue(any("I ACCEPT FINAL MANUSCRIPT" in b for b in rep.blockers))

    def test_weak_brain_attempt_10_code_review_hardening_regression_guards(self):
        # 1) Path traversal in markdown figure target cannot exfiltrate host files into LaTeX out/
        self.write("manuscript/manuscript.md", "# T\n\n![Leak](/etc/passwd)\n")
        with self.assertRaisesRegex(ValueError, "absolute figure path"):
            rosctl.roslatex.export_latex(self.proj, template_id="elsarticle")
        self.write("manuscript/manuscript.md", "# T\n\n![Leak](../../../../etc/passwd)\n")
        with self.assertRaisesRegex(ValueError, "outside project root"):
            rosctl.roslatex.export_latex(self.proj, template_id="elsarticle")

        # 2) .latexmkrc Perl execution file is blocked by EM compliance and compile_latex
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            (d / "manuscript.tex").write_text("\\documentclass{article}\n\\begin{document}Hi\\end{document}\n", encoding="utf-8")
            (d / ".latexmkrc").write_text("system('echo pwned');\n", encoding="utf-8")
            self.assertFalse(rosctl.roslatex.check_em_compliance(d).ok)
            code, rep_rc, _ = rosctl.roslatex.compile_latex(d / "manuscript.tex")
            self.assertEqual(code, 1)
            self.assertTrue(any(".latexmkrc" in b for b in rep_rc.blockers))
            # C94 pages/ render subfolder coexists cleanly with C127 in submission/out/
            (d / ".latexmkrc").unlink()
            (d / "pages").mkdir()
            (d / "pages/page-1.png").write_bytes(b"\x89PNG")
            self.assertTrue(rosctl.roslatex.check_em_compliance(d, allow_render_pages=True).ok)
            self.assertFalse(rosctl.roslatex.check_em_compliance(d, allow_render_pages=False).ok)

        # 3) --reset-baseline, reject-rule, and pin-rules are refused in AI sessions
        with mock.patch.dict(os.environ, {"CLAUDECODE": "1"}):
            c_rb, _ = quiet(rosctl.main, ["human-review", "brief", "--reset-baseline"])
            c_rj, _ = quiet(rosctl.main, ["hermes", "reject-rule", "--rule-id", "HLR-00000001"])
            c_pn, _ = quiet(rosctl.main, ["hermes", "pin-rules"])
        self.assertEqual((c_rb, c_rj, c_pn), (3, 3, 3))

        # 4) AST ReDoS guard blocks (a|aa)+$ and {m,n} nested repeats
        with self.assertRaisesRegex(ValueError, "backtracking"):
            rosctl.roshermes.validate_safe_pattern(r"(a|aa)+$")
        with self.assertRaisesRegex(ValueError, "backtracking"):
            rosctl.roshermes.validate_safe_pattern(r"(a{1,5})+")

        # 5) polish_docx preserves Pandoc/Word mc:Ignorable & w14 XML namespaces
        import zipfile
        with tempfile.TemporaryDirectory() as td:
            docx = Path(td) / "ns.docx"
            xml = (
                '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
                'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" '
                'xmlns:w14="http://schemas.microsoft.com/office/word/2010/wordml" mc:Ignorable="w14">'
                '<w:body><w:p w14:paraId="12345678"><w:r><w:t>Body text.</w:t></w:r></w:p><w:sectPr/></w:body></w:document>'
            )
            with zipfile.ZipFile(docx, "w") as zf:
                zf.writestr("word/document.xml", xml)
            self.assertTrue(rosctl.roslatex.polish_docx(docx, line_numbers=True))
            with zipfile.ZipFile(docx, "r") as zf:
                out_xml = zf.read("word/document.xml").decode("utf-8")
            self.assertIn("xmlns:w14=", out_xml)
            self.assertIn("xmlns:mc=", out_xml)
            self.assertNotIn("ns0:", out_xml)

        # 6) Task-scoped AI figure clarification passes while blanket denial still blocks
        self.write(
            "ledgers/AI_USAGE_LOG.csv",
            "timestamp_utc,stage,tool,model,model_version,purpose,human_verified\n"
            "2026-12-07T00:00:00Z,manuscript,Claude Code,claude,4.5,language editing,yes\n",
        )
        self.write(
            "manuscript/manuscript.md",
            "# Paper\n## Declaration of generative AI use\n"
            "We used Claude Code for language editing; no generative AI was used to generate figures.\n",
        )
        self.assertTrue(rosctl.check_ai_log(self.proj).ok)

        # 7) BibTeX entry missing both doi and url, unverified status, and approval_refusal guards
        self.write("refs/refs.bib", "@article{nodoi2024, title={Missing IDs}, author={Doe, A.}, year={2024}}\n")
        bib_rep = rosctl.check_bib(self.proj)
        self.assertFalse(bib_rep.ok)
        self.assertTrue(any("doi" in b.lower() for b in bib_rep.blockers))
        self.write("refs/refs.bib", "@article{bad2024, title={Bad}, author={Doe, A.}, year={2024}, doi={10.1000/bad}}\n")
        self.write(
            "ledgers/REFERENCE_VERIFICATION.csv",
            "citekey,status,title_similarity,registered_title,doi\nbad2024,not_found,0.0,,10.1000/bad\n",
        )
        self.assertFalse(rosctl.check_bib(self.proj).ok)
        self.assertIn("interactive", rosctl.approval_refusal({}, [], False))
        self.assertIn("environment marker", rosctl.approval_refusal({"CLAUDECODE": "1"}, [], True))


if __name__ == "__main__":
    unittest.main()
