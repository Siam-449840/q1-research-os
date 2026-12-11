"""Every `rosctl ...` command a NEXT hint tells a researcher or a small brain to run must parse with the real CLI."""
import contextlib
import io
import re
import shlex
import sys
import unittest
from pathlib import Path

FW = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FW / "bin"))
import rosctl  # noqa: E402


def hint_commands(hints):
    for code, text in hints:
        for seg in re.findall(r"rosctl\s+([^;()]+)", text):
            seg = re.split(r",\s*then\b|\s+then\b|\s{3,}", seg)[0].strip().rstrip(".,:")
            seg = re.sub(r"<[^>]+>", "X", seg)  # <placeholder> -> a value
            seg = re.sub(r"(\w+)(\|[\w-]+)+", r"\1", seg)  # a|b|c -> a
            yield code, seg


def broken(hints):
    parser = rosctl.build_parser()
    out = []
    for code, seg in hint_commands(hints):
        with contextlib.redirect_stderr(io.StringIO()) as err:
            try:
                parser.parse_args(shlex.split(seg))
            except SystemExit:
                out.append(f"{code}: rosctl {seg} -> {err.getvalue().strip().splitlines()[-1]}")
    return out


class TestNextHintsParse(unittest.TestCase):
    def test_every_hint_command_parses(self):
        self.assertEqual(broken(rosctl.NEXT_HINTS), [])

    def test_the_checker_catches_a_wrong_hint(self):
        wrong = [("C133", "rosctl screen --id <record> --decision include|exclude --reason \"x\""),
                 ("C141", "rosctl eval --brain deterministic   (re-run)")]
        self.assertEqual(len(broken(wrong)), 2)


if __name__ == "__main__":
    unittest.main()
