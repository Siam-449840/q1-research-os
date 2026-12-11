"""v4.1.3: each test fails on v4.1.2."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bin"))
import rosbase  # noqa: E402
import roschecks  # noqa: E402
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


if __name__ == "__main__":
    unittest.main()
