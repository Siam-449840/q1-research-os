"""Every text read/write names its encoding: Windows defaults to cp1252 and crashes on UTF-8 bytes (CI windows)."""
import ast
import sys
import tempfile
import unittest
from pathlib import Path

FW = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FW / "bin"))
# receivers whose .open() is not a text file: os.open (fd), webbrowser, zip/tar members, urllib openers
NOT_TEXT_OPEN = {"os", "webbrowser", "tarfile", "zipfile", "zf", "opener", "tf", "t"}


def missing_encoding(tree: ast.AST):
    for n in ast.walk(tree):
        if not isinstance(n, ast.Call):
            continue
        kw = {k.arg for k in n.keywords}
        if "encoding" in kw or None in kw:
            continue
        fn = n.func
        name = fn.attr if isinstance(fn, ast.Attribute) else (fn.id if isinstance(fn, ast.Name) else "")
        recv = fn.value.id if isinstance(fn, ast.Attribute) and isinstance(fn.value, ast.Name) else ""
        if name in ("read_text", "write_text") and isinstance(fn, ast.Attribute) and not recv.startswith("ros"):
            yield n.lineno, name  # rosbase.read_text(path) is the project helper, not Path.read_text
        elif name == "open":
            if isinstance(fn, ast.Attribute) and recv in NOT_TEXT_OPEN:
                continue
            args = n.args if isinstance(fn, ast.Attribute) else n.args[1:]
            mode = args[0].value if args and isinstance(args[0], ast.Constant) else "r"
            for k in n.keywords:
                if k.arg == "mode" and isinstance(k.value, ast.Constant):
                    mode = k.value.value
            if "b" not in str(mode):
                yield n.lineno, f"open({mode!r})"


class TestEncodingLint(unittest.TestCase):
    def test_no_text_io_without_explicit_encoding(self):
        bad = []
        for folder in ("bin", "tests", "packaging", "skills"):
            for f in sorted((FW / folder).rglob("*.py")):
                for line, what in missing_encoding(ast.parse(f.read_text(encoding="utf-8"))):
                    bad.append(f"{f.relative_to(FW)}:{line} {what}")
        self.assertEqual(bad, [], "add encoding='utf-8' (or 'utf-8-sig' for CSV reads)")

    def test_lint_catches_a_bare_call(self):
        tree = ast.parse("p.read_text()\nq.open('w')\nopen(x)\nos.open(x, 1)\np.open('rb')\nread_text(p)\nrosbase.read_text(p)\n")
        self.assertEqual([w for _, w in missing_encoding(tree)], ["read_text", "open('w')", "open('r')"])

    def test_read_text_drops_bom_and_survives_bad_bytes(self):
        import rosbase
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "m.md"
            p.write_bytes(b"\xef\xbb\xbfTitle \x81 ok")
            self.assertEqual(rosbase.read_text(p), "Title � ok")
            self.assertEqual(rosbase.read_text(Path(d)), "")  # a folder is not a file


if __name__ == "__main__":
    unittest.main()
