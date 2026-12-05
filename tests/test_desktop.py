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

    def test_release_publishes_only_on_a_version_tag(self):
        wf = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
        self.assertIn("if: startsWith(github.ref, 'refs/tags/v')", wf)
        self.assertIn("packaging/build.py --smoke", wf)
        for runner in ("macos-latest", "windows-latest", "ubuntu-22.04"):
            self.assertIn(runner, wf)
        self.assertTrue((ROOT / "packaging" / "RELEASE_NOTES.md").is_file())
        self.assertTrue((ROOT / "packaging" / "windows" / "q1studio.iss").is_file())

    def test_release_notes_say_the_app_is_unsigned(self):
        notes = (ROOT / "packaging" / "RELEASE_NOTES.md").read_text(encoding="utf-8")
        self.assertIn("not code-signed", notes)
        self.assertIn("Run anyway", notes)


if __name__ == "__main__":
    unittest.main()
