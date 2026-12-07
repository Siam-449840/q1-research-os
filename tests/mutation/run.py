#!/usr/bin/env python3
"""Targeted mutation testing of the committed HEAD, never the live working tree.

Each phase runs in its own detached `git worktree` of HEAD. The phase's tests must pass unmutated first (a failing
baseline would count every mutant as killed). Then each mutant is applied alone, the tests run, and the file is
restored. Outcomes: KILLED, SURVIVED, TIMEOUT (the tests hung; counted as failure), SKIPPED (the
target text is not found) and ERROR (ambiguous target, failing baseline, or a worktree left dirty). Any SURVIVED,
TIMEOUT, SKIPPED or ERROR makes the exit code 1.

Usage: python3 tests/mutation/run.py [phase ...] [--workers 1|2] [--timeout SECONDS] [--log FILE]
"""
import argparse
import json
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mutants import PHASES  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
MAX_WORKERS = 4  # more parallel test processes overheat a laptop and distort timeouts
BAD = ("SURVIVED", "TIMEOUT", "SKIPPED", "ERROR")


def git(*args: str, cwd: Path = REPO) -> str:
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True,
                          stdin=subprocess.DEVNULL).stdout.strip()


def run_tests(wt: Path, tests, timeout: int) -> str:
    # -f (stop at the first failure) must follow "discover" when discovering, or unittest exits 2 (usage error)
    argv = [sys.executable, "-W", "ignore", "-m", "unittest"] + (["-f", *tests] if tests else ["discover", "-f", "-s", "tests"])
    try:
        r = subprocess.run(argv, cwd=wt, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=timeout)
    except subprocess.TimeoutExpired:
        return "TIMEOUT"
    if r.returncode not in (0, 1):  # 1 = a test failed; anything else means the tests did not run
        return "ERROR"
    return "PASS" if r.returncode == 0 else "FAIL"


def locate(wt: Path, rel, old: str):
    """(path, None) when the text occurs exactly once in exactly one file, else (None, outcome)."""
    files = [wt / rel] if rel else sorted((wt / "bin").glob("ros*.py"))
    counts = {f: f.read_text(encoding="utf-8").count(old) for f in files if f.is_file()}
    hits = {f: n for f, n in counts.items() if n}
    if not hits:
        return None, "SKIPPED"
    if len(hits) > 1 or next(iter(hits.values())) != 1:
        return None, "ERROR"
    return next(iter(hits)), None


def run_phase(name: str, head: str, timeout: int, log) -> dict:
    spec = PHASES[name]
    counts = dict.fromkeys(("KILLED", "SURVIVED", "TIMEOUT", "SKIPPED", "ERROR"), 0)
    wt = Path(tempfile.mkdtemp(prefix=f"mut-{name}-")) / "wt"
    git("worktree", "add", "--detach", str(wt), head)
    try:
        baseline = run_tests(wt, spec["tests"], timeout)
        if baseline != "PASS":
            log({"phase": name, "mutant": 0, "outcome": "ERROR", "detail": f"baseline {baseline}"})
            counts["ERROR"] += len(spec["mutants"])
            return counts
        for i, (rel, old, new) in enumerate(spec["mutants"], 1):
            path, outcome = locate(wt, rel, old)
            if path:
                orig = path.read_bytes()
                path.write_bytes(orig.decode("utf-8").replace(old, new).encode("utf-8"))
                try:
                    res = run_tests(wt, spec["tests"], timeout)
                finally:
                    path.write_bytes(orig)
                outcome = {"PASS": "SURVIVED", "FAIL": "KILLED", "TIMEOUT": "TIMEOUT", "ERROR": "ERROR"}[res]
                if git("status", "--porcelain", "--untracked-files=no", cwd=wt):
                    outcome = "ERROR"  # the mutant was not restored; later results would be meaningless
            counts[outcome] += 1
            log({"phase": name, "mutant": i, "outcome": outcome, "file": str(path.relative_to(wt)) if path else rel,
                 "target": old[:80]})
            if outcome == "ERROR" and path:
                counts["ERROR"] += len(spec["mutants"]) - i  # the rest cannot be trusted on a dirty tree
                break
        return counts
    finally:
        subprocess.run(["git", "worktree", "remove", "--force", str(wt)], cwd=REPO, capture_output=True,
                       stdin=subprocess.DEVNULL)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("phases", nargs="*", help=f"default: all ({', '.join(PHASES)})")
    p.add_argument("--workers", type=int, default=1, choices=range(1, MAX_WORKERS + 1))
    p.add_argument("--timeout", type=int, default=900, help="seconds per test run (default 900)")
    p.add_argument("--log", type=Path, help="JSON-lines log, one line per mutant")
    args = p.parse_args(argv)
    unknown = [n for n in args.phases if n not in PHASES]
    if unknown:
        p.error(f"unknown phase(s): {', '.join(unknown)}")
    git("worktree", "prune")  # registrations left by an interrupted earlier run
    head = git("rev-parse", "HEAD")
    if git("status", "--porcelain", "--untracked-files=no"):
        print("note: uncommitted changes are NOT tested; mutants run against HEAD", head[:12])
    logf = args.log.open("a", encoding="utf-8") if args.log else None

    def log(rec: dict) -> None:
        rec["head"] = head
        line = json.dumps(rec)
        if logf:
            logf.write(line + "\n")
            logf.flush()
        if rec["outcome"] != "KILLED":
            print(line, flush=True)

    names = args.phases or list(PHASES)
    with ThreadPoolExecutor(args.workers) as ex:
        results = dict(zip(names, ex.map(lambda n: run_phase(n, head, args.timeout, log), names)))
    if logf:
        logf.close()
    print(f"HEAD {head}")
    print(f"{'phase':6} {'total':>5} " + " ".join(f"{k:>8}" for k in next(iter(results.values()))))
    for n, c in results.items():
        print(f"{n:6} {len(PHASES[n]['mutants']):5} " + " ".join(f"{v:8}" for v in c.values()))
    return 1 if any(c[k] for c in results.values() for k in BAD) else 0


if __name__ == "__main__":
    sys.exit(main())
