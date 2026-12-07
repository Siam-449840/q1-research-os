"""P2: proposal import (C86), proposal v2 plan sections and gap grounding (C85), and the four method/data paths with the
owner-method lock (C84). An imported proposal never overwrites the owner's text; an owner's method cannot be changed by
the agent without the owner approving again."""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_e2e import EXAMPLE, PROSE, TestEndToEnd, quiet, rosctl  # noqa: E402

TEXT = EXAMPLE.read_text(encoding="utf-8")
DATA_SECTION = TEXT.split("## 5. Data Sources")[1].split("## 6.")[0]
OWN_DATA = ("\n| ID | Dataset | URL | Version / date | License | Coverage | Unit | Known issues | Access status |\n"
            "|---|---|---|---|---|---|---|---|---|\n"
            "| D1 | Plot yields measured by the owner's team | none: own data | 2025 Boro season | ownership: the owner's lab; "
            "terms of use: processed data shared under CC BY 4.0 | 40 plots, one season | plot | two plots flooded | "
            "collected; access on the lab drive |\n\nThe plots are collected with data/COLLECTION_PROTOCOL.md; yields are "
            "weighed at harvest by two people and entered twice.\n\n")
OWNER_METHOD_TEXT = "# Owner method\n\n" + PROSE * 6


def variant(method, data, owner_ref=False, own_data_section=False):
    text = TEXT.replace("- **Method source:** agent", f"- **Method source:** {method}")
    text = text.replace("- **Data source:** public", f"- **Data source:** {data}")
    if owner_ref:
        text = text.replace("- **Baselines:**", "- **Owner method:** implemented exactly as written in "
                                                "protocol/OWNER_METHOD.md.\n- **Baselines:**")
    if own_data_section:
        text = text.replace(DATA_SECTION, OWN_DATA)
    return text


def lint(text):
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "PROPOSAL.md"
        p.write_text(text, encoding="utf-8")
        return " | ".join(rosctl.lint_proposal(p).blockers)


def minimal_pdf(line):
    """A one-page PDF with a text layer, built by hand so the test needs no PDF writer."""
    stream = f"BT /F1 12 Tf 72 720 Td ({line}) Tj ET".encode()
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
            b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    out, offsets = b"%PDF-1.4\n", []
    for i, body in enumerate(objs, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return out


class TestImportProposal(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.proj = Path(self.tmp.name) / "p"
        self.assertEqual(quiet(rosctl.main, ["init", str(self.proj), "--domain", "agriculture"])[0], 0)
        self.cwd = Path.cwd()
        import os
        os.chdir(self.proj)

    def tearDown(self):
        import os
        os.chdir(self.cwd)
        self.tmp.cleanup()

    def src(self, name, data):
        p = Path(self.tmp.name) / name
        p.write_bytes(data) if isinstance(data, bytes) else p.write_text(data, encoding="utf-8")
        return p

    def test_markdown_replaces_only_the_untouched_template_and_keeps_the_original(self):
        code, out = quiet(rosctl.main, ["import-proposal", str(self.src("mine.md", TEXT))])
        self.assertEqual(code, 0, out)
        self.assertEqual((self.proj / "PROPOSAL.md").read_text(encoding="utf-8"), TEXT)
        report = (self.proj / "proposal/IMPORT_REPORT.md").read_text(encoding="utf-8")
        self.assertIn(f"Template coverage: {len(rosctl.PROPOSAL_SECTIONS)}/{len(rosctl.PROPOSAL_SECTIONS)}", report)
        self.assertIn("Lint: score 100/100, 0 blocker(s)", report)
        kept = list((self.proj / "proposal/source").glob("*_mine.md"))
        self.assertEqual(len(kept), 1)
        self.assertFalse(kept[0].stat().st_mode & 0o222)  # the original is read-only

    def test_owner_text_is_never_overwritten(self):
        mine = TEXT.replace("Bangladesh", "Bangladesh (owner draft)")
        (self.proj / "PROPOSAL.md").write_text(mine, encoding="utf-8")
        code, out = quiet(rosctl.main, ["import-proposal", str(self.src("new.md", TEXT))])
        self.assertEqual(code, 0, out)
        self.assertEqual((self.proj / "PROPOSAL.md").read_text(encoding="utf-8"), mine)
        self.assertEqual((self.proj / "proposal/PROPOSAL.imported.md").read_text(encoding="utf-8"), TEXT)
        report = (self.proj / "proposal/IMPORT_REPORT.md").read_text(encoding="utf-8")
        self.assertRegex(report, r"Against the existing PROPOSAL.md: \+\d+ / -\d+ lines")
        self.assertIn("PROPOSAL.md was NOT changed", report)

    @unittest.skipUnless(shutil.which("pandoc"), "pandoc not installed")
    def test_docx_proposal_imports_and_lints(self):
        md = self.src("p.md", TEXT)
        docx = Path(self.tmp.name) / "proposal.docx"
        subprocess.run(["pandoc", str(md), "-o", str(docx)], check=True, capture_output=True)
        code, out = quiet(rosctl.main, ["import-proposal", str(docx)])
        self.assertEqual(code, 0, out)
        self.assertIn("pandoc", (self.proj / "proposal/IMPORT_REPORT.md").read_text(encoding="utf-8"))
        self.assertIn("## 14. Risk Register", (self.proj / "PROPOSAL.md").read_text(encoding="utf-8"))
        self.assertEqual(rosctl.lint_proposal(self.proj / "PROPOSAL.md").blockers, [])

    @unittest.skipUnless(shutil.which("pdftotext"), "pdftotext not installed")
    def test_pdf_text_is_imported_and_lost_headings_are_reported(self):
        code, out = quiet(rosctl.main, ["import-proposal", str(self.src("p.pdf", minimal_pdf("Rice yield transfer proposal")))])
        self.assertEqual(code, 0, out)
        self.assertIn("Rice yield transfer proposal", (self.proj / "PROPOSAL.md").read_text(encoding="utf-8"))
        report = (self.proj / "proposal/IMPORT_REPORT.md").read_text(encoding="utf-8")
        self.assertIn("MISSING: Metadata", report)  # PDF has no heading markup: the agent restructures, never invents
        self.assertIn("pdftotext", report)
        with self.assertRaises(SystemExit) as ctx:  # a damaged or scanned PDF is refused, not imported as empty text
            rosctl.convert_proposal(self.src("broken.pdf", b"%PDF-1.4\nnot a real pdf\n"))
        self.assertIn("pdftotext could not read broken.pdf", str(ctx.exception))

    def test_unsupported_files_and_missing_converters_are_refused(self):
        with self.assertRaises(SystemExit) as ctx:
            rosctl.convert_proposal(self.src("p.pages", "x"))
        self.assertIn("cannot import .pages", str(ctx.exception))
        with mock.patch("rosproposal.shutil.which", return_value=None), self.assertRaises(SystemExit) as ctx:
            rosctl.convert_proposal(self.src("p.docx", b"PK"))
        self.assertIn("pandoc is needed", str(ctx.exception))
        self.assertFalse((self.proj / "proposal/IMPORT_REPORT.md").exists())


class TestProposalV2Lint(unittest.TestCase):
    def test_four_method_and_data_paths(self):
        self.assertEqual(lint(variant("agent", "public")), "")
        self.assertEqual(lint(variant("agent", "own", own_data_section=True)), "")  # own data needs no URL
        self.assertIn("must point to protocol/OWNER_METHOD.md", lint(variant("own", "public")))
        self.assertEqual(lint(variant("own", "public", owner_ref=True)), "")
        both = variant("own", "both", owner_ref=True).replace(DATA_SECTION, DATA_SECTION + "Own plot yields are collected "
                                                                "in the 2025 season with data/COLLECTION_PROTOCOL.md.\n\n")
        self.assertEqual(lint(both), "")  # public URLs plus own collection
        no_collection = variant("agent", "both")
        self.assertIn("own data: say how and when it is (or was) collected", lint(no_collection))
        self.assertIn("Data section needs at least one dataset URL",
                      lint(variant("agent", "public", own_data_section=True)))
        self.assertIn("Metadata must say 'Method source", lint(TEXT.replace("- **Method source:** agent\n", "")))
        self.assertIn("Metadata must say 'Data source", lint(TEXT.replace("public\n", "maybe\n", 1)))

    def test_feasible_plan_needs_dated_milestones_and_a_risk_register(self):
        timeline = TEXT.split("## 13. Feasibility and Timeline")[1].split("## 14.")[0]
        few = re.sub(r"^- Week (?:[3-9]|10):.*\n", "", timeline, flags=re.M)
        self.assertIn("needs >= 3 milestones", lint(TEXT.replace(timeline, few)))
        risks = TEXT.split("## 14. Risk Register")[1]
        self.assertIn("likelihood, impact and mitigation columns", lint(TEXT.replace("| Likelihood | Impact |", "| Odds | Size |")))
        rows = [ln for ln in risks.splitlines() if ln.startswith("|")]
        two = "\n\n" + "\n".join(rows[:4]) + "\n"
        self.assertIn("lists 2 risks", lint(TEXT.replace(risks, two)))


class TestOwnerMethodAndGap(TestEndToEnd):
    def test_full_pipeline_s0_to_s10_then_fault_injection(self):
        """Inherited e2e test; already covered by test_e2e."""

    def test_owner_method_is_required_locked_and_cited_by_the_protocol(self):
        self.write("PROPOSAL.md", variant("own", "public", owner_ref=True))
        code, out = self.gate("intake")
        self.assertEqual(code, 1)
        self.assertIn("protocol/OWNER_METHOD.md missing", out)
        self.write("protocol/OWNER_METHOD.md", OWNER_METHOD_TEXT)
        self.assert_gate("intake")
        self.s_understanding(); self.approve("understanding")
        self.write("protocol/OWNER_METHOD.md", OWNER_METHOD_TEXT + "\nThe agent swapped the model for a neural network.\n")
        code, out = self.gate("literature")
        self.assertEqual(code, 1)
        self.assertIn("understanding approval is stale", out)
        self.assertIn("protocol/OWNER_METHOD.md", out)
        self.write("protocol/OWNER_METHOD.md", OWNER_METHOD_TEXT)
        self.s1_literature(); self.approve("literature")
        self.s2_protocol()
        self.assertIn("frozen protocol must implement and cite protocol/OWNER_METHOD.md",
                      " ".join(rosctl.stage_protocol(self.proj, rosctl.load_state(self.proj)).blockers))
        proto = self.proj / "protocol/PROTOCOL.md"
        proto.write_text(proto.read_text(encoding="utf-8").replace("## 5. Primary Analysis\n\n", "## 5. Primary Analysis\n\n"
                                                   "The owner's method in protocol/OWNER_METHOD.md, unchanged.\n\n"), encoding="utf-8")
        self.assertFalse(any("C84" in b for b in rosctl.stage_protocol(self.proj, rosctl.load_state(self.proj)).blockers))

    def test_gap_must_rest_on_verified_references(self):
        self.write("PROPOSAL.md", TEXT)
        self.s_understanding()
        self.assertEqual(rosctl.check_gap_grounded(self.proj).blockers, [])
        self.write("PROPOSAL.md", TEXT.replace("(doi:10.3390/w15122278)", "(doi:10.9999/invented.2024) [@ghost2024]"))
        text = " | ".join(rosctl.check_gap_grounded(self.proj).blockers)
        self.assertIn("cites 10.9999/invented.2024, which is not in refs/refs.bib", text)
        self.assertIn("cites @ghost2024", text)
        self.s1_literature()  # the literature gate itself must run the check
        self.assertTrue(any("10.9999/invented.2024" in b for b in
                            rosctl.stage_literature(self.proj, rosctl.load_state(self.proj)).blockers))


if __name__ == "__main__":
    unittest.main()
