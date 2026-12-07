"""P7: `rosctl setup` (C98). Preflight, a tool plan with size, cost and login, a separate list of what the owner must set
up personally, nothing installed without one confirmation, isolated uv installs, a lock, and verification of every
tool. Installs run against a fake runner here: tests never install anything on the machine."""

from __future__ import annotations

import csv
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_rosctl import quiet, rosctl  # noqa: E402

rossetup = rosctl.rossetup
FW = rosctl.FRAMEWORK_ROOT
CORE_CHECKS = ["python3", "git", "uv", "pandoc", "pdftoppm", "brew"]
LIT_CHECKS = ["paper-search", "pqa", "academic-refchecker", "bibvet", "zotero-mcp"]
INSTALLS = {("brew", "install", "pandoc"): "pandoc", ("brew", "install", "--cask", "libreoffice"): "soffice",
            ("uv", "tool", "install", "paper-search-mcp"): "paper-search"}


class FakeMachine:
    """`which` over a set of installed programs (each a real temp file, so it can be hashed) and a command runner."""

    def __init__(self, tmp: Path, present, fail=()):
        self.tmp, self.present, self.fail, self.calls = tmp, set(present), set(fail), []
        self.broken = set()
        self.versions = {}

    def which(self, name):
        if name not in self.present:
            return None
        path = self.tmp / "bin" / name
        path.parent.mkdir(exist_ok=True)
        if not path.exists():
            path.write_text(f"binary {name}\n", encoding="utf-8")
        return str(path)

    def run(self, argv, timeout):
        self.calls.append(list(argv))
        key = tuple(argv)
        if key in INSTALLS:
            if INSTALLS[key] in self.fail:
                return 1, "Error: download failed"
            self.present.add(INSTALLS[key])
            return 0, "done"
        if argv[:2] in (["sysctl", "-n"],):
            return 0, str(16 * 1024 ** 3)
        if argv[:3] == ["uv", "tool", "dir"] or argv[:2] in (["brew", "--cellar"], ["brew", "--caskroom"]):
            return 0, str(self.tmp / "store")
        if argv[0] in self.broken:
            return 1, f"{argv[0]}: library not loaded"
        return 0, f"{argv[0]} {self.versions.get(argv[0], '1.0')}"

    def installs(self):
        return [c for c in self.calls if tuple(c) in INSTALLS]


class SetupCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        env = mock.patch.dict(os.environ, {"ROS_DATA_DIR": str(self.root / "data")})
        env.start()
        self.addCleanup(env.stop)
        self.addCleanup(self.tmp.cleanup)

    def setup(self, machine, *argv, tty=False):
        # pin the platform so RAM comes from the fake sysctl on every OS (CI runs Linux)
        with mock.patch.object(rossetup, "find_tool", machine.which), mock.patch.object(rossetup, "run_cmd", machine.run), \
                mock.patch("sys.stdin.isatty", return_value=tty), mock.patch.object(rossetup.sys, "platform", "darwin"):
            return quiet(rosctl.main, ["setup", *argv])


class TestRegistry(unittest.TestCase):
    def test_every_tool_states_install_size_basis_cost_login_and_verify(self):
        with (FW / rossetup.SETUP_FILE).open(newline="", encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
        lock = json.loads((FW / "tools.lock").read_text(encoding="utf-8"))
        for r in rows:
            method, _, target = r["install"].partition(":")
            self.assertIn(r["group"], {"core", "literature", "large", "service"}, r["id"])
            self.assertIn(method, {"brew", "cask", "uv", "uv-lock", "manual"}, r["id"])
            self.assertIn(r["cost"], {"free", "paid-api"}, r["id"])
            self.assertIn(r["login"], {"none", "account", "api-key"}, r["id"])
            self.assertTrue(r["size_basis"], r["id"])  # never a bare number without saying how it is known
            self.assertTrue(r["size_mb"] == "" or r["size_mb"].isdigit(), r["id"])
            self.assertEqual(bool(r["check"]), bool(r["verify"]), r["id"])
            self.assertEqual(r["group"] == "service", not r["check"], r["id"])
            if method == "uv-lock":
                self.assertIn(target, lock)
        self.assertEqual(rossetup.install_argv(next(r for r in rows if r["id"] == "bibvet"), FW),
                         ["uv", "tool", "install", f"git+https://github.com/dipta007/bibvet@{lock['bibvet']['commit']}"])
        self.assertEqual(rossetup.install_argv(next(r for r in rows if r["id"] == "libreoffice"), FW),
                         ["brew", "install", "--cask", "libreoffice"])
        self.assertIsNone(rossetup.install_argv(next(r for r in rows if r["id"] == "git"), FW))


class TestPlan(SetupCase):
    def test_plan_shows_size_cost_login_and_lists_owner_tasks_apart(self):
        m = FakeMachine(self.root, CORE_CHECKS + LIT_CHECKS)
        code, out = self.setup(m)
        self.assertEqual(code, 0, out)
        self.assertIn("Preflight:", out)
        self.assertIn("RAM 16.0 GB", out)
        self.assertIn("279 MB", out)
        owner = out.split("Needs an account, a key or money")[1]
        self.assertIn("pqa: api-key, paid-api", owner)
        self.assertIn("zotero: account", owner)
        self.assertNotIn("earth-engine", out)
        self.assertNotIn("libreoffice", out)
        self.assertIn("Nothing was installed", out)
        self.assertEqual(m.installs(), [])
        code, out = self.setup(m, "--discipline", "agriculture", "--include-large")
        self.assertIn("earth-engine: account", out)
        self.assertIn("copernicus-cds: api-key", out)
        self.assertNotIn("github-token", out)
        self.assertIn("700 MB   (estimate (INFERRED)", out)

    def test_ram_is_read_from_proc_meminfo_on_linux(self):
        meminfo = self.root / "meminfo"
        meminfo.write_text("MemFree:  100 kB\nMemTotal:       16384000 kB\n", encoding="utf-8")
        with mock.patch.object(rossetup.sys, "platform", "linux"), mock.patch.object(rossetup, "MEMINFO", meminfo):
            self.assertEqual(rossetup.ram_bytes(), 16384000 * 1024)
        with mock.patch.object(rossetup.sys, "platform", "linux"), mock.patch.object(rossetup, "MEMINFO", self.root / "none"):
            self.assertIsNone(rossetup.ram_bytes())

    def test_missing_core_tool_fails_the_plan(self):
        code, out = self.setup(FakeMachine(self.root, ["python3", "git", "uv", "pdftoppm", "brew"]))
        self.assertEqual(code, 1, out)
        self.assertIn("missing  pandoc", out)


class TestInstall(SetupCase):
    def test_install_needs_one_permission(self):
        m = FakeMachine(self.root, ["python3", "git", "uv", "pdftoppm", "brew"] + LIT_CHECKS)
        code, out = self.setup(m, "--install")  # an agent's shell has no terminal
        self.assertEqual(code, 3, out)
        self.assertIn("REFUSED", out)
        self.assertEqual(m.installs(), [])
        with mock.patch("builtins.input", return_value="no"):
            code, out = self.setup(m, "--install", tty=True)
        self.assertEqual(code, 3, out)
        self.assertEqual(m.installs(), [])
        with mock.patch("builtins.input", return_value="install") as asked:
            code, out = self.setup(m, "--install", tty=True)
        self.assertEqual(code, 0, out)
        self.assertEqual(asked.call_count, 1)  # one question for the whole plan
        self.assertEqual(m.installs(), [["brew", "install", "pandoc"]])
        self.assertIn("verify pandoc          OK   pandoc 1.0", out)

    def test_install_locks_and_verify_reports_drift(self):
        m = FakeMachine(self.root, ["python3", "git", "uv", "pdftoppm", "brew"] + LIT_CHECKS)
        (self.root / "store/paper-search-mcp").mkdir(parents=True)
        (self.root / "store/paper-search-mcp/lib.bin").write_bytes(b"x" * (3 * 1024 ** 2))
        code, out = self.setup(m, "--install", "--yes")
        self.assertEqual(code, 0, out)
        lock = json.loads((self.root / "data" / rossetup.LOCK_NAME).read_text(encoding="utf-8"))["tools"]
        self.assertEqual(lock["pandoc"]["version"], "pandoc 1.0")
        self.assertEqual(lock["paper-search"]["size_mb"], 3)  # measured from the isolated uv environment
        self.assertEqual(len(lock["pandoc"]["sha256"]), 64)
        m.versions["pandoc"] = "2.0"
        (self.root / "bin/git").write_text("a different git\n", encoding="utf-8")
        m.present.discard("bibvet")
        code, out = self.setup(m, "--verify")
        self.assertIn("pandoc: version changed from 'pandoc 1.0' to 'pandoc 2.0'", out)
        self.assertIn("git: same version line but a different binary", out)
        self.assertIn("bibvet: locked", out)
        self.assertEqual(code, 0, out)  # literature tools are not core

    def test_a_failed_install_does_not_stop_the_others_and_core_failure_blocks(self):
        m = FakeMachine(self.root, ["python3", "git", "uv", "pdftoppm", "brew", "pqa", "academic-refchecker", "bibvet",
                                    "zotero-mcp"], fail={"pandoc"})
        code, out = self.setup(m, "--install", "--yes")
        self.assertEqual(code, 1, out)
        self.assertEqual(len(m.installs()), 2)
        self.assertIn("install pandoc: failed (exit 1)", out)
        self.assertIn("install paper-search: installed", out)
        self.assertIn("BLOCKED: core tool(s) not working: pandoc", out)

    def test_a_tool_that_is_present_but_broken_fails_verification(self):
        m = FakeMachine(self.root, CORE_CHECKS + LIT_CHECKS)
        m.broken.add("pandoc")
        code, out = self.setup(m, "--verify")
        self.assertEqual(code, 1, out)
        self.assertIn("verify pandoc          FAIL verify failed (exit 1): pandoc: library not loaded", out)

    def test_a_paid_tool_without_a_login_is_still_listed_for_the_owner(self):
        rows = [{"id": "x", "login": "none", "cost": "paid-api"}, {"id": "y", "login": "none", "cost": "free"}]
        self.assertEqual([r["id"] for r in rossetup.needs_owner(rows)], ["x"])

    def test_missing_package_manager_is_blocked_not_crashed(self):
        m = FakeMachine(self.root, ["python3", "git", "uv", "pdftoppm"] + LIT_CHECKS)
        code, out = self.setup(m, "--install", "--yes")
        self.assertEqual(code, 1, out)
        self.assertIn("install pandoc: BLOCKED: brew is not installed", out)
        self.assertEqual(m.installs(), [])


if __name__ == "__main__":
    unittest.main()
