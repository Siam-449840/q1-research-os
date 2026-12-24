"""P11: the legal full-text ladder and per-user config. Nothing personal may reach a project or a log."""

from __future__ import annotations

import csv
import json
import os
import shutil
import sqlite3
import ssl
import stat
import sys
import unittest
import urllib.error
from contextlib import closing
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_rosctl import ProjectCase, quiet, rosctl  # noqa: E402

rosaccess, rosconfig, rosauto = rosctl.rosaccess, rosctl.rosconfig, rosctl.rosauto

DOI = "10.1111/ecog.02881"
KEY = "roberts2017cross"
BIB = f"@article{{{KEY},\n  title={{Cross-validation strategies}},\n  doi={{{DOI}}},\n  year={{2017}}\n}}\n"
LONG = " ".join(f"word{i}" for i in range(rosaccess.FULL_TEXT_MIN_WORDS + 10))
ABSTRACT = {"abstract_inverted_index": {"Spatial": [0], "blocking": [1]}}


def fake_pdf(text: str) -> bytes:
    return b"%PDF-1.4\n" + text.encode()


def fake_pdf_to_text(data: bytes) -> str:
    return data[len(b"%PDF-1.4\n"):].decode()


def api(routes):
    """JSON/XML fetch stand-in: first URL substring that matches wins; unknown URLs are 404."""
    def fetch(url, headers):
        fetch.calls.append((url, headers))
        for needle, resp in routes.items():
            if needle in url:
                return resp
        return 404, ""
    fetch.calls = []
    return fetch


def files(routes):
    def get(url, headers):
        get.calls.append((url, headers))
        return routes.get(url, (404, b""))
    get.calls = []
    return get


class AccessCase(ProjectCase):
    def setUp(self):
        super().setUp()
        self.write("refs/refs.bib", BIB)
        patcher = mock.patch.object(rosaccess, "pdf_to_text", fake_pdf_to_text)
        patcher.start()
        self.addCleanup(patcher.stop)

    def log(self):
        with open(self.proj / rosaccess.ACCESS_LOG, newline="", encoding="utf-8") as fh:
            return list(csv.DictReader(fh))

    def outcomes(self):
        return [(r["route"], r["outcome"]) for r in self.log()]

    def text(self):
        return (self.proj / f"literature/text/{KEY}.txt").read_text(encoding="utf-8")


class TestLadder(AccessCase):
    def test_open_access_pdf_from_openalex_is_saved_as_full_text_with_its_version(self):
        work = {**ABSTRACT, "best_oa_location": {"pdf_url": "https://repo.example.org/a.pdf", "version": "acceptedVersion"}}
        get = files({"https://repo.example.org/a.pdf": (200, fake_pdf(LONG))})
        level = rosauto.fetch_text(self.proj, KEY, api({"api.openalex.org": (200, json.dumps(work))}), get)
        self.assertEqual(level, "full-text")
        self.assertTrue(self.text().startswith("ACCESS: full-text\nSOURCE: literature/pdfs/"))
        self.assertIn("version acceptedVersion", self.text())
        self.assertEqual((self.proj / f"literature/pdfs/{KEY}.pdf").read_bytes(), fake_pdf(LONG))
        self.assertEqual(self.outcomes(), [("zotero", "skipped"), ("openalex", "full-text")])

    def test_denied_and_landing_page_links_fall_through_to_the_next_route(self):
        work = {"locations": [{"pdf_url": "https://pub.example.org/denied.pdf"},
                              {"pdf_url": "https://pub.example.org/landing"}]}
        fetch = api({"api.openalex.org": (200, json.dumps(work)),
                     "api.semanticscholar.org": (200, json.dumps({"openAccessPdf": {"url": "https://s2.example.org/x.pdf"}}))})
        get = files({"https://pub.example.org/denied.pdf": (403, b""),
                     "https://pub.example.org/landing": (200, b"<html>Sign in</html>"),
                     "https://s2.example.org/x.pdf": (200, fake_pdf(LONG))})
        self.assertEqual(rosauto.fetch_text(self.proj, KEY, fetch, get), "full-text")
        self.assertEqual(self.outcomes(), [("zotero", "skipped"), ("openalex", "failed"), ("openalex", "not-a-pdf"),
                                           ("semantic-scholar", "full-text")])
        self.assertEqual(self.log()[1]["http_status"], "403")

    def test_shadow_library_links_are_refused_without_a_request(self):
        work = {"locations": [{"pdf_url": "https://sci-hub.example/10.1111/x.pdf"},
                              {"pdf_url": "https://www.libgen.example/get?md5=1"}]}
        get = files({})
        level = rosauto.fetch_text(self.proj, KEY, api({"api.openalex.org": (200, json.dumps({**work, **ABSTRACT}))}), get)
        self.assertEqual(level, "abstract-only")
        self.assertEqual(get.calls, [])
        self.assertEqual([o for r, o in self.outcomes() if r == "openalex"], ["blocked", "blocked"])

    def test_europe_pmc_open_access_xml_is_full_text_without_any_pdf(self):
        hit = {"resultList": {"result": [{"pmcid": "PMC123", "isOpenAccess": "Y"}]}}
        xml = f"<article><body><p>{LONG} &amp; more</p></body></article>"
        fetch = api({"rest/search?": (200, json.dumps(hit)), "PMC123/fullTextXML": (200, xml)})
        self.assertEqual(rosauto.fetch_text(self.proj, KEY, fetch, files({})), "full-text")
        self.assertIn("SOURCE: Europe PMC PMC123 full-text XML", self.text())
        self.assertTrue(self.text().endswith(f"word{rosaccess.FULL_TEXT_MIN_WORDS + 9} & more"))
        self.assertNotIn("<p>", self.text())

    def test_pubmed_central_gives_what_europe_pmc_cannot(self):
        record = json.dumps({"records": [{"doi": "x", "pmcid": "PMC77"}]})
        down = {"rest/search?": (500, ""), "idconv/api": (200, record)}
        fetch = api({**down, "efetch.fcgi?db=pmc&id=77": (200, f"<article><front/><body><p>{LONG}</p></body></article>")})
        self.assertEqual(rosauto.fetch_text(self.proj, KEY, fetch, files({})), "full-text")
        self.assertIn("SOURCE: PubMed Central PMC77 full-text XML", self.text())
        self.assertEqual(rosaccess.xml_to_text("<title>A</title><p>One\n <i>two</i></p><p>3 &lt; 4</p>").splitlines(), ["A", "One two", "3 < 4"])

    def test_a_publisher_s_no_and_a_service_that_is_down_are_not_the_same(self):
        record = json.dumps({"records": [{"pmcid": "PMC77"}]})
        fetch = api({"api.openalex.org": (200, json.dumps(ABSTRACT)), "rest/search?": (500, ""), "idconv/api": (200, record),
                     "efetch.fcgi": (200, f"<article><!--The publisher does not allow it--><front>{LONG}</front></article>")})
        self.assertEqual(rosauto.fetch_text(self.proj, KEY, fetch, files({})), "abstract-only")
        rows = {r["route"]: r for r in self.log()}
        self.assertEqual(rows["pubmed-central"]["outcome"], "no-oa")
        self.assertRegex(rows["human-handoff"]["note"], r"^[^.]*europe-pmc[^.]* did not answer now: run this again later first\.")

    def test_the_abstract_comes_from_crossref_when_openalex_has_only_a_citation_line(self):
        line = "(1978). The effect of preliminary tests. Journal of Simulation: Vol. 8, No. 1, pp. 1-11."
        work = {"abstract_inverted_index": {w: [i] for i, w in enumerate(line.split())}}
        self.assertEqual(rosauto.abstract_from_openalex(work), "")
        crossref = json.dumps({"message": {"abstract": "<jats:p>We test &amp; report coverage.</jats:p>"}})
        fetch = api({"api.openalex.org": (200, json.dumps(work)), "api.crossref.org/works/": (200, crossref)})
        self.assertEqual(rosauto.fetch_text(self.proj, KEY, fetch, files({})), "abstract-only")
        self.assertIn("SOURCE: Crossref abstract", self.text())
        self.assertTrue(self.text().endswith("We test & report coverage.\n"))

    def test_an_older_text_that_stays_is_named(self):
        self.write(f"literature/text/{KEY}.txt", "ACCESS: abstract-only\n\nVol. 8, No. 1, pp. 1-11.\n")
        with self.assertRaisesRegex(RuntimeError, "from an earlier run stays as it was"):
            rosauto.fetch_text(self.proj, KEY, api({}), files({}))

    def test_unconfigured_optional_routes_are_skipped_and_the_paper_handed_to_a_human(self):
        level = rosauto.fetch_text(self.proj, KEY, api({"api.openalex.org": (200, json.dumps(ABSTRACT))}), files({}))
        self.assertEqual(level, "abstract-only")
        rows = {r["route"]: r for r in self.log()}
        for route, why in (("zotero", "no zotero_data_dir configured"), ("unpaywall", "no unpaywall email configured"),
                           ("core", "no core_api_key configured")):
            self.assertEqual((rows[route]["outcome"], rows[route]["note"]), ("skipped", why))
        self.assertEqual(rows["human-handoff"]["outcome"], "pending")
        self.assertIn(f"literature/pdfs/{KEY}.pdf", rows["human-handoff"]["note"])
        self.assertIn("institution", rows["human-handoff"]["note"])

    def test_configured_email_and_key_are_used_but_never_logged(self):
        os.environ["ROS_UNPAYWALL_EMAIL"] = "someone@example.org"
        os.environ["CORE_API_KEY"] = "sekret-core-key"
        fetch = api({"api.openalex.org": (200, json.dumps(ABSTRACT)),
                     "api.unpaywall.org": (200, json.dumps({"best_oa_location": {"url_for_pdf": "https://u.example/1.pdf"}})),
                     "api.core.ac.uk": (200, json.dumps({"results": [{"downloadUrl": "https://core.example/2.pdf"}]}))})
        get = files({"https://core.example/2.pdf": (200, fake_pdf(LONG))})
        self.assertEqual(rosauto.fetch_text(self.proj, KEY, fetch, get), "full-text")
        self.assertIn("email=someone%40example.org", next(u for u, _ in fetch.calls if "unpaywall" in u))
        self.assertEqual(next(h for u, h in fetch.calls if "core.ac.uk" in u)["Authorization"], "Bearer sekret-core-key")
        logged = (self.proj / rosaccess.ACCESS_LOG).read_text(encoding="utf-8") + self.text()
        self.assertFalse("someone" in logged or "sekret" in logged)
        self.assertEqual(self.outcomes()[-1], ("core", "full-text"))

    def test_a_failed_unpaywall_call_is_logged_with_the_email_redacted(self):
        os.environ["ROS_UNPAYWALL_EMAIL"] = "someone@example.org"
        fetch = api({"api.openalex.org": (200, json.dumps(ABSTRACT)), "api.unpaywall.org": (503, "")})
        rosauto.fetch_text(self.proj, KEY, fetch, files({}))
        row = next(r for r in self.log() if r["route"] == "unpaywall")
        self.assertEqual((row["outcome"], row["http_status"]), ("failed", "503"))
        self.assertTrue(row["url"].endswith("?email=<redacted>"), row["url"])
        self.assertNotIn("someone", (self.proj / rosaccess.ACCESS_LOG).read_text(encoding="utf-8"))

    def test_short_extraction_is_kept_as_partial_only_when_nothing_better_exists(self):
        work = {**ABSTRACT, "locations": [{"pdf_url": "https://a.example/short.pdf"}, {"pdf_url": "https://a.example/long.pdf"}]}
        fetch = api({"api.openalex.org": (200, json.dumps(work))})
        both = files({"https://a.example/short.pdf": (200, fake_pdf("two words")),
                      "https://a.example/long.pdf": (200, fake_pdf(LONG))})
        self.assertEqual(rosauto.fetch_text(self.proj, KEY, fetch, both), "full-text")
        (self.proj / f"literature/pdfs/{KEY}.pdf").unlink()
        short = files({"https://a.example/short.pdf": (200, fake_pdf("two words"))})
        self.assertEqual(rosauto.fetch_text(self.proj, KEY, fetch, short), "partial")
        self.assertTrue(self.text().startswith("ACCESS: partial\n"))
        self.assertIn("only 2 words extracted", self.text())
        self.assertFalse((self.proj / f"literature/pdfs/{KEY}.pdf").exists())  # a short file is never kept as the copy

    def test_longest_short_extraction_is_the_partial_text_kept(self):
        work = {"locations": [{"pdf_url": "https://a.example/3.pdf"}, {"pdf_url": "https://a.example/5.pdf"},
                              {"pdf_url": "https://a.example/4.pdf"}]}
        get = files({f"https://a.example/{n}.pdf": (200, fake_pdf(" ".join(["w"] * n))) for n in (3, 5, 4)})
        self.assertEqual(rosauto.fetch_text(self.proj, KEY, api({"api.openalex.org": (200, json.dumps(work))}), get), "partial")
        self.assertIn("only 5 words extracted", self.text())

    def test_europe_pmc_record_that_is_not_open_access_is_not_fetched(self):
        hit = {"resultList": {"result": [{"pmcid": "PMC9", "isOpenAccess": "N"}]}}
        fetch = api({"api.openalex.org": (200, json.dumps(ABSTRACT)), "rest/search?": (200, json.dumps(hit)),
                     "PMC9/fullTextXML": (200, f"<article>{LONG}</article>")})
        self.assertEqual(rosauto.fetch_text(self.proj, KEY, fetch, files({})), "abstract-only")
        self.assertFalse(any("fullTextXML" in u for u, _ in fetch.calls))

    def test_reference_without_doi_or_pdf_makes_no_network_call(self):
        self.write("refs/refs.bib", "@book{nodoi2020,\n  title={A book},\n  year={2020}\n}\n")
        fetch = api({})
        with self.assertRaises(RuntimeError):
            rosauto.fetch_text(self.proj, "nodoi2020", fetch, files({}))
        self.assertEqual(fetch.calls, [])

    def test_cli_downloads_open_access_pdfs(self):
        work = {"best_oa_location": {"pdf_url": "https://repo.example.org/a.pdf"}}
        with mock.patch.object(rosctl.rosrefs, "http_fetch", api({"api.openalex.org": (200, json.dumps(work))})), \
                mock.patch.object(rosaccess, "http_get_bytes", files({"https://repo.example.org/a.pdf": (200, fake_pdf(LONG))})):
            code, out = quiet(rosctl.main, ["fetch-text", KEY])
        self.assertEqual(code, 0, out)
        self.assertIn("full-text", out)
        self.assertIn(rosaccess.ACCESS_LOG, out)

    def test_the_screen_says_why_a_free_copy_was_not_taken(self):
        """Seen in a real run: a free PDF behind a broken certificate, and a Zenodo record cited by its all-versions DOI."""
        broken = "https://uni.example.org/a.pdf"
        error = urllib.error.URLError(ssl.SSLCertVerificationError(1, "unable to get local issuer certificate"))
        with mock.patch("urllib.request.OpenerDirector.open", side_effect=error):
            self.assertEqual(rosaccess.http_get_bytes(broken, {}), (0, rosaccess.BAD_CERTIFICATE))
        zenodo = {"doi": "10.5281/zenodo.100", "best_oa_location": {"pdf_url": "https://zenodo.org/r.pdf"}, **ABSTRACT}
        for bib, pdf, got, words in (
                (BIB, broken, (0, rosaccess.BAD_CERTIFICATE), "certificate of uni.example.org"),
                (BIB.replace(DOI, "10.5281/zenodo.100"), "https://zenodo.org/r.pdf",
                 (200, fake_pdf("doi: 10.5281/zenodo.101 " + LONG)), "cite the one printed on the paper: 10.5281/zenodo.101")):
            self.write("refs/refs.bib", bib)
            work = {**zenodo, "best_oa_location": {"pdf_url": pdf}}
            with mock.patch.object(rosctl.rosrefs, "http_fetch", api({"api.openalex.org": (200, json.dumps(work))})), \
                    mock.patch.object(rosaccess, "http_get_bytes", files({pdf: got})):
                out = quiet(rosctl.main, ["fetch-text", KEY])[1]
            self.assertIn(pdf, out)
            self.assertIn(words, out)

    def test_owner_pdf_still_wins_and_needs_no_network(self):
        self.write(f"literature/pdfs/{KEY}.pdf", "")
        (self.proj / f"literature/pdfs/{KEY}.pdf").write_bytes(fake_pdf(LONG))
        fetch = api({})
        self.assertEqual(rosauto.fetch_text(self.proj, KEY, fetch, files({})), "full-text")
        self.assertEqual(fetch.calls, [])
        self.assertEqual(self.outcomes(), [("local-pdf", "full-text")])


class TestZotero(AccessCase):
    def library(self, stored_doi: str) -> Path:
        zdir = Path(self.tmp.name) / "Zotero"
        (zdir / "storage/ATTKEY01").mkdir(parents=True)
        (zdir / "storage/ATTKEY01/paper.pdf").write_bytes(fake_pdf(LONG))
        with closing(sqlite3.connect(zdir / "zotero.sqlite")) as con:
            con.executescript(
                "CREATE TABLE items(itemID INTEGER PRIMARY KEY, key TEXT);"
                "CREATE TABLE fields(fieldID INTEGER PRIMARY KEY, fieldName TEXT);"
                "CREATE TABLE itemDataValues(valueID INTEGER PRIMARY KEY, value TEXT);"
                "CREATE TABLE itemData(itemID INT, fieldID INT, valueID INT);"
                "CREATE TABLE itemAttachments(itemID INT, parentItemID INT, contentType TEXT, path TEXT);"
                "INSERT INTO items VALUES (1, 'PARENT01'), (2, 'ATTKEY01');"
                "INSERT INTO fields VALUES (26, 'DOI');")
            con.execute("INSERT INTO itemDataValues VALUES (7, ?)", (stored_doi,))
            con.executescript("INSERT INTO itemData VALUES (1, 26, 7);"
                              "INSERT INTO itemAttachments VALUES (2, 1, 'application/pdf', 'storage:paper.pdf');")
            con.commit()
        return zdir

    def test_pdf_attached_in_local_zotero_is_copied_before_any_network_call(self):
        os.environ["ROS_ZOTERO_DATA_DIR"] = str(self.library(f"https://doi.org/{DOI.upper()}"))
        fetch = api({})
        self.assertEqual(rosauto.fetch_text(self.proj, KEY, fetch, files({})), "full-text")
        self.assertEqual(fetch.calls, [])
        self.assertEqual((self.proj / f"literature/pdfs/{KEY}.pdf").read_bytes(), fake_pdf(LONG))
        self.assertIn("copied from the local Zotero library", self.text())

    def test_zotero_without_a_match_logs_it_and_the_ladder_continues(self):
        os.environ["ROS_ZOTERO_DATA_DIR"] = str(self.library("10.9999/other"))
        level = rosauto.fetch_text(self.proj, KEY, api({"api.openalex.org": (200, json.dumps(ABSTRACT))}), files({}))
        self.assertEqual(level, "abstract-only")
        self.assertEqual(self.outcomes()[0], ("zotero", "no-match"))

    def test_broken_zotero_folder_is_a_logged_failure_not_a_crash(self):
        os.environ["ROS_ZOTERO_DATA_DIR"] = str(Path(self.tmp.name) / "nowhere")
        level = rosauto.fetch_text(self.proj, KEY, api({"api.openalex.org": (200, json.dumps(ABSTRACT))}), files({}))
        self.assertEqual(level, "abstract-only")
        self.assertEqual(self.outcomes()[0], ("zotero", "failed"))


class TestConfig(ProjectCase):
    def test_environment_overrides_the_file_and_unset_means_empty(self):
        self.assertEqual(rosconfig.get("unpaywall_email"), "")
        rosconfig.save({"unpaywall_email": "file@example.org"})
        self.assertEqual(rosconfig.get("unpaywall_email"), "file@example.org")
        os.environ["ROS_UNPAYWALL_EMAIL"] = "env@example.org"
        self.assertEqual(rosconfig.get("unpaywall_email"), "env@example.org")

    def test_file_lives_outside_the_project_and_only_the_user_can_read_it(self):
        path = rosconfig.save({"core_api_key": "k"})
        self.assertEqual(path, Path(os.environ["XDG_CONFIG_HOME"]) / "q1-research-os/config.json")
        self.assertNotIn(str(self.proj), str(path))
        if os.name != "nt":  # Windows os.chmod does not expose POSIX group/other bits
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)

    def test_bad_values_are_refused(self):
        for key, value in (("unpaywall_email", "not-an-email"), ("zotero_data_dir", self.tmp.name), ("nope", "x"),
                           ("core_api_key", "  "), ("auto_update", "no")):
            with self.assertRaises(ValueError, msg=key):
                rosconfig.validate(key, value)

    def test_cli_sets_shows_masked_and_unsets(self):
        code, out = quiet(rosctl.main, ["config", "set", "core_api_key", "abcdef123456"])
        self.assertEqual(code, 0, out)
        code, out = quiet(rosctl.main, ["config", "show"])
        self.assertIn("ab***", out)
        self.assertNotIn("abcdef123456", out)
        self.assertEqual(quiet(rosctl.main, ["config", "set", "unpaywall_email", "x"])[0], 2)
        self.assertEqual(quiet(rosctl.main, ["config", "unset", "core_api_key"])[0], 0)
        self.assertEqual(rosconfig.get("core_api_key"), "")

    def test_no_secret_or_address_is_shipped_in_the_repository(self):
        repo = Path(rosctl.__file__).resolve().parents[1]
        for rel in ("bin/rosaccess.py", "bin/rosconfig.py", "core/SETUP_TOOLS.csv"):
            self.assertNotRegex((repo / rel).read_text(encoding="utf-8"), r"[\w.+-]+@(?!example\.)[\w-]+\.[\w.]+", rel)


@unittest.skipUnless(shutil.which("pdftotext"), "poppler not installed")
class TestRealPdfToText(unittest.TestCase):
    def test_pdf_bytes_are_extracted_through_stdin(self):
        stream = b"BT /F1 12 Tf 72 720 Td (ladder check phrase) Tj ET"
        objs = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
                b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
                b"/Resources << /Font << /F1 5 0 R >> >> >>",
                b"<< /Length %d >>\nstream\n%s\nendstream" % (len(stream), stream),
                b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
        out, offsets = b"%PDF-1.4\n", []
        for i, body in enumerate(objs, 1):
            offsets.append(len(out))
            out += b"%d 0 obj\n%s\nendobj\n" % (i, body)
        xref = len(out)
        out += b"xref\n0 6\n0000000000 65535 f \n" + b"".join(b"%010d 00000 n \n" % o for o in offsets)
        out += b"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % xref
        self.assertIn("ladder check phrase", rosaccess.pdf_to_text(out))


if __name__ == "__main__":
    unittest.main()
