"""v4.1.1 round 2, Gates 3-7: regression tests for the verified algorithm, connector, docs and CI fixes.
Each test fails on 4e1b222."""
import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest import mock

FW = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FW / "bin"))
import rosaccess  # noqa: E402
import rosauto  # noqa: E402
import roshermes  # noqa: E402
import roslatex  # noqa: E402
import rospdfimg  # noqa: E402
import rosrefs  # noqa: E402
import rosrender  # noqa: E402
import rossearch  # noqa: E402


class TestLatexText(unittest.TestCase):
    def test_bold_citation_never_leaks_a_stash_token(self):
        out = roslatex._convert_inline("**bold [@doe2024]** and *see @smith2020*")
        self.assertEqual(out, r"\textbf{bold \cite{doe2024}} and \textit{see \cite{smith2020}}")
        self.assertNotIn("@@TEX", out)

    def test_scientific_unicode_becomes_latex(self):
        out = roslatex._tex_escape("RMSE ≤ 0.5 ± 0.1, r ≥ 0.9, Δ − 2 × 3 at 20 °C, α = β, 5 μm, m²")
        for raw in "≤±≥−×°αβμ²":
            self.assertNotIn(raw, out)
        for cmd in (r"$\leq$", r"$\pm$", r"$\geq$", r"$-$", r"$\times$", r"\textdegree{}", r"$\alpha$", r"$\beta$",
                    r"$\mu$", r"\textsuperscript{2}"):
            self.assertIn(cmd, out)

    def test_currency_is_text_and_math_stays_math(self):
        self.assertEqual(roslatex._tex_escape("costs $50 and $100 per ha"), r"costs \$50 and \$100 per ha")
        self.assertEqual(roslatex._tex_escape("we fit $y = a_1 x$ and $b$"), "we fit $y = a_1 x$ and $b$")


class TestRenderAndExtract(unittest.TestCase):
    def test_libreoffice_runs_on_a_private_profile(self):
        seen = {}

        def fake_run(cmd, **kw):
            seen["cmd"] = cmd
            Path(cmd[cmd.index("--outdir") + 1], "m.pdf").write_bytes(b"%PDF")
            return mock.Mock(returncode=0, stderr="")
        with tempfile.TemporaryDirectory() as d, mock.patch.object(rosrender.subprocess, "run", fake_run):
            rosrender.docx_to_pdf("soffice", Path(d, "m.docx"), Path(d))
        prof = [a for a in seen["cmd"] if a.startswith("-env:UserInstallation=file:")]
        self.assertEqual(len(prof), 1, seen["cmd"])
        self.assertEqual(seen["cmd"].index(prof[0]), 1)  # before --headless: LibreOffice reads it first

    def test_pdfimages_names_carry_the_page(self):
        self.assertEqual(rospdfimg._page_from_filename("emb-004-001.png", "embedded"), "4")
        self.assertEqual(rospdfimg._page_from_filename("emb-p007-000.png", "embedded"), "7")
        self.assertIn('"-png", "-p", "-f", "1"', (FW / "bin/rospdfimg.py").read_text(encoding="utf-8"))


ZOTERO_SCHEMA = """
CREATE TABLE items (itemID INTEGER PRIMARY KEY, key TEXT);
CREATE TABLE fields (fieldID INTEGER PRIMARY KEY, fieldName TEXT);
CREATE TABLE itemDataValues (valueID INTEGER PRIMARY KEY, value TEXT);
CREATE TABLE itemData (itemID INTEGER, fieldID INTEGER, valueID INTEGER);
CREATE TABLE itemAttachments (itemID INTEGER, parentItemID INTEGER, path TEXT, contentType TEXT);
"""


class TestZoteroLiveLibrary(unittest.TestCase):
    def test_reads_rows_still_in_the_wal_of_a_running_zotero(self):
        with tempfile.TemporaryDirectory() as d:
            data = Path(d)
            (data / "storage/ATT1").mkdir(parents=True)
            (data / "storage/ATT1/paper.pdf").write_bytes(b"%PDF-1.4")
            with closing(sqlite3.connect(data / "zotero.sqlite")) as zotero:  # stays open, like Zotero 7
                zotero.execute("PRAGMA journal_mode=WAL")
                zotero.execute("PRAGMA wal_autocheckpoint=0")
                zotero.executescript(ZOTERO_SCHEMA)
                zotero.executescript(
                    "INSERT INTO items VALUES (1, 'PARENT'), (2, 'ATT1');"
                    "INSERT INTO fields VALUES (1, 'DOI');"
                    "INSERT INTO itemDataValues VALUES (1, 'https://dx.doi.org/10.1000/x1');"
                    "INSERT INTO itemData VALUES (1, 1, 1);"
                    "INSERT INTO itemAttachments VALUES (2, 1, 'storage:paper.pdf', 'application/pdf');")
                zotero.commit()
                self.assertTrue(Path(f"{data / 'zotero.sqlite'}-wal").stat().st_size > 0)
                found = rosaccess.zotero_pdf(data, "10.1000/x1")
            self.assertEqual(found, data / "storage/ATT1/paper.pdf")


class TestConnectors(unittest.TestCase):
    def test_openalex_results_carry_author_names(self):
        self.assertIn("authorships", rosauto.OPENALEX_FIELDS.split(","))
        papers = rossearch.normalize_openalex({"results": [{
            "display_name": "Yield transfer", "doi": "https://doi.org/10.1/x", "publication_year": 2024,
            "authorships": [{"author": {"display_name": "Jane Doe"}}, {"author": {"display_name": "Ali Khan"}},
                            {"author": None}, "junk"]}]})
        self.assertEqual(papers[0]["authors"], "Jane Doe; Ali Khan")

    def test_saved_s2_key_reaches_both_semantic_scholar_calls(self):
        sent = []

        def fetch(url, headers):
            sent.append(dict(headers))
            return 404, ""
        with mock.patch.dict("os.environ", {}, clear=False) as env, \
                mock.patch("rosconfig.get", lambda key, env=None: "saved-key" if key == "s2_api_key" else ""):
            env.pop("S2_API_KEY", None)
            rosrefs._s2_published_doi("10.48550/arxiv.1", fetch)
            lad = rosaccess.Ladder(Path(tempfile.gettempdir()), "k", "10.1/x", fetch, None, {})
            with mock.patch.object(lad, "log"):
                rosaccess.semantic_scholar(lad)
        self.assertEqual([h.get("x-api-key") for h in sent], ["saved-key", "saved-key"])


class TestOpenAlexKey(unittest.TestCase):
    def test_the_saved_key_goes_to_openalex_only(self):
        seen = []

        class Answer:
            status = 200

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def read(self, n):
                return b"{}"

        def opened(req, timeout):
            seen.append(req.full_url)
            return Answer()
        with mock.patch("rosconfig.get", lambda key, env=None: "k&y" if key == "openalex_api_key" else ""), \
                mock.patch("urllib.request.urlopen", opened):
            for url in ("https://api.openalex.org/works?search=x", "https://api.openalex.org/works/W1",
                        "https://api.crossref.org/works?query=x", "https://api.openalex.org.example.com/works"):
                rosrefs.http_fetch(url, {})
        self.assertEqual([("api_key=k%26y" in u) for u in seen], [True, True, False, False], seen)

    def test_crossref_figures_are_no_papers(self):
        body = '{"message": {"total-results": 2, "items": [{"type": "component", "title": ["Figure 5"], "DOI": "10.1/a/fig-5"},' \
               ' {"type": "journal-article", "title": ["A paper"], "DOI": "10.1/a"}]}}'
        found = rossearch.search_crossref("x", lambda url, headers: (200, body))
        self.assertEqual([p["title"] for p in found["papers"]], ["A paper"])


class TestHermesRedos(unittest.TestCase):
    def test_both_redos_bypasses_are_closed_and_normal_patterns_pass(self):
        for bad in (r"\w+\w+\w+\w+$", r"((a|ab)){25}", r"(a+)+$"):
            with self.assertRaises(ValueError, msg=bad):
                roshermes.validate_safe_pattern(bad)
        for ok in (r"\d+\.\d+", r"\s*\w+", r"\b(?:RMSE|MAE)\b", r"[A-Z]{2,}\d{3}", r"(foo|bar)\s+\w+", r"\d{4}-\d{2}"):
            self.assertEqual(roshermes.validate_safe_pattern(ok), ok)


class TestDocsAndCi(unittest.TestCase):
    def test_ci_checks_studio_js_and_install_sh(self):
        ci = (FW / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        self.assertIn("node --check apps/studio/studio.js", ci)
        self.assertIn("bash -n install.sh", ci)
        rel = (FW / ".github/workflows/release.yml").read_text(encoding="utf-8")
        for path in ('"core/**"', '"skills/**"', '"templates/**"', '"domains/**"', '"tools.lock"'):
            self.assertIn(path, rel)

    def test_playbooks_and_constitution_match_the_gates(self):
        self.assertIn("DATA_CARD.md` (>= 120 words", (FW / "skills/q1-pipeline/stages/04_data.md").read_text(encoding="utf-8"))
        self.assertIn('require_file(root, "data/DATA_CARD.md", rep, 120)', (FW / "bin/rosstages.py").read_text(encoding="utf-8"))
        const = (FW / "core/CONSTITUTION.md").read_text(encoding="utf-8")
        for need in ("UNKNOWN — needs researcher", "human_review", "rosctl context <stage>", ".agent/skills", "revision"):
            self.assertIn(need, const)
        import json
        guide = json.loads((FW / "apps/studio/guide.json").read_text(encoding="utf-8"))
        protocol = " ".join(guide["stages"]["protocol"]["en"]["ai"]).lower()
        self.assertNotIn("gap hunt", protocol)  # stage_protocol runs no gap hunt
        self.assertFalse((FW / "skills/q1-literature/scripts/snowball_openalex.py").exists())  # rosctl snowball replaced it


if __name__ == "__main__":
    unittest.main()
