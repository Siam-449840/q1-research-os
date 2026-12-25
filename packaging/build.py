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

Signing happens only when these are set (the release workflow sets them from repository secrets):
- macOS: MACOS_SIGN_IDENTITY ("Developer ID Application: ...", in the keychain) signs the app with the hardened
  runtime; APPLE_ID + APPLE_TEAM_ID + APPLE_APP_PASSWORD then notarize and staple the .dmg, so Gatekeeper opens it
  without any warning.
- Windows: WINDOWS_CERT_PFX (path to a .pfx code-signing certificate) + WINDOWS_CERT_PASSWORD sign the exe and the
  installer with signtool.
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


def _step(name: str, argv: list, env: dict, cwd=None, ok=(0,), timeout=300) -> int:
    """Run one smoke step with its output captured and shown (a windowed Windows exe has no console of its own)."""
    print("+", " ".join(str(a) for a in argv), flush=True)
    try:
        res = subprocess.run([str(a) for a in argv], env=env, cwd=cwd, capture_output=True, text=True,
                             encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        tail = (exc.stderr or b"")
        tail = tail.decode("utf-8", "replace") if isinstance(tail, bytes) else tail
        sys.exit(f"smoke: {name} hung for {timeout}s. Where it was stuck:\n{tail[-6000:]}")
    print(res.stdout[-3000:], res.stderr[-3000:], sep="\n", flush=True)
    if res.returncode not in ok or "Traceback" in res.stderr:
        sys.exit(f"smoke: {name} failed ({res.returncode})")
    return res.returncode


def _https_step(argv: list, env: dict, cwd=None) -> None:
    """One real search must succeed. A service may limit a shared build machine (HTTP 429), so the next one is asked."""
    for source in ("openalex", "crossref", "europe_pmc"):
        if _step(f"frozen https ({source})", [*argv, "--source", source], env, cwd=cwd, ok=(0, 1)) == 0:
            return
    sys.exit("smoke: frozen https failed: no source answered")


BUNDLED_DIRS = ("bin", "core", "apps", "skills", "templates", "domains", "knowledge", "examples")
BUNDLED_CSVS = ("core/STAGES.csv", "core/CONTROLS.csv", "core/ERROR_CONTROLS.csv", "core/DISCIPLINES.csv")


def _source_files(base: Path) -> set:
    return {
        p.relative_to(base).as_posix()
        for p in base.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts and p.suffix.lower() not in {".pyc", ".pyo"}
    }


def verify_bundle_parity(bundle_root: Path, repo_root: Path = ROOT) -> list:
    """Compare bundled OS files and CSV row counts against the source repository; return problems."""
    import csv
    problems = []
    for folder in BUNDLED_DIRS:
        src_dir, dst_dir = repo_root / folder, bundle_root / folder
        if not dst_dir.is_dir():
            problems.append(f"bundled folder missing: {folder}/")
            continue
        missing = sorted(_source_files(src_dir) - _source_files(dst_dir))
        if missing:
            problems.append(f"bundled {folder}/ missing {len(missing)} file(s): {', '.join(missing[:5])}")
    for rel in BUNDLED_CSVS:
        src_csv, dst_csv = repo_root / rel, bundle_root / rel
        if not dst_csv.is_file():
            problems.append(f"bundled CSV missing: {rel}")
            continue
        with src_csv.open(encoding="utf-8") as s_fh, dst_csv.open(encoding="utf-8") as d_fh:
            s_n = sum(1 for _ in csv.DictReader(s_fh))
            d_n = sum(1 for _ in csv.DictReader(d_fh))
        if s_n != d_n:
            problems.append(f"bundled {rel} row count {d_n} != repo {s_n}")
    return problems


def smoke(version: str) -> None:
    """The frozen app must carry the complete OS and pass init/status/doctor/context/gate (no Python needed)."""
    exe, rosctl = binary(), bundled_rosctl()
    bundle_root = rosctl.parent.parent
    parity = verify_bundle_parity(bundle_root, ROOT)
    if parity:
        sys.exit("smoke: bundle parity failed:\n  " + "\n  ".join(parity))
    out = subprocess.run([str(exe), "--version"], capture_output=True, text=True, encoding="utf-8", errors="replace",
                         timeout=120, stdin=subprocess.DEVNULL)
    print(out.stdout.strip() or out.stderr.strip())
    if out.returncode != 0 or version not in out.stdout.split():
        sys.exit(f"smoke: `--version` did not report {version}")
    help_out = subprocess.run([str(exe), "--help"], capture_output=True, text=True, encoding="utf-8", errors="replace",
                              timeout=120, stdin=subprocess.DEVNULL)
    if help_out.returncode != 0 or "human-review" not in help_out.stdout or "export-latex" not in help_out.stdout:
        sys.exit("smoke: `--help` failed or missing v4 commands")
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, XDG_CONFIG_HOME=tmp, XDG_CACHE_HOME=tmp, XDG_DATA_HOME=tmp, APPDATA=tmp,
                   LOCALAPPDATA=tmp, ROS_HANG_DUMP="150")  # rosdesktop prints every thread's stack after 150 s
        src = Path(tmp) / "source-project"  # the same steps from the checkout first: frozen-only faults stand out
        _step("source init", [sys.executable, ROOT / "bin" / "rosctl.py", "init", src], env)
        _step("source gate", [sys.executable, ROOT / "bin" / "rosctl.py", "gate", "intake"], env, cwd=src, ok=(0, 1))
        proj = Path(tmp) / "smoke-project"
        _step("frozen init", [exe, rosctl, "init", proj], env)
        _step("frozen doctor", [exe, rosctl, "doctor"], env, cwd=proj, ok=(0, 1))
        _step("frozen status", [exe, rosctl, "status"], env, cwd=proj)
        _step("frozen context", [exe, rosctl, "context", "intake"], env, cwd=proj)
        _step("frozen writing-profile", [exe, rosctl, "writing-profile", "show"], env, cwd=proj)
        _step("frozen gate", [exe, rosctl, "gate", "intake"], env, cwd=proj, ok=(0, 1))  # 1 = blockers listed
        # beyond init/gate: code paths the source tests never run frozen (4.1.2 shipped with every HTTPS call broken)
        example = bundle_root / "examples" / "agriculture-rice-yield-transfer" / "PROPOSAL.md"
        _step("frozen lint-proposal", [exe, rosctl, "lint-proposal", example], env, cwd=proj, ok=(0, 1))
        _step("frozen template list", [exe, rosctl, "template", "list"], env, cwd=proj)
        _step("frozen config show", [exe, rosctl, "config", "show"], env, cwd=proj)
        _https_step([exe, rosctl, "quick", "search", "rice yield", "--limit", "1", "--out", Path(tmp) / "quick"], env, cwd=proj)
    print("smoke: frozen bundle parity + --help + init / doctor / status / context / gate / lint / template / config "
          "/ HTTPS OK")


def mac_sign_and_notarize(dmg: Path) -> None:
    ident = os.environ.get("MACOS_SIGN_IDENTITY")
    if not ident:
        print("macOS: not signed (no MACOS_SIGN_IDENTITY): users see the Gatekeeper steps in the README")
        return
    run(["codesign", "--force", "--timestamp", "--sign", ident, dmg])
    creds = [os.environ.get(k) for k in ("APPLE_ID", "APPLE_TEAM_ID", "APPLE_APP_PASSWORD")]
    if not all(creds):
        print("macOS: signed but NOT notarized (APPLE_ID / APPLE_TEAM_ID / APPLE_APP_PASSWORD missing)")
        return
    run(["xcrun", "notarytool", "submit", dmg, "--apple-id", creds[0], "--team-id", creds[1],
         "--password", creds[2], "--wait"])
    run(["xcrun", "stapler", "staple", dmg])
    run(["spctl", "--assess", "--type", "open", "--context", "context:primary-signature", "-v", dmg])
    print("macOS: signed, notarized and stapled")


def signtool() -> str:
    found = sorted(Path(r"C:\Program Files (x86)\Windows Kits\10\bin").glob("*/x64/signtool.exe"))
    return str(found[-1]) if found else (shutil.which("signtool") or "")


def win_sign(path: Path) -> None:
    pfx, pwd = os.environ.get("WINDOWS_CERT_PFX"), os.environ.get("WINDOWS_CERT_PASSWORD", "")
    if not pfx:
        return
    tool = signtool()
    if not tool:
        sys.exit("WINDOWS_CERT_PFX is set but signtool.exe was not found")
    print("+ signtool sign", path.name, flush=True)  # never echo the password
    subprocess.run([tool, "sign", "/f", pfx, "/p", pwd, "/fd", "sha256", "/tr", "http://timestamp.digicert.com",
                    "/td", "sha256", str(path)], check=True)


def mac_dmg(version: str) -> Path:
    arch = "arm64" if platform.machine() in ("arm64", "aarch64") else "x64"
    dmg = OUT / f"Q1-Research-Studio-macos-{arch}.dmg"
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "dmg"
        src.mkdir()
        run(["ditto", DIST / f"{NAME}.app", src / f"{NAME}.app"])
        (src / "Applications").symlink_to("/Applications")
        run(["hdiutil", "create", "-volname", NAME, "-srcfolder", src, "-ov", "-format", "UDZO", dmg])
    mac_sign_and_notarize(dmg)
    return dmg


def iscc() -> str:
    for c in (shutil.which("iscc"), r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
              r"C:\Program Files\Inno Setup 6\ISCC.exe"):
        if c and Path(c).exists():
            return c
    return ""


def windows(version: str) -> list:
    folder = DIST / NAME
    if os.environ.get("WINDOWS_CERT_PFX"):
        win_sign(folder / f"{NAME}.exe")
    else:
        print("Windows: not signed (no WINDOWS_CERT_PFX): users see the SmartScreen steps in the README")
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
    setup = OUT / "Q1-Research-Studio-windows-x64-setup.exe"
    win_sign(setup)
    return [setup, *out]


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
