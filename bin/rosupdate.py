"""Automatic updates for the packaged desktop app (macOS .app, Windows installed .exe).

At each launch a background thread opens github.com/<repo>/releases/latest (a plain page redirect, not the API,
which allows only 60 calls an hour per network) and reads the tag it redirects to. If it is newer than VERSION it downloads this
system's installer, checks its SHA-256 against the release's SHA256SUMS.txt, and keeps it ready. When the researcher
quits, a small detached helper waits for the app to exit, installs the new version in place, and the next launch is
the new version. Nothing is installed while the app runs, and nothing ever touches project folders.

Skipped (the app just keeps working): source installs (use `git pull`), Linux packages (.deb needs sudo), the Windows
portable .zip, an app run from the .dmg or a quarantine (translocated) path, `rosctl config set auto_update off` or
ROS_AUTO_UPDATE=off. Every step is logged to <cache>/updates/update.log.
"""
from __future__ import annotations

import hashlib
import os
import platform
import re
import subprocess
import sys
import threading
import urllib.request
from pathlib import Path
from typing import Callable, Optional, Tuple

import rosbase

REPO = "Siam-449840/q1-research-os"
LATEST_PAGE = f"https://github.com/{REPO}/releases/latest"
TAG_PREFIX = f"https://github.com/{REPO}/releases/tag/"
DOWNLOAD_PREFIX = f"https://github.com/{REPO}/releases/download/"
APP_NAME = "Q1 Research Studio"
Fetch = Callable[[str], Tuple[str, bytes]]  # url -> (final url after redirects, body)


def parse_version(text: str) -> tuple:
    m = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", (text or "").strip())
    return tuple(int(x) for x in m.groups()) if m else ()


def is_newer(tag: str, current: str = rosbase.VERSION) -> bool:
    new, cur = parse_version(tag), parse_version(current)
    return bool(new and cur and new > cur)


def asset_name(system: Optional[str] = None, machine: Optional[str] = None) -> str:
    """The release file this system installs automatically ('' = no automatic install here)."""
    system = system or platform.system()
    machine = (machine or platform.machine()).lower()
    if system == "Darwin":
        return f"Q1-Research-Studio-macos-{'arm64' if machine in ('arm64', 'aarch64') else machine}.dmg"
    if system == "Windows":
        return "Q1-Research-Studio-windows-x64-setup.exe"
    return ""


def app_location(executable: Optional[str] = None, system: Optional[str] = None) -> Optional[Path]:
    """What the update replaces: the .app bundle (macOS) or the install folder (Windows). None = do not update."""
    exe = Path(executable or sys.executable).resolve()
    system = system or platform.system()
    if system == "Darwin":
        app = next((p for p in exe.parents if p.suffix == ".app"), None)
        if app is None or str(app).startswith("/Volumes/") or "AppTranslocation" in str(app):
            return None  # running from the .dmg or a quarantine copy: replacing it would not stick
        return app
    if system == "Windows":
        folder = exe.parent
        return folder if any(folder.glob("unins*.exe")) else None  # no uninstaller: portable .zip, leave it alone
    return None


def enabled(env: Optional[dict] = None) -> bool:
    env = os.environ if env is None else env
    if not getattr(sys, "frozen", False):
        return False
    import rosconfig
    try:
        return rosconfig.get("auto_update", env).lower() not in ("off", "0", "false", "no")
    except RuntimeError:  # unreadable config: keep the default (on)
        return True


def expected_sha256(sums: str, name: str) -> str:
    for line in sums.splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[1].lstrip("*") == name and re.fullmatch(r"[0-9a-f]{64}", parts[0]):
            return parts[0]
    return ""


def _fetch(url: str) -> Tuple[str, bytes]:
    req = urllib.request.Request(url, headers={"User-Agent": "q1-research-studio-updater"})
    with urllib.request.urlopen(req, timeout=60) as resp:  # noqa: S310  fixed https github.com URLs only
        return resp.geturl(), resp.read()


class Updater:
    def __init__(self, cache: Path, fetch: Fetch = _fetch, system: Optional[str] = None):
        self.dir = cache / "updates"
        self.fetch = fetch
        self.system = system or platform.system()
        self.ready: Optional[Path] = None
        self.version = ""

    def log(self, msg: str) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        with open(self.dir / "update.log", "a", encoding="utf-8") as fh:
            fh.write(f"{rosbase.now_utc()} {msg}\n")

    def check(self) -> Optional[Path]:
        """Download and verify a newer installer; return its path, or None. Never raises."""
        try:
            name = asset_name(self.system)
            if not name:
                return None
            final, _ = self.fetch(LATEST_PAGE)
            tag = final[len(TAG_PREFIX):] if final.startswith(TAG_PREFIX) else ""
            if not parse_version(tag):  # also keeps anything but vX.Y.Z out of the download URLs below
                self.log(f"latest release page went to {final!r}, not {TAG_PREFIX}vX.Y.Z; skipped")
                return None
            if not is_newer(tag):
                return None
            want = expected_sha256(self.fetch(f"{DOWNLOAD_PREFIX}{tag}/SHA256SUMS.txt")[1].decode("utf-8"), name)
            data = self.fetch(f"{DOWNLOAD_PREFIX}{tag}/{name}")[1]
            if not want or hashlib.sha256(data).hexdigest() != want:
                self.log(f"{tag}: {name} does not match SHA256SUMS.txt; not installed")
                return None
            target = self.dir / f"{tag}-{name}"
            self.dir.mkdir(parents=True, exist_ok=True)
            tmp = target.with_name(target.name + ".part")
            tmp.write_bytes(data)
            os.replace(tmp, target)
            self.ready, self.version = target, tag
            self.log(f"{tag}: downloaded and verified {name}; installs when the app quits")
            return target
        except Exception as exc:  # noqa: BLE001  offline, rate-limited, bad JSON: try again next launch
            self.log(f"check failed: {type(exc).__name__}: {exc}")
            return None

    def install_command(self, app: Path, pid: int) -> list:
        """argv of the detached helper that waits for `pid` to exit, then installs self.ready over `app`."""
        pkg = str(self.ready)
        if self.system == "Darwin":
            script = (
                'while kill -0 "$1" 2>/dev/null; do sleep 1; done\n'
                'mnt=$(mktemp -d) || exit 1\n'
                'hdiutil attach -nobrowse -readonly -mountpoint "$mnt" "$2" || exit 1\n'
                f'ditto "$mnt/{APP_NAME}.app" "$3.new" && rm -rf "$3" && mv "$3.new" "$3"; ok=$?\n'
                'hdiutil detach "$mnt" -quiet; rm -rf "$3.new"; [ $ok -eq 0 ] && rm -f "$2"; exit $ok\n')
            return ["/bin/sh", "-c", script, "q1-update", str(pid), pkg, str(app)]
        q = pkg.replace("'", "''")  # PowerShell single-quoted string
        # same AppId, so Inno Setup installs over the existing copy in its previous folder
        ps = (f"Wait-Process -Id {int(pid)} -ErrorAction SilentlyContinue; "
              f"$p = Start-Process -FilePath '{q}' -ArgumentList '/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART' "
              f"-Wait -PassThru; if ($p.ExitCode -eq 0) {{ Remove-Item -LiteralPath '{q}' }}")
        return ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden", "-Command", ps]

    def apply_on_exit(self, app: Optional[Path], pid: Optional[int] = None) -> bool:
        """Start the helper (only when an installer is ready and the app lives where it can be replaced)."""
        if not self.ready or not self.ready.is_file() or app is None:
            return False
        argv = self.install_command(app, pid or os.getpid())
        kw: dict = {"stdin": subprocess.DEVNULL, "close_fds": True}
        log = open(self.dir / "update.log", "a", encoding="utf-8")
        kw["stdout"] = kw["stderr"] = log
        if self.system == "Windows":
            kw["creationflags"] = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
        else:
            kw["start_new_session"] = True
        try:
            subprocess.Popen(argv, **kw)  # noqa: S603  fixed argv, verified installer
            self.log(f"{self.version}: installing over {app} after this app exits")
            return True
        except OSError as exc:
            self.log(f"could not start the installer helper: {exc}")
            return False
        finally:
            log.close()


def start(cache: Path) -> Optional[Updater]:
    """Called by the desktop app at launch: check in the background; None when updates do not apply here."""
    if not enabled() or app_location() is None or not asset_name():
        return None
    up = Updater(cache)
    threading.Thread(target=up.check, daemon=True).start()
    return up
