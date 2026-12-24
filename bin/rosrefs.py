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
import ipaddress
import json
import os
import re
import sys
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import rosbase  # noqa: E402

LEDGER = Path("ledgers/REFERENCE_VERIFICATION.csv")
COLUMNS = ["citekey", "doi", "url", "status", "title_similarity", "registered_title", "registered_year",
           "bib_year", "first_author_bib", "first_author_registered", "work_type", "is_retracted", "source",
           "checked_at", "published_doi", "venue_status"]
PREPRINT_SERVERS = re.compile(r"arxiv|biorxiv|medrxiv|ssrn|research square|preprints\.org|osf preprints|agrirxiv|eartharxiv|techrxiv", re.I)
PREPRINT_DOI_RE = re.compile(r"^10\.(?:48550/arxiv\.|1101/|21203/|20944/|31219/|31234/|31235/|31223/|26434/|36227/)", re.I)
OPENREVIEW_ID_RE = re.compile(r"openreview\.net/(?:forum|pdf|note)\?[^#\s]*\bid=([A-Za-z0-9_-]+)", re.I)
OPENREVIEW_CLAIMED_VENUE_RE = re.compile(
    r"\b(?:ICLR|NeurIPS|NIPS|ICML|AAAI|IJCAI|ACL|EMNLP|NAACL|CVPR|ICCV|ECCV|KDD|COLM|AISTATS|UAI|CoRL|ICRA|IROS)\b",
    re.I,
)
OPENREVIEW_REJECTED_RE = re.compile(
    r"\b(?:withdrawn|desk\s+rejected|rejected|submitted\s+to|conference\s+submission|under\s+review)\b",
    re.I,
)
RETRACT_REL_RE = re.compile(r"retract|withdraw", re.I)
MIN_PACKAGE_AGE_DAYS = 90
DEP_LEDGER = Path("ledgers/DEPENDENCY_VERIFICATION.csv")
DEP_COLUMNS = ["package", "ecosystem", "status", "first_release", "latest_version", "checked_at"]
MIN_TITLE_SIMILARITY = 0.85
USER_AGENT = f"Q1ResearchOS/{rosbase.VERSION} (+https://github.com/Siam-449840/q1-research-os)"
TIMEOUT_S = 20
FULL_TEXT_TIMEOUT_S, FULL_TEXT_URL = 75, re.compile(r"/fullTextXML|efetch\.fcgi\?db=pmc")  # a whole article took 35 s and was then "not available"
OK_STATUSES = {"verified"}
WEAK_OK_STATUSES = {"url_reachable"}

Fetch = Callable[[str, Dict[str, str]], Tuple[int, str]]


MAX_FETCH_BYTES = 60_000_000  # PyPI's answer for wrapt has 6.4 MB, and a cut answer cannot be read


def url_refusal(url: str) -> str:
    """Why a refs.bib URL must not be fetched ('' = fine): only public http(s); never local files, this computer,
    the private network, or a shadow library."""
    import rosaccess  # local import: rosaccess imports this module
    parts = urllib.parse.urlparse(url.strip())
    if parts.scheme.lower() not in {"http", "https"}:
        return f"scheme '{parts.scheme or 'none'}' refused (only http/https)"
    host = (parts.hostname or "").lower().rstrip(".")
    if not host or host == "localhost" or host.endswith(".localhost") or host.endswith(".local"):
        return f"host '{host or 'none'}' refused (this computer or the local network)"
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        ip = None
    if ip is not None and (ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or
                           ip.is_multicast or ip.is_unspecified):
        return f"address {host} refused (not a public internet address)"
    if rosaccess.is_blocked(url):
        return f"host '{host}' is a shadow library (refused by policy)"
    return ""


REGISTRY_WORKERS = 3
CROSSREF_TURN = threading.Lock()  # Crossref (behind doi.org) answers one request at a time: x-concurrency-limit: 1
HTTP_ATTEMPTS = 3
MAX_RETRY_AFTER_S = 60.0


def retry_delay(exc: urllib.error.HTTPError, attempt: int) -> float:
    """Seconds to wait before retrying: the server's Retry-After (seconds, capped), else 2 s, 4 s, ..."""
    raw = (exc.headers.get("Retry-After", "") if exc.headers else "").strip()
    if raw.isdigit():
        return min(float(raw), MAX_RETRY_AFTER_S)
    return 2.0 * (2 ** attempt)


def http_fetch(url: str, headers: Dict[str, str]) -> Tuple[int, str]:
    """GET; retries 429/5xx (honouring Retry-After) and network errors. Returns (status, body); status 0 on network
    failure or a refused URL."""
    if url_refusal(url):
        return 0, ""
    if re.match(r"https?://(?:dx\.)?(?:doi|api\.crossref)\.org/", url):
        with CROSSREF_TURN:
            return _get(url, headers)
    return _get(url, headers)


def what_to_do(problem: str) -> str:
    """A failed request's status in plain words, with the next step; '' when the message holds no status."""
    m = re.search(r"HTTP (\d+|no answer)|network error", problem)
    code = (m.group(1) or "0") if m else ""
    if code in {"0", "no answer"}:
        return "No answer: check the internet connection, then run it again."
    if code == "429":
        return ("Too many requests at this moment, not a mistake of yours: wait a few minutes, or use another source. "
                "A free key of your own raises the limit: `rosctl config set openalex_api_key` (from openalex.org/settings/api) "
                "or `rosctl config set s2_api_key` (Semantic Scholar).")
    if code in {"202", "401", "403"}:
        return ("The service turns programs away (a browser check) or is closed for maintenance; rosctl does not get around "
                "that. Use another source, or search on its website yourself.")
    return "The service itself has a problem: run it again later." if code.startswith("5") else ""


def _get(url: str, headers: Dict[str, str]) -> Tuple[int, str]:
    import rosconfig  # lazy, as below
    key = rosconfig.get("openalex_api_key") if url.startswith("https://api.openalex.org/") else ""
    if key:  # added here only: the address that is logged or saved never holds it
        url += ("&" if "?" in url else "?") + "api_key=" + urllib.parse.quote(key)
    for attempt in range(HTTP_ATTEMPTS):
        last = attempt == HTTP_ATTEMPTS - 1
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, **headers})
        try:
            with urllib.request.urlopen(req, timeout=FULL_TEXT_TIMEOUT_S if FULL_TEXT_URL.search(url) else TIMEOUT_S) as resp:
                return resp.status, resp.read(MAX_FETCH_BYTES).decode("utf-8", "replace")
        except urllib.error.HTTPError as exc:
            delay = retry_delay(exc, attempt)
            exc.close()
            if exc.code in (429, 500, 502, 503, 504) and not last:
                if delay > 10:
                    print(f"  the service asks us to wait {delay:.0f} seconds ...", file=sys.stderr, flush=True)
                time.sleep(delay)
                continue
            return exc.code, ""
        except (urllib.error.URLError, TimeoutError, OSError):
            if not last:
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


_LATIN_TRANSLIT = str.maketrans({
    "ł": "l", "Ł": "L", "ø": "o", "Ø": "O", "đ": "d", "Đ": "D",
    "ß": "ss", "æ": "ae", "Æ": "AE", "œ": "oe", "Œ": "OE", "þ": "th", "Þ": "TH",
})
_LATEX_SYMBOL_ACCENT_RE = re.compile(r"\\['`^\"~=.]\s*\{?([A-Za-z])\}?")
_LATEX_LETTER_ACCENT_RE = re.compile(r"\\[uvHckbrl](?:\s+|\s*\{)([A-Za-z])\}?")
_LATEX_SPECIAL_RE = re.compile(r"\\([lLoO])(?:\s*\{\s*\}|\b)")


def _fold_ascii(text: str) -> str:
    """Fold Unicode diacritics, non-decomposing Latin letters (ł, ø, đ, ß), and LaTeX accents without mangling STEM macros."""
    s = _LATEX_SYMBOL_ACCENT_RE.sub(r"\1", text or "")
    s = _LATEX_LETTER_ACCENT_RE.sub(r"\1", s)
    s = _LATEX_SPECIAL_RE.sub(lambda m: m.group(1), s)
    s = s.translate(_LATIN_TRANSLIT)
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")
    return s


def norm_title(title: str) -> str:
    title = re.sub("[\u2010-\u2015\u2212]", "-", title or "")  # '2014–2017' is not '20142017'
    return " ".join(re.findall(r"[a-z0-9]+", _fold_ascii(title).lower()))


def title_similarity(a: str, b: str) -> float:
    return round(difflib.SequenceMatcher(None, norm_title(a), norm_title(b)).ratio(), 3)


def _csl_year(meta: dict) -> str:
    for key in ("issued", "published-print", "published-online", "created"):
        parts = (meta.get(key) or {}).get("date-parts") or [[None]]
        if parts and parts[0] and parts[0][0]:
            return str(parts[0][0])
    return ""


def _csl_retracted(meta: dict) -> bool:
    """Detect retraction/withdrawal notices directly inside Crossref CSL-JSON metadata. [C134]"""
    for upd in (meta.get("update-to") or []):
        if isinstance(upd, dict) and RETRACT_REL_RE.search(str(upd.get("type") or "") + " " + str(upd.get("label") or "")):
            return True
    rel = meta.get("relation") or {}
    if isinstance(rel, dict) and any(RETRACT_REL_RE.search(str(k)) and rel.get(k) for k in rel):
        return True
    return False


def _csl_published_doi(meta: dict, preprint_doi: str) -> str:
    """Extract a peer-reviewed published DOI from Crossref `relation.is-preprint-of` if present. [C134]"""
    rel = meta.get("relation") or {}
    if not isinstance(rel, dict):
        return ""
    for item in (rel.get("is-preprint-of") or []):
        if isinstance(item, dict) and item.get("id-type") == "doi" and item.get("id"):
            cand = norm_doi(str(item["id"]))
            if cand and cand != preprint_doi and not PREPRINT_DOI_RE.match(cand):
                return cand
    return ""


def _openalex_info(doi: str, fetch: Fetch) -> Tuple[str, str]:
    """Return (retracted_status, published_doi_if_superseded) from OpenAlex. [C134]"""
    status, body = fetch(f"https://api.openalex.org/works/doi:{urllib.parse.quote(doi)}", {"Accept": "application/json"})
    if status != 200:
        return "unknown", ""
    try:
        data = json.loads(body)
    except ValueError:
        return "unknown", ""
    if not isinstance(data, dict):
        return "unknown", ""
    retracted = "yes" if data.get("is_retracted") else "no"
    pub_doi = ""
    # Check if OpenAlex records a published non-preprint location with a different DOI or journal source
    oa_doi = norm_doi(str(data.get("doi") or "")) if data.get("doi") else ""
    if oa_doi and oa_doi != doi and not PREPRINT_DOI_RE.match(oa_doi):
        pub_doi = oa_doi
    return retracted, pub_doi


def _s2_published_doi(preprint_doi: str, fetch: Fetch) -> str:
    """Query Semantic Scholar for a peer-reviewed published DOI superseding an arXiv/preprint DOI. [C134]"""
    url = f"https://api.semanticscholar.org/graph/v1/paper/DOI:{urllib.parse.quote(preprint_doi)}?fields=externalIds,venue,publicationTypes"
    headers = {"Accept": "application/json"}
    import rosconfig  # lazy: rosconfig is a leaf module, kept out of rosrefs' import-time graph
    s2_key = rosconfig.get("s2_api_key")  # env S2_API_KEY or the saved key (rosctl config set s2_api_key ...)
    if s2_key:
        headers["x-api-key"] = s2_key
    status, body = fetch(url, headers)
    if status != 200:
        return ""
    try:
        data = json.loads(body)
    except ValueError:
        return ""
    if not isinstance(data, dict):
        return ""
    ext = data.get("externalIds") or {}
    cand = norm_doi(str(ext.get("DOI") or "")) if isinstance(ext, dict) and ext.get("DOI") else ""
    if cand and cand != preprint_doi and not PREPRINT_DOI_RE.match(cand):
        return cand
    return ""


def _openreview_acceptance(url: str, fields: Dict[str, str], fetch: Fetch) -> str:
    """Verify OpenReview venue status when an OpenReview link is cited as a peer-reviewed conference. [C134, E152]"""
    m = OPENREVIEW_ID_RE.search(url or "")
    if not m:
        return ""
    claimed = " ".join([fields.get("booktitle", ""), fields.get("journal", ""), fields.get("venue", "")])
    if not OPENREVIEW_CLAIMED_VENUE_RE.search(claimed):
        return ""
    note_id = m.group(1)
    for api_url in (
        f"https://api2.openreview.net/notes?id={urllib.parse.quote(note_id)}",
        f"https://api.openreview.net/notes?id={urllib.parse.quote(note_id)}",
    ):
        status, body = fetch(api_url, {"Accept": "application/json"})
        if status != 200:
            continue
        try:
            data = json.loads(body)
        except ValueError:
            continue
        notes = data.get("notes") if isinstance(data, dict) else None
        if not isinstance(notes, list) or not notes:
            continue
        content = (notes[0].get("content") or {}) if isinstance(notes[0], dict) else {}
        venue_raw = content.get("venue")
        venue = venue_raw.get("value") if isinstance(venue_raw, dict) else (venue_raw or "")
        venue_str = str(venue).strip()
        if not venue_str:
            continue
        if OPENREVIEW_REJECTED_RE.search(venue_str):
            return f"not_accepted:{venue_str}"
        return f"accepted:{venue_str}"
    return "unverified"


def _csl_text(value: object) -> str:
    text = value if isinstance(value, str) else " ".join(map(str, value or []))
    return " ".join(re.sub(r"<[^>]+>", "", text).split())  # Crossref titles may carry JATS markup


def near_name(a: str, b: str) -> bool:
    """One letter added, lost or changed in a name of six letters or more: a typing error, or another person."""
    if min(len(a), len(b)) < 6 or a == b or abs(len(a) - len(b)) > 1:
        return False
    i = next((n for n, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    return a[i + 1:] == b[i + 1:] or a[i:] == b[i + 1:] or a[i + 1:] == b[i:]


def verify_doi(key: str, fields: Dict[str, str], fetch: Fetch) -> Dict[str, str]:
    doi = norm_doi(fields["doi"])
    row = {"citekey": key, "doi": doi, "url": fields.get("url", ""), "bib_year": fields.get("year", ""),
           "source": "doi.org", "published_doi": "", "venue_status": ""}
    status, body = fetch(f"https://doi.org/{urllib.parse.quote(doi, safe='/')}",
                         {"Accept": "application/vnd.citationstyles.csl+json"})
    if status == 404:  # the metadata service also answers 404 when it fails; the DOI system itself knows what exists
        known, _ = fetch(f"https://doi.org/api/handles/{urllib.parse.quote(doi, safe='/')}", {"Accept": "application/json"})
        return {**row, "status": "not_found" if known == 404 else "error_http_404"}
    if status != 200:
        return {**row, "status": f"error_http_{status}"}
    try:
        meta = json.loads(body)
    except ValueError:
        return {**row, "status": "error_bad_response"}
    short, sub = (_csl_text(meta.get(k)) for k in ("title", "subtitle"))
    sim, reg_title = max((title_similarity(fields["title"], t) if fields.get("title") else 0.0, t)
                         for t in {short, f"{short}: {sub}" if sub else short})  # some publishers register the two apart
    oa_retracted, oa_pub_doi = _openalex_info(doi, fetch)
    retracted = "yes" if (oa_retracted == "yes" or _csl_retracted(meta)) else oa_retracted
    wtype = work_type(meta)
    pub_doi = ""
    if wtype == "preprint" or PREPRINT_DOI_RE.match(doi):
        pub_doi = _csl_published_doi(meta, doi) or oa_pub_doi or _s2_published_doi(doi, fetch)
    venue_status = _openreview_acceptance(fields.get("url", ""), fields, fetch)
    reg_year, bib_author, reg_author = _csl_year(meta), first_author(fields.get("author", "")), _csl_first_author(meta)
    if retracted == "yes" or norm_title(reg_title).startswith("retracted"):
        verdict = "retracted"
    elif venue_status.startswith("not_accepted:"):
        verdict = "openreview_not_accepted"
    elif sim < MIN_TITLE_SIMILARITY:
        verdict = "title_mismatch"
    elif _year_mismatch(fields.get("year", ""), reg_year) or (bib_author and reg_author and bib_author != reg_author):
        verdict = "metadata_mismatch"
    elif pub_doi:
        verdict = "preprint_superseded"
    else:
        verdict = "verified"
    return {**row, "status": verdict, "title_similarity": f"{sim:.3f}", "registered_title": reg_title,
            "registered_year": reg_year, "first_author_bib": bib_author, "first_author_registered": reg_author,
            "work_type": wtype, "is_retracted": retracted, "published_doi": pub_doi, "venue_status": venue_status}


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
    refused = url_refusal(fields["url"])
    if refused:
        return {"citekey": key, "doi": "", "url": fields["url"], "bib_year": fields.get("year", ""),
                "status": "url_refused", "source": "policy", "venue_status": refused}
    venue_status = _openreview_acceptance(fields["url"], fields, fetch)
    if venue_status.startswith("not_accepted:"):
        return {"citekey": key, "doi": "", "url": fields["url"], "bib_year": fields.get("year", ""),
                "status": "openreview_not_accepted", "source": "openreview", "venue_status": venue_status}
    status, _ = fetch(fields["url"], {"Accept": "*/*"})
    return {"citekey": key, "doi": "", "url": fields["url"], "bib_year": fields.get("year", ""),
            "status": "url_reachable" if 200 <= status < 400 else f"url_unreachable_{status}",
            "source": "http", "venue_status": venue_status}


def verify_bib(entries: Dict[str, str], fetch: Fetch = http_fetch, pause_s: float = 0.2) -> List[Dict[str, str]]:
    stamp = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")

    def one(item: Tuple[str, str]) -> Dict[str, str]:
        key, body = item
        f = bib_fields(body)
        if f.get("doi"):
            row = verify_doi(key, f, fetch)
        elif f.get("url"):
            row = verify_url(key, f, fetch)
        else:
            row = {"citekey": key, "status": "no_identifier"}
        time.sleep(pause_s)
        return {**{c: row.get(c, "") for c in COLUMNS}, "checked_at": stamp}
    with ThreadPoolExecutor(REGISTRY_WORKERS) as pool:  # the answers stay in the order of refs.bib
        return list(pool.map(one, entries.items()))


NO_ANSWER_RE = re.compile(r"(?:error_http|url_unreachable)_(?:0|429|5\d\d)$")


def keep_known(old: List[Dict[str, str]], new: List[Dict[str, str]], ids: Tuple[str, ...]) -> List[Dict[str, str]]:
    """A registry that did not answer says nothing about a reference: its last good row stays, with its own date."""
    good = {tuple(r.get(c, "") for c in ids): r for r in old if r.get("status") in OK_STATUSES | WEAK_OK_STATUSES}
    return [good.get(tuple(r.get(c, "") for c in ids), r) if NO_ANSWER_RE.match(r["status"]) else r for r in new]


def write_ledger(root: Path, rows: List[Dict[str, str]]) -> Path:
    path = root / LEDGER
    path.parent.mkdir(parents=True, exist_ok=True)
    with rosbase.atomic_open(path) as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    return path


# ----------------------------------------------------------------------------- dependency verification [E105]

def constraint_files(root: Path) -> List[Path]:
    """Files that requirements.txt names with `-c`: the pins of indirect packages."""
    req = root / "requirements.txt"
    names = re.findall(r"^\s*(?:-c|--constraint)[ =]\s*([\w.-]+)\s*(?:#.*)?$", req.read_text(encoding="utf-8") if req.is_file() else "", re.M)
    return [root / n for n in names if (root / n).is_file()]


def declared_dependencies(root: Path) -> List[Tuple[str, str]]:
    """Direct dependencies from pyproject.toml, requirements*.txt and DESCRIPTION (R)."""
    deps = set()
    for req in {*root.glob("requirements*.txt"), *constraint_files(root)}:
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
    with rosbase.atomic_open(path) as fh:
        w = csv.DictWriter(fh, fieldnames=DEP_COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    return path
