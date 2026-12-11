"""`rosctl setup` (v2 P7): preflight, the tool plan (size, cost, login), one permission, isolated install, lock, verify.

Stdlib only. Tools come from core/SETUP_TOOLS.csv. uv tools install into their own isolated environments; Homebrew
formulas and casks are system packages. Nothing is installed without the owner's single confirmation.
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

SETUP_FILE = "core/SETUP_TOOLS.csv"
LOCK_NAME = "SETUP_LOCK.json"
LARGE_GROUP = "large"
VERIFY_TIMEOUT_S = 60
INSTALL_TIMEOUT_S = 1800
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


def find_tool(name: str) -> Optional[str]:
    return shutil.which(name)


def data_dir() -> Path:
    return Path(os.environ.get("ROS_DATA_DIR", str(Path.home() / ".local/share/q1-research-os")))


def load_tools(framework_root: Path) -> List[Dict[str, str]]:
    with (framework_root / SETUP_FILE).open(newline="", encoding="utf-8-sig") as fh:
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


def install_argv(row: Dict[str, str], framework_root: Path) -> Optional[List[str]]:
    """The install command for a tool, or None for one the owner installs by hand (manual)."""
    method, _, target = row["install"].partition(":")
    if method == "brew":
        return ["brew", "install", target]
    if method == "cask":
        return ["brew", "install", "--cask", target]
    if method == "uv":
        return ["uv", "tool", "install", target]
    if method == "uv-lock":
        pin = json.loads((framework_root / "tools.lock").read_text(encoding="utf-8"))[target]
        url = pin["url"][:-4] if pin["url"].endswith(".git") else pin["url"]
        return ["uv", "tool", "install", f"git+{url}@{pin['commit']}"]
    return None


def needs_owner(rows: List[Dict[str, str]]) -> List[Dict[str, str]]:
    """Tools and services that need an account, a key or money: the owner sets these up personally."""
    return [r for r in rows if r["login"] != "none" or r["cost"] != "free"]


def missing(rows: List[Dict[str, str]], which: Callable[[str], Optional[str]] = shutil.which) -> List[Dict[str, str]]:
    return [r for r in rows if r["check"] and not which(r["check"])]


def install_tools(rows: List[Dict[str, str]], framework_root: Path, which: Callable[[str], Optional[str]] = shutil.which,
                  run: Runner = run_cmd) -> List[Tuple[str, str]]:
    """Install each row; one failure does not stop the others. Returns (id, message); verification decides success."""
    out = []
    for r in rows:
        argv = install_argv(r, framework_root)
        if argv is None:
            out.append((r["id"], f"install it yourself: {r['install'].partition(':')[2]}"))
        elif not which(argv[0]):
            out.append((r["id"], f"BLOCKED: {argv[0]} is not installed (see the uv/Homebrew install pages)"))
        else:
            code, text = run(argv, INSTALL_TIMEOUT_S)
            out.append((r["id"], "installed" if code == 0 else f"failed (exit {code}): {text[-300:]}"))
    return out


def dir_mb(path: Path) -> int:
    total = sum(os.path.getsize(os.path.join(d, f)) for d, _, files in os.walk(path) for f in files
                if not os.path.islink(os.path.join(d, f)))
    return round(total / 1024 ** 2)


def installed_size_mb(row: Dict[str, str], run: Runner = run_cmd) -> Optional[int]:
    """Measured size on disk after install: the uv tool environment or the Homebrew keg. None when unknown."""
    method, _, target = row["install"].partition(":")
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
            results.append({"id": r["id"], "group": r["group"], "ok": False, "path": "", "version": "not found"})
            continue
        code, text = run(r["verify"].split(), VERIFY_TIMEOUT_S)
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
    path.write_text(json.dumps(body, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path
