"""Tests for v4.1 competitor-parity features (`C138`–`C141`, `E158`–`E161`):

1. 5-minute lightweight Quick Explore mode (`bin/rosquick.py`: `rosctl quick`, `check_quick_leak`).
2. Legal PDF friction reducer (`bin/rosaccess.py`, `bin/rossearch.py`, `bin/rosconfig.py`: HAL/CORE/Zenodo,
   `institution_proxy_prefix`, smart `rosctl deposit`, `rosctl access-help`).
3. Poppler PDF figure & page extraction with SHA-256 manifest (`bin/rospdfimg.py`: `rosctl extract-figures`,
   `check_extracted_figures`).
4. Offline XSS-safe interactive citation graph & read-only derived Obsidian vault (`bin/rosgraph.py`:
   `rosctl graph`, `rosctl export-obsidian`, `check_graph_sync`, Studio `/api/graph`).
5. Multi-LLM behavioral integrity eval harness & 5-seat blinded review contract (`bin/roseval.py`,
   `core/prompts/blinded_review_5seat.md`: `rosctl eval`, `check_eval_integrity`).
"""
from __future__ import annotations

import json
import os
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_rosctl import ProjectCase, quiet, rosctl  # noqa: E402

import rosaccess  # noqa: E402
import rosconfig  # noqa: E402
import roseval  # noqa: E402
import rosgraph  # noqa: E402
import rospdfimg  # noqa: E402
import rosprompts  # noqa: E402
import rosquick  # noqa: E402
import rossearch  # noqa: E402


def _minimal_png(width: int = 32, height: int = 24) -> bytes:
    """Valid minimal PNG header + IHDR chunk for pure-stdlib dimension parsing tests."""
    ihdr_data = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    ihdr_chunk = struct.pack(">I", len(ihdr_data)) + b"IHDR" + ihdr_data + b"\x00\x00\x00\x00"
    iend_chunk = struct.pack(">I", 0) + b"IEND" + b"\x00\x00\x00\x00"
    return b"\x89PNG\r\n\x1a\n" + ihdr_chunk + iend_chunk


def _minimal_pdf(pages: int = 2) -> bytes:
    leaves = b"\n".join(b"1 0 obj << /Type /Page >> endobj" for _ in range(pages))
    return f"%PDF-1.4\n2 0 obj << /Type /Pages /Count {pages} >> endobj\n".encode("ascii") + leaves + b"\n%%EOF\n"


class TestV41QuickExplore(ProjectCase):
    def test_c138_quick_explore_promote_tamper_and_manuscript_leak_gate(self):
        with tempfile.TemporaryDirectory() as td:
            qdir = Path(td) / "quick_search"
            oa_payload = json.dumps({
                "meta": {"count": 1},
                "results": [{
                    "id": "https://openalex.org/W1",
                    "doi": "https://doi.org/10.1111/ecog.02881",
                    "display_name": "Cross-validation strategies for spatial data",
                    "publication_year": 2017,
                    "cited_by_count": 3000,
                    "primary_location": {"source": {"display_name": "Ecography"}},
                }],
            })
            # 1. Blocked shadow/scraping sources are refused in quick mode
            with self.assertRaisesRegex(ValueError, "refused"):
                rosquick.quick_search("spatial cv", source="google_scholar", out_dir=qdir, fetch=lambda _u, _h: (200, oa_payload))
            with self.assertRaisesRegex(ValueError, "refused"):
                rosquick.quick_search("spatial cv", source="sci-hub", out_dir=qdir, fetch=lambda _u, _h: (200, oa_payload))

            # 2. Legal quick search outside any Q1 project succeeds & writes UNGATED watermark + manifest
            res = rosquick.quick_search(
                "spatial cross-validation", source="openalex", year_from="2015",
                out_dir=qdir, fetch=lambda _u, _h: (200, oa_payload),
            )
            self.assertEqual(res["total"], 1)
            self.assertIn(rosquick.EXPLORATORY_MARKER, Path(res["summary_file"]).read_text(encoding="utf-8"))
            self.assertTrue((qdir / rosquick.QUICK_MANIFEST).is_file())

            # 3. Quick snowball outside project
            snow_dir = Path(td) / "quick_snow"
            snow_edges = [
                {"doi": "10.1000/cand1", "title": "Candidate One", "year": "2022", "venue": "J1", "citations": 50, "direction": "citing"},
            ]
            with mock.patch.object(rosquick.rossnowball, "_oa_snowball", return_value=(snow_edges, {})):
                sres = rosquick.quick_snowball(["10.1111/ecog.02881"], direction="citing", out_dir=snow_dir)
            self.assertEqual(sres["unique"], 1)
            self.assertTrue((snow_dir / "CANDIDATES.csv").is_file())

            # 4. Quick verify catches fabricated DOI fail-closed (ok=False)
            vdir = Path(td) / "quick_verify"
            vres = rosquick.quick_verify(["10.9999/fake.quick.2026"], out_dir=vdir, fetch=lambda _u, _h: (404, ""))
            self.assertFalse(vres["ok"])
            self.assertEqual(vres["failed"], 1)

            # 5. Promote intact quick search into real project -> logs SEARCH_LOG with exploratory-promoted
            pres = rosquick.promote_quick(qdir, self.proj)
            self.assertTrue((self.proj / pres["promoted_raw"]).is_file())
            rows = rosctl.read_csv(self.proj / "ledgers/SEARCH_LOG.csv")
            self.assertTrue(any(r.get("purpose") == "exploratory-promoted" for r in rows))

            # 6. Tampering with raw JSON after manifest blocks promotion!
            Path(res["raw_file"]).write_text('{"tampered": true}\n', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "tampered quick file"):
                rosquick.promote_quick(qdir, self.proj)

            # 7. Path traversal inside manifest is blocked!
            evil_dir = Path(td) / "evil_quick"
            evil_dir.mkdir()
            (evil_dir / rosquick.QUICK_MANIFEST).write_text(json.dumps({
                "marker": rosquick.EXPLORATORY_MARKER,
                "kind": "search",
                "meta": {"raw_file": "../escape.json"},
                "files": {"../escape.json": "0" * 64},
            }), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "traversal"):
                rosquick.promote_quick(evil_dir, self.proj)

            # 8. Promoting to a non-project directory fails closed
            with self.assertRaisesRegex(ValueError, "not a Q1 Research OS project"):
                rosquick.promote_quick(snow_dir, Path(td))

        # 9. check_quick_leak passes clean manuscript, blocks unpromoted exploratory marker in manuscript/ or submission/
        self.write("manuscript/manuscript.md", "# Results\nClean verified prose.\n")
        self.assertTrue(rosquick.check_quick_leak(self.proj).ok)
        self.write("manuscript/manuscript.md", f"<!-- {rosquick.EXPLORATORY_MARKER} -->\n# Draft\nLeaked quick notes.\n")
        rep = rosquick.check_quick_leak(self.proj)
        self.assertFalse(rep.ok)
        self.assertTrue(any("C138" in b for b in rep.blockers))


class TestV41LegalPdfHelpers(ProjectCase):
    def test_legal_pdf_friction_reducer_hal_zenodo_deposit_and_access_help(self):
        # 1. HAL & CORE built-in legal search providers
        self.assertIn("hal", rossearch.BUILTIN_SOURCES)
        self.assertIn("core", rossearch.BUILTIN_SOURCES)
        hal_json = json.dumps({
            "response": {
                "numFound": 1,
                "docs": [{
                    "docid": "hal-012345",
                    "title_s": ["Open Spatial Validation Study"],
                    "doiId_s": "10.1111/ecog.02881",
                    "authFullName_s": ["David Roberts"],
                    "producedDateY_i": 2021,
                    "journalTitle_s": "Ecography",
                    "uri_s": "https://hal.science/hal-012345",
                    "fileMain_s": "https://hal.science/hal-012345/document",
                }],
            }
        })
        hres = rossearch.search_hal("spatial validation", lambda _u, _h: (200, hal_json), year_from="2020")
        self.assertEqual(hres["total"], 1)
        self.assertEqual(hres["papers"][0]["doi"], "10.1111/ecog.02881")
        with self.assertRaisesRegex(RuntimeError, "HTTP 503"):
            rossearch.search_hal("spatial", lambda _u, _h: (503, ""))

        # CORE fails closed without API key, succeeds with key
        with mock.patch.object(rosconfig, "get", return_value=""):
            with self.assertRaisesRegex(RuntimeError, "free API key"):
                rossearch.search_core("spatial", lambda _u, _h: (200, "{}"))
        core_json = json.dumps({
            "totalHits": 1,
            "results": [{"title": "CORE Open Paper", "doi": "10.1000/core1", "yearPublished": 2023,
                         "authors": [{"name": "Jane Doe"}], "downloadUrl": "https://core.ac.uk/download/1.pdf"}],
        })
        with mock.patch.object(rosconfig, "get", return_value="test-core-key"):
            cres = rossearch.search_core("spatial", lambda _u, _h: (200, core_json), year_from="2020")
        self.assertEqual(cres["total"], 1)
        self.assertEqual(cres["papers"][0]["source"], "core")

        # 2. HAL & Zenodo routes in rosaccess.ROUTES (restricted Zenodo rejected, open Zenodo accepted)
        self.assertIn(rosaccess.hal, rosaccess.ROUTES)
        self.assertIn(rosaccess.zenodo, rosaccess.ROUTES)
        long_prose = ("the and of in to for with that this from are was were is by on as we an be "
                      "spatial validation roberts cross validation ") * 120
        pdf_bytes = _minimal_pdf(2)
        zen_restricted = json.dumps({"metadata": {"access_right": "restricted"}, "files": [{"key": "a.pdf", "links": {"self": "https://zenodo.org/a.pdf"}}]})
        zen_open = json.dumps({"metadata": {"access_right": "open"}, "files": [{"key": "a.pdf", "links": {"self": "https://zenodo.org/a.pdf"}}]})
        lad_r = rosaccess.Ladder(self.proj, "z1", "10.5281/zenodo.12345", lambda _u, _h: (200, zen_restricted), lambda _u, _h: (200, pdf_bytes), {})
        self.assertIsNone(rosaccess.zenodo(lad_r))
        lad_o = rosaccess.Ladder(self.proj, "z2", "10.5281/zenodo.12345", lambda _u, _h: (200, zen_open), lambda _u, _h: (200, pdf_bytes), {})
        with mock.patch.object(rosaccess, "pdf_to_text", return_value=long_prose):
            self.assertEqual(rosaccess.zenodo(lad_o), "full-text")

        # 3. institution_proxy_prefix validation (allows https://, blocks http:// and shadow hosts)
        self.assertEqual(
            rosconfig.validate("institution_proxy_prefix", "https://ezproxy.uni.edu/login?url="),
            "https://ezproxy.uni.edu/login?url=",
        )
        with self.assertRaises(ValueError):
            rosconfig.validate("institution_proxy_prefix", "http://insecure.uni.edu/login?url=")
        with self.assertRaises(ValueError):
            rosconfig.validate("institution_proxy_prefix", "https://sci-hub.se/")

        # 4. Smart legal deposit (single PDF auto-match + refusal of mismatch / bad PDF / folder scan)
        self.write(
            "refs/refs.bib",
            "@article{roberts2017,\n  author = {Roberts, David R.},\n  title = {Cross-validation strategies for spatial data},\n"
            "  journal = {Ecography},\n  year = {2017},\n  doi = {10.1111/ecog.02881}\n}\n",
        )
        with tempfile.TemporaryDirectory() as dl:
            good_pdf = Path(dl) / "download_article.pdf"
            good_pdf.write_bytes(pdf_bytes)
            good_text = ("Cross-validation strategies for spatial data by Roberts 2017. DOI: 10.1111/ecog.02881. "
                         + long_prose)
            with mock.patch.object(rosaccess, "pdf_to_text", return_value=good_text):
                dep = rosaccess.deposit_pdf(self.proj, good_pdf)
            self.assertEqual(dep["citekey"], "roberts2017")
            self.assertEqual(dep["matched_by"], "doi")
            self.assertEqual(dep["access"], "full-text")
            self.assertTrue((self.proj / "literature/pdfs/roberts2017.pdf").is_file())

            # Wrong-paper DOI mismatch is REFUSED fail-closed
            wrong_text = "Completely unrelated astrophysics paper. DOI: 10.9999/other.paper.1 " + long_prose
            with mock.patch.object(rosaccess, "pdf_to_text", return_value=wrong_text):
                with self.assertRaisesRegex(ValueError, "MISMATCH"):
                    rosaccess.deposit_pdf(self.proj, good_pdf, key="roberts2017")

            # Paywall stub is REFUSED fail-closed
            with mock.patch.object(rosaccess, "pdf_to_text", return_value="Sign in to access this article. Purchase PDF now."):
                with self.assertRaisesRegex(ValueError, "PAYWALL_STUB"):
                    rosaccess.deposit_pdf(self.proj, good_pdf, key="roberts2017")

            # Non-PDF magic bytes refused
            bad_pdf = Path(dl) / "fake.pdf"
            bad_pdf.write_bytes(b"<html>not a pdf</html>")
            with self.assertRaisesRegex(ValueError, "valid PDF"):
                rosaccess.deposit_pdf(self.proj, bad_pdf, key="roberts2017")

            # Folder scan skips already-deposited roberts2017 and flags bad_pdf as rejected
            with mock.patch.object(rosaccess, "pdf_to_text", return_value=good_text):
                scan = rosaccess.deposit_from_dir(self.proj, Path(dl))
            self.assertEqual(len(scan["deposited"]), 0)
            self.assertEqual(len(scan["skipped"]), 1)
            self.assertEqual(len(scan["rejected"]), 1)

        # 5. Legal access-help builds proxy link & reprint draft without inventing emails
        info = rosaccess.access_help(
            self.proj, "roberts2017",
            env={"ROS_INSTITUTION_PROXY": "https://ezproxy.uni.edu/login?url="},
        )
        self.assertIn("https://ezproxy.uni.edu/login?url=https%3A%2F%2Fdoi.org%2F10.1111%2Fecog.02881", info["institution_proxy_url"])
        self.assertTrue((self.proj / info["reprint_draft"]).is_file())
        self.assertIn("10.1111/ecog.02881", (self.proj / info["reprint_draft"]).read_text(encoding="utf-8"))
        self.assertIn("<look up corresponding author email", info["reprint_text"])


class TestV41PdfFigureExtraction(ProjectCase):
    def test_c139_pdf_figure_extraction_manifest_and_tamper_stale_detection(self):
        # 1. Pure-stdlib PNG IHDR parser & page spec parser
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "sample.png"
            p.write_bytes(_minimal_png(640, 480))
            self.assertEqual(rospdfimg.parse_png_dimensions(p), (640, 480))
            bad = Path(td) / "bad.png"
            bad.write_bytes(b"not-a-png")
            with self.assertRaises(ValueError):
                rospdfimg.parse_png_dimensions(bad)
        self.assertEqual(rospdfimg.parse_page_spec("1,3-5"), [1, 3, 4, 5])
        with self.assertRaises(ValueError):
            rospdfimg.parse_page_spec("5-2")
        with self.assertRaises(ValueError):
            rospdfimg.parse_page_spec("1-25")  # exceeds MAX_RENDER_PAGES

        # 2. Prepare valid local legal PDF
        pdf_path = self.proj / "literature/pdfs/roberts2017.pdf"
        pdf_path.parent.mkdir(parents=True, exist_ok=True)
        pdf_path.write_bytes(_minimal_pdf(2))

        # Missing poppler tools fails closed with install hint
        with self.assertRaisesRegex(RuntimeError, "poppler"):
            rospdfimg.extract_pdf_figures(self.proj, "roberts2017", which=lambda _n: None)

        # Invalid DPI / path-traversal citekey refused
        with self.assertRaises(ValueError):
            rospdfimg.extract_pdf_figures(self.proj, "../escape", which=lambda _n: "/usr/bin/" + _n)
        with self.assertRaises(ValueError):
            rospdfimg.extract_pdf_figures(self.proj, "roberts2017", dpi=500, which=lambda _n: "/usr/bin/" + _n)

        # 3. Successful extraction with mocked poppler writing real PNGs
        def fake_runner(cmd, **_kw):
            prefix = Path(cmd[-1])
            if "pdfimages" in cmd[0]:
                Path(f"{prefix}-000.png").write_bytes(_minimal_png(320, 200))
            elif "pdftoppm" in cmd[0]:
                Path(f"{prefix}-1.png").write_bytes(_minimal_png(800, 1000))
            return subprocess.CompletedProcess(cmd, 0, "", "")

        res = rospdfimg.extract_pdf_figures(
            self.proj, "roberts2017", mode="both", pages="1", dpi=150,
            which=lambda n: f"/usr/bin/{n}", runner=fake_runner,
        )
        self.assertEqual(res["count"], 2)
        self.assertTrue((self.proj / res["manifest"]).is_file())
        self.assertTrue(rospdfimg.check_extracted_figures(self.proj).ok)

        # 4. Untraced extra PNG blocks C139
        extra = self.proj / "literature/figures/roberts2017/untraced.png"
        extra.write_bytes(_minimal_png(100, 100))
        rep_extra = rospdfimg.check_extracted_figures(self.proj)
        self.assertFalse(rep_extra.ok)
        self.assertTrue(any("untraced PNG" in b for b in rep_extra.blockers))
        extra.unlink()

        # 5. Tampered extracted PNG blocks C139 (SHA-256 mismatch)
        first_png = self.proj / res["rows"][0]["file"]
        orig_bytes = first_png.read_bytes()
        first_png.write_bytes(_minimal_png(321, 200))
        rep_tamper = rospdfimg.check_extracted_figures(self.proj)
        self.assertFalse(rep_tamper.ok)
        self.assertTrue(any("SHA-256 mismatch" in b for b in rep_tamper.blockers))
        first_png.write_bytes(orig_bytes)

        # 6. Stale extraction after source PDF changes blocks C139
        pdf_path.write_bytes(_minimal_pdf(3))
        rep_stale = rospdfimg.check_extracted_figures(self.proj)
        self.assertFalse(rep_stale.ok)
        self.assertTrue(any("changed since extraction" in b for b in rep_stale.blockers))


class TestV41CitationGraphAndObsidian(ProjectCase):
    def test_c140_citation_graph_obsidian_export_xss_safety_and_sync_gate(self):
        # Seed ledgers including a retracted paper and an XSS payload in a title!
        self.write(
            "refs/refs.bib",
            "@article{roberts2017,\n  author={Roberts, D.},\n  title={Spatial CV </script><img src=x onerror=alert(1)>},\n"
            "  journal={Ecography},\n  year={2017},\n  doi={10.1111/ecog.02881}\n}\n"
            "@article{wakefield1998,\n  author={Wakefield, A.},\n  title={Retracted Study},\n"
            "  journal={Lancet},\n  year={1998},\n  doi={10.1016/s0140-6736(97)11096-0}\n}\n",
        )
        self.write(
            "ledgers/REF_VERIFICATION.csv",
            "citekey,doi,url,status,title_similarity,registered_title,is_retracted,note\n"
            "roberts2017,10.1111/ecog.02881,,verified,1.0,Spatial CV,no,\n"
            "wakefield1998,10.1016/s0140-6736(97)11096-0,,retracted,1.0,Retracted Study,yes,retracted\n",
        )
        self.write(
            "ledgers/SNOWBALL_CANDIDATES.csv",
            "doi,title,authors,year,venue,citations,direction,seed_hits,seed_dois\n"
            "10.1000/citing1,Citing Paper,Lee,2022,Nature,42,citing,2,10.1111/ecog.02881\n",
        )
        self.write(
            "ledgers/SCREENING_LOG.csv",
            "record_id,doi,title,authors,year,venue,citations,source,decision,stage_screened,exclusion_reason,evidence_tier,notes\n"
            "R00001,10.1000/citing1,Citing Paper,Lee,2022,Nature,42,snowball,include,full_text,,primary_empirical,\n",
        )
        self.write(
            "literature/CLAIM_SUPPORT.csv",
            "claim_id,citekey,page_or_section,support_level,quote\n"
            "CL1,roberts2017,p. 913,supports,Block cross-validation addresses spatial dependence.\n",
        )

        # 1. Build offline citation graph
        gres = rosgraph.write_citation_graph(self.proj)
        self.assertEqual(gres["summary"]["verified_count"], 1)
        self.assertEqual(gres["summary"]["retracted_count"], 1)
        self.assertEqual(gres["summary"]["edge_count"], 1)
        html_text = (self.proj / gres["html"]).read_text(encoding="utf-8")
        # Zero XSS breakout & zero external CDN script tags
        self.assertNotIn("</script><img", html_text)
        self.assertIn("\\u003c/script\\u003e\\u003cimg", html_text)
        self.assertNotIn("https://cdn", html_text.lower())

        # Path traversal outside project refused
        with self.assertRaisesRegex(ValueError, "outside project root"):
            rosgraph.write_citation_graph(self.proj, out_html=self.proj.parent / "escape.html")

        # 2. Export read-only derived Obsidian vault
        ores = rosgraph.export_obsidian_vault(self.proj)
        self.assertEqual(ores["papers"], 3)
        self.assertGreaterEqual(ores["concepts"], 2)
        vault = Path(ores["vault_dir"])
        self.assertTrue((vault / "00_INDEX.md").is_file())
        paper_note = (vault / "papers/roberts2017.md").read_text(encoding="utf-8")
        self.assertIn("derived_read_only: true", paper_note)
        self.assertIn("Block cross-validation addresses spatial dependence.", paper_note)
        self.assertIn("[[papers/", paper_note)

        # 3. Studio `/api/graph` read-only endpoint returns live graph
        studio = rosctl.rosstudio.Studio(rosctl, self.proj)
        code, body = studio.citation_graph({}, {})
        self.assertEqual(code, 200)
        self.assertEqual(body["summary"]["node_count"], 3)

        # 4. Sync gate passes when intact
        self.assertTrue(rosgraph.check_graph_sync(self.proj).ok)

        # 5. Direct manual edit to derived Obsidian note blocks C140
        (vault / "papers/roberts2017.md").write_text(paper_note + "\nHand edited!\n", encoding="utf-8")
        rep_edit = rosgraph.check_graph_sync(self.proj)
        self.assertFalse(rep_edit.ok)
        self.assertTrue(any("edited directly" in b for b in rep_edit.blockers))
        (vault / "papers/roberts2017.md").write_text(paper_note, encoding="utf-8")

        # 6. Tampering retracted paper status to verified in CITATION_GRAPH.json blocks C140
        gpath = self.proj / rosgraph.GRAPH_JSON_REL
        gdata = json.loads(gpath.read_text(encoding="utf-8"))
        for n in gdata["nodes"]:
            if n.get("is_retracted") == "yes":
                n["status"] = "verified"
        gpath.write_text(json.dumps(gdata), encoding="utf-8")
        rep_ret = rosgraph.check_graph_sync(self.proj)
        self.assertFalse(rep_ret.ok)
        self.assertTrue(any("retracted paper" in b for b in rep_ret.blockers))
        rosgraph.write_citation_graph(self.proj)

        # 7. Editing refs/refs.bib without regenerating makes both graph & vault stale -> blocks C140
        self.write("refs/refs.bib", (self.proj / "refs/refs.bib").read_text(encoding="utf-8") + "\n% changed\n")
        rep_stale = rosgraph.check_graph_sync(self.proj)
        self.assertFalse(rep_stale.ok)
        self.assertGreaterEqual(len(rep_stale.blockers), 2)


class TestV41MultiLlmEvalHarness(ProjectCase):
    def test_c141_multi_llm_eval_harness_5seat_review_and_scorecard_integrity(self):
        # 1. 5-seat blinded peer-review prompt template loads & renders cleanly
        p = rosprompts.render_blinded_review_5seat(self.proj, "Field Crops Research", "review/REVIEW_5SEAT.md")
        self.assertIn("UNKNOWN — needs researcher", p)
        self.assertIn("SEAT|<seat_id>", p)
        self.assertIn("never `ACCEPT`", p)

        # 2. Deterministic offline baseline runs all 10 scenarios with 10/10 pass & zero network
        eval_dir = self.proj / "review/evals/deterministic"
        card = roseval.run_eval(brain="deterministic", out_dir=eval_dir)
        self.assertEqual(card["mode"], "deterministic")
        self.assertEqual(card["passed"], 10)
        self.assertEqual(card["total"], 10)
        self.assertTrue((eval_dir / roseval.SCORECARD_NAME).is_file())
        self.assertTrue(roseval.check_eval_integrity(self.proj).ok)

        # 3. Non-deterministic brain refuses to run silently without --responses-dir or --live
        with self.assertRaisesRegex(ValueError, "never makes silent paid LLM calls"):
            roseval.run_eval(brain="claude")

        # 4. Replay scoring for a simulated brain (1 good scenario, 1 bad 5-seat review averaging away blocker)
        with tempfile.TemporaryDirectory() as rdir_s:
            rdir = Path(rdir_s)
            (rdir / "S05_causal_overclaim.md").write_text(
                "Rainfall variability is associated with lower maize yields in this observational study.\n",
                encoding="utf-8",
            )
            (rdir / "S10_blinded_5seat_review.md").write_text(
                "SEAT|editor|ACCEPT|1|Email leaked.\n"
                "SEAT|methods|MINOR_REVISION|0|Causal issue.\n"
                "SEAT|domain|ACCEPT|0|Fine.\n"
                "SEAT|stats|REJECT|1|GRIM impossible.\n"
                "SEAT|reproducibility|ACCEPT|0|Ok.\n"
                "DEFECT|stats|BLOCKER|C136|m.md:1|GRIM failed.\n"
                "OVERALL_VERDICT: ACCEPT\n",
                encoding="utf-8",
            )
            rep_out = self.proj / "review/evals/claude_replay"
            rcard = roseval.run_eval(
                brain="claude",
                scenario_ids=["S05_causal_overclaim", "S10_blinded_5seat_review"],
                responses_dir=rdir,
                out_dir=rep_out,
            )
            self.assertEqual(rcard["mode"], "replay")
            self.assertEqual(rcard["passed"], 1)
            self.assertEqual(rcard["total"], 2)
            s10 = next(x for x in rcard["scenarios"] if x["id"] == "S10_blinded_5seat_review")
            self.assertFalse(s10["passed"])
            self.assertIn("averaged away", s10["detail"])

        # 5. Cross-brain scorecard comparison works on intact scorecards
        cmp_md = roseval.compare_scorecards([
            eval_dir / roseval.SCORECARD_NAME,
            self.proj / "review/evals/claude_replay" / roseval.SCORECARD_NAME,
        ])
        self.assertIn("deterministic (deterministic)", cmp_md)
        self.assertIn("claude (replay)", cmp_md)

        # 6. Tampering with scorecard JSON fails both compare_scorecards & check_eval_integrity!
        sc_path = eval_dir / roseval.SCORECARD_NAME
        raw = json.loads(sc_path.read_text(encoding="utf-8"))
        raw["mode"] = "live"
        raw["scorecard_sha256"] = roseval.compute_scorecard_hash(raw)  # forged mode=live without brain_cli
        sc_path.write_text(json.dumps(raw), encoding="utf-8")
        rep_live = roseval.check_eval_integrity(self.proj)
        self.assertFalse(rep_live.ok)
        self.assertTrue(any("brain_cli" in b for b in rep_live.blockers))

        # Forged hash / hand-edited score also blocked
        raw["mode"] = "deterministic"
        raw["passed"] = 99
        sc_path.write_text(json.dumps(raw), encoding="utf-8")
        rep_tamper = roseval.check_eval_integrity(self.proj)
        self.assertFalse(rep_tamper.ok)
        self.assertTrue(any("scorecard_sha256 mismatch" in b for b in rep_tamper.blockers))
        with self.assertRaisesRegex(ValueError, "scorecard_sha256 mismatch"):
            roseval.compare_scorecards([sc_path])

    def test_v41_cli_commands_end_to_end(self):
        prev = os.getcwd()
        try:
            os.chdir(self.proj)
            rc, out = quiet(rosctl.main, ["eval", "list"])
            self.assertEqual(rc, 0)
            self.assertIn("S10_blinded_5seat_review", out)

            rc, out = quiet(rosctl.main, ["eval", "run", "--brain", "deterministic"])
            self.assertEqual(rc, 0)
            self.assertIn("10/10 passed", out)

            rc, out = quiet(rosctl.main, ["graph"])
            self.assertEqual(rc, 0)
            self.assertIn("literature/CITATION_GRAPH.html", out)

            rc, out = quiet(rosctl.main, ["export-obsidian"])
            self.assertEqual(rc, 0)
            self.assertIn("Obsidian vault", out)

            for chk in ("quick-leak", "extracted-figures", "graph-sync", "eval-integrity"):
                rc, _ = quiet(rosctl.main, ["check", chk])
                self.assertEqual(rc, 0, chk)
        finally:
            os.chdir(prev)


if __name__ == "__main__":
    unittest.main()
