#!/usr/bin/env python3
"""Fetch every source_url in core/DISCIPLINES.csv and record the HTTP status and date (stdlib only).

Maintainers run this before a release: python3 bin/check_discipline_urls.py
A status of 200-399 means the URL resolved. 401/403 means the server answered but refuses automated
clients (open it in a browser); 0 means no answer (DNS, TLS or timeout). Failures are recorded, never hidden.
"""

import csv
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bin"))
from rosrefs import http_fetch  # noqa: E402

REGISTRY = ROOT / "core/DISCIPLINES.csv"
WORKERS = 8


def main() -> int:
    with REGISTRY.open(newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        header, rows = reader.fieldnames, list(reader)
    urls = sorted({r["source_url"] for r in rows})
    with ThreadPoolExecutor(WORKERS) as pool:
        status = dict(zip(urls, pool.map(lambda u: http_fetch(u, {})[0], urls)))
    today = date.today().isoformat()
    for r in rows:
        r["url_status"], r["url_checked"] = str(status[r["source_url"]]), today
    with REGISTRY.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=header, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    bad = sorted({(s, u) for u, s in status.items() if not 200 <= s < 400})
    print(f"{len(urls) - len(bad)}/{len(urls)} URLs resolved")
    for s, u in bad:
        print(f"  {s or 'no answer'}: {u}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
