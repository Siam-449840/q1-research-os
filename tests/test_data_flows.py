"""AST-pinned outbound network and data-flow hygiene tests (docs/DATA_FLOWS.md)."""

from __future__ import annotations

import ast
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_rosctl import rosctl  # noqa: E402

FW = rosctl.FRAMEWORK_ROOT
NET_MODULES = {"urllib", "http", "socket", "webbrowser", "ftplib", "smtplib", "xmlrpc"}
FORBIDDEN_HTTP_DEPS = {"requests", "httpx", "aiohttp", "curl_cffi", "selenium", "playwright"}
FORBIDDEN_URLS_RE = re.compile(r"https?://[^/\s]*(?:sci-hub|libgen|annas-archive|scholar\.google\.)", re.I)


def _imported_roots(path: Path) -> set:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    roots = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                roots.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            roots.add(node.module.split(".")[0])
    return roots


class TestDataFlowsAudit(unittest.TestCase):
    def test_every_network_module_in_bin_is_documented_in_data_flows(self):
        doc_path = FW / "docs/DATA_FLOWS.md"
        self.assertTrue(doc_path.is_file(), "docs/DATA_FLOWS.md is missing")
        doc = doc_path.read_text(encoding="utf-8")
        for py in sorted((FW / "bin").glob("*.py")):
            roots = _imported_roots(py)
            rel = py.relative_to(FW).as_posix()
            self.assertEqual(
                roots & FORBIDDEN_HTTP_DEPS, set(),
                f"{rel} imports forbidden non-stdlib HTTP/scraping dependency: {roots & FORBIDDEN_HTTP_DEPS}",
            )
            if roots & NET_MODULES:
                self.assertIn(f"`{rel}`", doc, f"{rel} imports {sorted(roots & NET_MODULES)} but is missing from docs/DATA_FLOWS.md")

    def test_no_shadow_library_or_google_scholar_urls_in_bin(self):
        for py in sorted((FW / "bin").glob("*.py")):
            text = py.read_text(encoding="utf-8")
            m = FORBIDDEN_URLS_RE.search(text)
            self.assertIsNone(m, f"{py.name} contains forbidden shadow-library or scraping URL: {m.group(0) if m else ''}")


if __name__ == "__main__":
    unittest.main()
