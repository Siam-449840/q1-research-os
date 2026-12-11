"""v4.1.3: each test fails on v4.1.2."""
from __future__ import annotations

import email.message
import io
import json
import re
import sys
import urllib.error
import urllib.parse
import tempfile
import unittest
from unittest import mock
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bin"))
import rosbase  # noqa: E402
import roschecks  # noqa: E402
import roslang  # noqa: E402
import rosrefs  # noqa: E402
import rosscreen  # noqa: E402
import rossearch  # noqa: E402
import rosstats  # noqa: E402


class TestScientificNotation(unittest.TestCase):
    """Rule (b): 'p = 1.2e-5' used to be checked as the number 5."""

    def test_one_number_not_its_exponent(self):
        cases = {"p = 1.2e-5 and n = 40": ["1.2e-5", "40"], "p = 3.4 × 10^-5": ["3.4 × 10^-5"],
                 "p = 3.4×10⁻⁵": ["3.4×10⁻⁵"], "rate 2.5E+3 kg": ["2.5E+3"],
                 "2 x 10 plots, 3 × 10 m": ["2", "10", "3", "10"]}  # a size, not a power of ten
        for text, want in cases.items():
            self.assertEqual(rosbase.NUMBER_RE.findall(text), want, text)

    def test_value_and_rounding_of_scientific_tokens(self):
        for tok, val, dec in (("1.2e-5", 1.2e-5, 6), ("3.4 × 10^-5", 3.4e-5, 6), ("3.4×10⁻⁵", 3.4e-5, 6),
                              ("2.5E+3", 2500.0, 0), ("<1e-4", 1e-4, 4), ("0.42", 0.42, 2)):
            self.assertAlmostEqual(rosbase.to_float(tok), val, places=15, msg=tok)
            self.assertEqual(rosbase.decimals(tok), dec, tok)

    def test_provenance_needs_the_real_value(self):
        self.assertTrue(roschecks.number_matches("1.2e-5", "0.000012"))
        self.assertTrue(roschecks.number_matches("3.4×10⁻⁵", "3.4e-05"))
        self.assertFalse(roschecks.number_matches("1.2e-5", "5"))
        found = roschecks.manuscript_numbers("Yield rose (p < 1e-4) by 2.5E+3 kg at 3 sites in 2021; p = 3.4×10⁻⁵.")
        self.assertEqual([t for _, t in found], ["<1e-4", "2.5E+3", "3.4×10⁻⁵"])  # small p is not a skipped count

    def test_superscript_p_is_checked_not_read_as_3_4(self):
        ok, = rosstats.check_text("t(20) = 9.10, p = 1.5×10⁻⁸")
        self.assertTrue(ok.consistent)
        self.assertEqual(ok.problem, "")
        bad, = rosstats.check_text("t(20) = 9.10, p = 3.4×10⁻⁵")
        self.assertFalse(bad.consistent)
        self.assertEqual(bad.problem, "")


class TestAtomicWrites(unittest.TestCase):
    """A crash mid-write used to leave a half-written ledger (screening log, verification, provenance...)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "ledgers" / "SCREENING_LOG.csv"
        self.path.parent.mkdir()
        self.path.write_text("record_id,title\nR1,kept\n", encoding="utf-8")

    def test_failure_mid_write_keeps_the_old_file_and_no_temp(self):
        rows = [{"record_id": "R1", "title": "new"}, {"record_id": "R2", "title": object()}]
        with mock.patch.object(rosscreen.csv.DictWriter, "writerow", side_effect=[None, OSError("disk full")]):
            with self.assertRaises(OSError):
                rosscreen._write_rows(self.path, rows)
        self.assertEqual(self.path.read_text(encoding="utf-8"), "record_id,title\nR1,kept\n")
        self.assertEqual([p.name for p in self.path.parent.iterdir()], ["SCREENING_LOG.csv"])

    def test_success_replaces_whole_file_with_unix_newlines(self):
        with rosbase.atomic_open(self.path) as fh:
            fh.write("a\nb\n")
        self.assertEqual(self.path.read_bytes(), b"a\nb\n")

    def test_no_ledger_is_rewritten_in_place(self):
        offenders = []
        for f in sorted((ROOT / "bin").glob("*.py")):
            for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
                if re.search(r'\.open\("w"', line) and not re.search(r"\btmp\.open", line):
                    offenders.append(f"{f.name}:{n}")
        self.assertEqual(offenders, [], "use rosbase.atomic_open(path)")


def _http_error(code, retry_after=None):
    hdrs = email.message.Message()
    if retry_after is not None:
        hdrs["Retry-After"] = retry_after
    return urllib.error.HTTPError("https://api.openalex.org/x", code, "busy", hdrs, io.BytesIO(b""))


class TestRateLimits(unittest.TestCase):
    """OpenAlex/S2/Crossref answer 429 under load: one 2 s retry used to give up and fail the search."""

    def test_retry_after_is_honoured_then_succeeds(self):
        ok = mock.MagicMock()
        ok.__enter__.return_value = mock.Mock(status=200, read=mock.Mock(return_value=b"{}"))
        with mock.patch.object(rosrefs.urllib.request, "urlopen",
                               side_effect=[_http_error(429, "7"), _http_error(503), ok]) as op, \
                mock.patch.object(rosrefs.time, "sleep") as sleep:
            self.assertEqual(rosrefs.http_fetch("https://api.openalex.org/works?search=x", {}), (200, "{}"))
        self.assertEqual(op.call_count, 3)
        self.assertEqual([c.args[0] for c in sleep.call_args_list], [7.0, 4.0])  # server's wait, then backoff

    def test_gives_up_after_three_attempts_with_the_real_status(self):
        with mock.patch.object(rosrefs.urllib.request, "urlopen", side_effect=[_http_error(429)] * 3) as op, \
                mock.patch.object(rosrefs.time, "sleep"):
            self.assertEqual(rosrefs.http_fetch("https://api.openalex.org/works", {}), (429, ""))
        self.assertEqual(op.call_count, 3)

    def test_retry_after_is_capped_and_404_is_not_retried(self):
        self.assertEqual(rosrefs.retry_delay(_http_error(429, "86400"), 0), rosrefs.MAX_RETRY_AFTER_S)
        self.assertEqual(rosrefs.retry_delay(_http_error(429, "soon"), 0), 2.0)
        with mock.patch.object(rosrefs.urllib.request, "urlopen", side_effect=[_http_error(404)]) as op, \
                mock.patch.object(rosrefs.time, "sleep") as sleep:
            self.assertEqual(rosrefs.http_fetch("https://api.openalex.org/works", {}), (404, ""))
        self.assertEqual(op.call_count, 1)
        sleep.assert_not_called()


class TestPubMedAndArxiv(unittest.TestCase):
    def query(self, url):
        return urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)

    def test_pubmed_year_filter_is_applied_and_client_named(self):
        seen = []

        def fetch(url, headers):
            seen.append(url)
            return 200, json.dumps({"esearchresult": {"idlist": [], "count": "0"}})
        rossearch.search_pubmed("rice", fetch, year_from="2020")
        q = self.query(seen[0])
        self.assertEqual((q["mindate"], q["maxdate"], q["datetype"]), (["2020"], ["3000"], ["pdat"]))
        self.assertEqual(q["tool"], ["q1-research-os"])
        self.assertNotIn("email", q)  # never sends the researcher's address

    def test_arxiv_requires_every_word_and_filters_on_the_server(self):
        self.assertEqual(rossearch.arxiv_query("rice  yield"), "(all:rice AND all:yield)")
        self.assertEqual(rossearch.arxiv_query('"rice yield" transfer'), '(all:"rice yield" AND all:transfer)')
        self.assertEqual(rossearch.arxiv_query("ti:rice OR abs:drought"), "(ti:rice OR abs:drought)")
        seen = []

        def fetch(url, headers):
            seen.append(url)
            return 200, ('<feed xmlns="http://www.w3.org/2005/Atom" xmlns:opensearch="http://a9.com/-/spec/opensearch/1.1/">'
                         "<opensearch:totalResults>76</opensearch:totalResults></feed>")
        res = rossearch.search_arxiv("rice yield", fetch, year_from="2024")
        self.assertEqual(self.query(seen[0])["search_query"],
                         ["(all:rice AND all:yield) AND submittedDate:[202401010000 TO 300001010000]"])
        self.assertEqual(res["total"], 76)


class TestFoundOnTheRealPilot(unittest.TestCase):
    """Running v4.1.2 on a copy of the P2 pilot raised blockers that were false or unexplained."""

    def test_causal_noun_is_not_a_causal_claim(self):
        for ok in ("this is an association, not a demonstrated cause. The",
                   "its cause, the change of the default soil, was found",
                   "recomputes every table from archived results in about four minutes",
                   "the results in Table 2 show", "our results in rice were robust"):
            self.assertIsNone(roslang.CAUSAL_VERB_RE.search(ok), ok)
        for claim in ("Drought can cause yield loss.", "Late sowing results in lower yield.",
                      "Nitrogen may cause (in part) lodging", "Heat caused loss", "This leads to errors"):
            self.assertIsNotNone(roslang.CAUSAL_VERB_RE.search(claim), claim)

    def test_rows_recorded_from_an_exponent_explain_the_fix(self):
        hint = roschecks.exponent_hint("16", "| PCSE: noise 4.2e-16, phenology shift 0 |")
        self.assertIn("exponent of '4.2e-16'", hint)
        self.assertIn("rosctl provenance --apply", hint)
        self.assertEqual(roschecks.exponent_hint("16", "16 sites"), "")
        self.assertEqual(roschecks.exponent_hint("4.2", "noise 4.2e-16"), "")
        self.assertEqual(roschecks.exponent_hint("", "noise 1e0"), "")
        self.assertIn("exponent of '3×10⁻⁸'", roschecks.exponent_hint("8", "p = 3×10⁻⁸"))


class TestSciTokensAreNotSkippedAsSmallIntegers(unittest.TestCase):
    def test_integer_valued_sci_and_percent_are_traced(self):
        toks = [t for _, t in roschecks.manuscript_numbers("noise 1e1, rate 5% in 2e3")]
        self.assertEqual(toks, ["1e1", "5%", "2e3"])


class TestAtomicOpenNewline(unittest.TestCase):
    def test_csv_writes_are_not_newline_translated(self):
        import tempfile
        from pathlib import Path
        seen = []
        real = Path.open

        def spy(self, *a, **k):
            seen.append(k.get("newline"))
            return real(self, *a, **k)
        with tempfile.TemporaryDirectory() as d, mock.patch.object(Path, "open", spy):
            with rosbase.atomic_open(Path(d) / "x.csv") as fh:
                fh.write("a\n")
        self.assertEqual(seen, [""])  # csv module writes \r\n itself; translation would make \r\r\n on Windows


class TestProvenanceParsesOnce(unittest.TestCase):
    def test_cells_are_read_once_and_match_like_before(self):
        import tempfile
        from pathlib import Path
        import rosauto
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "results").mkdir()
            (root / "results/t.csv").write_text("term,est\na,0.3559\nb,1.25\n", encoding="utf-8")
            (root / "results/s.json").write_text('{"n": 42}', encoding="utf-8")
            (root / "results/dup.csv").write_text("k,v\nx,0.36\nx,0.36\n", encoding="utf-8")  # no unique key
            files = sorted((root / "results").iterdir())
            cells = rosauto.locator_cells(root, files)
            with mock.patch.object(rosauto, "locator_cells", side_effect=AssertionError("re-parsed")):
                got = rosauto.locator_candidates(root, "0.36", roschecks.value_matches_cell, files, cells)
                self.assertEqual(got, [("results/t.csv", "term=a:est")])
                self.assertEqual(rosauto.locator_candidates(root, "42", roschecks.value_matches_cell, files, cells),
                                 [("results/s.json", "$.n")])


if __name__ == "__main__":
    unittest.main()
