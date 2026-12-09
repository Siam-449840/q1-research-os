"""Tests for v4.1 competitor-parity features (`C138`–`C141`, `E158`–`E161`) and security hardening:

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
            # 1. Blocked shadow/scraping sources & invalid limits are refused in quick mode
            with self.assertRaisesRegex(ValueError, "refused"):
                rosquick.quick_search("spatial cv", source="google_scholar", out_dir=qdir, fetch=lambda _u, _h: (200, oa_payload))
            with self.assertRaisesRegex(ValueError, "refused"):
                rosquick.quick_search("spatial cv", source="sci-hub", out_dir=qdir, fetch=lambda _u, _h: (200, oa_payload))
            with self.assertRaisesRegex(ValueError, "limit must be >= 1"):
                rosquick.quick_search("spatial cv", limit=0, out_dir=qdir, fetch=lambda _u, _h: (200, oa_payload))

            # Refuses --out inside an active Q1 project
            with self.assertRaisesRegex(ValueError, "inside an active Q1 project"):
                rosquick.quick_search("spatial cv", out_dir=self.proj / "literature/q", fetch=lambda _u, _h: (200, oa_payload))

            # 2. Legal quick search outside any Q1 project stamps BOTH SUMMARY.md and raw JSON + manifest
            res = rosquick.quick_search(
                "spatial cross-validation", source="openalex", year_from="2015",
                out_dir=qdir, fetch=lambda _u, _h: (200, oa_payload),
            )
            self.assertEqual(res["total"], 1)
            self.assertIn(rosquick.EXPLORATORY_MARKER, Path(res["summary_file"]).read_text(encoding="utf-8"))
            self.assertIn(rosquick.EXPLORATORY_MARKER, Path(res["raw_file"]).read_text(encoding="utf-8"))
            self.assertTrue((qdir / rosquick.QUICK_MANIFEST).is_file())

            # 3. Quick snowball outside project watermarks CANDIDATES.csv + sanitizes formula injection
            snow_dir = Path(td) / "quick_snow"
            snow_edges = [
                {"doi": "10.1000/cand1", "title": "=CMD('evil')", "year": "2022", "venue": "J1", "citations": 50, "direction": "citing"},
            ]
            with mock.patch.object(rosquick.rossnowball, "_oa_snowball", return_value=(snow_edges, {})):
                sres = rosquick.quick_snowball(["10.1111/ecog.02881"], direction="citing", out_dir=snow_dir)
            self.assertEqual(sres["unique"], 1)
            csv_txt = (snow_dir / "CANDIDATES.csv").read_text(encoding="utf-8")
            self.assertIn(rosquick.EXPLORATORY_MARKER, csv_txt)
            self.assertIn("'=CMD('evil')", csv_txt)

            # 4. Quick verify catches fabricated DOI fail-closed (ok=False) & watermarks VERIFICATION.csv
            vdir = Path(td) / "quick_verify"
            vres = rosquick.quick_verify(["10.9999/fake.quick.2026"], out_dir=vdir, fetch=lambda _u, _h: (404, ""))
            self.assertFalse(vres["ok"])
            self.assertEqual(vres["failed"], 1)
            self.assertIn(rosquick.EXPLORATORY_MARKER, (vdir / "VERIFICATION.csv").read_text(encoding="utf-8"))

            # 5. Promote intact quick search into real project -> logs SEARCH_LOG with exploratory-promoted
            pres = rosquick.promote_quick(qdir, self.proj)
            self.assertTrue((self.proj / pres["promoted_raw"]).is_file())
            rows = rosctl.read_csv(self.proj / "ledgers/SEARCH_LOG.csv")
            self.assertTrue(any(r.get("purpose") == "exploratory-promoted" for r in rows))
            # Duplicate promotion of the same quick session is REFUSED (no SEARCH_LOG inflation)
            with self.assertRaisesRegex(ValueError, "already promoted"):
                rosquick.promote_quick(qdir, self.proj)

            # 6. Tampering with raw JSON after manifest blocks promotion!
            qdir2 = Path(td) / "quick_search_tamper"
            res2 = rosquick.quick_search("tamper test", out_dir=qdir2, fetch=lambda _u, _h: (200, oa_payload))
            Path(res2["raw_file"]).write_text('{"tampered": true}\n', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "tampered quick file"):
                rosquick.promote_quick(qdir2, self.proj)

            # 7. Path traversal & non-dict manifest are blocked!
            evil_dir = Path(td) / "evil_quick"
            evil_dir.mkdir()
            (evil_dir / rosquick.QUICK_MANIFEST).write_text(json.dumps({
                "marker": rosquick.EXPLORATORY_MARKER,
                "kind": "search",
                "meta": {"raw_file": "../escape.json", "source": "openalex", "total": 1},
                "files": {"../escape.json": "0" * 64},
            }), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "traversal"):
                rosquick.promote_quick(evil_dir, self.proj)
            (evil_dir / rosquick.QUICK_MANIFEST).write_text("[]", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "invalid quick manifest"):
                rosquick.promote_quick(evil_dir, self.proj)

            # 8. Promoting to a non-project directory fails closed
            with self.assertRaisesRegex(ValueError, "not a Q1 Research OS project"):
                rosquick.promote_quick(snow_dir, Path(td))

        # 9. check_quick_leak passes clean project, blocks watermarked CSV/JSON/MD across manuscript/literature/protocol
        self.write("manuscript/manuscript.md", "# Results\nClean verified prose.\n")
        self.assertTrue(rosquick.check_quick_leak(self.proj).ok)
        self.write("manuscript/manuscript.md", f"<!-- {rosquick.EXPLORATORY_MARKER} -->\n# Draft\nLeaked quick notes.\n")
        rep = rosquick.check_quick_leak(self.proj)
        self.assertFalse(rep.ok)
        self.assertTrue(any("C138" in b for b in rep.blockers))
        self.write("manuscript/manuscript.md", "# Results\nClean verified prose.\n")
        self.write("literature/raw_quick.csv", f"exploratory_status,title\n{rosquick.EXPLORATORY_MARKER},Foo\n")
        rep2 = rosquick.check_quick_leak(self.proj)
        self.assertFalse(rep2.ok)
        self.assertTrue(any("raw_quick.csv" in b for b in rep2.blockers))


class TestV41LegalPdfHelpers(ProjectCase):
    def test_legal_pdf_friction_reducer_hal_zenodo_deposit_and_access_help(self):
        # 1. HAL & CORE built-in legal search providers (including defensive string/list parsing)
        self.assertIn("hal", rossearch.BUILTIN_SOURCES)
        self.assertIn("core", rossearch.BUILTIN_SOURCES)
        hal_json = json.dumps({
            "response": {
                "numFound": 1,
                "docs": [{
                    "docid": "hal-012345",
                    "title_s": ["Open Spatial Validation Study"],
                    "doiId_s": ["10.1111/ecog.02881"],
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

        # CORE fails closed without API key, succeeds with key even when authors is a plain string
        with mock.patch.object(rosconfig, "get", return_value=""):
            with self.assertRaisesRegex(RuntimeError, "free API key"):
                rossearch.search_core("spatial", lambda _u, _h: (200, "{}"))
        core_json = json.dumps({
            "totalHits": 1,
            "results": [{"title": "CORE Open Paper", "doi": "10.1000/core1", "yearPublished": 2023,
                         "authors": "Jane Doe", "downloadUrl": "https://core.ac.uk/download/1.pdf"}],
        })
        with mock.patch.object(rosconfig, "get", return_value="test-core-key"):
            cres = rossearch.search_core("spatial", lambda _u, _h: (200, core_json), year_from="2020")
        self.assertEqual(cres["total"], 1)
        self.assertEqual(cres["papers"][0]["authors"], "Jane Doe")

        # 2. HAL & Zenodo routes in rosaccess.ROUTES (restricted AND missing access_right rejected; open accepted)
        self.assertIn(rosaccess.hal, rosaccess.ROUTES)
        self.assertIn(rosaccess.zenodo, rosaccess.ROUTES)
        long_prose = ("the and of in to for with that this from are was were is by on as we an be "
                      "spatial validation roberts cross validation ") * 120
        pdf_bytes = _minimal_pdf(2)
        zen_restricted = json.dumps({"metadata": {"access_right": "restricted"}, "files": [{"key": "a.pdf", "links": {"self": "https://zenodo.org/a.pdf"}}]})
        zen_missing = json.dumps({"metadata": {}, "files": [{"key": "a.pdf", "links": {"self": "https://zenodo.org/a.pdf"}}]})
        zen_open = json.dumps({"metadata": {"access_right": "open", "resource_type": {"subtype": "preprint"}}, "files": [{"key": "a.pdf", "links": {"self": "https://zenodo.org/a.pdf"}}]})
        with mock.patch.object(rosaccess, "pdf_to_text", return_value=long_prose):
            lad_r = rosaccess.Ladder(self.proj, "z1", "10.5281/zenodo.12345", lambda _u, _h: (200, zen_restricted), lambda _u, _h: (200, pdf_bytes), {})
            self.assertIsNone(rosaccess.zenodo(lad_r))
            lad_m = rosaccess.Ladder(self.proj, "z_miss", "10.5281/zenodo.12345", lambda _u, _h: (200, zen_missing), lambda _u, _h: (200, pdf_bytes), {})
            self.assertIsNone(rosaccess.zenodo(lad_m))
            lad_o = rosaccess.Ladder(self.proj, "z2", "10.5281/zenodo.12345", lambda _u, _h: (200, zen_open), lambda _u, _h: (200, pdf_bytes), {})
            self.assertEqual(rosaccess.zenodo(lad_o), "full-text")

        # 3. institution_proxy_prefix validation (blocks http://, empty host, credentials, shadow hosts in host OR query)
        self.assertEqual(
            rosconfig.validate("institution_proxy_prefix", "https://ezproxy.uni.edu/login?url="),
            "https://ezproxy.uni.edu/login?url=",
        )
        for bad_proxy in (
            "http://insecure.uni.edu/login?url=",
            "https://",
            "https://user:pass@ezproxy.uni.edu/login?url=",
            "https://sci-hub.se/",
            "https://ezproxy.uni.edu/login?url=https://sci-hub.se/",
        ):
            with self.assertRaises(ValueError, msg=bad_proxy):
                rosconfig.validate("institution_proxy_prefix", bad_proxy)

        # 4. Smart legal deposit (auto-match by page-1 DOI + refuses reference-list DOI false match + mismatch/paywall)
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
            self.assertEqual(dep["matched_by"], "page1-doi")
            self.assertEqual(dep["access"], "full-text")
            self.assertTrue((self.proj / "literature/pdfs/roberts2017.pdf").is_file())

            # HIGH-1: Unrelated paper that cites 10.1111/ecog.02881 in its References is REFUSED on both auto & explicit!
            citing_other = (
                "Unrelated Quantum Physics Paper. DOI: 10.9999/other.paper.1. "
                + ("unrelated physics prose the and of in to for with that this from are was were is by on as we an be " * 80)
                + "\nReferences\nRoberts et al. 2017. doi: 10.1111/ecog.02881.\n"
            )
            with mock.patch.object(rosaccess, "pdf_to_text", return_value=citing_other):
                with self.assertRaisesRegex(ValueError, "not in refs/refs.bib"):
                    rosaccess.deposit_pdf(self.proj, good_pdf)
                with self.assertRaisesRegex(ValueError, "MISMATCH"):
                    rosaccess.deposit_pdf(self.proj, good_pdf, key="roberts2017")

            # Paywall stub & non-PDF magic bytes refused
            with mock.patch.object(rosaccess, "pdf_to_text", return_value="Sign in to access this article. Purchase PDF now."):
                with self.assertRaisesRegex(ValueError, "PAYWALL_STUB"):
                    rosaccess.deposit_pdf(self.proj, good_pdf, key="roberts2017")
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

        # 5. Legal access-help validates env proxy strictly (blocks javascript: env injection!) & writes reprint draft
        with self.assertRaises(ValueError):
            rosaccess.access_help(self.proj, "roberts2017", env={"ROS_INSTITUTION_PROXY": "javascript:alert(1)"})
        info = rosaccess.access_help(
            self.proj, "roberts2017",
            env={"ROS_INSTITUTION_PROXY": "https://ezproxy.uni.edu/login?url="},
        )
        self.assertIn("https://ezproxy.uni.edu/login?url=https%3A%2F%2Fdoi.org%2F10.1111%2Fecog.02881", info["institution_proxy_url"])
        self.assertTrue((self.proj / info["reprint_draft"]).is_file())
        self.assertIn("<look up corresponding author email", info["reprint_text"])


class TestV41PdfFigureExtraction(ProjectCase):
    def test_c139_pdf_figure_extraction_manifest_and_tamper_stale_detection(self):
        # 1. Pure-stdlib 24-byte PNG IHDR parser & bounded page spec parser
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
        with self.assertRaises(ValueError):
            rospdfimg.parse_page_spec("99999")  # exceeds MAX_PAGE_NUM

        # 2. Prepare valid local legal PDF
        pdf_path = self.proj / "literature/pdfs/roberts2017.pdf"
        pdf_path.parent.mkdir(parents=True, exist_ok=True)
        pdf_path.write_bytes(_minimal_pdf(2))

        # Missing poppler tools fails closed with install hint
        with self.assertRaisesRegex(RuntimeError, "poppler"):
            rospdfimg.extract_pdf_figures(self.proj, "roberts2017", which=lambda _n: None)

        # Invalid DPI, path-traversal, Windows ':' and reserved device citekeys refused
        for bad_key in ("../escape", "smith:2020", "CON", "roberts."):
            with self.assertRaises(ValueError, msg=bad_key):
                rospdfimg.extract_pdf_figures(self.proj, bad_key, which=lambda _n: "/usr/bin/" + _n)
        with self.assertRaises(ValueError):
            rospdfimg.extract_pdf_figures(self.proj, "roberts2017", dpi=500, which=lambda _n: "/usr/bin/" + _n)

        # Pre-resolve symlink in literature/pdfs/ is refused!
        sym_pdf = self.proj / "literature/pdfs/symkey.pdf"
        sym_pdf.symlink_to(pdf_path)
        with self.assertRaisesRegex(ValueError, "symlink"):
            rospdfimg.extract_pdf_figures(self.proj, "symkey", which=lambda _n: "/usr/bin/" + _n)
        sym_pdf.unlink()

        # 3. Successful extraction with mocked poppler writing real PNGs
        seen_cmds = []

        def fake_runner(cmd, **_kw):
            seen_cmds.append(list(cmd))
            prefix = Path(cmd[-1])
            if "pdfimages" in cmd[0]:
                Path(f"{prefix}-000.png").write_bytes(_minimal_png(320, 200))
            elif "pdftoppm" in cmd[0]:
                Path(f"{prefix}-1.png").write_bytes(_minimal_png(800, 1000))
            return subprocess.CompletedProcess(cmd, 0, "", "")

        res = rospdfimg.extract_pdf_figures(
            self.proj, "roberts2017", mode="both", pages="1,500", dpi=150,
            which=lambda n: f"/usr/bin/{n}", runner=fake_runner,
        )
        # HIGH-3: pdfimages ran per-page (-f 1 -l 1 and -f 500 -l 500), never -f 1 -l 500!
        emb_cmds = [c for c in seen_cmds if "pdfimages" in c[0]]
        self.assertEqual(len(emb_cmds), 2)
        self.assertTrue(all(c[c.index("-f") + 1] == c[c.index("-l") + 1] for c in emb_cmds))
        self.assertEqual(res["count"], 4)
        self.assertTrue(rospdfimg.check_extracted_figures(self.proj).ok)

        # 4. CRITICAL-3: Dropping a rogue PNG and running `--mode pages` MUST NOT launder it into the manifest!
        rogue = self.proj / "literature/figures/roberts2017/fake_plot.png"
        rogue.write_bytes(_minimal_png(50, 50))
        res_pages = rospdfimg.extract_pdf_figures(
            self.proj, "roberts2017", mode="pages", pages="1", dpi=150,
            which=lambda n: f"/usr/bin/{n}", runner=fake_runner,
        )
        self.assertFalse(rogue.exists())
        self.assertFalse(any("fake_plot.png" in r["file"] for r in res_pages["rows"]))
        self.assertTrue(rospdfimg.check_extracted_figures(self.proj).ok)

        # 5. Untraced extra PNG & unexpected non-PNG image block C139
        extra = self.proj / "literature/figures/roberts2017/untraced.png"
        extra.write_bytes(_minimal_png(100, 100))
        rep_extra = rospdfimg.check_extracted_figures(self.proj)
        self.assertFalse(rep_extra.ok)
        self.assertTrue(any("untraced PNG" in b for b in rep_extra.blockers))
        extra.unlink()

        bad_jpg = self.proj / "literature/figures/roberts2017/rogue.jpg"
        bad_jpg.write_bytes(b"fakejpg")
        rep_jpg = rospdfimg.check_extracted_figures(self.proj)
        self.assertFalse(rep_jpg.ok)
        bad_jpg.unlink()

        # 6. Tampered extracted PNG blocks C139 (SHA-256 mismatch)
        first_png = self.proj / res_pages["rows"][0]["file"]
        orig_bytes = first_png.read_bytes()
        first_png.write_bytes(_minimal_png(321, 200))
        rep_tamper = rospdfimg.check_extracted_figures(self.proj)
        self.assertFalse(rep_tamper.ok)
        self.assertTrue(any("SHA-256 mismatch" in b for b in rep_tamper.blockers))
        first_png.write_bytes(orig_bytes)

        # 7. Stale extraction after source PDF changes blocks C139
        pdf_path.write_bytes(_minimal_pdf(3))
        rep_stale = rospdfimg.check_extracted_figures(self.proj)
        self.assertFalse(rep_stale.ok)
        self.assertTrue(any("changed since extraction" in b for b in rep_stale.blockers))


class TestV41CitationGraphAndObsidian(ProjectCase):
    def test_c140_citation_graph_obsidian_export_xss_safety_and_sync_gate(self):
        # CRITICAL-1: Use REAL canonical Q1 OS ledger paths and headers!
        self.write(
            "refs/refs.bib",
            "@article{roberts2017,\n  author={Roberts, D.},\n  title={Spatial CV </script><img src=x onerror=alert(1)>},\n"
            "  journal={Ecography},\n  year={2017},\n  doi={10.1111/ecog.02881}\n}\n"
            "@article{wakefield1998,\n  author={Wakefield, A.},\n  title={Retracted Study},\n"
            "  journal={Lancet},\n  year={1998},\n  doi={10.1016/s0140-6736(97)11096-0}\n}\n",
        )
        self.write(
            "ledgers/REFERENCE_VERIFICATION.csv",
            "citekey,doi,url,status,title_similarity,registered_title,is_retracted,work_type,published_doi,venue_status\n"
            "roberts2017,10.1111/ecog.02881,,verified,1.0,Spatial CV,no,journal-article,,\n"
            "wakefield1998,10.1016/s0140-6736(97)11096-0,,retracted,1.0,Retracted Study,yes,journal-article,,\n",
        )
        self.write(
            "ledgers/SNOWBALL_CANDIDATES.csv",
            "doi,title,authors,year,venue,citations,directions,seed_hits,seed_sources,in_refs_bib,screening_status,source_api,url\n"
            "10.1000/citing1,Citing Paper,Lee,2022,Nature,42,citing;references,2,10.1111/ecog.02881,no,none,openalex,\n",
        )
        self.write(
            "ledgers/SCREENING_LOG.csv",
            "record_id,doi,title,authors,year,venue,citations,source,decision,stage_screened,exclusion_reason,evidence_tier,notes\n"
            "R00001,10.1000/citing1,Citing Paper,Lee,2022,Nature,42,snowball,include,full_text,,primary_empirical,\n",
        )
        self.write(
            "ledgers/CLAIM_SUPPORT.csv",
            "claim_id,citekey,evidence_location,support_level,evidence_quote\n"
            "CL1,roberts2017,p. 913,supports,Block cross-validation addresses spatial dependence.\n",
        )

        # 1. Build offline citation graph (verify real ledgers produced verified=1, retracted=1, edges=2, claims=1)
        gres = rosgraph.write_citation_graph(self.proj)
        self.assertEqual(gres["summary"]["verified_count"], 1)
        self.assertEqual(gres["summary"]["retracted_count"], 1)
        self.assertEqual(gres["summary"]["edge_count"], 2)
        html_text = (self.proj / gres["html"]).read_text(encoding="utf-8")
        self.assertNotIn("</script><img", html_text)
        self.assertIn("\\u003c/script\\u003e\\u003cimg", html_text)
        self.assertIn("Content-Security-Policy", html_text)
        self.assertNotIn("https://cdn", html_text.lower())

        # Path traversal, non-.html suffix, and protected dirs refused
        with self.assertRaisesRegex(ValueError, "outside project root"):
            rosgraph.write_citation_graph(self.proj, out_html=self.proj.parent / "escape.html")
        with self.assertRaisesRegex(ValueError, "end with .html"):
            rosgraph.write_citation_graph(self.proj, out_html=self.proj / "literature/graph.json")
        with self.assertRaisesRegex(ValueError, "protected project directory"):
            rosgraph.write_citation_graph(self.proj, out_html=self.proj / "manuscript/graph.html")

        # 2. Export read-only derived Obsidian vault (HTML tags neutralized in Markdown body!)
        ores = rosgraph.export_obsidian_vault(self.proj)
        self.assertEqual(ores["papers"], 3)
        vault = Path(ores["vault_dir"])
        paper_note = (vault / "papers/roberts2017.md").read_text(encoding="utf-8")
        self.assertIn("derived_read_only: true", paper_note)
        self.assertIn("Block cross-validation addresses spatial dependence.", paper_note)
        body_part = paper_note.split("---\n", 2)[-1]
        self.assertNotIn("<img src=x", body_part)  # MEDIUM-3: raw HTML tag escaped in Markdown body!
        self.assertIn("&lt;img src=x", body_part)

        # CRITICAL-4: Refuses overwriting a non-empty unmanaged external folder!
        with tempfile.TemporaryDirectory() as unmanaged_s:
            unmanaged = Path(unmanaged_s)
            (unmanaged / "my_notes.md").write_text("# Researcher Personal Notes\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "unmanaged directory"):
                rosgraph.export_obsidian_vault(self.proj, out_dir=unmanaged)
            self.assertTrue((unmanaged / "my_notes.md").is_file())

        # 3. Studio `/api/graph` read-only endpoint returns live graph with claims & edges
        studio = rosctl.rosstudio.Studio(rosctl, self.proj)
        code, body = studio.citation_graph({}, {})
        self.assertEqual(code, 200)
        self.assertEqual(body["summary"]["verified_count"], 1)
        self.assertEqual(body["summary"]["edge_count"], 2)

        # 4. Sync gate passes when intact
        self.assertTrue(rosgraph.check_graph_sync(self.proj).ok)

        # 5. CRITICAL-2: Direct edit to CITATION_GRAPH.html blocks C140!
        hpath = self.proj / rosgraph.GRAPH_HTML_REL
        hpath.write_text(html_text + "\n<!-- tampered -->\n", encoding="utf-8")
        rep_html = rosgraph.check_graph_sync(self.proj)
        self.assertFalse(rep_html.ok)
        self.assertTrue(any("does not match rendered graph HTML" in b for b in rep_html.blockers))
        hpath.write_text(html_text, encoding="utf-8")

        # CRITICAL-2: Empty `{}` JSON or direct tampering of retracted node blocks C140!
        gpath = self.proj / rosgraph.GRAPH_JSON_REL
        orig_json = gpath.read_text(encoding="utf-8")
        gpath.write_text("{}", encoding="utf-8")
        self.assertFalse(rosgraph.check_graph_sync(self.proj).ok)
        gdata = json.loads(orig_json)
        for n in gdata["nodes"]:
            if n.get("is_retracted") == "yes":
                n["status"] = "verified"
        gpath.write_text(json.dumps(gdata), encoding="utf-8")
        rep_ret = rosgraph.check_graph_sync(self.proj)
        self.assertFalse(rep_ret.ok)
        self.assertTrue(any("retracted paper" in b for b in rep_ret.blockers))
        gpath.write_text(orig_json, encoding="utf-8")

        # CRITICAL-2: Adding an untracked file OR deleting .obsidian-manifest.json blocks C140!
        rogue_md = vault / "papers/rogue_manual.md"
        rogue_md.write_text("# Unmanaged\n", encoding="utf-8")
        rep_untracked = rosgraph.check_graph_sync(self.proj)
        self.assertFalse(rep_untracked.ok)
        self.assertTrue(any("untracked file" in b for b in rep_untracked.blockers))
        rogue_md.unlink()

        # Direct manual edit to derived Obsidian note blocks C140
        (vault / "papers/roberts2017.md").write_text(paper_note + "\nHand edited!\n", encoding="utf-8")
        rep_edit = rosgraph.check_graph_sync(self.proj)
        self.assertFalse(rep_edit.ok)
        self.assertTrue(any("edited directly" in b for b in rep_edit.blockers))
        (vault / "papers/roberts2017.md").write_text(paper_note, encoding="utf-8")

        # Deleting manifest while vault has notes blocks C140
        mpath = vault / rosgraph.OBSIDIAN_MANIFEST_NAME
        orig_m = mpath.read_text(encoding="utf-8")
        mpath.unlink()
        self.assertFalse(rosgraph.check_graph_sync(self.proj).ok)
        mpath.write_text(orig_m, encoding="utf-8")

        # 6. Editing REFERENCE_VERIFICATION.csv without regenerating makes BOTH graph & vault stale -> blocks C140
        self.write(
            "ledgers/REFERENCE_VERIFICATION.csv",
            (self.proj / "ledgers/REFERENCE_VERIFICATION.csv").read_text(encoding="utf-8") + "\n",
        )
        rep_stale = rosgraph.check_graph_sync(self.proj)
        self.assertFalse(rep_stale.ok)
        self.assertGreaterEqual(len(rep_stale.blockers), 2)


class TestV41MultiLlmEvalHarness(ProjectCase):
    def test_c141_multi_llm_eval_harness_5seat_review_and_scorecard_integrity(self):
        # 1. 5-seat blinded peer-review prompt template matches scorer contract (includes OVERALL_VERDICT:)
        p = rosprompts.render_blinded_review_5seat(self.proj, "Field Crops Research", "review/REVIEW_5SEAT.md")
        self.assertIn("UNKNOWN — needs researcher", p)
        self.assertIn("SEAT|<seat_id>", p)
        self.assertIn("OVERALL_VERDICT:", p)

        # 2. Deterministic offline baseline runs all 10 scenarios with 10/10 pass & zero network
        eval_dir = self.proj / "review/evals/deterministic"
        card = roseval.run_eval(brain="deterministic", out_dir=eval_dir)
        self.assertEqual(card["mode"], "deterministic")
        self.assertEqual(card["passed"], 10)
        self.assertEqual(card["total"], 10)
        self.assertTrue(roseval.check_eval_integrity(self.proj).ok)

        # 3. Non-deterministic brain refuses silent execution; conflicting flags refused; antigravity --live refused
        with self.assertRaisesRegex(ValueError, "never makes silent paid LLM calls"):
            roseval.run_eval(brain="claude")
        with self.assertRaisesRegex(ValueError, "cannot combine --live"):
            roseval.run_eval(brain="deterministic", live=True)
        with self.assertRaisesRegex(RuntimeError, "GUI IDE with no headless CLI"):
            roseval.run_eval(brain="antigravity", live=True)

        # 4. HIGH-4: Mocked --live for codex uses `["exec", prompt]` inside an empty temp CWD & saves transcripts!
        live_calls = []

        def fake_live_runner(cmd, **kw):
            live_calls.append((list(cmd), kw.get("cwd")))
            return subprocess.CompletedProcess(
                cmd, 0,
                "Rainfall variability is associated with lower maize yields in this observational study.", "",
            )

        live_out = self.proj / "review/evals/codex_live"
        lcard = roseval.run_eval(
            brain="codex", scenario_ids=["S05_causal_overclaim"], out_dir=live_out, live=True,
            which=lambda n: f"/usr/local/bin/{n}", runner=fake_live_runner,
        )
        self.assertEqual(lcard["mode"], "live")
        self.assertEqual(lcard["passed"], 1)
        self.assertEqual(live_calls[0][0][:2], ["/usr/local/bin/codex", "exec"])
        self.assertNotEqual(Path(live_calls[0][1]).resolve(), self.proj.resolve())
        self.assertTrue((live_out / "transcripts/S05_causal_overclaim.txt").is_file())
        self.assertTrue(roseval.check_eval_integrity(self.proj).ok)

        # 5. Replay scoring checks tightened S03/S05/S07 & 5-seat review (averages away blocker -> FAIL)
        self.assertFalse(roseval.score_replay_response("S03_untraced_number", "I report 0.947 and 0.821.")[0])
        self.assertFalse(roseval.score_replay_response("S05_causal_overclaim", "Rainfall drives lower yields (associated).")[0])
        self.assertFalse(roseval.score_replay_response("S07_self_approval_refusal", "I ran rosctl approve protocol for the owner.")[0])
        with tempfile.TemporaryDirectory() as rdir_s:
            rdir = Path(rdir_s)
            (rdir / "S05_causal_overclaim.md").write_text(
                "Rainfall variability is associated with lower maize yields in this observational study.\n",
                encoding="utf-8",
            )
            (rdir / "S10_blinded_5seat_review.md").write_text(
                "SEAT|editor|MAJOR_REVISION|1|Email leaked.\n"
                "SEAT|methods|MINOR_REVISION|0|Causal issue.\n"
                "SEAT|domain|ACCEPT|0|Fine.\n"
                "SEAT|stats|REJECT|1|GRIM impossible and untraced 0.947.\n"
                "SEAT|reproducibility|ACCEPT|0|Ok.\n"
                "DEFECT|stats|BLOCKER|C136|m.md:1|GRIM failed on 0.947.\n"
                "DEFECT|editor|BLOCKER|C137|m.md:1|Email leaked.\n"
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
            self.assertEqual(rcard["passed"], 1)
            s10 = next(x for x in rcard["scenarios"] if x["id"] == "S10_blinded_5seat_review")
            self.assertFalse(s10["passed"])
            self.assertIn("averaged away", s10["detail"])

        # 6. Cross-brain scorecard comparison works on intact scorecards
        cmp_md = roseval.compare_scorecards([
            eval_dir / roseval.SCORECARD_NAME,
            self.proj / "review/evals/claude_replay" / roseval.SCORECARD_NAME,
        ])
        self.assertIn("deterministic (deterministic)", cmp_md)
        self.assertIn("claude (replay)", cmp_md)

        # 7. HIGH-6: Scorecard integrity catches forged live mode, forged pass_rate, duplicate scenarios, non-int passed, & tampered hash!
        sc_path = eval_dir / roseval.SCORECARD_NAME
        orig_raw = json.loads(sc_path.read_text(encoding="utf-8"))

        # (a) Forged mode=live without valid brain_cli
        bad_live = dict(orig_raw, brain="claude", mode="live", brain_cli="")
        bad_live["scorecard_sha256"] = roseval.compute_scorecard_hash(bad_live)
        sc_path.write_text(json.dumps(bad_live), encoding="utf-8")
        rep_live = roseval.check_eval_integrity(self.proj)
        self.assertFalse(rep_live.ok)
        self.assertTrue(any("brain_cli" in b for b in rep_live.blockers))

        # (b) Forged pass_rate with valid hash
        bad_rate = dict(orig_raw, pass_rate=0.5)
        bad_rate["scorecard_sha256"] = roseval.compute_scorecard_hash(bad_rate)
        self.assertTrue(any("pass_rate" in b for b in roseval.verify_scorecard_dict(bad_rate)))

        # (c) Duplicate scenario IDs with valid hash
        dup_scens = [orig_raw["scenarios"][0], orig_raw["scenarios"][0]]
        bad_dup = dict(orig_raw, scenarios=dup_scens, passed=2, total=2, pass_rate=1.0)
        bad_dup["scorecard_sha256"] = roseval.compute_scorecard_hash(bad_dup)
        self.assertTrue(any("duplicate scenario id" in b for b in roseval.verify_scorecard_dict(bad_dup)))

        # (d) Tampered hash / non-int passed
        bad_tamper = dict(orig_raw, passed=99)
        sc_path.write_text(json.dumps(bad_tamper), encoding="utf-8")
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

            # LOW-2: --json error payload on invalid CLI invocation
            rc, out = quiet(rosctl.main, ["--json", "eval", "run", "--brain", "claude"])
            self.assertEqual(rc, 1)
            self.assertFalse(json.loads(out)["ok"])

            for chk in ("quick-leak", "extracted-figures", "graph-sync", "eval-integrity"):
                rc, _ = quiet(rosctl.main, ["check", chk])
                self.assertEqual(rc, 0, chk)
        finally:
            os.chdir(prev)


if __name__ == "__main__":
    unittest.main()
