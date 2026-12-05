#!/usr/bin/env python3
"""Build the Q1 Research Studio desktop app and its installer for THIS operating system.

    python packaging/build.py                # version from bin/rosbase.py
    python packaging/build.py --version 3.2.0 --smoke

Needs PyInstaller (and pywebview on macOS and Windows for the native window). Output goes to build/release/:

- macOS:   Q1-Research-Studio-macos-<arch>.dmg     (drag the app to Applications)
- Windows: Q1-Research-Studio-windows-x64-setup.exe (Inno Setup, when ISCC is installed) and a portable .zip
- Linux:   q1-research-studio_amd64.deb and Q1-Research-Studio-linux-x64.tar.gz

File names carry no version on purpose: the README links releases/latest/download/<name>, which then always
downloads the newest release with one click. The version is in the release title, the app and the .deb metadata.

The release workflow (.github/workflows/release.yml) runs this on one runner per OS. Nothing here signs the app:
unsigned builds trigger the macOS Gatekeeper and Windows SmartScreen warnings described in the README.
"""
from __future__ import annotations

import argparse
import os
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACK = ROOT / "packaging"
BUILD = ROOT / "build"
DIST = BUILD / "dist"
OUT = BUILD / "release"
NAME = "Q1 Research Studio"
SLUG = "q1-research-studio"


def os_name() -> str:
    return {"darwin": "macos", "win32": "windows"}.get(sys.platform, "linux")


def source_version() -> str:
    m = re.search(r'^VERSION = "([^"]+)"', (ROOT / "bin" / "rosbase.py").read_text(encoding="utf-8"), re.M)
    if not m:
        sys.exit("cannot read VERSION from bin/rosbase.py")
    return m.group(1)


def run(cmd: list, **kw) -> None:
    print("+", " ".join(str(c) for c in cmd), flush=True)
    subprocess.run([str(c) for c in cmd], check=True, **kw)


def pyinstaller(version: str) -> None:
    shutil.rmtree(DIST, ignore_errors=True)
    env = dict(os.environ, ROS_APP_VERSION=version)
    run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--log-level", "WARN", "--distpath", DIST,
         "--workpath", BUILD / "work", PACK / "q1studio.spec"], env=env)


def binary() -> Path:
    """The built executable (also the `rosctl` dispatcher)."""
    if sys.platform == "darwin":
        return DIST / f"{NAME}.app" / "Contents" / "MacOS" / NAME
    if sys.platform == "win32":
        return DIST / NAME / f"{NAME}.exe"
    return DIST / SLUG / SLUG


def bundled_rosctl() -> Path:
    """bin/rosctl.py inside the bundle: the path the Studio passes when it starts a job."""
    if sys.platform == "darwin":
        return DIST / f"{NAME}.app" / "Contents" / "Resources" / "bin" / "rosctl.py"
    folder = DIST / (NAME if sys.platform == "win32" else SLUG)
    return folder / "_internal" / "bin" / "rosctl.py"


def _step(name: str, argv: list, env: dict, cwd=None, ok=(0,), timeout=300) -> None:
    """Run one smoke step with its output captured and shown (a windowed Windows exe has no console of its own)."""
    print("+", " ".join(str(a) for a in argv), flush=True)
    try:
        res = subprocess.run([str(a) for a in argv], env=env, cwd=cwd, capture_output=True, text=True,
                             stdin=subprocess.DEVNULL, timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        tail = (exc.stderr or b"")
        tail = tail.decode("utf-8", "replace") if isinstance(tail, bytes) else tail
        sys.exit(f"smoke: {name} hung for {timeout}s. Where it was stuck:\n{tail[-6000:]}")
    print(res.stdout[-3000:], res.stderr[-3000:], sep="\n", flush=True)
    if res.returncode not in ok or "Traceback" in res.stderr:
        sys.exit(f"smoke: {name} failed ({res.returncode})")


def smoke(version: str) -> None:
    """The frozen app must start a project and gate it exactly like a checkout (no Python on PATH needed)."""
    exe, rosctl = binary(), bundled_rosctl()
    out = subprocess.run([str(exe), "--version"], capture_output=True, text=True, timeout=120,
                         stdin=subprocess.DEVNULL)
    print(out.stdout.strip() or out.stderr.strip())
    if out.returncode != 0 or version not in out.stdout.split():
        sys.exit(f"smoke: `--version` did not report {version}")
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, XDG_CONFIG_HOME=tmp, XDG_CACHE_HOME=tmp, XDG_DATA_HOME=tmp, APPDATA=tmp,
                   LOCALAPPDATA=tmp, ROS_HANG_DUMP="150")  # rosdesktop prints every thread's stack after 150 s
        src = Path(tmp) / "source-project"  # the same steps from the checkout first: frozen-only faults stand out
        _step("source init", [sys.executable, ROOT / "bin" / "rosctl.py", "init", src], env)
        _step("source gate", [sys.executable, ROOT / "bin" / "rosctl.py", "gate", "intake"], env, cwd=src, ok=(0, 1))
        proj = Path(tmp) / "smoke-project"
        _step("frozen init", [exe, rosctl, "init", proj], env)
        _step("frozen status", [exe, rosctl, "status"], env, cwd=proj)
        _step("frozen gate", [exe, rosctl, "gate", "intake"], env, cwd=proj, ok=(0, 1))  # 1 = blockers listed
    print("smoke: frozen init / status / gate OK")


def mac_dmg(version: str) -> Path:
    arch = "arm64" if platform.machine() in ("arm64", "aarch64") else "x64"
    dmg = OUT / f"Q1-Research-Studio-macos-{arch}.dmg"
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "dmg"
        src.mkdir()
        run(["ditto", DIST / f"{NAME}.app", src / f"{NAME}.app"])
        (src / "Applications").symlink_to("/Applications")
        run(["hdiutil", "create", "-volname", NAME, "-srcfolder", src, "-ov", "-format", "UDZO", dmg])
    return dmg


def iscc() -> str:
    for c in (shutil.which("iscc"), r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
              r"C:\Program Files\Inno Setup 6\ISCC.exe"):
        if c and Path(c).exists():
            return c
    return ""


def windows(version: str) -> list:
    folder = DIST / NAME
    portable = OUT / "Q1-Research-Studio-windows-x64-portable.zip"
    with zipfile.ZipFile(portable, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(folder.rglob("*")):
            z.write(p, Path(NAME) / p.relative_to(folder))
    out = [portable]
    compiler = iscc()
    if not compiler:
        print("Inno Setup (ISCC) not found: only the portable .zip was made", file=sys.stderr)
        return out
    run([compiler, f"/DAppVersion={version}", f"/DSourceDir={folder}", f"/DOutputDir={OUT}",
         "/DOutputBase=Q1-Research-Studio-windows-x64-setup", PACK / "windows" / "q1studio.iss"])
    return [OUT / "Q1-Research-Studio-windows-x64-setup.exe", *out]


def linux(version: str) -> list:
    folder = DIST / SLUG
    tgz = OUT / "Q1-Research-Studio-linux-x64.tar.gz"
    with tarfile.open(tgz, "w:gz") as t:
        t.add(folder, arcname=f"{SLUG}-{version}")
        t.add(PACK / "icons" / "ros-256.png", arcname=f"{SLUG}-{version}/{SLUG}.png")
        t.add(PACK / "linux" / f"{SLUG}.desktop", arcname=f"{SLUG}-{version}/{SLUG}.desktop")
    out = [tgz]
    if not shutil.which("dpkg-deb"):
        print("dpkg-deb not found: only the .tar.gz was made", file=sys.stderr)
        return out
    with tempfile.TemporaryDirectory() as tmp:
        pkg = Path(tmp) / "pkg"
        shutil.copytree(folder, pkg / "opt" / SLUG, symlinks=True)
        (pkg / "usr" / "bin").mkdir(parents=True)
        (pkg / "usr" / "bin" / SLUG).symlink_to(f"/opt/{SLUG}/{SLUG}")
        apps = pkg / "usr" / "share" / "applications"
        apps.mkdir(parents=True)
        shutil.copy(PACK / "linux" / f"{SLUG}.desktop", apps / f"{SLUG}.desktop")
        for px in (256, 512):  # the ROS logo for menus and docks
            icons = pkg / "usr" / "share" / "icons" / "hicolor" / f"{px}x{px}" / "apps"
            icons.mkdir(parents=True)
            shutil.copy(PACK / "icons" / f"ros-{px}.png", icons / f"{SLUG}.png")
        size = sum(p.stat().st_size for p in pkg.rglob("*") if p.is_file() and not p.is_symlink()) // 1024
        (pkg / "DEBIAN").mkdir()
        control = (PACK / "linux" / "control").read_text(encoding="utf-8")
        (pkg / "DEBIAN" / "control").write_text(control.format(version=version, size=size), encoding="utf-8")
        for p in pkg.rglob("*"):  # dpkg wants 0755 dirs; keep executables executable
            if p.is_dir():
                p.chmod(0o755)
        deb = OUT / f"{SLUG}_amd64.deb"
        run(["dpkg-deb", "--root-owner-group", "--build", pkg, deb])
    return [deb, *out]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", default="", help="release version (default: VERSION in bin/rosbase.py)")
    ap.add_argument("--smoke", action="store_true", help="test the frozen app before packaging it")
    ap.add_argument("--skip-build", action="store_true", help="package an existing build/dist")
    args = ap.parse_args(argv)
    version = args.version.lstrip("v") or source_version()
    if version != source_version():
        sys.exit(f"version {version} does not match bin/rosbase.py VERSION {source_version()}: bump it first")
    if not args.skip_build:
        pyinstaller(version)
    if args.smoke:
        smoke(version)
    OUT.mkdir(parents=True, exist_ok=True)
    made = {"macos": lambda v: [mac_dmg(v)], "windows": windows, "linux": linux}[os_name()](version)
    for p in made:
        print(f"built {p.relative_to(ROOT)}  ({p.stat().st_size / 1e6:.1f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
