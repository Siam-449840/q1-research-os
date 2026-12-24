"""Keep the desktop app in step with main: every change to shipped files must ship under a new VERSION.

Prints `version=X.Y.Z`, `publish=true|false` and `beta=true|false` (for $GITHUB_OUTPUT). publish is true when tag vVERSION does not
exist yet, so a merge that bumps VERSION releases the app automatically. Exits 1 when shipped files changed since
--since (default: the tag vVERSION) while vVERSION is already released: that change would never reach the app.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SHIPPED = re.compile(r"^(bin|apps|packaging|core|skills|templates|domains|knowledge|examples)/|^tools\.lock$")


def source_version() -> str:
    m = re.search(r'^VERSION = "([^"]+)"', (ROOT / "bin" / "rosbase.py").read_text(encoding="utf-8"), re.M)
    if not m:
        sys.exit("cannot read VERSION from bin/rosbase.py")
    return m.group(1)


def is_beta() -> bool:
    return bool(re.search(r"^BETA = True\b", (ROOT / "bin" / "rosbase.py").read_text(encoding="utf-8"), re.M))


def git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)


def problem(version: str, released: bool, changed: list) -> str:
    shipped = [p for p in changed if SHIPPED.match(p)]
    if released and shipped:
        return (f"v{version} is already released, but app files changed ({', '.join(shipped[:5])}"
                f"{' ...' if len(shipped) > 5 else ''}). Bump VERSION in bin/rosbase.py, CITATION.cff and "
                f"CHANGELOG.md so this change ships as a new release.")
    return ""


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--since", help="git ref to compare with (default: tag vVERSION)")
    args = ap.parse_args(argv)
    version = source_version()
    released = git("rev-parse", "-q", "--verify", f"refs/tags/v{version}").returncode == 0
    since = args.since or (f"v{version}" if released else "")
    changed = []
    if since:
        diff = git("diff", "--name-only", since, "HEAD")
        if diff.returncode != 0:
            sys.exit(f"git diff {since} HEAD failed: {diff.stderr.strip()}")
        changed = diff.stdout.split()
    msg = problem(version, released, changed)
    if msg:
        print(f"::error::{msg}", file=sys.stderr)
        return 1
    print(f"version={version}")
    print(f"publish={'false' if released else 'true'}")
    print(f"beta={str(is_beta()).lower()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
