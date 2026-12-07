"""Reference verification against registries (stdlib only).

For each refs.bib entry:
- DOI  -> resolve via doi.org content negotiation (CSL-JSON; covers Crossref, DataCite, mEDRA ...),
          compare the registered title with the bib title, check the year, and ask OpenAlex
          whether the work is retracted.
- URL only -> check the URL is reachable (weaker; reported as such).
Results are written to ledgers/REFERENCE_VERIFICATION.csv so gates can check offline.
"""

from __future__ import annotations

import csv
import difflib
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

LEDGER = Path("ledgers/REFERENCE_VERIFICATION.csv")
COLUMNS = ["citekey", "doi", "url", "status", "title_similarity", "registered_title", "registered_year",
           "bib_year", "first_author_bib", "first_author_registered", "work_type", "is_retracted", "source", "checked_at"]
PREPRINT_SERVERS = re.compile(r"arxiv|biorxiv|medrxiv|ssrn|research square|preprints\.org|osf preprints|agrirxiv|eartharxiv|techrxiv", re.I)
MIN_PACKAGE_AGE_DAYS = 90
DEP_LEDGER = Path("ledgers/DEPENDENCY_VERIFICATION.csv")
DEP_COLUMNS = ["package", "ecosystem", "status", "first_release", "latest_version", "checked_at"]
MIN_TITLE_SIMILARITY = 0.85
USER_AGENT = "Q1ResearchOS/1.1 (+https://github.com/Siam-449840/q1-research-os)"
TIMEOUT_S = 20
OK_STATUSES = {"verified"}
WEAK_OK_STATUSES = {"url_reachable"}

Fetch = Callable[[str, Dict[str, str]], Tuple[int, str]]


def http_fetch(url: str, headers: Dict[str, str]) -> Tuple[int, str]:
    """GET with one retry on 429/5xx. Returns (status, body); status 0 on network failure."""
    for attempt in range(2):
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, **headers})
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT_S) as resp:
                return resp.status, resp.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as exc:
            if exc.code in (429, 500, 502, 503, 504) and attempt == 0:
                time.sleep(2.0)
                continue
            return exc.code, ""
        except (urllib.error.URLError, TimeoutError, OSError):
            if attempt == 0:
                time.sleep(1.0)
                continue
            return 0, ""
    return 0, ""


_FIELD_RE = re.compile(r"([A-Za-z_][\w-]*)\s*=\s*")
_BARE_RE = re.compile(r"[^,\n}]*")


def bib_fields(body: str) -> Dict[str, str]:
    """Parse `name = {value}` / `"value"` / bare value fields, honouring nested braces and ignoring `=` inside values."""
    fields: Dict[str, str] = {}
    i, n = 0, len(body)
    while i < n:
        while i < n and body[i] in " \t\r\n,":
            i += 1
        if i >= n or body[i] == "}":
            break
        m = _FIELD_RE.match(body, i)
        if not m:
            i += 1
            continue
        name = m.group(1).lower()
        i = m.end()
        if i >= n:
            break
        if body[i] == "{":
            depth, j = 0, i
            while j < n:
                ch = body[j]
                if ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth == 0:
                        break
                j += 1
            value = body[i + 1:j]
            i = j + 1
        elif body[i] == '"':
            j, qdepth = i + 1, 0
            while j < n:
                ch = body[j]
                if ch == "{":
                    qdepth += 1
                elif ch == "}" and qdepth > 0:
                    qdepth -= 1
                elif ch == '"' and qdepth == 0:
                    bs = 0
                    k = j - 1
                    while k > i and body[k] == "\\":
                        bs += 1
                        k -= 1
                    if bs % 2 == 0:
                        break
                j += 1
            value = body[i + 1:j]
            i = j + 1
        else:
            bare = _BARE_RE.match(body, i)
            value = bare.group(0) if bare else ""
            i += len(value)
        fields.setdefault(name, re.sub(r"[{}]", "", value).strip())
    return fields


def norm_doi(doi: str) -> str:
    return re.sub(r"^(https?://(dx\.)?doi\.org/|doi:)", "", doi.strip(), flags=re.I).lower()


def norm_title(title: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", title.lower()))


def title_similarity(a: str, b: str) -> float:
    return round(difflib.SequenceMatcher(None, norm_title(a), norm_title(b)).ratio(), 3)


def _csl_year(meta: dict) -> str:
    for key in ("issued", "published-print", "published-online", "created"):
        parts = (meta.get(key) or {}).get("date-parts") or [[None]]
        if parts and parts[0] and parts[0][0]:
            return str(parts[0][0])
    return ""


def _retracted(doi: str, fetch: Fetch) -> str:
    status, body = fetch(f"https://api.openalex.org/works/doi:{urllib.parse.quote(doi)}", {"Accept": "application/json"})
    if status != 200:
        return "unknown"
    try:
        return "yes" if json.loads(body).get("is_retracted") else "no"
    except ValueError:
        return "unknown"


def verify_doi(key: str, fields: Dict[str, str], fetch: Fetch) -> Dict[str, str]:
    doi = norm_doi(fields["doi"])
    row = {"citekey": key, "doi": doi, "url": fields.get("url", ""), "bib_year": fields.get("year", ""),
           "source": "doi.org"}
    status, body = fetch(f"https://doi.org/{urllib.parse.quote(doi, safe='/')}",
                         {"Accept": "application/vnd.citationstyles.csl+json"})
    if status == 404:
        return {**row, "status": "not_found"}
    if status != 200:
        return {**row, "status": f"error_http_{status}"}
    try:
        meta = json.loads(body)
    except ValueError:
        return {**row, "status": "error_bad_response"}
    reg_title = meta.get("title") if isinstance(meta.get("title"), str) else " ".join(meta.get("title") or [])
    reg_title = " ".join(re.sub(r"<[^>]+>", "", reg_title).split())  # Crossref titles may carry JATS markup
    sim = title_similarity(fields.get("title", ""), reg_title) if fields.get("title") else 0.0
    retracted = _retracted(doi, fetch)
    reg_year, bib_author, reg_author = _csl_year(meta), first_author(fields.get("author", "")), _csl_first_author(meta)
    if retracted == "yes" or norm_title(reg_title).startswith("retracted"):
        verdict = "retracted"
    elif sim < MIN_TITLE_SIMILARITY:
        verdict = "title_mismatch"
    elif _year_mismatch(fields.get("year", ""), reg_year) or (bib_author and reg_author and bib_author != reg_author):
        verdict = "metadata_mismatch"
    else:
        verdict = "verified"
    return {**row, "status": verdict, "title_similarity": f"{sim:.3f}", "registered_title": reg_title,
            "registered_year": reg_year, "first_author_bib": bib_author, "first_author_registered": reg_author,
            "work_type": work_type(meta), "is_retracted": retracted}


def first_author(author_field: str) -> str:
    """Family name of the first author from a BibTeX author field ('Family, Given and ...' or 'Given Family')."""
    first = re.split(r"\s+and\s+", author_field.strip(), maxsplit=1, flags=re.I)[0].strip() if author_field.strip() else ""
    family = first.split(",")[0] if "," in first else (first.split()[-1] if first.split() else "")
    return norm_title(family).replace(" ", "")


def _csl_first_author(meta: dict) -> str:
    authors = meta.get("author") or []
    return norm_title(authors[0].get("family", "") if authors else "").replace(" ", "")


def _year_mismatch(bib_year: str, reg_year: str) -> bool:
    """Online-first vs print year may differ by one; more than that is a metadata error."""
    return bool(bib_year.strip().isdigit() and reg_year.isdigit() and abs(int(bib_year) - int(reg_year)) > 1)


def work_type(meta: dict) -> str:
    container = meta.get("container-title") or ""
    container = container if isinstance(container, str) else " ".join(container)
    publisher = str(meta.get("publisher") or "")
    if meta.get("type") == "posted-content" or PREPRINT_SERVERS.search(container + " " + publisher):
        return "preprint"
    return str(meta.get("type") or "unknown")


def verify_url(key: str, fields: Dict[str, str], fetch: Fetch) -> Dict[str, str]:
    status, _ = fetch(fields["url"], {"Accept": "*/*"})
    return {"citekey": key, "doi": "", "url": fields["url"], "bib_year": fields.get("year", ""),
            "status": "url_reachable" if 200 <= status < 400 else f"url_unreachable_{status}", "source": "http"}


def verify_bib(entries: Dict[str, str], fetch: Fetch = http_fetch, pause_s: float = 0.2) -> List[Dict[str, str]]:
    rows = []
    stamp = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    for key, body in entries.items():
        f = bib_fields(body)
        if f.get("doi"):
            row = verify_doi(key, f, fetch)
        elif f.get("url"):
            row = verify_url(key, f, fetch)
        else:
            row = {"citekey": key, "status": "no_identifier"}
        rows.append({c: row.get(c, "") for c in COLUMNS} | {"checked_at": stamp})
        time.sleep(pause_s)
    return rows


def write_ledger(root: Path, rows: List[Dict[str, str]]) -> Path:
    path = root / LEDGER
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    return path


# ----------------------------------------------------------------------------- dependency verification [E105]

def declared_dependencies(root: Path) -> List[Tuple[str, str]]:
    """Direct dependencies from pyproject.toml, requirements*.txt and DESCRIPTION (R)."""
    deps = set()
    for req in root.glob("requirements*.txt"):
        for line in req.read_text(encoding="utf-8").splitlines():
            m = re.match(r"\s*([A-Za-z0-9][A-Za-z0-9._-]*)", line.split("#")[0])
            if m:
                deps.add(("pypi", m.group(1).lower()))
    pyproject = root / "pyproject.toml"
    if pyproject.is_file():
        block = re.search(r"^dependencies\s*=\s*\[(.*?)\]", pyproject.read_text(encoding="utf-8"), re.S | re.M)
        for item in re.findall(r"[\"']([^\"']+)[\"']", block.group(1) if block else ""):
            m = re.match(r"\s*([A-Za-z0-9][A-Za-z0-9._-]*)", item)
            if m:
                deps.add(("pypi", m.group(1).lower()))
    desc = root / "DESCRIPTION"
    if desc.is_file():
        for field in re.findall(r"^(?:Imports|Depends):(.*?)(?=^\S|\Z)", desc.read_text(encoding="utf-8"), re.S | re.M):
            for name in re.findall(r"([A-Za-z][A-Za-z0-9.]+)", field):
                if name != "R":
                    deps.add(("cran", name))
    return sorted(deps)


def verify_dependency(eco: str, name: str, fetch: Fetch, now: Optional[datetime] = None) -> Dict[str, str]:
    now = now or datetime.now(timezone.utc)
    row = {"package": name, "ecosystem": eco}
    if eco == "cran":
        status, _ = fetch(f"https://crandb.r-pkg.org/{urllib.parse.quote(name)}", {"Accept": "application/json"})
        return {**row, "status": "verified" if status == 200 else ("not_found" if status == 404 else f"error_http_{status}")}
    status, body = fetch(f"https://pypi.org/pypi/{urllib.parse.quote(name)}/json", {"Accept": "application/json"})
    if status == 404:
        return {**row, "status": "not_found"}
    if status != 200:
        return {**row, "status": f"error_http_{status}"}
    try:
        data = json.loads(body)
    except ValueError:
        return {**row, "status": "error_bad_response"}
    uploads = [f["upload_time_iso_8601"] for files in data.get("releases", {}).values() for f in files if f.get("upload_time_iso_8601")]
    if not uploads:
        return {**row, "status": "no_releases"}
    first = min(uploads)
    age = (now - datetime.fromisoformat(first.replace("Z", "+00:00"))).days
    verdict = "verified" if age >= MIN_PACKAGE_AGE_DAYS else "too_new"
    return {**row, "status": verdict, "first_release": first[:10], "latest_version": data.get("info", {}).get("version", "")}


def verify_dependencies(root: Path, fetch: Fetch = http_fetch) -> List[Dict[str, str]]:
    stamp = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    return [{c: r.get(c, "") for c in DEP_COLUMNS} | {"checked_at": stamp}
            for r in (verify_dependency(eco, name, fetch) for eco, name in declared_dependencies(root))]


def write_dep_ledger(root: Path, rows: List[Dict[str, str]]) -> Path:
    path = root / DEP_LEDGER
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=DEP_COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    return path
