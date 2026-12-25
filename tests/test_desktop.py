"""The desktop app entry (bin/rosdesktop.py) and the release build (packaging/).

What these tests protect (owner brief, 2026-12-05: "release it like an app: DMG, EXE, Linux"):
- the frozen binary runs ONLY this app's own rosctl.py / rosmanu.py when the Studio starts a job with it;
- with no arguments it opens the desktop window, with other arguments it is `rosctl`;
- the build refuses a release version that differs from VERSION in bin/rosbase.py;
- the PyInstaller spec bundles every folder the OS reads, and the release workflow publishes only on a version tag.
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bin"))
import rosbase  # noqa: E402
import rosdesktop  # noqa: E402


def load_build():
    spec = importlib.util.spec_from_file_location("q1_build", ROOT / "packaging" / "build.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestSmokeSearch(unittest.TestCase):
    def test_one_real_answer_is_needed_and_a_busy_service_is_not_the_end(self):
        build = load_build()
        with mock.patch.object(build, "_step", side_effect=[1, 0]) as step:
            build._https_step(["app"], {})
        self.assertEqual([c.args[1][-1] for c in step.call_args_list], ["openalex", "crossref"])
        with mock.patch.object(build, "_step", return_value=1) as step, self.assertRaises(SystemExit):
            build._https_step(["app"], {})
        import rossearch
        for call in step.call_args_list:
            self.assertIn(call.args[1][-1], rossearch.BUILTIN_SOURCES)


class TestRunScript(unittest.TestCase):
    def test_refuses_a_script_outside_the_app(self):
        with tempfile.TemporaryDirectory() as tmp:
            evil = Path(tmp) / "rosctl.py"
            evil.write_text("raise SystemExit(99)\n", encoding="utf-8")
            with contextlib.redirect_stderr(io.StringIO()) as err:
                self.assertEqual(rosdesktop.run_script(str(evil), []), 2)
            self.assertIn("refusing", err.getvalue())

    def test_refuses_other_files_inside_bin(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(rosdesktop.run_script(str(rosdesktop.BIN / "rosbase.py"), []), 2)

    def test_runs_the_apps_own_rosctl(self):
        saved = sys.argv[:]
        try:
            with contextlib.redirect_stdout(io.StringIO()) as out:
                code = rosdesktop.run_script(str(rosdesktop.BIN / "rosctl.py"), ["--version"])
        finally:
            sys.argv = saved
        self.assertEqual(code, 0)
        self.assertIn(rosbase.VERSION, out.getvalue())


class TestMainRouting(unittest.TestCase):
    def test_no_arguments_opens_the_desktop(self):
        with mock.patch.object(rosdesktop, "desktop", return_value=0) as desk:
            self.assertEqual(rosdesktop.main([]), 0)
            self.assertEqual(rosdesktop.main(["-psn_0_12345"]), 0)
        self.assertEqual(desk.call_count, 2)

    def test_script_path_goes_to_run_script(self):
        with mock.patch.object(rosdesktop, "run_script", return_value=7) as rs, \
                mock.patch.object(rosdesktop, "desktop") as desk:
            self.assertEqual(rosdesktop.main(["/x/bin/rosmanu.py", "draw", "a"]), 7)
        rs.assert_called_once_with("/x/bin/rosmanu.py", ["draw", "a"])
        desk.assert_not_called()

    def test_other_arguments_are_rosctl(self):
        import rosctl
        with mock.patch.object(rosctl, "main", return_value=3) as rm, \
                mock.patch.object(rosdesktop, "desktop") as desk:
            self.assertEqual(rosdesktop.main(["status"]), 3)
        rm.assert_called_once_with(["status"])
        desk.assert_not_called()

    def test_no_native_window_falls_back_to_the_browser(self):
        server = mock.Mock(url="http://127.0.0.1:1/")
        with mock.patch.object(rosdesktop, "start_server", return_value=server), \
                mock.patch.object(rosdesktop, "native_window", return_value=False), \
                mock.patch("webbrowser.open") as wb, \
                mock.patch("threading.Event") as ev, contextlib.redirect_stdout(io.StringIO()):
            ev.return_value.wait.side_effect = KeyboardInterrupt
            self.assertEqual(rosdesktop.desktop(), 0)
        wb.assert_called_once_with(server.url)
        server.shutdown.assert_called_once()

    def test_native_window_shuts_down_server_without_opening_browser(self):
        server = mock.Mock(url="http://127.0.0.1:1/")
        with mock.patch.object(rosdesktop, "start_server", return_value=server), \
                mock.patch.object(rosdesktop, "native_window", return_value=True), \
                mock.patch("webbrowser.open") as wb, \
                mock.patch("threading.Event") as ev, contextlib.redirect_stdout(io.StringIO()):
            ev.return_value.wait.side_effect = RuntimeError("must not fall back to browser wait when native_window=True")
            self.assertEqual(rosdesktop.desktop(), 0)
        wb.assert_not_called()
        server.shutdown.assert_called_once()


class TestReleaseBuild(unittest.TestCase):
    def test_version_must_match_the_source(self):
        build = load_build()
        self.assertEqual(build.source_version(), rosbase.VERSION)
        with self.assertRaises(SystemExit) as cm, mock.patch.object(build, "pyinstaller") as pi:
            build.main(["--version", "v0.0.1"])
        self.assertIn("does not match", str(cm.exception.code))
        pi.assert_not_called()

    def test_spec_bundles_every_folder_the_os_reads(self):
        spec = (ROOT / "packaging" / "q1studio.spec").read_text(encoding="utf-8")
        for folder in ("bin", "core", "apps", "skills", "templates", "domains", "knowledge", "examples"):
            self.assertIn(f'"{folder}"', spec)
            self.assertTrue((ROOT / folder).is_dir(), folder)
        self.assertIn("rosdesktop.py", spec)

    def test_release_publishes_only_for_an_unreleased_version(self):
        wf = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
        self.assertIn("    branches: [main]\n    tags: [\"v*\"]", wf)  # a merge to main releases by itself
        self.assertIn("python3 packaging/release_guard.py > out.txt", wf)
        self.assertIn("if: needs.version.outputs.publish == 'true'", wf)
        self.assertIn("if: github.event_name != 'push' || needs.version.outputs.publish == 'true'", wf)
        self.assertIn('WHERE=(--target "$GITHUB_SHA")', wf)
        ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
        self.assertIn('run: python3 packaging/release_guard.py --since "${{ github.event.pull_request.base.sha }}"', ci)
        self.assertIn("packaging/build.py --smoke", wf)
        for runner in ("macos-latest", "windows-latest", "ubuntu-22.04"):
            self.assertIn(runner, wf)
        self.assertTrue((ROOT / "packaging" / "RELEASE_NOTES.md").is_file())
        self.assertTrue((ROOT / "packaging" / "windows" / "q1studio.iss").is_file())

    def test_a_beta_is_a_pre_release_that_nobody_gets_by_an_update(self):
        """GitHub's releases/latest skips pre-releases, and the updater and the README's buttons follow releases/latest."""
        wf = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
        self.assertIn("beta: ${{ steps.v.outputs.beta }}", wf)
        self.assertIn('if [ "$BETA" = true ]; then KIND=(--prerelease); NAME="$TAG Beta"', wf)
        self.assertIn('"${WHERE[@]}" "${KIND[@]}"', wf)
        # its own files, not those of the last full release
        self.assertIn('sed "s#releases/latest/download#releases/download/$TAG#g" packaging/RELEASE_NOTES.md > notes.md', wf)
        self.assertIn("--notes-file notes.md", wf)
        spec = importlib.util.spec_from_file_location("q1_release_guard_b", ROOT / "packaging" / "release_guard.py")
        guard = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(guard)
        for beta in (True, False):
            out = io.StringIO()
            with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(out):
                (Path(tmp) / "bin").mkdir()
                (Path(tmp) / "bin/rosbase.py").write_text(f'VERSION = "9.9.9"\nBETA = {beta}\n', encoding="utf-8")
                with mock.patch.object(guard, "ROOT", Path(tmp)), mock.patch.object(guard, "git", return_value=mock.Mock(returncode=1)):
                    self.assertEqual(guard.main([]), 0)
            self.assertIn(f"beta={str(beta).lower()}", out.getvalue().splitlines())
        self.assertIs(rosbase.BETA, guard.is_beta())
        notes = (ROOT / "packaging" / "RELEASE_NOTES.md").read_text(encoding="utf-8")
        self.assertEqual(rosbase.BETA, notes.startswith("## This is a Beta"))  # the text and the mark never disagree

    def test_release_notes_say_the_app_is_unsigned(self):
        notes = (ROOT / "packaging" / "RELEASE_NOTES.md").read_text(encoding="utf-8")
        self.assertIn("no Apple or Microsoft certificate", notes)
        self.assertIn("Run anyway", notes)

    def test_bundle_completeness_matches_repo_files_and_csv_counts(self):
        import shutil
        build = load_build()
        # Spec bundles every required directory including core/prompts, v4 modules, and 13 playbooks
        self.assertEqual(build.verify_bundle_parity(ROOT, ROOT), [])
        for must_exist in (
            "bin/roscontext.py", "bin/rosscope.py", "bin/roslang.py", "bin/rosprompts.py",
            "bin/roshermes.py", "bin/roshuman.py", "bin/roslatex.py",
            "core/prompts/stage_task.md", "core/prompts/resume_checkpoint.md",
            "core/prompts/human_review_suggest.md", "core/prompts/review_panel.md",
            "skills/q1-pipeline/stages/10_human_review.md",
        ):
            self.assertTrue((ROOT / must_exist).is_file(), f"missing {must_exist}")
        # Dropping a file or CSV row from a simulated bundle fails verify_bundle_parity
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / "bundle"
            for folder in build.BUNDLED_DIRS:
                shutil.copytree(ROOT / folder, fake / folder, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            self.assertEqual(build.verify_bundle_parity(fake, ROOT), [])
            (fake / "core/prompts/stage_task.md").unlink()
            probs = build.verify_bundle_parity(fake, ROOT)
            self.assertTrue(any("core/ missing" in p for p in probs), probs)
            # Restore file, drop one row from ERROR_CONTROLS.csv -> count mismatch detected
            shutil.copy2(ROOT / "core/prompts/stage_task.md", fake / "core/prompts/stage_task.md")
            ec = fake / "core/ERROR_CONTROLS.csv"
            ec.write_text("\n".join(ec.read_text(encoding="utf-8").splitlines()[:-1]) + "\n", encoding="utf-8")
            probs2 = build.verify_bundle_parity(fake, ROOT)
            self.assertTrue(any("ERROR_CONTROLS.csv row count" in p for p in probs2), probs2)


class TestBrainsFindRosctl(unittest.TestCase):
    """A brain started by the Studio runs in its own terminal and must find `rosctl` even in an app-only install."""

    def setUp(self):
        import rosstudio
        self.rs = rosstudio
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        patcher = mock.patch.object(rosstudio, "cache_dir", return_value=Path(self.tmp.name))
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_shim_runs_this_os(self):
        folder = self.rs.rosctl_shim_dir()
        shim = Path(self.rs.shim_command())
        self.assertEqual(shim.parent, folder)
        body = shim.read_text(encoding="utf-8")
        self.assertIn(str(self.rs.ROSCTL), body)
        self.assertIn(sys.executable, body)
        if os.name != "nt":
            import subprocess
            out = subprocess.run([str(shim), "--version"], capture_output=True, text=True, timeout=60)
            self.assertEqual(out.returncode, 0, out.stderr)
            self.assertIn(rosbase.VERSION, out.stdout)

    def test_brain_path_starts_with_the_shim(self):
        env = self.rs.agent_env()
        self.assertTrue(env["PATH"].startswith(str(self.rs.rosctl_shim_dir()) + os.pathsep))

    def test_terminal_brain_gets_the_shim_on_path(self):
        agent = {"name": "Claude Code", "kind": "cli", "cli_found": "/usr/local/bin/claude", "interactive": []}
        with mock.patch.object(self.rs, "platform_name", return_value="mac"), \
                mock.patch.object(self.rs, "terminal_script", return_value=(Path("x"), ["open", "x"])) as ts:
            self.rs.agent_window(agent, Path(self.tmp.name), "task")
        inner = ts.call_args[0][1][-1]
        self.assertTrue(inner.startswith("export PATH="), inner)
        self.assertIn(str(self.rs.rosctl_shim_dir()), inner)

    def test_task_names_the_full_path_fallback(self):
        self.assertTrue(hasattr(self.rs, "shim_command"))
        tpl = (ROOT / "core" / "prompts" / "stage_task.md").read_text(encoding="utf-8")
        self.assertIn("If the `rosctl` command is not found, use the full path instead", tpl)
        rendered = self.rs.agent_prompt(Path(self.tmp.name), "intake", "Intake", {}, "00_intake.md", [])
        self.assertIn(self.rs.shim_command(), rendered)


class TestLogo(unittest.TestCase):
    def test_every_system_has_the_ros_icon(self):
        icons = ROOT / "packaging" / "icons"
        for name in ("ros.svg", "ros.icns", "ros.ico", "ros-256.png", "ros-512.png"):
            self.assertTrue((icons / name).is_file(), name)
        spec = (ROOT / "packaging" / "q1studio.spec").read_text(encoding="utf-8")
        self.assertIn("icon=ICON", spec)
        self.assertIn("SetupIconFile", (ROOT / "packaging" / "windows" / "q1studio.iss").read_text(encoding="utf-8"))
        self.assertIn("Icon=q1-research-studio",
                      (ROOT / "packaging" / "linux" / "q1-research-studio.desktop").read_text(encoding="utf-8"))
        self.assertIn('href="/icon.svg"', (ROOT / "apps" / "studio" / "index.html").read_text(encoding="utf-8"))


class TestWindowsPipesPrintUtf8(unittest.TestCase):
    """Windows pipes default to cp1252: a 'Δ' in a check message crashed `rosctl gate` (seen in the Windows build)."""

    def test_cp1252_pipe_is_switched_to_utf8(self):
        raw = io.BytesIO()
        stream = io.TextIOWrapper(raw, encoding="cp1252")
        with mock.patch.object(sys, "stdout", stream), mock.patch.object(sys, "stderr", stream):
            rosbase.utf8_stdio()
            print("change Δ → ok")
            sys.stdout.flush()
        self.assertIn("Δ → ok".encode("utf-8"), raw.getvalue())

    def test_gate_survives_a_cp1252_pipe(self):
        import subprocess
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(os.environ, PYTHONIOENCODING="cp1252", XDG_CACHE_HOME=tmp, XDG_CONFIG_HOME=tmp)
            rosctl = str(ROOT / "bin" / "rosctl.py")
            subprocess.run([sys.executable, rosctl, "init", str(Path(tmp) / "p")], env=env, capture_output=True,
                           check=True, timeout=120)
            out = subprocess.run([sys.executable, rosctl, "gate", "intake"], cwd=Path(tmp) / "p", env=env,
                                 capture_output=True, timeout=120)
        self.assertIn(out.returncode, (0, 1))
        self.assertNotIn(b"UnicodeEncodeError", out.stderr)

    def test_desktop_entry_prints_a_crash_instead_of_a_dialog(self):
        with mock.patch.object(rosdesktop, "_dispatch", side_effect=RuntimeError("boom")), \
                contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(rosdesktop.main(["status"]), 1)
        self.assertIn("RuntimeError: boom", err.getvalue())


class TestReadmeDownloadLinks(unittest.TestCase):
    """The README download buttons point at releases/latest/download/<name>: each name must be one the build makes."""

    def test_every_readme_download_is_a_built_file(self):
        import re
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        build = (ROOT / "packaging" / "build.py").read_text(encoding="utf-8")
        names = set(re.findall(r"releases/latest/download/([A-Za-z0-9_.-]+)", readme))
        self.assertTrue({"Q1-Research-Studio-macos-arm64.dmg", "Q1-Research-Studio-windows-x64-setup.exe",
                         "q1-research-studio_amd64.deb"} <= names, names)
        built = build.replace('{SLUG}', 'q1-research-studio').replace('{arch}', 'arm64')
        for name in names:
            self.assertIn(name.rsplit(".", 1)[0] if name.endswith(".exe") else name, built, name)


class TestSigning(unittest.TestCase):
    """Unsigned builds warn once; with certificates in repository secrets the release signs and notarizes."""

    def test_workflow_signs_only_when_secrets_exist(self):
        wf = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
        for secret in ("MACOS_CERT_P12", "MACOS_SIGN_IDENTITY", "APPLE_ID", "APPLE_TEAM_ID", "APPLE_APP_PASSWORD",
                       "WINDOWS_CERT_PFX_BASE64", "WINDOWS_CERT_PASSWORD"):
            self.assertIn(f"secrets.{secret}", wf)
        self.assertIn("no certificate: unsigned build", wf)

    def test_build_notarizes_and_staples_when_configured(self):
        build = (ROOT / "packaging" / "build.py").read_text(encoding="utf-8")
        for step in ('"notarytool", "submit"', '"stapler", "staple"', '"spctl", "--assess"', '"sign", "/f"'):
            self.assertIn(step, build)
        spec = (ROOT / "packaging" / "q1studio.spec").read_text(encoding="utf-8")
        self.assertIn("codesign_identity=SIGN_ID", spec)
        self.assertTrue((ROOT / "packaging" / "macos" / "entitlements.plist").is_file())

    def test_users_get_the_current_gatekeeper_steps(self):
        for doc in ("README.md", "packaging/RELEASE_NOTES.md"):
            text = (ROOT / doc).read_text(encoding="utf-8")
            self.assertIn("Open Anyway", text, doc)
            self.assertIn("Privacy & Security", text, doc)
            self.assertIn("Run anyway", text, doc)


if __name__ == "__main__":
    unittest.main()


class TestWindowsLaunchers(unittest.TestCase):
    """cmd reads a batch file in the computer's old code page: without `chcp 65001` no path with Bangla letters starts."""

    def test_every_batch_file_works_with_a_path_in_any_language(self):
        import rosstudio
        with tempfile.TemporaryDirectory() as tmp:
            place = Path(tmp) / "আমার 100% গবেষণা"
            place.mkdir()
            rosctl_py = place / "rosctl.py"
            with mock.patch.object(rosstudio, "platform_name", return_value="windows"), \
                    mock.patch.object(rosstudio, "ROSCTL", rosctl_py), mock.patch.object(rosstudio, "cache_dir", return_value=place):
                bats = [rosstudio.make_shortcut(place), Path(rosstudio.shim_command()), rosstudio.terminal_script(place, ["x"], "t", [])[0]]
                agent = {"id": "claude", "kind": "cli", "name": "Claude Code", "cli_found": "claude", "interactive": []}
                bats.append(Path(rosstudio.agent_window(agent, place, "hello")[-1]))
            self.assertEqual([b.suffix for b in bats], [".bat", ".cmd", ".bat", ".bat"])
            for bat in bats:
                lines = bat.read_bytes().decode("utf-8").splitlines()
                self.assertEqual(lines[:2], ["@echo off", "chcp 65001 >nul"], bat.name)
                self.assertIn("100%% গবেষণা", "\n".join(lines[2:]), bat.name)


class TestReleaseGuard(unittest.TestCase):
    """Main auto-releases the app; a shipped change under an already released VERSION is refused."""

    def setUp(self):
        spec = importlib.util.spec_from_file_location("q1_release_guard", ROOT / "packaging" / "release_guard.py")
        self.g = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.g)

    def test_app_change_under_a_released_version_is_refused(self):
        msg = self.g.problem("4.1.1", True, ["README.md", "bin/rosctl.py"])
        self.assertIn("v4.1.1 is already released", msg)
        self.assertIn("bin/rosctl.py", msg)
        self.assertNotIn("README.md", msg)
        for path in ("apps/studio/studio.js", "packaging/build.py", "core/STAGES.csv", "skills/x.md", "tools.lock"):
            self.assertTrue(self.g.problem("4.1.1", True, [path]), path)

    def test_docs_only_changes_and_new_versions_pass(self):
        self.assertEqual(self.g.problem("4.1.1", True, ["README.md", "docs/X.md", ".github/workflows/ci.yml",
                                                        "tests/test_x.py", "binder/x"]), "")
        self.assertEqual(self.g.problem("4.1.2", False, ["bin/rosctl.py"]), "")

    def test_versions_agree_and_changelog_leads_with_this_version(self):
        self.assertEqual(self.g.source_version(), rosbase.VERSION)
        cff = (ROOT / "CITATION.cff").read_text(encoding="utf-8")
        self.assertIn(f"\nversion: {rosbase.VERSION}\n", cff)
        first = next(l for l in (ROOT / "CHANGELOG.md").read_text(encoding="utf-8").splitlines() if l.startswith("## "))
        self.assertTrue(first.startswith(f"## {rosbase.VERSION} "), first)

    def test_main_reports_publish_and_fails_on_unbumped_change(self):
        out = io.StringIO()
        ok = mock.Mock(returncode=0, stdout="", stderr="")
        with mock.patch.object(self.g, "git", return_value=mock.Mock(returncode=1)), contextlib.redirect_stdout(out):
            self.assertEqual(self.g.main([]), 0)
        self.assertIn(f"version={rosbase.VERSION}\npublish=true", out.getvalue())
        out = io.StringIO()
        with mock.patch.object(self.g, "git", side_effect=[ok, ok]), contextlib.redirect_stdout(out):
            self.assertEqual(self.g.main([]), 0)  # already released, nothing shipped changed: no second release
        self.assertIn("publish=false", out.getvalue())
        changed = mock.Mock(returncode=0, stdout="bin/rosctl.py\n", stderr="")
        with mock.patch.object(self.g, "git", side_effect=[ok, changed]), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(self.g.main([]), 1)
