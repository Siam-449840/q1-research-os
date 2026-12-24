"""`rosctl setup` (v2 P7): preflight, the tool plan (size, cost, login), one permission, isolated install, lock, verify.

Stdlib only. Tools come from core/SETUP_TOOLS.csv; its `install` column lists routes in order ("brew:x | winget:y |
release:z | manual:url") and the first route that works on this computer is used. uv tools install into their own
isolated environments. `release` downloads the official build pinned by SHA-256 in core/TOOL_RELEASES.json, so a computer
without Homebrew or winget still works. Nothing is installed without the owner's single confirmation.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import rosio

SETUP_FILE = "core/SETUP_TOOLS.csv"
LOCK_NAME = "SETUP_LOCK.json"
LARGE_GROUP = "large"
VERIFY_TIMEOUT_S = 60
INSTALL_TIMEOUT_S = 1800
# uv fetches this Python itself. With the system's own 3.9 (macOS) it would pick an old paper-qa that has no `pqa` command.
UV_INSTALL = ["uv", "tool", "install", "--python", "3.12"]
MIN_FREE_GB = 10  # docs/SETUP_GUIDE.md recommends >= 10 GB for datasets, PDFs and environments
GB = 1024 ** 3

Runner = Callable[[List[str], int], Tuple[int, str]]


def run_cmd(argv: List[str], timeout: int) -> Tuple[int, str]:
    """Exit code and combined output; a missing program or a timeout is a failure, never an exception."""
    try:
        p = subprocess.run(argv, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 127, f"{type(exc).__name__}: {exc}"
    return p.returncode, (p.stdout + p.stderr).strip()


def tool_dirs(home: Optional[Path] = None) -> List[str]:
    """Folders where installers put programs but a double-clicked app does not look: macOS starts apps with
    PATH=/usr/bin:/bin:/usr/sbin:/sbin, and a running Windows app keeps the PATH from before an install."""
    home = home or Path.home()
    dirs = [home / d for d in (".local/bin", ".cargo/bin", ".bun/bin", ".opencode/bin", ".volta/bin", ".npm-global/bin")]
    if os.name == "nt":
        dirs += _registry_path()
        dirs += [Path(os.environ[var]) / sub for var, sub in (
            ("APPDATA", "npm"), ("LOCALAPPDATA", "Microsoft/WinGet/Links"), ("LOCALAPPDATA", "Pandoc"),
            ("ProgramFiles", "Pandoc"), ("ProgramFiles", "Git/cmd"), ("ProgramFiles", "LibreOffice/program"))
            if os.environ.get(var)]
    else:
        dirs += sorted(home.glob(".nvm/versions/node/*/bin"), reverse=True)
        for tex in ("Library/TinyTeX/bin/*", ".TinyTeX/bin/*"):  # where TinyTeX's own installer puts it
            dirs += sorted(home.glob(tex))
        dirs += sorted(Path("/usr/local/texlive").glob("*/bin/*"), reverse=True)
        dirs += [Path(d) for d in ("/opt/homebrew/bin", "/usr/local/bin", "/home/linuxbrew/.linuxbrew/bin", "/opt/local/bin",
                                   "/snap/bin", "/Library/TeX/texbin", "/Applications/LibreOffice.app/Contents/MacOS")]
    dirs += sorted((data_dir() / "TinyTeX/bin").glob("*"))
    return [str(d) for d in dirs]


def _registry_path() -> List[Path]:
    """The user's and the machine's current PATH on Windows, as a newly opened terminal would see it."""
    import winreg
    out: List[Path] = []
    for hive, key in ((winreg.HKEY_CURRENT_USER, "Environment"),
                      (winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment")):
        try:
            with winreg.OpenKey(hive, key) as handle:
                value = os.path.expandvars(str(winreg.QueryValueEx(handle, "Path")[0]))
        except OSError:
            continue
        out += [Path(p) for p in value.split(os.pathsep) if p.strip()]
    return out


def extend_path(env=os.environ, home: Optional[Path] = None) -> None:
    """Append tool_dirs() to PATH once, for this process and everything it starts. The user's own order stays first.
    Folders that do not exist yet are kept: a tool installed a minute from now must be found without a restart."""
    have = [p for p in env.get("PATH", "").split(os.pathsep) if p]
    env["PATH"] = os.pathsep.join([*have, *(d for d in dict.fromkeys(tool_dirs(home)) if d not in have)])


def find_tool(name: str) -> Optional[str]:
    if name == "python3" and os.name == "nt":  # python.org installs `python` and `py`; `python3` is often a Store stub
        return next((p for p in map(shutil.which, ("py", "python", name)) if p and "WindowsApps" not in p), None)
    found = shutil.which(name)
    if not found and os.name == "nt":  # an installer writes the new folder to the registry; this process has the old PATH
        extend_path()
        found = shutil.which(name)
    return found


def data_dir() -> Path:
    base = os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share"
    return Path(os.environ.get("ROS_DATA_DIR") or Path(base) / "q1-research-os")


def load_tools(framework_root: Path) -> List[Dict[str, str]]:
    with rosio.open_csv(framework_root / SETUP_FILE) as fh:
        return list(csv.DictReader(fh))


def select_tools(rows: List[Dict[str, str]], discipline: str = "", include_large: bool = False) -> List[Dict[str, str]]:
    def wanted(r: Dict[str, str]) -> bool:
        scope = r["disciplines"].split(";")
        return ("*" in scope or discipline in scope) and (include_large or r["group"] != LARGE_GROUP)
    return [r for r in rows if wanted(r)]


MEMINFO = Path("/proc/meminfo")


def ram_bytes(run: Runner = run_cmd) -> Optional[int]:
    if sys.platform == "darwin":
        code, out = run(["sysctl", "-n", "hw.memsize"], 10)
        return int(out) if code == 0 and out.isdigit() else None
    if MEMINFO.is_file():
        for line in MEMINFO.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("MemTotal:"):
                return int(line.split()[1]) * 1024
    return None


def preflight(which: Callable[[str], Optional[str]] = shutil.which, run: Runner = run_cmd) -> Dict[str, object]:
    ram = ram_bytes(run)
    return {"os": f"{platform.system()} {platform.release()} ({platform.machine()})",
            "python": sys.version.split()[0], "python_ok": sys.version_info >= (3, 9),
            "ram_gb": round(ram / GB, 1) if ram else None,
            "disk_free_gb": round(shutil.disk_usage(str(Path.home())).free / GB, 1),
            "brew": which("brew"), "uv": which("uv")}


def install_routes(row: Dict[str, str]) -> List[Tuple[str, str]]:
    """[(method, target)] in the order to try them."""
    return [(m, t) for m, _, t in (r.strip().partition(":") for r in row["install"].split(" | "))]


def manual_step(row: Dict[str, str]) -> str:
    """What the owner does by hand on this system: the command for it, else the official page."""
    routes = dict(install_routes(row))
    return routes.get(sys.platform) or routes.get("manual", "")


def install_argv(route: Tuple[str, str], framework_root: Path) -> Optional[List[str]]:
    """The command for one route, or None when the route is not a command (release, manual, a hand-typed step)."""
    method, target = route
    if method == "brew":
        return ["brew", "install", target]
    if method == "cask":
        return ["brew", "install", "--cask", target]
    if method == "winget":
        return ["winget", "install", "--exact", "--id", target, "--silent", "--accept-package-agreements",
                "--accept-source-agreements"]
    if method == "uv":
        return [*UV_INSTALL, target]
    if method == "uv-lock":
        pin = json.loads((framework_root / "tools.lock").read_text(encoding="utf-8"))[target]
        url = pin["url"][:-4] if pin["url"].endswith(".git") else pin["url"]
        return [*UV_INSTALL, f"git+{url}@{pin['commit']}"]
    return None


def can_install(row: Dict[str, str], framework_root: Path, which: Callable[[str], Optional[str]] = shutil.which) -> bool:
    """True when one click can install it here: a pinned download, or a package manager this computer has."""
    builds = json.loads((framework_root / "core/TOOL_RELEASES.json").read_text(encoding="utf-8"))
    for route in install_routes(row):
        argv = install_argv(route, framework_root)
        if (route[0] == "release" and machine_key() in builds[route[1]]["files"]) or (argv and which(argv[0])):
            return True
    return False


def needs_owner(rows: List[Dict[str, str]]) -> List[Dict[str, str]]:
    """Tools and services that need an account, a key or money: the owner sets these up personally."""
    return [r for r in rows if r["login"] != "none" or r["cost"] != "free"]


def missing(rows: List[Dict[str, str]], which: Callable[[str], Optional[str]] = shutil.which) -> List[Dict[str, str]]:
    return [r for r in rows if r["check"] and not which(r["check"])]


def fetch(url: str) -> bytes:
    import rosupdate
    return rosupdate._fetch(url)[1]


def machine_key() -> str:
    cpu = platform.machine().lower()
    return f"{platform.system().lower()}-" + ("arm64" if cpu in {"arm64", "aarch64"} else "x86_64" if cpu in {"x86_64", "amd64"} else cpu)


def install_release(name: str, framework_root: Path, bin_dir: Optional[Path] = None) -> None:
    """Download the official build, check it against the pinned SHA-256 and put its programs in ~/.local/bin."""
    spec = json.loads((framework_root / "core/TOOL_RELEASES.json").read_text(encoding="utf-8"))[name]
    if machine_key() not in spec["files"]:
        raise ValueError(f"no {name} build for {machine_key()}")
    file, want = spec["files"][machine_key()]
    data = fetch(spec["url"] + file)
    if hashlib.sha256(data).hexdigest() != want:
        raise ValueError(f"{file} does not match its pinned SHA-256; nothing was installed")
    if spec.get("tree"):
        return _install_tree(spec, data, file)
    bin_dir = bin_dir or Path.home() / ".local/bin"
    bin_dir.mkdir(parents=True, exist_ok=True)
    wanted = {p + (".exe" if os.name == "nt" else "") for p in spec["programs"]}
    # Only the named programs are read from the archive, by base name, so no path inside it can choose where to write.
    if file.endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            found = {Path(i.filename).name: z.read(i) for i in z.infolist() if Path(i.filename).name in wanted and i.file_size}
    else:
        with tarfile.open(fileobj=io.BytesIO(data)) as t:
            found = {Path(m.name).name: t.extractfile(m).read() for m in t if m.isfile() and Path(m.name).name in wanted}
    if set(found) != wanted:
        raise ValueError(f"{file} does not contain {', '.join(sorted(wanted - set(found)))}")
    for prog, body in found.items():
        tmp = bin_dir / f".{prog}.part"
        tmp.write_bytes(body)
        tmp.chmod(0o755)
        os.replace(tmp, bin_dir / prog)


def _install_tree(spec: Dict[str, object], data: bytes, file: str) -> None:
    """A program that needs its whole folder (LaTeX): unpack beside the old one, then swap."""
    base, tree = data_dir(), str(spec["tree"])
    base.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=base) as tmp:
        if file.endswith(".exe"):  # Windows: an archive that unpacks itself; its hash was checked above
            exe = Path(tmp) / file
            exe.write_bytes(data)
            code, text = run_cmd([str(exe), "-y", f"-o{tmp}"], INSTALL_TIMEOUT_S)
            if code:
                raise ValueError(f"{file} could not unpack (exit {code}): {text[-200:]}")
        else:
            with tarfile.open(fileobj=io.BytesIO(data)) as t:
                if any(m.name.startswith("/") or ".." in Path(m.name).parts for m in t):
                    raise ValueError("the archive writes outside its own folder; nothing was installed")
                t.extractall(tmp, **({"filter": "tar"} if hasattr(tarfile, "tar_filter") else {}))
        top = next((p for p in (Path(tmp) / tree, Path(tmp) / f".{tree}") if p.is_dir()), Path(tmp) / tree)  # hidden on Linux
        have = {p.name[:-4] if p.name.endswith(".exe") else p.name for p in (top / "bin").glob("*/*")}
        if not set(spec["programs"]) <= have:  # type: ignore[call-overload]
            raise ValueError(f"the archive does not contain {', '.join(sorted(set(spec['programs']) - have))}")  # type: ignore[call-overload]
        shutil.rmtree(base / tree, ignore_errors=True)
        os.replace(top, base / tree)
    extend_path()


def _install_one(row: Dict[str, str], framework_root: Path, which, run: Runner) -> str:
    problems, absent = [], []
    for route in install_routes(row):
        argv = install_argv(route, framework_root)
        if route[0] == "release":
            try:
                install_release(route[1], framework_root)
                return "installed"
            except (OSError, ValueError, KeyError, tarfile.TarError, zipfile.BadZipFile) as exc:
                problems.append(f"download: {exc}")
        elif argv and not which(argv[0]):
            absent.append(argv[0])
        elif argv:
            code, text = run(argv, INSTALL_TIMEOUT_S)
            if code == 0:
                return "installed"
            problems.append(f"{argv[0]} (exit {code}): {text[-300:]}")
    step = manual_step(row)
    if problems:
        return f"failed: {'; '.join(problems)}" + (f". Do it by hand: {step}" if step else "")
    if step:
        return f"needs you: {step}"
    return f"BLOCKED: {' and '.join(absent)} not installed yet"


def install_tools(rows: List[Dict[str, str]], framework_root: Path, which: Callable[[str], Optional[str]] = shutil.which,
                  run: Runner = run_cmd, say: Callable[[str], None] = lambda line: None) -> List[Tuple[str, str]]:
    """Install each row; one failure does not stop the others. Returns (id, message); verification decides success."""
    out = []
    for n, r in enumerate(rows, 1):
        say(f"[{n}/{len(rows)}] installing {r['id']} (this can take a few minutes) ...")
        out.append((r["id"], _install_one(r, framework_root, which, run)))
        say(f"  install {r['id']}: {out[-1][1]}")
    return out


def dir_mb(path: Path) -> int:
    total = sum(os.path.getsize(os.path.join(d, f)) for d, _, files in os.walk(path) for f in files
                if not os.path.islink(os.path.join(d, f)))
    return round(total / 1024 ** 2)


def installed_size_mb(row: Dict[str, str], run: Runner = run_cmd) -> Optional[int]:
    """Measured size on disk after install: the uv tool environment or the Homebrew keg. None when unknown."""
    method, target = install_routes(row)[0]
    query = {"uv": ["uv", "tool", "dir"], "uv-lock": ["uv", "tool", "dir"],
             "brew": ["brew", "--cellar"], "cask": ["brew", "--caskroom"]}.get(method)
    if not query:
        return None
    code, out = run(query, 30)
    base = Path(out.strip()) / target
    return dir_mb(base) if code == 0 and base.is_dir() else None


def sha256_of(path: str) -> str:
    h = hashlib.sha256()
    with open(os.path.realpath(path), "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_tools(rows: List[Dict[str, str]], which: Callable[[str], Optional[str]] = shutil.which,
                 run: Runner = run_cmd) -> List[Dict[str, object]]:
    """Run each tool's verify command; the first output line is the version evidence."""
    results = []
    for r in rows:
        if not r["check"]:
            continue
        path = which(r["check"])
        if not path:
            results.append({"id": r["id"], "group": r["group"], "ok": False, "path": "", "version": "not installed"})
            continue
        argv = r["verify"].split()
        # Windows starts a .cmd program only by its full name, and `python3` may be `py` there
        code, text = run([path, *argv[1:]] if os.name == "nt" else argv, VERIFY_TIMEOUT_S)
        first = next((ln.strip() for ln in text.splitlines() if ln.strip()), "")
        results.append({"id": r["id"], "group": r["group"], "ok": code == 0, "path": path,
                        "version": first if code == 0 else f"verify failed (exit {code}): {first}",
                        "sha256": sha256_of(path)})
    return results


def lock_drift(lock: Dict[str, Dict[str, object]], results: List[Dict[str, object]]) -> List[str]:
    """What changed since the last locked setup: a tool gone, a new version, or a different binary."""
    out = []
    for res in results:
        old = lock.get(str(res["id"]))
        if not old:
            continue
        if not res["ok"]:
            out.append(f"{res['id']}: locked {old.get('version')} but now {res['version']}")
        elif old.get("version") != res["version"]:
            out.append(f"{res['id']}: version changed from '{old.get('version')}' to '{res['version']}'")
        elif old.get("sha256") != res.get("sha256"):
            out.append(f"{res['id']}: same version line but a different binary (sha256 changed)")
    return out


def read_lock(directory: Path) -> Dict[str, Dict[str, object]]:
    path = directory / LOCK_NAME
    return json.loads(path.read_text(encoding="utf-8")).get("tools", {}) if path.is_file() else {}


def write_lock(directory: Path, results: List[Dict[str, object]], pre: Dict[str, object]) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / LOCK_NAME
    body = {"locked_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "machine": pre["os"],
            "tools": {str(r["id"]): {k: r.get(k) for k in ("path", "version", "sha256", "size_mb")}
                      for r in results if r["ok"]}}
    rosio.atomic_write_text(path, json.dumps(body, indent=2, sort_keys=True) + "\n")
    return path
