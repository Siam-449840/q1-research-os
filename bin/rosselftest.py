"""`rosctl selftest`: run every piece of evidence for this copy of Q1 Research OS again, in one command.

The evidence is the test suite: a fault for the controls, each check, command and stage, in throwaway projects with a
throwaway home folder. `--live` also asks each literature and dataset service one small question.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Callable, Dict, List, Tuple

import rosauto
import rosconfig
import rosdata
import rosrefs
import rossearch

Say = Callable[[str], None]
SERVICES = ("openalex", *rossearch.PROVIDERS)
MODULE_TIMEOUT_S = 900
QUESTION = "crop yield"


def run_module(framework: Path, module: Path) -> Dict[str, object]:
    """One test file in a process of its own: how many tests ran, which failed."""
    try:
        done = subprocess.run([sys.executable, "-m", "unittest", f"tests.{module.stem}"], cwd=framework, stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=MODULE_TIMEOUT_S)
        code, out = done.returncode, done.stdout.decode("utf-8", "replace")
    except subprocess.TimeoutExpired:
        code, out = 1, f"no answer after {MODULE_TIMEOUT_S} s"
    ran = re.findall(r"^Ran (\d+) tests? in", out, re.M)  # the last one: some tests run a small suite of their own
    skipped = re.findall(r"^OK \(skipped=(\d+)\)", out, re.M)
    failed = sorted(set(re.findall(r"^(?:FAIL|ERROR): (.+)$", out, re.M)))
    tests = int(ran[-1]) if ran else 0
    if (code or not tests) and not failed:
        failed = ["it ran no tests" if ran and not tests else (out.strip().splitlines() or ["no output"])[-1][:200]]
    return {"module": module.stem, "tests": tests, "skipped": int(skipped[-1]) if skipped else 0, "failed": failed}


def run_all(framework: Path, say: Say, jobs: int = 0) -> List[Dict[str, object]]:
    modules = sorted((framework / "tests").glob("test_*.py"), key=lambda p: -p.stat().st_size)  # the long ones first
    rows = []
    with ThreadPoolExecutor(jobs or max(1, min(6, (os.cpu_count() or 2) - 2))) as pool:
        for row in pool.map(lambda m: run_module(framework, m), modules):
            say(f"  {'ok' if not row['failed'] else 'FAILED':<7} {row['module']:<32} {row['tests']} tests"
                + (f", {row['skipped']} skipped" if row["skipped"] else ""))
            for name in row["failed"]:
                say(f"            {name}")
            rows.append(row)
    return rows


def ask_services(say: Say, fetch: rosrefs.Fetch = rosrefs.http_fetch) -> List[Tuple[str, bool]]:
    """One small search per service, saved nowhere: (service, answered)."""
    rows = []
    with tempfile.TemporaryDirectory() as td:
        def literature(name: str) -> str:
            return f"{rosauto.run_search(Path(td), QUESTION, name, 'main', '', fetch)['hits']} hits"

        def dataset(name: str) -> str:
            row = rosdata.search(Path(td), QUESTION, fetch, [name])[0]
            if row["outcome"] != "ok":
                raise RuntimeError(row["note"])
            return f"{row['hits']} hits"
        for name, ask in [(n, literature) for n in SERVICES] + [(n, dataset) for n in rosdata.SOURCES]:
            if name == "core" and not rosconfig.get("core_api_key"):
                say(f"  no key  {name:<18} needs your own free key: `rosctl config set core_api_key`")
                continue
            try:
                answer, ok = ask(name), True
            except (RuntimeError, ValueError) as exc:
                answer, ok = f"{exc}. {rosrefs.what_to_do(str(exc))}", False
            say(f"  {'ok' if ok else 'silent':<7} {name:<18} {answer}")
            rows.append((name, ok))
    return rows
