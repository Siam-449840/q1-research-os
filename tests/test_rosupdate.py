"""v4.1.2: the desktop app updates itself, and its HTTPS calls find CA certificates (they all failed with "HTTP 0")."""
from __future__ import annotations

import hashlib
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bin"))
import rosbase  # noqa: E402
import rosdesktop  # noqa: E402
import rosupdate  # noqa: E402

DL = rosupdate.DOWNLOAD_PREFIX


def bump(v: str) -> str:
    a, b, c = rosupdate.parse_version(v)
    return f"v{a}.{b}.{c + 1}"


class FakeGitHub:
    def __init__(self, tag, payload=b"installer-bytes", name="Q1-Research-Studio-macos-arm64.dmg", sums=None,
                 landing=None):
        self.calls = []
        digest = hashlib.sha256(payload).hexdigest() if sums is None else sums
        self.landing = landing or rosupdate.TAG_PREFIX + tag  # where releases/latest redirects
        self.files = {
            f"{DL}{tag}/{name}": payload,
            f"{DL}{tag}/SHA256SUMS.txt": f"{digest}  {name}\n".encode(),
        }

    def __call__(self, url):
        self.calls.append(url)
        if url == rosupdate.LATEST_PAGE:
            return self.landing, b"<html>"
        return url, self.files[url]


class TestVersionsAndTargets(unittest.TestCase):
    def test_only_strictly_newer_semver_tags_count(self):
        self.assertTrue(rosupdate.is_newer("v4.1.10", "4.1.9"))  # numeric, not string, comparison
        self.assertTrue(rosupdate.is_newer("v5.0.0", "4.9.9"))
        for tag in ("v4.1.1", "v4.1.0", "", "latest", "v4.1", "v4.1.2-rc1"):
            self.assertFalse(rosupdate.is_newer(tag, "4.1.1"), tag)

    def test_asset_per_system(self):
        self.assertEqual(rosupdate.asset_name("Darwin", "arm64"), "Q1-Research-Studio-macos-arm64.dmg")
        self.assertEqual(rosupdate.asset_name("Windows", "AMD64"), "Q1-Research-Studio-windows-x64-setup.exe")
        self.assertEqual(rosupdate.asset_name("Linux", "x86_64"), "")  # .deb needs sudo: no silent install

    def test_only_a_replaceable_install_is_updated(self):
        exe = "/Applications/Q1 Research Studio.app/Contents/MacOS/Q1 Research Studio"
        self.assertEqual(rosupdate.app_location(exe, "Darwin"), Path("/Applications/Q1 Research Studio.app").resolve())
        self.assertIsNone(rosupdate.app_location("/Volumes/Q1 Research Studio/Q1 Research Studio.app/Contents/MacOS/x",
                                                 "Darwin"))
        self.assertIsNone(rosupdate.app_location("/private/var/folders/x/AppTranslocation/Q.app/Contents/MacOS/x",
                                                 "Darwin"))
        self.assertIsNone(rosupdate.app_location("/usr/bin/python3", "Darwin"))
        with tempfile.TemporaryDirectory() as tmp:
            exe_w = Path(tmp) / "Q1 Research Studio.exe"
            exe_w.write_text("", encoding="utf-8")
            self.assertIsNone(rosupdate.app_location(str(exe_w), "Windows"))  # portable .zip
            (Path(tmp) / "unins000.exe").write_text("", encoding="utf-8")
            self.assertEqual(rosupdate.app_location(str(exe_w), "Windows"), Path(tmp).resolve())

    def test_source_installs_and_opt_out_never_update(self):
        self.assertFalse(rosupdate.enabled({}))  # not frozen: git pull is the update path
        with mock.patch.object(sys, "frozen", True, create=True), tempfile.TemporaryDirectory() as tmp:
            env = {"XDG_CONFIG_HOME": tmp, "APPDATA": tmp}
            self.assertTrue(rosupdate.enabled(env))
            for off in ("off", "OFF", "0", "false", "no"):
                self.assertFalse(rosupdate.enabled(dict(env, ROS_AUTO_UPDATE=off)), off)


class TestCheck(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.cache = Path(self.tmp.name)

    def log(self):
        return (self.cache / "updates/update.log").read_text(encoding="utf-8")

    def test_newer_release_is_downloaded_and_verified(self):
        gh = FakeGitHub(bump(rosbase.VERSION))
        up = rosupdate.Updater(self.cache, fetch=gh, system="Darwin")
        with mock.patch.object(rosupdate.platform, "machine", return_value="arm64"):
            path = up.check()
        self.assertEqual(path.name, f"{bump(rosbase.VERSION)}-Q1-Research-Studio-macos-arm64.dmg")
        self.assertEqual(path.read_bytes(), b"installer-bytes")
        self.assertEqual(up.ready, path)
        self.assertEqual(list(path.parent.glob("*.part")), [])
        self.assertIn("installs when the app quits", self.log())

    def test_same_version_downloads_nothing(self):
        gh = FakeGitHub(f"v{rosbase.VERSION}")
        self.assertIsNone(rosupdate.Updater(self.cache, fetch=gh, system="Darwin").check())
        self.assertEqual(gh.calls, [rosupdate.LATEST_PAGE])

    def test_tampered_installer_is_refused(self):
        gh = FakeGitHub(bump(rosbase.VERSION), sums="0" * 64)
        up = rosupdate.Updater(self.cache, fetch=gh, system="Darwin")
        with mock.patch.object(rosupdate.platform, "machine", return_value="arm64"):
            self.assertIsNone(up.check())
        self.assertIsNone(up.ready)
        self.assertIn("does not match SHA256SUMS.txt", self.log())
        self.assertEqual(list((self.cache / "updates").glob("*.dmg")), [])

    def test_only_a_plain_version_tag_of_this_repo_is_followed(self):
        for landing in ("https://evil.example/o/r/releases/tag/v99.0.0",
                        rosupdate.TAG_PREFIX + "v99.0.0/../../x", rosupdate.TAG_PREFIX + "nightly"):
            gh = FakeGitHub("v99.0.0", landing=landing)
            up = rosupdate.Updater(self.cache, fetch=gh, system="Darwin")
            self.assertIsNone(up.check(), landing)
            self.assertEqual(gh.calls, [rosupdate.LATEST_PAGE], landing)
        self.assertIn("not " + rosupdate.TAG_PREFIX, self.log())

    def test_installer_without_a_published_hash_is_refused(self):
        gh = FakeGitHub(bump(rosbase.VERSION))
        gh.files[f"{DL}{bump(rosbase.VERSION)}/SHA256SUMS.txt"] = b"0" * 64 + b"  some-other-file.zip\n"
        up = rosupdate.Updater(self.cache, fetch=gh, system="Darwin")
        with mock.patch.object(rosupdate.platform, "machine", return_value="arm64"):
            self.assertIsNone(up.check())
        self.assertIsNone(up.ready)

    def test_offline_never_raises(self):
        def offline(url):
            raise OSError("no network")
        self.assertIsNone(rosupdate.Updater(self.cache, fetch=offline, system="Windows").check())
        self.assertIn("check failed: OSError: no network", self.log())

    def test_sums_lookup_is_exact(self):
        sums = "bad  x.dmg\n" + "a" * 64 + "  prefix-x.dmg\n" + "b" * 64 + " *x.dmg\n"
        self.assertEqual(rosupdate.expected_sha256(sums, "x.dmg"), "b" * 64)
        self.assertEqual(rosupdate.expected_sha256(sums, "missing.dmg"), "")


class TestInstall(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.cache = Path(self.tmp.name)

    def ready(self, system):
        up = rosupdate.Updater(self.cache, system=system)
        up.dir.mkdir(parents=True)
        up.ready = up.dir / "v9.9.9-pkg"
        up.ready.write_bytes(b"x")
        up.version = "v9.9.9"
        return up

    def test_mac_helper_waits_then_swaps_the_bundle(self):
        argv = self.ready("Darwin").install_command(Path("/Applications/Q1 Research Studio.app"), 4242)
        self.assertEqual(argv[:2], ["/bin/sh", "-c"])
        self.assertEqual(argv[4:], ["4242", str(self.cache / "updates/v9.9.9-pkg"),
                                    str(Path("/Applications/Q1 Research Studio.app"))])
        script = argv[2]
        self.assertLess(script.index('kill -0 "$1"'), script.index("hdiutil attach"))  # never while the app runs
        self.assertIn('ditto "$mnt/Q1 Research Studio.app" "$3.new" && rm -rf "$3" && mv "$3.new" "$3"', script)

    def test_windows_helper_runs_the_silent_installer_after_exit(self):
        up = self.ready("Windows")
        up.ready = Path("C:/Users/O'Neil/AppData/Local/q1/updates/v9.9.9-setup.exe")
        ps = up.install_command(Path("C:/x"), 77)[-1]
        self.assertTrue(ps.startswith("Wait-Process -Id 77 "))
        self.assertIn("'/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART'", ps)
        self.assertIn("O''Neil", ps)  # a quote in the path cannot break out of the string

    def test_apply_on_exit_starts_one_detached_helper_only_when_ready(self):
        up = self.ready("Darwin")
        with mock.patch.object(rosupdate.subprocess, "Popen") as popen:
            self.assertFalse(up.apply_on_exit(None))
            self.assertTrue(up.apply_on_exit(Path("/Applications/Q1 Research Studio.app"), pid=5))
        popen.assert_called_once()
        self.assertTrue(popen.call_args.kwargs["start_new_session"])
        up.ready.unlink()
        with mock.patch.object(rosupdate.subprocess, "Popen") as popen:
            self.assertFalse(up.apply_on_exit(Path("/Applications/Q1 Research Studio.app")))
        popen.assert_not_called()

    def test_desktop_quit_triggers_the_install(self):
        server = mock.Mock(url="http://127.0.0.1:1/")
        updater = mock.Mock()
        with mock.patch.object(rosdesktop, "start_server", return_value=server), \
                mock.patch.object(rosdesktop, "start_updater", return_value=updater), \
                mock.patch.object(rosdesktop, "native_window", return_value=True), \
                mock.patch.object(rosupdate, "app_location", return_value=Path("/A.app")):
            self.assertEqual(rosdesktop.desktop(), 0)
        updater.apply_on_exit.assert_called_once_with(Path("/A.app"))


class TestCaBundle(unittest.TestCase):
    def test_frozen_app_gets_the_system_ca_bundle(self):
        with tempfile.TemporaryDirectory() as tmp:
            pem = Path(tmp) / "cert.pem"
            pem.write_text("x", encoding="utf-8")
            env = {}
            paths = mock.Mock(cafile=str(Path(tmp) / "build-machine/cert.pem"))
            with mock.patch("ssl.get_default_verify_paths", return_value=paths), \
                    mock.patch.object(rosdesktop.os, "name", "posix"):
                self.assertEqual(rosdesktop.use_system_ca_bundle(env, ("/nope", str(pem))), str(pem))
                self.assertEqual(env["SSL_CERT_FILE"], str(pem))
                self.assertEqual(rosdesktop.use_system_ca_bundle({"SSL_CERT_FILE": "/mine"}, (str(pem),)), "")
                paths.cafile = str(pem)  # OpenSSL already finds its bundle: leave it alone
                self.assertEqual(rosdesktop.use_system_ca_bundle({}, (str(pem),)), "")


if __name__ == "__main__":
    unittest.main()
