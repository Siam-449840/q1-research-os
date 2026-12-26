"""Tests for Part A.3 clean-room competitor adoptions (built-in multi-source search, snowballing,
structured screening & PRISMA [C133], hardened DOI/preprint/OpenReview verification [C134],
PDF preflight & content-mismatch guard [C135], exact-rational stats-math [C136],
double-blind residue verifier [C137], and verified-only Zotero 7 local connector)."""

from __future__ import annotations

import json
import urllib.parse
import sys
import unittest
import zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_rosctl import ProjectCase, quiet, rosctl  # noqa: E402

rosauto = rosctl.rosauto
rosrefs = rosctl.rosrefs
rosaccess = rosctl.rosaccess
rosstats = rosctl.rosstats
roslatex = rosctl.roslatex
rossearch = rosctl.rossearch
rossnowball = rosctl.rossnowball
rosscreen = rosctl.rosscreen
roszotero = rosctl.roszotero
rosstudio = rosctl.rosstudio


class TestBuiltinMultiSourceSearch(ProjectCase):
    def test_all_builtin_stdlib_providers_search_log_and_fail_closed(self):
        def fake_fetch(url, headers):
            if "api.crossref.org" in url:
                return 200, json.dumps({
                    "message": {"total-results": 2, "items": [
                        {"title": ["Crop Yield Drift"], "DOI": "10.1000/cr.1",
                         "issued": {"date-parts": [[2024]]}, "author": [{"family": "Smith"}],
                         "container-title": ["Field Crops"], "is-referenced-by-count": 7},
                    ]}
                })
            if "api.semanticscholar.org" in url:
                return 200, json.dumps({
                    "total": 1, "data": [
                        {"paperId": "p1", "title": "Spatial CV Methods", "year": 2023,
                         "authors": [{"name": "Jane Doe"}], "venue": "NeurIPS", "citationCount": 12,
                         "externalIds": {"DOI": "10.1000/s2.1"}, "url": "https://s2.example/p1"},
                    ]
                })
            if "export.arxiv.org" in url:
                return 200, (
                    '<?xml version="1.0" encoding="UTF-8"?>'
                    '<feed xmlns="http://www.w3.org/2005/Atom" xmlns:opensearch="http://a9.com/-/spec/opensearch/1.1/">'
                    '<opensearch:totalResults>1</opensearch:totalResults>'
                    '<entry><id>http://arxiv.org/abs/2401.12345v1</id><title>ArXiv Drift Study</title>'
                    '<published>2024-02-01T00:00:00Z</published><author><name>A. Author</name></author></entry></feed>'
                )
            if "esearch.fcgi" in url:
                return 200, json.dumps({"esearchresult": {"count": "1", "idlist": ["38000001"]}})
            if "esummary.fcgi" in url:
                return 200, json.dumps({
                    "result": {"38000001": {
                        "title": "PubMed Clinical Study.", "pubdate": "2024 Jan",
                        "fulljournalname": "BMJ", "authors": [{"name": "Lee K"}],
                        "articleids": [{"idtype": "doi", "value": "10.1000/pm.1"}],
                    }}
                })
            if "europepmc" in url:
                return 200, json.dumps({
                    "hitCount": 1, "resultList": {"result": [
                        {"title": "Europe PMC Paper", "doi": "10.1000/epmc.1", "pubYear": "2023",
                         "authorString": "Patel R", "journalTitle": "PLOS ONE", "citedByCount": 3}
                    ]}
                })
            if "dblp.org" in url:
                return 200, "<html><title>503 Maintenance</title><body>Busy</body></html>"
            if "dblp.uni-trier.de" in url:
                return 200, json.dumps({
                    "result": {"hits": {"@total": "1", "hit": [
                        {"info": {"title": "DBLP Failover Paper.", "year": "2024", "venue": "ICML",
                                  "doi": "10.1000/dblp.1", "authors": {"author": [{"text": "Chen L"}]}}}
                    ]}}
                })
            return 404, ""

        for src in ("crossref", "semantic_scholar", "arxiv", "pubmed", "europe_pmc", "dblp"):
            row = rosauto.run_search(self.proj, "release drift", src, "main", "2022", fake_fetch)
            self.assertEqual(row["source"], src)
            raw = json.loads((self.proj / row["raw_output"]).read_text(encoding="utf-8"))
            self.assertEqual(len(raw["papers"]), 1, src)
            if src == "dblp":
                self.assertIn("dblp.uni-trier.de", raw["host"])
            self.assertEqual("sent as (TITLE_ABS:(release drift)) AND PUB_YEAR" in row["filters"], src == "europe_pmc", row["filters"])

        # Non-Atom HTTP 200 from arXiv fails closed and logs nothing
        before = len(rosctl.read_csv(self.proj / "ledgers/SEARCH_LOG.csv"))
        with self.assertRaises(RuntimeError):
            rosauto.run_search(self.proj, "q", "arxiv", "main", "", lambda u, h: (200, "<html>Rate limit</html>"))
        # DBLP returning HTML-as-200 on all hosts must explicitly report HTML error page
        with self.assertRaises(RuntimeError) as ctx_dblp:
            rosauto.run_search(self.proj, "q", "dblp", "main", "", lambda u, h: (200, "<html><body>Busy</body></html>"))
        self.assertIn("HTML error page", str(ctx_dblp.exception))
        # Shadow libraries and Google Scholar scraping are explicitly refused
        for bad in ("sci-hub", "annas-archive", "google_scholar"):
            with self.assertRaises(ValueError):
                rosauto.run_search(self.proj, "q", bad, "main", "", fake_fetch)
        self.assertEqual(len(rosctl.read_csv(self.proj / "ledgers/SEARCH_LOG.csv")), before)


class TestSnowballing(ProjectCase):
    def test_snowball_multi_seed_cocitation_s2_fallback_and_library_annotations(self):
        self.write("refs/refs.bib", "@article{seed1,\n  title={Seed One},\n  doi={10.1000/seed.1},\n  year={2022}\n}\n"
                                    "@article{already2023,\n  title={Already Cited},\n  doi={10.1000/shared.1},\n  year={2023}\n}\n")
        self.write("ledgers/SCREENING_LOG.csv",
                   "record_id,title,doi,year,source,stage_screened,decision,exclusion_reason,evidence_tier,notes\n"
                   "R00001,Already Cited,10.1000/shared.1,2023,openalex,full_text,include,,primary_empirical,\n")

        def fake_fetch(url, headers):
            if "api.openalex.org/works/doi:10.1000/seed.1" in url:
                return 200, json.dumps({"id": "https://openalex.org/W1", "referenced_works": ["https://openalex.org/W2"]})
            if "filter=cites%3AW1" in url:
                return 200, json.dumps({"results": [
                    {"id": "https://openalex.org/W3", "doi": "https://doi.org/10.1000/shared.1",
                     "display_name": "Already Cited", "publication_year": 2023, "cited_by_count": 20},
                    {"id": "https://openalex.org/W4", "doi": "https://doi.org/10.1000/untitled.1",
                     "display_name": "", "publication_year": 2024, "cited_by_count": 2},
                ]})
            if "filter=openalex%3AW2" in url:
                return 200, json.dumps({"results": [
                    {"id": "https://openalex.org/W2", "doi": "https://doi.org/10.1000/ref.1",
                     "display_name": "Foundational Ref", "publication_year": 2019, "cited_by_count": 50},
                ]})
            if "api.openalex.org/works/doi:10.1000/seed.2" in url:
                return 404, ""  # triggers Semantic Scholar fallback
            if "api.semanticscholar.org/graph/v1/paper/DOI:10.1000/seed.2/citations" in url:
                return 200, json.dumps({"data": [
                    {"citingPaper": {"title": "Already Cited", "year": 2023, "venue": "ICSE", "citationCount": 25,
                                     "externalIds": {"DOI": "10.1000/shared.1"}}},
                ]})
            if "api.semanticscholar.org/graph/v1/paper/DOI:10.1000/seed.2/references" in url:
                return 200, json.dumps({"data": []})
            return 404, ""

        info = rossnowball.snowball_seeds(self.proj, ["@seed1", "10.1000/seed.2"], direction="both", limit=10, fetch=fake_fetch)
        self.assertEqual(info["total_unique"], 3)
        rows = {r["doi"]: r for r in rosctl.read_csv(self.proj / rossnowball.SNOWBALL_LEDGER)}
        self.assertEqual(rows["10.1000/shared.1"]["seed_hits"], "2")  # co-cited by both seeds
        self.assertEqual(list(rows), ["10.1000/shared.1", "10.1000/ref.1", "10.1000/untitled.1"])  # ranked: seed hits, then citations
        self.assertEqual(rows["10.1000/shared.1"]["in_refs_bib"], "yes")
        self.assertEqual(rows["10.1000/shared.1"]["screening_decision"], "include")
        self.assertEqual(rows["10.1000/untitled.1"]["title"], "(untitled work)")  # never crashes on blank title
        self.assertEqual(rows["10.1000/ref.1"]["in_refs_bib"], "no")
        slog = rosctl.read_csv(self.proj / "ledgers/SEARCH_LOG.csv")
        self.assertEqual(slog[-1]["purpose"], "snowball")
        self.assertTrue((self.proj / slog[-1]["raw_output"]).is_file())
        self.assertEqual(slog[-1]["source"], "openalex+semantic_scholar_snowball")

    def test_a_record_two_searches_returned_is_counted_twice_and_a_second_import_adds_nothing(self):
        paper = {"title": "Found by both searches", "doi": "10.1000/both", "year": 2020}
        for name, source, more in (("a", "openalex", "One"), ("b", "openalex", "Two"), ("s1", "snowball:openalex", "Three"), ("s2", "snowball:openalex", "Three")):
            papers = [{**paper, "source": source}, {"title": f"Only {more} has this", "doi": f"10.1000/{more}", "year": 2021, "source": source}]
            self.write(f"literature/search_raw/{name}.json", json.dumps({"total": 2, "papers": papers}))
        rosscreen = rosctl.rosscreen
        res = rosscreen.import_candidates(self.proj)
        self.assertEqual((res["added_unique"], res["added_duplicates"]), (4, 2))
        res = rosscreen.import_candidates(self.proj)
        self.assertEqual((res["added_unique"], res["added_duplicates"]), (0, 0))
        path = self.proj / rosscreen.SCREENING_LEDGER  # as an older version left it: without the second find
        rows = [r for r in rosctl.read_csv(path) if (r["decision"], r["source"]) != ("duplicate", "openalex")]
        rosscreen._write_rows(path, rows)
        res = rosscreen.import_candidates(self.proj)
        self.assertEqual((res["added_duplicates"], res["found_again"]), (1, 1))

    def test_a_citation_list_that_was_cut_off_is_said_logged_and_warned_about(self):
        works = [{"id": f"https://openalex.org/W{i}", "doi": f"https://doi.org/10.1000/c.{i}", "display_name": f"Citing {i}"} for i in range(100, 330)]

        def fake_fetch(url, headers):
            if "/works/doi:" in url:
                return 200, json.dumps({"id": "https://openalex.org/W1", "cited_by_count": 230,
                                        "referenced_works": [f"https://openalex.org/W{i}" for i in range(2, 42)]})
            q = {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlsplit(url).query).items()}
            if q.get("filter") == "cites:W1":
                size, page = int(q["per-page"]), int(q.get("page", 1))
                return 200, json.dumps({"meta": {"count": 230}, "results": works[(page - 1) * size:page * size]})
            return 200, json.dumps({"results": []})

        seed, log = "10.1000/seed(1);2-x", self.proj / "ledgers/SEARCH_LOG.csv"
        info = rossnowball.snowball_seeds(self.proj, [seed], limit=30, fetch=fake_fetch)
        self.assertEqual(info["cut"], [f"30 of 230 citing of {seed}", f"30 of 40 references of {seed}"])
        rows = rosctl.read_csv(log)
        self.assertEqual((rows[-1]["source"], rossnowball.still_cut(rows)), ("openalex_snowball", info["cut"]))
        self.assertIn("2 citation list(s) were not read to the end (30 of 230 citing", " ".join(rosctl.stage_literature(self.proj, {}).warnings))
        info = rossnowball.snowball_seeds(self.proj, [seed], direction="citing", limit=500, fetch=fake_fetch)
        self.assertEqual((info["fetched"], info["cut"]), (230, []))  # three pages
        self.assertEqual(rossnowball.still_cut(rosctl.read_csv(log)), [f"30 of 40 references of {seed}"])

    def test_semantic_scholar_says_when_there_is_more_or_no_answer(self):
        def fake_fetch(url, headers):
            return (200, json.dumps({"next": 5, "data": [{"citingPaper": {"title": "T"}}]})) if "/citations" in url else (429, "")
        _, raw = rossnowball._s2_snowball("10.1/x", "both", 5, fake_fetch)
        self.assertEqual(raw["cut"], [(1, "more", "citing"), (0, "an unknown number", "references")])


class TestScreeningAndPrisma(ProjectCase):
    def test_c133_screening_import_dedup_decisions_prisma_and_tamper_detection(self):
        self.write("literature/search_raw/01_oa.json", json.dumps({
            "source": "openalex", "total": 3, "papers": [
                {"title": "Machine Learning for Release Drift", "doi": "10.1000/a.1", "year": "2024", "source": "openalex"},
                {"title": "Machine Learning for Release Drift", "doi": "10.1000/a.1", "year": "2024", "source": "crossref"},
                # Same supplement DOI but totally different title -> MUST NOT silently merge!
                {"title": "Completely Unrelated Erratum Note", "doi": "10.1000/a.1", "year": "2024", "source": "crossref"},
                {"title": "Out of Scope Hardware Paper", "doi": "10.1000/b.2", "year": "2023", "source": "openalex"},
            ]
        }))
        res = rosscreen.import_candidates(self.proj)
        self.assertEqual(res["added_unique"], 3)
        self.assertEqual(res["added_duplicates"], 1)

        # Pending records block screening gate
        rep_pending = rosscreen.check_screening(self.proj)
        self.assertFalse(rep_pending.ok)
        self.assertTrue(any("still pending" in b for b in rep_pending.blockers))

        # Excluding without reason is refused fail-closed
        with self.assertRaises(ValueError):
            rosscreen.record_decisions(self.proj, "R00004", "exclude", "title_abstract", "")

        rosscreen.record_decisions(self.proj, "R00001", "include", "full_text", "", "primary_empirical")
        rosscreen.record_decisions(self.proj, "R00003", "exclude", "title_abstract", "wrong domain erratum")
        rosscreen.record_decisions(self.proj, "R00004", "exclude", "full_text", "hardware only")
        out_path, counts = rosscreen.write_prisma_flow(self.proj)
        self.assertEqual((counts["identified"], counts["duplicates"], counts["screened"], counts["included"]), (4, 1, 3, 1))
        self.assertTrue(rosscreen.check_screening(self.proj).ok)

        # Tampering PRISMA_FLOW.md counts is caught fail-closed
        tampered = out_path.read_text(encoding="utf-8").replace("| Studies included | 1 |", "| Studies included | 99 |")
        out_path.write_text(tampered, encoding="utf-8")
        rep_tamper = rosscreen.check_screening(self.proj)
        self.assertFalse(rep_tamper.ok)
        self.assertTrue(any("disagrees with" in b for b in rep_tamper.blockers))


class TestHardenedCitationVerification(ProjectCase):
    def test_c134_balanced_doi_dual_retraction_preprint_upgrade_and_openreview_gate(self):
        # 1. Balanced inner and trailing parentheses in DOIs are preserved while unbalanced outer prose parens strip
        dois = rosctl.extract_dois(
            "See (doi:10.1016/0022-1694(93)90119-t), (10.1000/spec(2024)) and [link](https://doi.org/10.1111/ecog.02881)."
        )
        self.assertEqual(dois, ["10.1016/0022-1694(93)90119-t", "10.1000/spec(2024)", "10.1111/ecog.02881"])

        # 2. Crossref-only retraction caught even if OpenAlex is_retracted=False
        def cr_retract_fetch(url, headers):
            if "doi.org/" in url:
                return 200, json.dumps({
                    "title": "Retracted Study", "issued": {"date-parts": [[2022]]},
                    "author": [{"family": "Doe"}], "type": "journal-article",
                    "update-to": [{"type": "retraction", "label": "Retraction"}],
                })
            if "api.openalex.org" in url:
                return 200, json.dumps({"is_retracted": False})
            return 404, ""
        row_ret = rosrefs.verify_doi("doe2022", {"doi": "10.1000/ret.1", "title": "Retracted Study", "year": "2022", "author": "Doe, J."}, cr_retract_fetch)
        self.assertEqual(row_ret["status"], "retracted")
        self.assertEqual(row_ret["is_retracted"], "yes")

        # 3. Preprint superseded by peer-reviewed published DOI blocks via preprint_superseded
        def preprint_up_fetch(url, headers):
            if "doi.org/" in url:
                return 200, json.dumps({
                    "title": "Drift Analysis", "issued": {"date-parts": [[2023]]},
                    "author": [{"family": "Lin"}], "type": "posted-content", "publisher": "arXiv",
                    "relation": {"is-preprint-of": [{"id-type": "doi", "id": "10.1145/3600001"}]},
                })
            if "api.openalex.org" in url:
                return 200, json.dumps({"is_retracted": False})
            return 404, ""
        row_pre = rosrefs.verify_doi("lin2023", {"doi": "10.48550/arxiv.2301.00001", "title": "Drift Analysis", "year": "2023", "author": "Lin, A."}, preprint_up_fetch)
        self.assertEqual(row_pre["status"], "preprint_superseded")
        self.assertEqual(row_pre["published_doi"], "10.1145/3600001")

        # 4. Rejected/withdrawn OpenReview paper cited as accepted ICLR proceedings blocks (both URL-only and DOI+URL)
        def openreview_fetch(url, headers):
            if "api2.openreview.net" in url:
                return 200, json.dumps({"notes": [{"content": {"venue": {"value": "Withdrawn from ICLR 2025"}}}]})
            if "doi.org/" in url:
                return 200, json.dumps({
                    "title": "Ghost Paper", "issued": {"date-parts": [[2025]]},
                    "author": [{"family": "Ghost"}], "type": "posted-content", "publisher": "arXiv",
                })
            if "api.openalex.org" in url:
                return 200, json.dumps({"is_retracted": False})
            return 200, ""
        row_or = rosrefs.verify_url(
            "ghost2025",
            {"url": "https://openreview.net/forum?id=abc123XYZ", "booktitle": "ICLR 2025", "year": "2025"},
            openreview_fetch,
        )
        self.assertEqual(row_or["status"], "openreview_not_accepted")
        row_or_doi = rosrefs.verify_doi(
            "ghostdoi2025",
            {"doi": "10.48550/arxiv.2501.00001", "title": "Ghost Paper", "author": "Ghost, A.",
             "url": "https://openreview.net/forum?id=abc123XYZ", "booktitle": "ICLR 2025", "year": "2025"},
            openreview_fetch,
        )
        self.assertEqual(row_or_doi["status"], "openreview_not_accepted")

        # Verify check_bib blocks both preprint_superseded and openreview_not_accepted with clear C134 messages
        self.write("refs/refs.bib",
                   "@article{lin2023,\n title={Drift Analysis},\n doi={10.48550/arxiv.2301.00001},\n year={2023}\n}\n"
                   "@inproceedings{ghost2025,\n title={Ghost Paper},\n booktitle={ICLR 2025},\n url={https://openreview.net/forum?id=abc123XYZ},\n year={2025}\n}\n")
        rosrefs.write_ledger(self.proj, [
            {c: row_pre.get(c, "") for c in rosrefs.COLUMNS} | {"checked_at": "2026-12-08T00:00:00Z"},
            {c: row_or.get(c, "") for c in rosrefs.COLUMNS} | {"checked_at": "2026-12-08T00:00:00Z"},
        ])
        rep = rosctl.check_bib(self.proj)
        self.assertFalse(rep.ok)
        joined = " | ".join(rep.blockers)
        self.assertIn("10.1145/3600001", joined)
        self.assertIn("OpenReview", joined)


class TestPdfPreflightAndContentMismatch(ProjectCase):
    def test_c135_pdf_preflight_content_mismatch_paywall_and_citation_gate(self):
        # 1. 3-signal PDF page-count preflight catches truncated page tree & scanned OCR-needed PDFs
        bad_pdf = b"%PDF-1.4\n/Type /Pages /Count 20\n/Type /Page\n/Type /Page\n"
        st_bad, _ = rosaccess.pdf_page_preflight(bad_pdf, "word " * 400)
        self.assertEqual(st_bad, "FAIL")

        scan_pdf = b"%PDF-1.4\n/Type /Pages /Count 5\n" + b"/Type /Page\n" * 5
        st_ocr, _ = rosaccess.pdf_page_preflight(scan_pdf, "Cover page only")
        self.assertEqual(st_ocr, "OCR_NEEDED")

        # 2. Content quality catches paywall stubs, garbled CID dumps, wrong page-1 DOI, and real-prose mismatch
        self.assertEqual(rosaccess.check_extracted_quality("Please Sign in to access this article. Purchase PDF now.")[0], "PAYWALL_STUB")
        self.assertEqual(rosaccess.check_extracted_quality(" ".join(f"(cid:{i})" for i in range(30)))[0], "GARBLED")
        plos = "PLoS ONE 11(6): e0156571. doi:10.1371/journal.\npone.0156571\nEditor: A. Person"  # as pdftotext prints it
        self.assertEqual(rosaccess.check_extracted_quality(plos, expected_doi="10.1371/journal.pone.0156571")[0], "OK")
        self.assertEqual(rosaccess._match_pdf_to_bib(plos, {"k": {"doi_norm": "10.1371/journal.pone.0156571"}}), ("k", "page1-doi"))
        self.assertEqual(rosaccess.check_extracted_quality(plos, expected_doi="10.1371/journal.pone.0999999")[0], "MISMATCH")
        self.assertEqual(
            rosaccess.check_extracted_quality("Article header doi: 10.1000/wrong.paper.99\nBody text", expected_doi="10.1000/right.paper.1")[0],
            "MISMATCH",
        )
        wrong_prose = (
            "Abstract Introduction Methods Results Discussion Conclusion. "
            "In this study we analyzed data from the marine biology survey and the coral reef temperature "
            "records were compared with historical measurements for the period by the research team on site as an observation."
        )
        self.assertEqual(
            rosaccess.check_extracted_quality(wrong_prose, expected_title="Transformer Pruning Quantization Accelerators", expected_author="Kowalski")[0],
            "MISMATCH",
        )

        # 3. `try_pdf` refuses a wrong-paper OA redirect and falls back to abstract-only instead of saving wrong PDF
        self.write("refs/refs.bib", "@article{kow2024,\n title={Transformer Pruning Quantization Accelerators},\n author={Kowalski, Anna},\n doi={10.1000/right.1},\n year={2024}\n}\n")
        wrong_full = (wrong_prose + " ") * 60
        oa_work = {"best_oa_location": {"pdf_url": "https://oa.example/wrong.pdf"}, "abstract_inverted_index": {"Pruning": [0], "helps": [1]}}
        with mock.patch.object(rosaccess, "pdf_to_text", lambda d: d[9:].decode()):
            lvl = rosauto.fetch_text(
                self.proj, "kow2024",
                lambda u, h: (200, json.dumps(oa_work)) if "openalex" in u else (404, ""),
                lambda u, h: (200, b"%PDF-1.4\n" + wrong_full.encode()),
            )
        self.assertEqual(lvl, "abstract-only")
        self.assertFalse((self.proj / "literature/pdfs/kow2024.pdf").exists())

        # 4. `check_citations` blocks if a cited text file has PREFLIGHT: FAIL or CONTENT_MATCH: MISMATCH
        rosrefs.write_ledger(self.proj, [{
            **{c: "" for c in rosrefs.COLUMNS},
            "citekey": "kow2024", "doi": "10.1000/right.1", "status": "verified",
            "title_similarity": "1.000", "registered_title": "Transformer Pruning Quantization Accelerators",
            "is_retracted": "no", "source": "doi.org", "checked_at": "2026-12-08T00:00:00Z",
        }])
        self.write("literature/text/kow2024.txt", "ACCESS: full-text\nSOURCE: local\nVERSION: unknown\nPREFLIGHT: FAIL (truncated)\n\nPruning helps.\n")
        self.write("ledgers/CLAIM_SUPPORT.csv", "claim_id,manuscript_location,claim_text,citekey,evidence_location,evidence_quote,support_level,checked_by\nc1,Intro,x,kow2024,p. 1,\"Pruning helps.\",supports,a\n")
        self.write("manuscript/manuscript.md", "## Introduction\nPrior work studied pruning [@kow2024].\n")
        rep = rosctl.check_citations(self.proj)
        self.assertFalse(rep.ok)
        self.assertTrue(any("preflight" in b.lower() for b in rep.blockers))


class TestExactRationalStatsMath(ProjectCase):
    def test_c136_exact_rational_grim_ci_containment_and_df_n_consistency(self):
        # Exact GRIM checks: N=10 cannot produce mean 3.45 (34.5 is not integer), CAN produce 3.40
        self.assertFalse(rosstats.grim_possible("3.45", 10))
        self.assertTrue(rosstats.grim_possible("3.40", 10))
        self.assertTrue(rosstats.grim_possible("3.45", 20))  # 3.45 * 20 = 69 -> valid!
        self.assertFalse(rosstats.grim_possible("5.19", 12))  # 5.19 * 12 = 62.28 -> impossible!

        self.write(
            "manuscript/manuscript.md",
            "## Results\n"
            "Likert score mean was M = 3.45 (N = 10).\n"
            "Effect size was 0.82 (95% CI [0.10, 0.45]).\n"
            "Inverted interval was 0.30 (95% CI [0.50, 0.20]).\n"
            "For N = 20, the test gave t(25) = 2.10, p = .046.\n"
            "Valid estimate was 0.35 (95% CI [0.20, 0.50]) with N = 30 and t(28) = 2.05.\n",
        )
        rep = rosctl.check_stats_math(self.proj)
        self.assertFalse(rep.ok)
        joined = " | ".join(rep.blockers)
        self.assertIn("GRIM", joined)
        self.assertIn("outside its reported CI", joined)
        self.assertIn("inverted confidence interval", joined)
        self.assertIn("exceeds maximum plausible df", joined)
        self.assertEqual(len(rep.blockers), 4)


class TestBlindReviewResidue(ProjectCase):
    def test_c137_blind_review_blocks_markdown_docx_xml_and_pdf_identity_leaks(self):
        self.write("submission/JOURNAL_PROFILE.md", "Review model: double-blind peer review\n")
        self.write("submission/TITLE_PAGE.md", "# Release Drift Study\n\nAlice Researcher\nState University\n")
        self.write(
            "manuscript/manuscript.md",
            "## Introduction\nAlice Researcher conducted this study (alice@stateuniv.edu).\n"
            "## Acknowledgements\nWe thank NSF Grant 123456.\n",
        )
        # Create minimal DOCX with author metadata, comment, and tracked deletion
        out = self.proj / "submission/out"
        out.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(out / "manuscript.docx", "w") as zf:
            zf.writestr("docProps/core.xml", "<cp:coreProperties><dc:creator>Alice Researcher</dc:creator></cp:coreProperties>")
            zf.writestr("word/comments.xml", "<w:comments><w:comment w:id='1'>Fix me</w:comment></w:comments>")
            zf.writestr("word/document.xml", "<w:document><w:body><w:del w:id='1'/></w:body></w:document>")
        (out / "manuscript.pdf").write_bytes(b"%PDF-1.4\n<< /Author (Alice Researcher) >>\n%%EOF")

        rep = roslatex.check_blind_review(self.proj)
        self.assertFalse(rep.ok)
        joined = " | ".join(rep.blockers)
        self.assertIn("author name 'Alice Researcher'", joined)
        self.assertIn("Acknowledgements", joined)
        self.assertIn("alice@stateuniv.edu", joined)
        self.assertIn("DOCX metadata <creator>", joined)
        self.assertIn("residual review comments", joined)
        self.assertIn("tracked changes", joined)
        self.assertIn("PDF author metadata", joined)

        # Single-blind journal skips automatically unless force=True
        self.write("submission/JOURNAL_PROFILE.md", "Review model: single-blind peer review\n")
        self.assertTrue(roslatex.check_blind_review(self.proj).ok)
        self.assertFalse(roslatex.check_blind_review(self.proj, force=True).ok)


class TestZoteroLocalConnectorAndStudio(ProjectCase):
    def test_zotero_push_refuses_unverified_and_pushes_verified_with_ascii_metadata(self):
        self.write("refs/refs.bib", "@article{ok2024,\n title={Étude of Drift},\n author={Müller, Hans},\n doi={10.1000/ok.1},\n year={2024}\n}\n"
                                    "@article{bad2024,\n title={Unverified},\n doi={10.1000/bad.1},\n year={2024}\n}\n")
        rosrefs.write_ledger(self.proj, [{
            **{c: "" for c in rosrefs.COLUMNS},
            "citekey": "ok2024", "doi": "10.1000/ok.1", "status": "verified", "is_retracted": "no", "checked_at": "2026-12-08T00:00:00Z",
        }])
        with self.assertRaises(ValueError):
            roszotero.push_references(self.proj, keys=["bad2024"])

        (self.proj / "literature/pdfs").mkdir(parents=True, exist_ok=True)
        (self.proj / "literature/pdfs/ok2024.pdf").write_bytes(b"%PDF-1.4\nbody")
        calls = []

        def fake_post(url, data, headers):
            calls.append((url, headers))
            return 201, "{}"

        res = roszotero.push_references(self.proj, keys=["ok2024"], include_pdf=True, post=fake_post)
        self.assertEqual(res, [{"citekey": "ok2024", "status": "pushed", "pdf": "pdf_attached"}])
        # X-Metadata header must be strictly ASCII so urllib never fails on Unicode/diacritics
        att_hdrs = calls[1][1]
        att_hdrs["X-Metadata"].encode("ascii")
        # Non-loopback URL is strictly refused
        with self.assertRaises(ValueError):
            roszotero.http_post("https://evil.example/connector/saveItems", b"{}", {})

    def test_studio_exposes_new_literature_actions(self):
        ids = {a["id"] for a in rosstudio.ACTIONS}
        for need in ("snowball", "screen-import", "screen-prisma", "zotero-push"):
            self.assertIn(need, ids)
        search_act = rosstudio.find_action("search")
        src_field = next(f for f in search_act["fields"] if f["name"] == "source")
        self.assertIn("europe_pmc", src_field["choices"])
        self.assertIn("dblp", src_field["choices"])


if __name__ == "__main__":
    unittest.main()
