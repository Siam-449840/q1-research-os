"""Tests for C128 (read-before-work context gate), C129 (scope creep / over-engineering),
C131 (analysis hygiene: vacuous tests, unseeded ML, undeclared imports), and
C132 (output hygiene: NaN/mock outputs, leaked secrets/home paths, unresolved UNKNOWN markers)."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_rosctl import ProjectCase, quiet, rosctl  # noqa: E402


def _make_valid_summary(proj: Path, manifest: dict) -> str:
    """Build an honest verbatim reading summary from every file in `manifest`."""
    blocks = [f"# Context summary for {manifest['stage']}\n"]
    for item in manifest["files"]:
        ref = item["path"]
        target = rosctl.roscontext._resolve_manifest_path(proj, ref)
        assert target is not None, ref
        lines = target.read_text(encoding="utf-8").splitlines()
        picked_ln, picked_txt = 1, ""
        for idx, ln in enumerate(lines, 1):
            clean = ln.strip().replace('"', "'")
            if len(clean) >= 12 and '"' not in ln:
                picked_ln, picked_txt = idx, ln.strip()[:80]
                break
        if not picked_txt:
            # fallback: pick a 20-char slice without double quotes from full text
            raw = " ".join(target.read_text(encoding="utf-8").split())
            picked_txt = raw.replace('"', "")[:40]
            # find a real quote slice directly in raw
            for part in raw.split('"'):
                if len(part.strip()) >= 12:
                    picked_txt = part.strip()[:60]
                    break
        blocks.append(f"## File: {ref}\n- L{picked_ln}: \"{picked_txt}\" — verified reading\n")
    return "\n".join(blocks)


class TestContextGateC128(ProjectCase):
    def test_c128_context_missing_summary_and_fabricated_quote_block_and_valid_passes(self):
        # 1. Generate reading manifest for intake
        code, out = quiet(rosctl.main, ["context", "intake"])
        self.assertEqual(code, 0, out)
        mpath = self.proj / ".ros/context/intake_manifest.json"
        self.assertTrue(mpath.is_file())
        manifest = json.loads(mpath.read_text())
        self.assertTrue(manifest["files"])
        self.assertTrue(any(f["role"] == "context_brief" for f in manifest["files"]))

        # 2. Missing summary blocks both `--check` and `rosctl gate intake`
        code, out = quiet(rosctl.main, ["context", "intake", "--check"])
        self.assertEqual(code, 1)
        self.assertIn("missing context summary", out)
        rep = rosctl.run_stage_checks(self.proj, rosctl.load_state(self.proj), "intake")
        self.assertTrue(any("missing context summary" in b for b in rep.blockers))

        # 3. Fabricated quote blocks
        bad = _make_valid_summary(self.proj, manifest)
        first_path = manifest["files"][0]["path"]
        bad = bad.replace(f"## File: {first_path}\n", f'## File: {first_path}\n- L1: "This sentence never existed in any file whatsoever" — fake\n', 1)
        summary_file = self.proj / ".ros/context/intake_run1.md"
        summary_file.write_text(bad, encoding="utf-8")
        rep_bad = rosctl.check_context_summary(self.proj, "intake")
        self.assertFalse(rep_bad.ok)
        self.assertTrue(any("fabricated or misquoted" in b for b in rep_bad.blockers), rep_bad.blockers)

        # 4. Omitted manifest file blocks
        partial = "\n".join(bad.splitlines()[:-3])
        summary_file.write_text(partial, encoding="utf-8")
        rep_part = rosctl.check_context_summary(self.proj, "intake")
        self.assertFalse(rep_part.ok)
        self.assertTrue(any("omits manifest file" in b for b in rep_part.blockers), rep_part.blockers)

        # 5. Complete verbatim summary saved via --save-from passes cleanly
        good = _make_valid_summary(self.proj, manifest)
        tmp_md = self.proj / "notes_ctx.md"
        tmp_md.write_text(good, encoding="utf-8")
        code, out = quiet(rosctl.main, ["context", "intake", "--save-from", str(tmp_md), "--run", "run2"])
        self.assertEqual(code, 0, out)
        self.assertTrue((self.proj / ".ros/context/intake_run2.md").is_file())
        self.assertTrue(rosctl.check_context_summary(self.proj, "intake").ok)

    def test_c128_studio_agent_task_writes_context_manifest(self):
        studio = rosctl.rosstudio.Studio(rosctl, self.proj)
        code, payload = studio.agent_task({}, {"stage": "intake"})
        self.assertEqual(code, 200)
        self.assertEqual(payload["context_manifest"], ".ros/context/intake_manifest.json")
        self.assertTrue((self.proj / ".ros/context/intake_manifest.json").is_file())
        self.assertTrue(payload["manifest_files"])


class TestScopeCreepC129(ProjectCase):
    def test_c129_blocks_unrequested_boilerplate_orphan_scripts_and_unused_deps(self):
        self.write("protocol/PROTOCOL.md", "# Protocol\nRun analysis/01_fit.py.\n")
        self.write("analysis/01_fit.py", "import json\nprint(json.dumps({'ok': 1}))\n")
        self.write("ledgers/RUN_LOG.csv", "timestamp_utc,command,git_commit,exit_code,duration_s,notes\n"
                                          "2026-12-07T00:00:00Z,python analysis/01_fit.py,abc,0,0.1,\n")
        self.write("requirements.txt", "# stdlib only\n")
        self.assertTrue(rosctl.check_scope_creep(self.proj, "analysis").ok)

        # Unrequested Dockerfile + dashboard server + orphan script + unused dependency
        self.write("Dockerfile", "FROM python:3.12\n")
        self.write("analysis/99_dashboard_server.py", "print('hello')\n")
        self.write("analysis/98_extra_unmapped.py", "print('unmapped')\n")
        self.write("requirements.txt", "fastapi==0.115.0\n")
        rep = rosctl.check_scope_creep(self.proj, "analysis")
        self.assertFalse(rep.ok)
        joined = " | ".join(rep.blockers)
        self.assertIn("Dockerfile", joined)
        self.assertIn("99_dashboard_server.py", joined)
        self.assertIn("98_extra_unmapped.py", joined)
        self.assertIn("fastapi", joined)

        # Allowlisting clears them cleanly
        self.write(
            ".ros/scope_allowlist.json",
            json.dumps({
                "files": ["Dockerfile", "analysis/99_dashboard_server.py", "analysis/98_extra_unmapped.py"],
                "packages": ["fastapi"],
            }),
        )
        self.assertTrue(rosctl.check_scope_creep(self.proj, "analysis").ok)


class TestAnalysisHygieneC131(ProjectCase):
    def test_c131_blocks_vacuous_tests_unseeded_ml_and_undeclared_imports(self):
        # Clean project passes
        self.write("requirements.txt", "numpy==2.1.0\nscikit-learn==1.5.2\n")
        self.write(
            "analysis/01_fit.py",
            "import numpy as np\n"
            "from sklearn.model_selection import KFold\n"
            "from sklearn.ensemble import RandomForestRegressor\n"
            "kf = KFold(n_splits=5, shuffle=True, random_state=42)\n"
            "rf = RandomForestRegressor(random_state=42)\n",
        )
        self.write(
            "analysis/tests/test_model.py",
            "import unittest\n"
            "class T(unittest.TestCase):\n"
            "    def test_metric_positive(self):\n"
            "        x = 2.0\n"
            "        self.assertGreater(x, 0)\n",
        )
        self.assertTrue(rosctl.check_analysis_hygiene(self.proj).ok)

        # Bad: vacuous tests + unseeded ML/CV + undeclared import (pandas)
        self.write(
            "analysis/tests/test_vacuous.py",
            "import unittest\n"
            "class Bad(unittest.TestCase):\n"
            "    def test_tautology(self):\n"
            "        assert True\n"
            "    def test_empty(self):\n"
            "        pass\n"
            "    def test_no_assert(self):\n"
            "        y = 1 + 1\n"
            "    @unittest.skip('later')\n"
            "    def test_skipped(self):\n"
            "        self.assertEqual(1, 1)\n",
        )
        self.write(
            "analysis/02_bad.py",
            "import pandas as pd\n"
            "from sklearn.model_selection import KFold\n"
            "from sklearn.ensemble import RandomForestRegressor\n"
            "kf = KFold(n_splits=5, shuffle=True)\n"
            "rf = RandomForestRegressor()\n",
        )
        rep = rosctl.check_analysis_hygiene(self.proj)
        self.assertFalse(rep.ok)
        joined = " | ".join(rep.blockers)
        self.assertIn("test_tautology", joined)
        self.assertIn("trivial tautology assertion", joined)
        self.assertIn("test_empty", joined)
        self.assertIn("test_no_assert", joined)
        self.assertIn("test_skipped", joined)
        self.assertIn("KFold", joined)
        self.assertIn("RandomForestRegressor", joined)
        self.assertIn("pandas", joined)


class TestOutputHygieneC132(ProjectCase):
    def test_c132_blocks_nan_mock_outputs_leaked_secrets_home_paths_and_unknown_markers(self):
        # Clean state passes
        self.write("results/metrics.json", json.dumps({"rmse": 0.42, "r2": 0.85}))
        self.write("manuscript/tables/table1.csv", "metric,value\nRMSE,0.42\n")
        self.write("analysis/01_clean.py", "import os\nkey = os.environ.get('API_KEY', '')\n")
        self.write("manuscript/manuscript.md", "# Title\nClean verified prose.\n")
        self.assertTrue(rosctl.check_output_hygiene(self.proj).ok)

        # Bad: NaN & TODO in results/tables, secret & home path in code/prose, unresolved UNKNOWN marker
        self.write("results/metrics.json", '{"rmse": NaN, "note": "TODO mock placeholder"}')
        self.write("manuscript/tables/table1.csv", "metric,value\nRMSE,NaN\nMAE,TBD\n")
        self.write(
            "analysis/02_leak.py",
            'API_KEY = "sk-proj-1234567890abcdefghij123456"\n'
            'DATA = "/Users/alice/private/raw.csv"\n',
        )
        self.write(
            "manuscript/manuscript.md",
            "# Title\nData from /home/bob/secret.csv.\nProfile: UNKNOWN — needs researcher.\n",
        )
        rep = rosctl.check_output_hygiene(self.proj)
        self.assertFalse(rep.ok)
        joined = " | ".join(rep.blockers)
        self.assertIn("results/metrics.json ($.rmse) contains non-finite", joined)
        self.assertIn("manuscript/tables/table1.csv:2 col 2 contains non-finite", joined)
        self.assertIn("mock/placeholder", joined)
        self.assertIn("API_KEY", joined)
        self.assertIn("LOCAL_HOME_PATH", joined)
        self.assertIn("UNKNOWN — needs researcher", joined)


if __name__ == "__main__":
    unittest.main()
