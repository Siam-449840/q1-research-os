"""The mutation harness itself: targets must stay locatable, and the locator must not guess."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "mutation"))
import run as mutation_run  # noqa: E402
from mutants import PHASES  # noqa: E402

REPO = Path(__file__).resolve().parents[1]


class TestMutationHarness(unittest.TestCase):
    def test_every_mutant_target_occurs_exactly_once_so_no_mutant_is_silently_skipped(self):
        bad = []
        for name, spec in PHASES.items():
            for i, (rel, old, new) in enumerate(spec["mutants"], 1):
                path, outcome = mutation_run.locate(REPO, rel, old)
                if not path:
                    bad.append(f"{name} M{i:02d} {outcome}: {old[:60]!r}")
                elif old == new:
                    bad.append(f"{name} M{i:02d} mutates nothing")
        self.assertEqual(bad, [])

    def test_every_phase_names_existing_test_modules(self):
        for name, spec in PHASES.items():
            for mod in spec["tests"] or []:
                self.assertTrue((REPO / (mod.replace(".", "/") + ".py")).is_file(), f"{name}: {mod}")

    def test_locate_reports_missing_and_ambiguous_targets_instead_of_guessing(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "bin").mkdir()
            (root / "bin/rosa.py").write_text("x = 1\ny = 2\ny = 2\n", encoding="utf-8")
            (root / "bin/rosb.py").write_text("z = 3\nx = 1\n", encoding="utf-8")
            self.assertEqual(mutation_run.locate(root, None, "w = 0"), (None, "SKIPPED"))
            self.assertEqual(mutation_run.locate(root, None, "y = 2"), (None, "ERROR"))  # twice in one file
            self.assertEqual(mutation_run.locate(root, None, "x = 1"), (None, "ERROR"))  # in two files
            self.assertEqual(mutation_run.locate(root, None, "z = 3"), (root / "bin/rosb.py", None))
            self.assertEqual(mutation_run.locate(root, "bin/rosa.py", "x = 1"), (root / "bin/rosa.py", None))

    def test_run_tests_tells_a_failing_test_from_tests_that_never_ran(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "tests").mkdir()
            (root / "tests/test_ok.py").write_text("import unittest\nclass T(unittest.TestCase):\n    def test_a(self): pass\n", encoding="utf-8")
            self.assertEqual(mutation_run.run_tests(root, None, 60), "PASS")  # discover mode
            self.assertEqual(mutation_run.run_tests(root, ["tests.test_ok"], 60), "PASS")  # module mode
            (root / "tests/test_bad.py").write_text("import unittest\nclass T(unittest.TestCase):\n    def test_b(self): self.fail()\n", encoding="utf-8")
            self.assertEqual(mutation_run.run_tests(root, None, 60), "FAIL")
            self.assertEqual(mutation_run.run_tests(root, ["tests.test_bad"], 60), "FAIL")
            self.assertEqual(mutation_run.run_tests(root, ["tests.test_missing_module"], 60), "FAIL")  # import error is a failure
            self.assertEqual(mutation_run.run_tests(root, ["--no-such-option"], 60), "ERROR")  # usage error: nothing ran


if __name__ == "__main__":
    unittest.main()
