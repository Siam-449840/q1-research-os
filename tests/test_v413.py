"""v4.1.3: each test fails on v4.1.2."""
from __future__ import annotations

import re
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bin"))
import rosbase  # noqa: E402
import roschecks  # noqa: E402
import rosscreen  # noqa: E402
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


if __name__ == "__main__":
    unittest.main()
