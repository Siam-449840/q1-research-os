"""v4.1.5: each test fails on v4.1.4."""
from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bin"))
import rosbase  # noqa: E402
import rosctl  # noqa: E402
import rosquick  # noqa: E402
import rosrefs  # noqa: E402

TITLE = "Array programming with NumPy"


def registry(title=TITLE, retracted=False, published="", work_type="journal-article"):
    """doi.org + OpenAlex answers for one DOI; everything else is 404."""
    meta = {"title": title, "type": work_type, "issued": {"date-parts": [[2020]]}, "author": [{"family": "Harris"}]}
    if published:
        meta["relation"] = {"is-preprint-of": [{"id-type": "doi", "id": published}]}

    def fetch(url, _headers):
        if url.startswith("https://doi.org/"):
            return 200, json.dumps(meta)
        if "api.openalex.org" in url:
            return 200, json.dumps({"is_retracted": retracted})
        return 404, ""
    return fetch


class TestQuickVerifyBareDoi(unittest.TestCase):
    """`rosctl quick verify <doi>` called every real paper a title_mismatch: a bare DOI has no title to compare."""

    def verify(self, target, fetch):
        with tempfile.TemporaryDirectory() as td:
            res = rosquick.quick_verify([target], out_dir=Path(td) / "q", fetch=fetch)
            return res, Path(res["summary_file"]).read_text(encoding="utf-8")

    def test_real_doi_passes_and_shows_the_registered_title(self):
        res, summary = self.verify("10.1038/s41586-020-2649-2", registry())
        self.assertTrue(res["ok"])
        self.assertEqual(res["rows"][0]["status"], "doi_exists")  # not "verified": no title was compared
        self.assertIn(TITLE, summary)
        self.assertIn("compare", summary)

    def test_bad_dois_still_fail(self):
        for want, fetch in (("not_found", lambda _u, _h: (404, "")),
                            ("retracted", registry(retracted=True)),
                            ("preprint_superseded", registry(published="10.1000/final", work_type="posted-content")),
                            ("title_mismatch", registry(title=""))):  # nothing to show the reader: do not pass it
            res, _ = self.verify("10.1000/x", fetch)
            self.assertEqual((res["ok"], res["rows"][0]["status"]), (False, want))

    def test_a_bib_entry_without_a_title_still_fails(self):
        with tempfile.TemporaryDirectory() as td:
            bib = Path(td) / "r.bib"
            bib.write_text("@article{k,\n doi={10.1000/x}\n}\n", encoding="utf-8")
            res, _ = self.verify(str(bib), registry())
        self.assertEqual((res["ok"], res["rows"][0]["status"]), (False, "title_mismatch"))

    def test_cli_tells_the_reader_to_compare_the_title(self):
        out = io.StringIO()
        with tempfile.TemporaryDirectory() as td, mock.patch.object(rosrefs, "http_fetch", registry()), \
                contextlib.redirect_stdout(out):
            code = rosctl.main(["quick", "verify", "10.1038/s41586-020-2649-2", "--out", str(Path(td) / "q")])
        self.assertEqual(code, 0)
        self.assertIn(TITLE, out.getvalue())


if __name__ == "__main__":
    unittest.main()
