#!/usr/bin/env python3
"""Fetch every URL of a registry and record the HTTP status and date (stdlib only).

Maintainers run this before a release:
  python3 bin/check_discipline_urls.py                                  # core/DISCIPLINES.csv, column source_url
  python3 bin/check_discipline_urls.py core/GUIDELINES.csv official_url # reporting-guideline registry (C106)
A status of 200-399 means the URL resolved. 401/403 means the server answered but refuses automated
clients (open it in a browser); 0 means no answer (DNS, TLS or timeout). Failures are recorded, never hidden,
and make the exit code 1.
"""

import csv
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bin"))
from rosrefs import http_fetch  # noqa: E402
import rosbase  # noqa: E402

WORKERS = 8
STATUS_COLUMNS = {"source_url": ("url_status", "url_checked"), "official_url": ("url_status", "url_checked")}


def main(argv: list) -> int:
    registry = ROOT / (argv[0] if argv else "core/DISCIPLINES.csv")
    column = argv[1] if len(argv) > 1 else "source_url"
    with registry.open(newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        header, rows = reader.fieldnames, list(reader)
    if column not in header:
        print(f"{registry.name} has no column {column!r}")
        return 2
    status_col, date_col = STATUS_COLUMNS.get(column, ("url_status", "url_checked"))
    urls = sorted({r[column] for r in rows if r[column]})
    with ThreadPoolExecutor(WORKERS) as pool:
        status = dict(zip(urls, pool.map(lambda u: http_fetch(u, {})[0], urls)))
    today = date.today().isoformat()
    for r in rows:
        if r[column]:
            r[status_col], r[date_col] = str(status[r[column]]), today
    with rosbase.atomic_open(registry) as fh:
        w = csv.DictWriter(fh, fieldnames=header, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    bad = sorted({(s, u) for u, s in status.items() if not 200 <= s < 400})
    print(f"{len(urls) - len(bad)}/{len(urls)} URLs resolved")
    for s, u in bad:
        print(f"  {s or 'no answer'}: {u}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
