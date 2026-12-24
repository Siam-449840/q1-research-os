"""P7: `rosctl setup` (C98). Preflight, a tool plan with size, cost and login, a separate list of what the owner must set
up personally, nothing installed without one confirmation, isolated uv installs, a lock, and verification of every
tool. Installs run against a fake runner here: tests never install anything on the machine."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import sys
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_rosctl import quiet, rosctl  # noqa: E402

rossetup = rosctl.rossetup
FW = rosctl.FRAMEWORK_ROOT
CORE_CHECKS = ["python3", "git", "uv", "pandoc", "pdftoppm", "brew"]
LIT_CHECKS = ["pdflatex", "paper-search", "pqa", "academic-refchecker", "bibvet", "zotero-mcp"]
INSTALLS = {("brew", "install", "pandoc"): "pandoc", ("brew", "install", "--cask", "libreoffice"): "soffice",
            ("uv", "tool", "install", "--python", "3.12", "paper-search-mcp"): "paper-search"}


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
        name = Path(argv[0]).name  # on Windows a tool is started by its full path
        if name in self.broken:
            return 1, f"{name}: library not loaded"
        return 0, f"{name} {self.versions.get(name, '1.0')}"

    def installs(self):
        return [c for c in self.calls if tuple(c) in INSTALLS]


class SetupCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        env = mock.patch.dict(os.environ, {"ROS_DATA_DIR": "", "XDG_DATA_HOME": str(self.root / "xdg")})
        with env:
            self.assertEqual(rossetup.data_dir(), self.root / "xdg/q1-research-os")
        env = mock.patch.dict(os.environ, {"ROS_DATA_DIR": str(self.root / "data")})
        env.start()
        self.addCleanup(env.stop)
        self.addCleanup(self.tmp.cleanup)
        offline = mock.patch.object(rossetup, "fetch", side_effect=OSError("no internet in tests"))
        offline.start()
        self.addCleanup(offline.stop)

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
            routes = dict(rossetup.install_routes(r))
            self.assertIn(r["group"], {"core", "literature", "writing", "large", "service"}, r["id"])
            self.assertLessEqual(set(routes), {"brew", "cask", "winget", "uv", "uv-lock", "release", "darwin", "linux", "manual"}, r["id"])
            if r["group"] in {"core", "writing", "large"}:  # every system has an automatic route or one clear step by hand
                self.assertIn("winget", routes, r["id"])
                self.assertTrue(routes.get("manual"), r["id"])
            self.assertIn(r["cost"], {"free", "paid-api"}, r["id"])
            self.assertIn(r["login"], {"none", "account", "api-key"}, r["id"])
            self.assertTrue(r["size_basis"], r["id"])  # never a bare number without saying how it is known
            self.assertTrue(r["size_mb"] == "" or r["size_mb"].isdigit(), r["id"])
            self.assertEqual(bool(r["check"]), bool(r["verify"]), r["id"])
            self.assertEqual(r["group"] == "service", not r["check"], r["id"])
            if "uv-lock" in routes:
                self.assertIn(routes["uv-lock"], lock)

        def first(tid):
            return rossetup.install_argv(rossetup.install_routes(next(r for r in rows if r["id"] == tid))[0], FW)
        self.assertEqual(first("bibvet"),
                         ["uv", "tool", "install", "--python", "3.12", f"git+https://github.com/dipta007/bibvet@{lock['bibvet']['commit']}"])
        self.assertEqual(first("libreoffice"), ["brew", "install", "--cask", "libreoffice"])
        self.assertIsNone(rossetup.install_argv(("manual", "https://example.org"), FW))
        self.assertEqual(rossetup.install_argv(("winget", "Git.Git"), FW)[:5], ["winget", "install", "--exact", "--id", "Git.Git"])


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
        self.assertIn("install pandoc: failed: brew (exit 1): Error: download failed; download: no internet in tests", out)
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

    def test_without_a_package_manager_the_owner_gets_one_clear_step(self):
        m = FakeMachine(self.root, ["python3", "git"])
        code, out = self.setup(m, "--install", "--yes")
        self.assertEqual(code, 1, out)
        self.assertIn("install poppler: needs you: install Homebrew from https://brew.sh", out)
        self.assertIn("install pandoc: failed: download: no internet in tests. Do it by hand: https://pandoc.org", out)
        self.assertIn("install pqa: BLOCKED: uv not installed yet", out)
        self.assertIn("RESULT: 2 of 11 tools work. Still to do:", out)
        self.assertEqual(m.installs(), [])


class TestFindingAndDownloading(unittest.TestCase):
    """A double-clicked app gets a bare PATH; before v4.2.0 it reported every installed tool as missing."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)

    def test_a_bare_app_path_still_finds_installed_tools_and_keeps_the_users_order(self):
        env = {"PATH": os.pathsep.join(["/usr/bin", "/bin"])}
        rossetup.extend_path(env, self.home)
        parts = env["PATH"].split(os.pathsep)
        self.assertEqual(parts[:2], ["/usr/bin", "/bin"])
        self.assertIn(str(self.home / ".local/bin"), parts)  # even before it exists: an install creates it
        if os.name != "nt":
            self.assertIn("/opt/homebrew/bin", parts)
        rossetup.extend_path(env, self.home)
        self.assertEqual(env["PATH"].split(os.pathsep), parts)  # a second call adds nothing

    @unittest.skipIf(os.name == "nt", "TinyTeX's installer puts itself on the Windows PATH")
    def test_a_latex_that_tinytex_installed_itself_is_found(self):
        for folder in ("Library/TinyTeX/bin/universal-darwin", ".TinyTeX/bin/x86_64-linux"):
            (self.home / folder).mkdir(parents=True)
            self.assertIn(str(self.home / folder), rossetup.tool_dirs(self.home))

    def release(self, data, sha=None):
        fw = self.home / "fw"
        (fw / "core").mkdir(parents=True, exist_ok=True)
        spec = {"uv": {"url": "https://example.org/", "programs": ["uv"], "files": {
            rossetup.machine_key(): ["uv.zip", sha or hashlib.sha256(data).hexdigest()]}}}
        (fw / "core/TOOL_RELEASES.json").write_text(json.dumps(spec), encoding="utf-8")
        with mock.patch.object(rossetup, "fetch", return_value=data):
            rossetup.install_release("uv", fw, self.home / "bin")

    def test_a_release_is_installed_only_when_its_pinned_hash_matches(self):
        exe = "uv.exe" if os.name == "nt" else "uv"
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr(f"../../{exe}", b"program")  # the path inside the archive must not choose where to write
            z.writestr("README", b"x")
        with self.assertRaisesRegex(ValueError, "pinned SHA-256"):
            self.release(buf.getvalue(), "0" * 64)
        self.assertFalse((self.home / "bin").exists())
        self.release(buf.getvalue())
        self.assertEqual([p.name for p in (self.home / "bin").iterdir()], [exe])
        self.assertTrue(os.access(self.home / "bin" / exe, os.X_OK))

    def tree(self, folder, run=None, name="TinyTeX.tar.xz"):
        """Install a made-up LaTeX whose archive has this top folder; return where its programs ended up."""
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w:xz") as t:
            for prog in ("pdflatex", "bibtex"):
                info = tarfile.TarInfo(f"{folder}/bin/x86_64-linux/{prog}")
                info.size, info.mode = 3, 0o755
                t.addfile(info, io.BytesIO(b"new"))
        fw, data = self.home / "fw", buf.getvalue()
        (fw / "core").mkdir(parents=True, exist_ok=True)
        (fw / "core/TOOL_RELEASES.json").write_text(json.dumps({"latex": {
            "url": "https://example.org/", "tree": "TinyTeX", "programs": ["pdflatex", "bibtex"],
            "files": {rossetup.machine_key(): [name, hashlib.sha256(data).hexdigest()]}}}), encoding="utf-8")
        env = {k: v for k, v in os.environ.items() if k != "ROS_DATA_DIR"}
        with mock.patch.dict(os.environ, {**env, "XDG_DATA_HOME": str(self.home / "data")}, clear=True), \
                mock.patch.object(rossetup, "fetch", return_value=data), \
                mock.patch.object(rossetup, "run_cmd", side_effect=run or AssertionError("nothing to run")):
            rossetup.install_release("latex", fw)
            return sorted(p.relative_to(self.home).as_posix() for p in rossetup.data_dir().glob("TinyTeX/bin/*/*")), rossetup.tool_dirs(self.home)

    def test_the_linux_latex_archive_has_a_hidden_folder(self):
        for folder in ("TinyTeX", ".TinyTeX"):
            found, dirs = self.tree(folder)
            self.assertEqual(found, [f"data/q1-research-os/TinyTeX/bin/x86_64-linux/{p}" for p in ("bibtex", "pdflatex")], folder)
            self.assertIn(str(self.home / "data/q1-research-os/TinyTeX/bin/x86_64-linux"), dirs)
        with self.assertRaisesRegex(ValueError, "does not contain bibtex, pdflatex"):
            self.tree("SomethingElse")

    def test_the_windows_latex_unpacks_itself_beside_the_old_one(self):
        def unpack(argv, timeout):
            self.assertEqual(argv[1], "-y")
            folder = Path(argv[0]).parent / "TinyTeX/bin/windows"
            self.assertEqual(argv[2], f"-o{Path(argv[0]).parent}")
            folder.mkdir(parents=True)
            for prog in ("pdflatex.exe", "bibtex.exe"):
                (folder / prog).write_bytes(b"new")
            return 0, ""
        self.assertEqual(self.tree("x", unpack, "TinyTeX.exe")[0],
                         [f"data/q1-research-os/TinyTeX/bin/windows/{p}.exe" for p in ("bibtex", "pdflatex")])
        with self.assertRaisesRegex(ValueError, "could not unpack.*disk is full"):
            self.tree("x", lambda argv, timeout: (2, "disk is full"), "TinyTeX.exe")

    def test_a_tool_installed_a_moment_ago_is_found_on_windows_without_a_restart(self):
        fresh = []
        with mock.patch.object(rossetup.os, "name", "nt"), mock.patch.object(rossetup, "extend_path", side_effect=lambda: fresh.append(1)), \
                mock.patch.object(rossetup.shutil, "which", side_effect=lambda n: f"C:/{n}.exe" if fresh or n == "git" else None):
            self.assertEqual((rossetup.find_tool("git"), fresh), ("C:/git.exe", []))
            self.assertEqual((rossetup.find_tool("pandoc"), fresh), ("C:/pandoc.exe", [1]))

    def test_every_pinned_release_covers_the_three_systems(self):
        for name, spec in json.loads((FW / "core/TOOL_RELEASES.json").read_text(encoding="utf-8")).items():
            routes = next(r["install"] for r in rossetup.load_tools(FW) if f"release:{name}" in r["install"])
            covered = set(spec["files"]) | ({"windows-x86_64"} if "winget:" in routes else set())
            self.assertLessEqual({"darwin-arm64", "darwin-x86_64", "linux-x86_64", "windows-x86_64"}, covered, name)
            self.assertTrue(spec["url"].startswith("https://github.com/"), name)
            for file, sha in spec["files"].values():
                self.assertRegex(sha, r"^[0-9a-f]{64}$")


if __name__ == "__main__":
    unittest.main()
