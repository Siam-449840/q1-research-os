"""v4.1.3: each test fails on v4.1.2."""
from __future__ import annotations

import ast
import builtins
import importlib
import contextlib
import csv
import email.message
import errno
import io
import json
import os
import re
import shutil
import sys
import urllib.error
import urllib.parse
import tempfile
import unittest
from unittest import mock
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bin"))
import rosauto  # noqa: E402
import rosbase  # noqa: E402
import roschecks  # noqa: E402
import rosctl  # noqa: E402
import rosgraph  # noqa: E402
import rosio  # noqa: E402
import roslang  # noqa: E402
import rosrefs  # noqa: E402
import rosscreen  # noqa: E402
import rossearch  # noqa: E402
import rosstages  # noqa: E402
import rosstats  # noqa: E402


class TestFilesOnDisk(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)

    def test_a_name_as_long_as_the_disk_allows_is_written(self):
        path = self.dir / ("n" * 250 + ".md")
        rosio.atomic_write_text(path, "x")
        self.assertEqual(path.read_text(encoding="utf-8"), "x")

    def test_a_row_another_program_added_meanwhile_is_kept(self):
        path = self.dir / "log.csv"
        path.write_bytes(b"a\n")
        real = Path.open

        def full(p, mode="r", *a, **k):
            fh = real(p, mode, *a, **k)
            if mode != "ab":
                return fh

            class Full:
                def __enter__(self): return self
                def __exit__(self, *x): fh.close()
                def fileno(self): return fh.fileno()
                def truncate(self, n): return fh.truncate(n)

                def write(self, data):
                    fh.write(added)
                    raise OSError(errno.ENOSPC, "full")
            return Full()
        for added, left in ((b"other\n", b"a\nother\n"), (b"mi", b"a\n")):  # someone else's row; the first part of ours
            path.write_bytes(b"a\n")
            with mock.patch.object(Path, "open", full), self.assertRaises(OSError):
                rosio.append_text(path, "mine\n")
            self.assertEqual(path.read_bytes(), left)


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

    def test_every_file_is_written_whole_or_not_at_all(self):
        """A plain write is cut off by a full disk or a killed process: only throwaway files may use one."""
        plain = re.compile(r"""\.write_(text|bytes)\(|\.open\(["'][wa]|shutil\.copy(file|2)?\(""")
        throwaway = re.compile(r"\b(tmp|doc|sig|allowed)\.|Path\(td\)|Path\(tmp\)|copyfile\(src, dst\)|encoding=encoding|\bpack / |\bout / |out_dir / |stage_dir / ")
        offenders = []
        for f in sorted((ROOT / "bin").glob("*.py")):
            if f.name in {"rosio.py", "roseval.py", "gen_matrix_doc.py"}:
                continue
            for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
                if plain.search(line) and "atomic_" not in line and not throwaway.search(line) and "path.write_bytes(data)" not in line:
                    offenders.append(f"{f.name}:{n}: {line.strip()[:90]}")
        self.assertEqual(offenders, [], "use rosio")

    def test_a_read_only_file_is_not_replaced(self):
        self.path.chmod(0o444)
        self.addCleanup(self.path.chmod, 0o644)
        if os.access(self.path, os.W_OK):
            self.skipTest("this user may write read-only files")
        with self.assertRaises(PermissionError):
            rosio.atomic_write_text(self.path, "new")
        self.assertEqual(self.path.read_text(encoding="utf-8"), "record_id,title\nR1,kept\n")

    @unittest.skipIf(os.name == "nt", "file modes")
    def test_a_rewritten_file_keeps_its_mode_and_a_link_stays_a_link(self):
        self.path.chmod(0o600)
        link = self.path.with_name("link.csv")
        link.symlink_to(self.path)
        rosio.atomic_write_text(link, "new\n")
        self.assertTrue(link.is_symlink())
        self.assertEqual((self.path.read_text(encoding="utf-8"), self.path.stat().st_mode & 0o777), ("new\n", 0o600))

    def test_a_row_that_does_not_fit_is_taken_off_again(self):
        before = self.path.read_bytes()
        real = os.fstat

        class Full(io.FileIO):  # takes ten bytes, then the disk is full
            def write(self, data):
                if real(self.fileno()).st_size >= len(before) + 10:
                    raise OSError(errno.ENOSPC, "No space left on device")
                return super().write(data[:10])
        with mock.patch.object(Path, "open", lambda p, mode, buffering: Full(str(p), mode)):
            with self.assertRaises(OSError):
                rosio.append_text(self.path, "R2,a title that is longer than ten bytes\n")
        self.assertEqual(self.path.read_bytes(), before)

    def test_a_full_disk_is_said_in_plain_words_with_the_command_to_repeat(self):
        for error in (OSError(errno.ENOSPC, "No space left on device", "ledgers/RUN_LOG.csv"),
                      shutil.Error([("a", "b", "[Errno 28] No space left on device: 'b'")])):
            err = io.StringIO()
            with mock.patch.object(rosctl, "cmd_status", side_effect=error), contextlib.redirect_stderr(err):
                self.assertEqual(rosctl.main(["status"]), 1)
            self.assertIn("the disk is full", err.getvalue())
            self.assertIn("rosctl status", err.getvalue())
        with mock.patch.object(rosctl, "cmd_status", side_effect=PermissionError(errno.EACCES, "no")):
            self.assertRaises(PermissionError, rosctl.main, ["status"])

    def test_raw_data_without_its_provenance_row_is_not_kept(self):
        """The file stayed, so the same command was refused for ever: "raw data is never overwritten"."""
        root, src = Path(self.tmp.name), Path(self.tmp.name) / "plots.csv"
        src.write_text("a\n1\n", encoding="utf-8")
        args = (root, src, "D1", "restricted", "agreement", "not applicable: no people", "letter", "", rosbase.sha256_file)
        with mock.patch.object(rosauto, "append_row", side_effect=OSError(errno.ENOSPC, "full")):
            self.assertRaises(OSError, rosauto.add_local_dataset, *args)
        self.assertFalse((root / "data/raw/D1/plots.csv").exists())
        self.assertEqual(rosauto.add_local_dataset(*args)["dataset_id"], "D1")
        self.assertTrue((root / "data/raw/D1/plots.csv").is_file())

    def test_an_init_that_was_cut_short_can_be_run_again(self):
        target = Path(self.tmp.name) / "new"
        (target / "ledgers").mkdir(parents=True)
        (target / "AGENTS.md").write_bytes((ROOT / "core/CONSTITUTION.md").read_bytes()[:500])
        self.assertEqual(rosctl.init_collisions(target), [])
        (target / "AGENTS.md").write_text("my own rules\n", encoding="utf-8")
        self.assertEqual(rosctl.init_collisions(target), ["AGENTS.md"])

    def test_a_damaged_project_file_is_named_with_the_way_back(self):
        """Excel's plain CSV is not UTF-8: every command ended in a page of Python with no file name in it."""
        root = Path(self.tmp.name)
        (root / ".ros").mkdir()
        state = root / rosbase.STATE_FILE
        state.write_text('{"version": 3', encoding="utf-8")
        with self.assertRaisesRegex(rosio.Unreadable, r"state\.json cannot be read.*git checkout"):
            rosbase.load_state(root)
        self.path.write_bytes("record_id,title\nR1,Müller\n".encode("cp1252"))
        err = io.StringIO()
        with mock.patch.object(rosctl, "cmd_status", side_effect=lambda a: rosbase.read_csv(self.path)), contextlib.redirect_stderr(err):
            self.assertEqual(rosctl.main(["status"]), 1)
        self.assertRegex(err.getvalue(), r"SCREENING_LOG\.csv cannot be read: it is not UTF-8 text.*CSV UTF-8.*git checkout -- SCREENING_LOG\.csv")
        with mock.patch.object(csv, "DictReader", side_effect=csv.Error("line contains NUL")), self.assertRaises(rosio.Unreadable):
            rosbase.read_csv(self.path)
        (root / rosstages.MANIFEST).write_bytes(b"\xff\xfe\n")
        self.assertIn("not valid JSON", rosstages.read_manifest(root)[1][0])

    def test_every_project_table_is_opened_through_the_reader_that_names_it(self):
        self.assertEqual([f.name for f in sorted((ROOT / "bin").glob("ros*.py")) if f.name != "rosio.py"
                          and re.search(r"open\([^)]*utf-8-sig", f.read_text(encoding="utf-8"))], [])

    def test_an_obsidian_export_that_was_cut_short_can_be_run_again(self):
        root = Path(self.tmp.name)
        with mock.patch.object(rosgraph, "build_citation_graph", side_effect=OSError(errno.ENOSPC, "full")):
            self.assertRaises(OSError, rosgraph.export_obsidian_vault, root)
        (root / "literature/obsidian_vault/papers/x.md").write_text("half", encoding="utf-8")
        rosgraph.export_obsidian_vault(root)
        self.assertEqual(list((root / "literature/obsidian_vault").rglob("x.md")), [])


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

    def test_a_long_wait_is_kept_and_said_on_screen(self):
        ok = mock.MagicMock()
        ok.__enter__.return_value = mock.Mock(status=200, read=mock.Mock(return_value=b"{}"))
        with mock.patch.object(rosrefs.urllib.request, "urlopen", side_effect=[_http_error(429, "36"), ok]), \
                mock.patch.object(rosrefs.time, "sleep") as sleep, contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(rosrefs.http_fetch("https://api.openalex.org/works?search=x", {}), (200, "{}"))
        sleep.assert_called_once_with(36.0)
        self.assertIn("wait 36 seconds", err.getvalue())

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


class TestNoUnknownNames(unittest.TestCase):
    def test_every_name_used_in_bin_exists(self):
        """A forgotten import stays hidden until its line runs: look at all lines."""
        unknown = []
        for path in sorted(Path(rosrefs.__file__).parent.glob("*.py")):
            module = importlib.import_module(path.stem)
            tree = ast.parse(path.read_text(encoding="utf-8"))
            known = set(dir(builtins)) | set(dir(module))
            for n in ast.walk(tree):
                if isinstance(n, ast.Name) and not isinstance(n.ctx, ast.Load):
                    known.add(n.id)
                elif isinstance(n, ast.arg):
                    known.add(n.arg)
                elif isinstance(n, (ast.FunctionDef, ast.ClassDef, ast.ExceptHandler)):
                    known.add(n.name)
                elif isinstance(n, (ast.Import, ast.ImportFrom)):
                    known.update((a.asname or a.name).split(".")[0] for a in n.names)
            unknown += [f"{path.name}:{n.lineno} {n.id}" for n in ast.walk(tree)
                        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load) and n.id not in known]
        self.assertEqual(unknown, [])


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
