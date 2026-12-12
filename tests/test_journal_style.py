"""v1.6: journal profile (C72), journal conformance (C73), science-adapted LLM-prose lint (C74, C75), Word export (C76)."""

from __future__ import annotations

import shutil
import sys
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_rosctl import EXAMPLE, ProjectCase, quiet, rosctl  # noqa: E402

rosjournal = rosctl.rosjournal
rosqa = rosctl.rosqa
HAS_PANDOC = bool(shutil.which("pandoc"))

PROFILE = """# Journal profile

- Journal: Field Crops Research
- Guide URL: https://www.sciencedirect.com/journal/field-crops-research/publish/guide-for-authors
- Guide retrieved: 2026-11-28
- Accepted formats: Word only
- Article type: Research paper
- Main text word limit: 8000
- Abstract word limit: 250
- Abstract format: unstructured
- Section order: Introduction; Methods; Results; Discussion; Conclusion
- Reference style: author-year (CSL: elsevier-harvard)
- Max references: none stated
- Max display items: none stated
- Keywords: not required
- Highlights: not required
- Exemplar papers: 10.1016/j.fcr.2020.107001; 10.1016/j.fcr.2021.108123
- Figure widths (mm): 90; 140; 190
- Minimum font size (pt): 7

## House style

""" + ("Use British spelling, SI units and the past tense for methods and results; number figures and tables in the "
       "order cited; give data availability, CRediT and generative AI statements. ") * 3

GUIDE = ("Guide for authors. Research papers should not exceed 8000 words of main text. The abstract must not exceed "
         "250 words. Use the Harvard reference style. ") * 10



def requirement_fixture(source="submission/GUIDE_FOR_AUTHORS.txt"):
    """One guide sentence per seed element and a REQUIREMENTS.csv quoting each verbatim (declarations optional, so a
    manuscript without every statement section still passes). [C105]"""
    sentences, rows = [], [",".join(rosctl.rosreq.REQ_HEADER)]
    for i, (element, (group, terms)) in enumerate(rosctl.rosreq.load_elements().items(), 1):
        quote = f"Authors follow the journal rule on {terms[0]} number {i}."
        sentences.append(quote)
        rows.append(f'R{i},{element},{"optional" if group == "declaration" else "required"},{source},"{quote}",,agent')
    return " ".join(sentences), "\n".join(rows) + "\n"


REQ_GUIDE, REQ_CSV = requirement_fixture()

CLEAN_SCIENCE = (
    "Yield was associated with cumulative rainfall (Spearman rho = 0.41, 95% CI 0.22 to 0.57) over 2001–2020. "
    "Plots were sampled at random and soil moisture was measured weekly. We used robust standard errors because "
    "residuals were heteroscedastic, and the key covariate was degree days. Table 2 compares the three validation "
    "designs. These results suggest, but do not establish, that drought reduced yield.\n")


class TestJournalProfile(ProjectCase):
    def setUp(self):
        super().setUp()
        self.write("PROPOSAL.md", EXAMPLE.read_text(encoding="utf-8"))
        self.write("submission/JOURNAL_PROFILE.md", PROFILE)
        self.write("submission/GUIDE_FOR_AUTHORS.txt", GUIDE + REQ_GUIDE)
        self.write("submission/REQUIREMENTS.csv", REQ_CSV)

    def blockers(self):
        return " | ".join(rosctl.check_journal_profile(self.proj).blockers)

    def test_journal_profile_must_come_from_the_guide_and_match_the_proposal(self):
        self.assertEqual(self.blockers(), "")
        cases = [
            (("Field Crops Research", "Journal of Imaginary Agronomy"), "is not in PROPOSAL.md"),
            (("Main text word limit: 8000", "Main text word limit: 12000"), "12000 does not appear in the saved guide"),
            (("Abstract word limit: 250", "Abstract word limit: about right"), "must be a number"),
            (("; 10.1016/j.fcr.2021.108123", ""), "Exemplar papers"),
            (("- Section order: Introduction; Methods; Results; Discussion; Conclusion\n", ""), "'Section order:' is missing"),
            (("Guide retrieved: 2026-11-28", "Guide retrieved: last week"), "YYYY-MM-DD"),
            (("Abstract format: unstructured", "Abstract format: short"), "Abstract format"),
        ]
        for (old, new), expected in cases:
            with self.subTest(expected):
                self.write("submission/JOURNAL_PROFILE.md", PROFILE.replace(old, new))
                self.assertIn(expected, self.blockers())
        self.write("submission/JOURNAL_PROFILE.md", PROFILE.split("## House style")[0] + "## House style\n\nBritish spelling.\n")
        self.assertIn("House style", self.blockers())
        self.write("submission/JOURNAL_PROFILE.md", PROFILE)
        (self.proj / "submission/GUIDE_FOR_AUTHORS.txt").unlink()
        self.assertIn("download the journal's current guide", self.blockers())

    def test_s2_gate_requires_journal_profile_before_writing(self):
        self.assertNotIn("JOURNAL_PROFILE", " ".join(rosctl.stage_protocol(self.proj, {}).blockers))
        (self.proj / "submission/JOURNAL_PROFILE.md").unlink()
        self.assertIn("submission/JOURNAL_PROFILE.md missing", " ".join(rosctl.stage_protocol(self.proj, {}).blockers))

    def test_primary_journal_with_guide_url_is_required(self):
        text = EXAMPLE.read_text(encoding="utf-8")
        start = text.index("- **Primary target journal:**")
        stripped = text[:start] + text[text.index("\n", start) + 1:]
        p = self.write("PROPOSAL_NOJOURNAL.md", stripped)
        self.assertIn("Primary target journal", " ".join(rosctl.lint_proposal(p).blockers))
        self.assertEqual(rosctl.lint_proposal(EXAMPLE).blockers, [])


MANUSCRIPT = """# A specific title
## Abstract
{abstract}
**Keywords:** yield; validation; transfer
## 1. Introduction
{body}
## 2. Methods
{body}
## 3. Results
{body} See Fig. 1 and Table 1. ![Fig. 1. Gap.](figures/fig1.png)
## 4. Discussion
{body}
## 5. Conclusion
{body}
## Data Availability
Public data.
"""


def conformance(profile=PROFILE, text=None, highlights=""):
    text = text or MANUSCRIPT.format(abstract="Short abstract with numbers. " * 10, body=CLEAN_SCIENCE)
    return rosjournal.check_conformance(profile, text, highlights)


class TestJournalConformance(unittest.TestCase):
    def test_manuscript_breaking_journal_limits_is_blocked(self):
        self.assertEqual(conformance()[0], [])
        ok = MANUSCRIPT.format(abstract="Short abstract. " * 10, body=CLEAN_SCIENCE)
        cases = [
            (PROFILE, MANUSCRIPT.format(abstract="word " * 260, body=CLEAN_SCIENCE), "", "abstract has 260 words"),
            (PROFILE, ok.replace("## 4. Discussion", "## 4. Interpretation"), "", "requires a '## Discussion'"),
            (PROFILE, ok.replace("## 2. Methods", "## 2. Tmp").replace("## 3. Results", "## 3. Methods")
             .replace("## 2. Tmp", "## 2. Results"), "", "out of the journal's order"),
            (PROFILE.replace("Keywords: not required", "Keywords: 4-6"), ok, "", "3 keywords"),
            (PROFILE.replace("Highlights: not required", "Highlights: 3-5, max 85 characters"), ok,
             "- " + "x" * 90 + "\n- b\n- c\n", "has 90 characters"),
            (PROFILE.replace("Highlights: not required", "Highlights: 3-5, max 85 characters"), ok, "- a\n", "has 1 bullets"),
            (PROFILE.replace("Highlights: not required", "Highlights: 3-5"), ok, "- <finding 1>\n- b\n- c\n", "placeholder"),
            (PROFILE.replace("Max display items: none stated", "Max display items: 1"), ok, "", "3 figures + tables"),
            (PROFILE.replace("Max references: none stated", "Max references: 1"), ok + "As shown [@smith2020; @jones2021].\n", "",
             "2 cited references"),
            (PROFILE.replace("Main text word limit: 8000", "Main text word limit: 100"), ok, "", "the journal allows 100"),
            (PROFILE.replace("Abstract format: unstructured", "Abstract format: structured: Background; Results"), ok, "",
             "label 'Background' is missing"),
        ]
        for profile, text, highlights, expected in cases:
            with self.subTest(expected):
                self.assertIn(expected, " | ".join(conformance(profile, text, highlights)[0]))

    def test_thin_text_is_a_warning(self):  # an unembedded figure is now a C93 blocker (tests/test_presentation.py)
        blockers, warnings = conformance()
        self.assertEqual(blockers, [])
        self.assertIn("under half", " ".join(warnings))

    def test_statement_sections_do_not_count_as_main_text(self):
        sections = rosjournal.level2_sections("## Introduction\none two\n## Funding\nthree four five\n## Results\nsix\n")
        self.assertEqual(rosjournal.main_text_words(sections), 3)


class TestStyle(unittest.TestCase):
    def find(self, text):
        return rosqa.check_style("m", text)

    def test_chatbot_residue_and_stock_phrasing_are_blocked_but_scientific_conventions_are_not(self):
        self.assertEqual(self.find(CLEAN_SCIENCE * 5), ([], []))
        for bad in ("Certainly! Here is the revised discussion.", "I hope this helps with the results.",
                    "As of my last training update, no study exists.", "Let's dive into the results.",
                    "As an AI, I cannot verify this."):
            with self.subTest(bad):
                self.assertTrue(self.find(CLEAN_SCIENCE + bad)[0])
        blockers, warnings = self.find(CLEAN_SCIENCE * 5 + "Rainfall plays a pivotal role in yield.\n")
        self.assertEqual(blockers, [])
        self.assertEqual(len(warnings), 1)  # one phrase, one warning
        dense = "This study delves into the intricate interplay and showcases a testament to robust design. "
        self.assertIn("generic LLM phrases", " ".join(self.find(dense * 3)[0]))
        quoted = CLEAN_SCIENCE * 5 + 'Farmers said "we delve into the intricate pivotal tapestry".\n'
        self.assertEqual(self.find(quoted), ([], []))
        dashes = CLEAN_SCIENCE.replace(", and", " — and").replace(" because", " — because") * 2
        self.assertIn("em dashes", " ".join(self.find(dashes)[1]))

    def test_truncated_sections_are_blocked(self):
        for bad in ("The remaining robustness checks are omitted for brevity.", "...",
                    "The rest of the section remains unchanged.", "Similarly for the other models.", "[…]",
                    "The discussion continues in the next response."):
            with self.subTest(bad):
                self.assertIn("C75", " ".join(self.find(CLEAN_SCIENCE + bad + "\n")[0]))


@unittest.skipUnless(HAS_PANDOC, "pandoc not installed")
class TestExportDocx(ProjectCase):
    def setUp(self):
        super().setUp()
        self.write("refs/refs.bib", "@article{smith2020,\n title={Spatial validation of yield models},\n author={Smith, Jane},\n"
                                    " journal={Field Crops Research},\n year={2020},\n doi={10.5555/x}\n}\n")
        png = bytes.fromhex("89504e470d0a1a0a0000000d4948445200000001000000010806000000"
                            "1f15c4890000000d49444154789c6360000002000154a24f5d0000000049454e44ae426082")
        (self.proj / "manuscript/figures").mkdir(parents=True, exist_ok=True)
        (self.proj / "manuscript/figures/fig1.png").write_bytes(png)
        self.write("manuscript/manuscript.md", "# Spatial validation title\n## Abstract\nRMSE rose [Source: results/m.json].\n"
                   "## 1. Introduction\nRandom splits are optimistic [@smith2020].\n\n![Fig. 1. Validation gap.](figures/fig1.png)\n"
                   "## References\n")

    def docx_text(self, rel):
        with zipfile.ZipFile(self.proj / rel) as z:
            return z.read("word/document.xml").decode("utf-8"), z.namelist()

    def test_export_refuses_failed_gate_and_marks_drafts(self):
        code, out = quiet(rosctl.main, ["export-docx"])
        self.assertEqual(code, 1)
        self.assertIn("refusing to export: the manuscript gate has", out)
        self.assertFalse((self.proj / "submission/out/manuscript.docx").exists())
        code, out = quiet(rosctl.main, ["export-docx", "--draft"])
        self.assertEqual(code, 0, out)
        xml, _ = self.docx_text("submission/out/manuscript_DRAFT.docx")
        self.assertIn("DRAFT: the manuscript gate reports", xml)
        self.assertFalse((self.proj / "submission/out/manuscript.docx").exists())
        self.assertFalse((self.proj / "submission/out/_export.md").exists())

    def test_export_builds_docx_with_citations_and_figure(self):
        code, out = quiet(rosctl.main, ["export-docx", "--draft"])
        self.assertEqual(code, 0, out)
        xml, names = self.docx_text("submission/out/manuscript_DRAFT.docx")
        self.assertIn("Smith", xml)  # citeproc rendered the citation from refs.bib
        self.assertNotIn("@smith2020", xml)
        self.assertNotIn("[Source:", xml)  # internal bindings are not shown to readers
        self.assertTrue(any(n.startswith("word/media/") for n in names), names)  # the figure is embedded
        code, out = quiet(rosctl.main, ["export-docx", "--draft", "--with-sources"])
        self.assertIn("[Source:", self.docx_text("submission/out/manuscript_DRAFT.docx")[0])


if __name__ == "__main__":
    unittest.main()
