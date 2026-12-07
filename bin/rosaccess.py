"""Legal full-text access ladder for `rosctl fetch-text` (P11). [C69, E7]

Order: local PDF -> local Zotero (optional) -> OpenAlex OA locations -> Semantic Scholar -> Europe PMC full text
-> Unpaywall (needs a configured email) -> CORE (needs a configured key) -> abstract only + human handoff
(institutional login, Research4Life, author request). Every attempt is one row in literature/ACCESS_LOG.csv,
with emails and keys redacted. Shadow libraries are refused by host, whatever route suggested them.
"""
from __future__ import annotations

import html
import json
import re
import shutil
import sqlite3
import subprocess
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Dict, List, Mapping, Optional, Tuple

import rosconfig
import rosrefs

Fetch = Callable[[str, Dict[str, str]], Tuple[int, str]]
GetBytes = Callable[[str, Dict[str, str]], Tuple[int, bytes]]

ACCESS_LOG = "literature/ACCESS_LOG.csv"
ACCESS_HEADER = ["timestamp_utc", "citekey", "doi", "route", "url", "http_status", "outcome", "note"]
FULL_TEXT_MIN_WORDS = 1500
MAX_PDF_BYTES = 60_000_000
BLOCKED_HOSTS = ("sci-hub", "libgen", "library.lol", "z-lib", "zlibrary", "z-library", "annas-archive", "booksc", "1lib")
SECRET_PARAM_RE = re.compile(r"((?:email|api_?key|apikey|insttoken|token)=)[^&#]*", re.I)
HANDOFF = ("not obtained automatically. Legal next steps: your institution's access (EZproxy, OpenAthens, library "
           "portal) or Research4Life if eligible, in your own logged-in browser; or ask the author. Save the PDF as "
           "literature/pdfs/{key}.pdf and re-run `rosctl fetch-text {key}`")
ZOTERO_SQL = """
SELECT ia.path, att.key FROM items i
JOIN itemData d ON d.itemID = i.itemID JOIN fields f ON f.fieldID = d.fieldID
JOIN itemDataValues v ON v.valueID = d.valueID
JOIN itemAttachments ia ON ia.parentItemID = i.itemID JOIN items att ON att.itemID = ia.itemID
WHERE f.fieldName = 'DOI' AND lower(trim(v.value)) IN (?, ?, ?) AND ia.contentType = 'application/pdf'
"""


def redact(url: str) -> str:
    return SECRET_PARAM_RE.sub(r"\1<redacted>", url)


# Hosts that serve preprints only: a copy from them is a preprint whatever a registry says. [E14]
PREPRINT_HOSTS = ("arxiv.org", "biorxiv.org", "medrxiv.org", "chemrxiv.org", "ssrn.com", "osf.io")
SOURCE_VERSIONS = {"submittedversion": "preprint", "acceptedversion": "accepted", "publishedversion": "published"}
UNKNOWN_VERSION = "unknown"


def version_label(url: str, reported: str, route: str) -> str:
    """`VERSION:` value: preprint | accepted | published | unknown, with its basis. A known preprint host is a fact;
    a registry's version term is only `source-reported` (OpenAlex has called publisher PDFs submittedVersion)."""
    host = (urllib.parse.urlsplit(url).hostname or "").lower()
    pre = next((h for h in PREPRINT_HOSTS if host == h or host.endswith("." + h)), "")
    if pre:
        return f"preprint (host {pre})"
    label = SOURCE_VERSIONS.get(reported.lower())
    return f"{label} (source-reported: {route} {reported})" if label else UNKNOWN_VERSION


def is_blocked(url: str) -> bool:
    host = (urllib.parse.urlparse(url).hostname or "").lower()
    return any(b in host for b in BLOCKED_HOSTS)


def _is_http(url: str) -> bool:
    return urllib.parse.urlparse(url).scheme.lower() in {"http", "https"}


class _NoBlockedRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not _is_http(newurl) or is_blocked(newurl):
            raise urllib.error.HTTPError(newurl, 403, "blocked or non-http redirect refused", headers, fp)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def http_get_bytes(url: str, headers: Dict[str, str]) -> Tuple[int, bytes]:
    """GET a file with an honest User-Agent and a size cap. Status 0 on network failure. Never retries a 403 or shadow redirect."""
    if not _is_http(url) or is_blocked(url):
        return 403, b""
    req = urllib.request.Request(url, headers={"User-Agent": rosrefs.USER_AGENT, **headers})
    opener = urllib.request.build_opener(_NoBlockedRedirect)
    try:
        with opener.open(req, timeout=60) as resp:
            if not _is_http(resp.geturl()) or is_blocked(resp.geturl()):
                return 403, b""
            data = resp.read(MAX_PDF_BYTES + 1)
            return (resp.status, data) if len(data) <= MAX_PDF_BYTES else (413, b"")
    except urllib.error.HTTPError as exc:
        code = exc.code
        exc.close()
        return code, b""
    except (urllib.error.URLError, TimeoutError, OSError):
        return 0, b""


def pdf_to_text(data: bytes) -> str:
    if not shutil.which("pdftotext"):
        return ""
    r = subprocess.run(["pdftotext", "-layout", "-", "-"], input=data, capture_output=True, timeout=300)
    text = r.stdout.decode("utf-8", "replace")
    if r.returncode == 0 and text.strip():
        return text
    # Some Windows/MiKTeX pdftotext builds fail on binary PDF streams piped via "-"; fall back to a temp file.
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tf:
        tf.write(data)
        tmp = Path(tf.name)
    out_txt = tmp.with_suffix(".txt")
    try:
        r2 = subprocess.run(["pdftotext", "-layout", str(tmp), "-"], capture_output=True, timeout=300)
        if r2.returncode == 0 and r2.stdout:
            return r2.stdout.decode("utf-8", "replace")
        r3 = subprocess.run(["pdftotext", str(tmp), str(out_txt)], capture_output=True, timeout=300)
        if r3.returncode == 0 and out_txt.is_file():
            return out_txt.read_text(encoding="utf-8", errors="replace")
    finally:
        tmp.unlink(missing_ok=True)
        out_txt.unlink(missing_ok=True)
    return text


def xml_to_text(xml: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", xml))).strip()


def zotero_pdf(data_dir: Path, doi: str) -> Optional[Path]:
    """The PDF attached to the item with this DOI in a local Zotero library, opened read-only (Zotero may be running)."""
    db = data_dir / "zotero.sqlite"
    if not db.is_file():
        raise RuntimeError(f"{db} not found")
    uri = "file:" + urllib.parse.quote(str(db)) + "?mode=ro&immutable=1"
    try:
        with closing(sqlite3.connect(uri, uri=True)) as con:
            rows = con.execute(ZOTERO_SQL, (doi, f"https://doi.org/{doi}", f"doi:{doi}")).fetchall()
    except sqlite3.Error as exc:
        raise RuntimeError(f"cannot read {db}: {exc}") from exc
    for path, att_key in rows:
        if not path:
            continue
        p = data_dir / "storage" / att_key / path[len("storage:"):] if path.startswith("storage:") else Path(path)
        if p.is_file():
            return p
    return None


class Ladder:
    def __init__(self, root: Path, key: str, doi: str, fetch: Fetch, get_bytes: Optional[GetBytes],
                 env: Optional[Mapping[str, str]]):
        self.root, self.key, self.doi, self.fetch, self.get_bytes, self.env = root, key, doi, fetch, get_bytes, env
        self.pdf = root / "literature/pdfs" / f"{key}.pdf"
        self.out = root / "literature/text" / f"{key}.txt"
        self.seen: set = set()
        self.partial: Optional[Tuple[str, str, str]] = None  # (text, source, version) of the best short extraction
        self.q = urllib.parse.quote(doi)
        self.work: dict = {}

    def log(self, route: str, url: str, status: object, outcome: str, note: str = "") -> None:
        import rosauto  # rosauto imports this module; the CSV helper lives there
        rosauto.append_row(self.root / ACCESS_LOG, ACCESS_HEADER, {
            "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "citekey": self.key,
            "doi": self.doi, "route": route, "url": redact(url), "http_status": str(status), "outcome": outcome,
            "note": note})

    def write(self, access: str, source: str, text: str, version: str = UNKNOWN_VERSION) -> str:
        self.out.parent.mkdir(parents=True, exist_ok=True)
        self.out.write_text(f"ACCESS: {access}\nSOURCE: {source}\nVERSION: {version}\n\n{text}", encoding="utf-8")
        return access

    def write_partial(self) -> str:
        text, source, version = self.partial
        return self.write("partial", source, text, version)

    def from_text(self, route: str, url: str, text: str, source: str, version: str = UNKNOWN_VERSION) -> Optional[str]:
        """Full text when long enough; a short extraction is kept as a fallback and the ladder goes on."""
        n = len(text.split())
        if n >= FULL_TEXT_MIN_WORDS:
            self.log(route, url, 200, "full-text", f"{n} words")
            return self.write("full-text", source, text, version)
        self.log(route, url, 200, "partial", f"only {n} words extracted")
        if self.partial is None or n > len(self.partial[0].split()):
            self.partial = (text, f"{source} (only {n} words extracted)", version)
        return None

    def local_pdf(self, route: str, note: str) -> Optional[str]:
        text = pdf_to_text(self.pdf.read_bytes())
        rel = self.pdf.relative_to(self.root).as_posix()
        if not text:
            self.log(route, rel, "", "no-text", "pdftotext missing or scanned PDF")
            return None
        source = f"{rel} ({text.count(chr(12))} pages, pdftotext{note})"
        return self.from_text(route, rel, text, source)

    def try_pdf(self, route: str, url: str, version: str = "") -> Optional[str]:
        if not url or url in self.seen:
            return None
        self.seen.add(url)
        if is_blocked(url):
            self.log(route, url, "", "blocked", "shadow library: never used")
            return None
        if self.get_bytes is None:
            self.log(route, url, "", "skipped", "no downloader (offline run)")
            return None
        status, data = self.get_bytes(url, {"Accept": "application/pdf"})
        if status != 200:
            self.log(route, url, status, "failed", "access denied, rate limited or not found" if status else "network error")
            return None
        if not data.startswith(b"%PDF"):
            self.log(route, url, status, "not-a-pdf", "landing page or login wall, not a file")
            return None
        text = pdf_to_text(data)
        if not text:
            self.log(route, url, status, "no-text", "pdftotext missing or scanned PDF")
            return None
        if len(text.split()) >= FULL_TEXT_MIN_WORDS:
            self.pdf.parent.mkdir(parents=True, exist_ok=True)
            self.pdf.write_bytes(data)  # later runs and the closest-work check read the local copy
            origin = f"literature/pdfs/{self.key}.pdf"
        else:
            origin = redact(url)
        source = (f"{origin} ({text.count(chr(12))} pages, pdftotext; from {redact(url)} via {route}"
                  f"{', version ' + version if version else ''})")
        return self.from_text(route, url, text, source, version_label(url, version, route))

    def json_route(self, route: str, url: str, headers: Optional[Dict[str, str]] = None) -> dict:
        status, body = self.fetch(url, {"Accept": "application/json", **(headers or {})})
        try:
            data = json.loads(body) if status == 200 else {}
        except json.JSONDecodeError:
            data = {}
        if status != 200 or not isinstance(data, dict):
            self.log(route, url, status, "failed", "no usable response")
            return {}
        return data

    def candidates(self, route: str, url: str, locs: List[Tuple[str, str]]) -> Optional[str]:
        locs = [(u, v) for u, v in locs if u]
        if not locs:
            self.log(route, url, 200, "no-oa", "no open full-text link")
        for u, v in locs:
            got = self.try_pdf(route, u, v)
            if got:
                return got
        return None


def run(root: Path, key: str, doi: str, fetch: Fetch, get_bytes: Optional[GetBytes] = None,
        env: Optional[Mapping[str, str]] = None) -> Tuple[Optional[str], dict]:
    """Climb the ladder. Returns (access level or None, the OpenAlex work for the abstract fallback)."""
    lad = Ladder(root, key, doi, fetch, get_bytes, env)
    if lad.pdf.is_file():
        got = lad.local_pdf("local-pdf", "")
        if got or lad.partial:  # the owner's own copy is authoritative, even when short
            return got or lad.write_partial(), {}
    for route in ROUTES:
        if route is not zotero and not doi:
            break
        got = route(lad)
        if got:
            return got, lad.work
    if lad.partial:
        return lad.write_partial(), lad.work
    lad.log("human-handoff", "", "", "pending", HANDOFF.format(key=key))
    return None, lad.work


def zotero(lad: Ladder) -> Optional[str]:
    zdir = rosconfig.get("zotero_data_dir", lad.env)
    if not zdir:
        lad.log("zotero", "", "", "skipped", "no zotero_data_dir configured")
        return None
    if not lad.doi:
        lad.log("zotero", "", "", "skipped", "reference has no DOI")
        return None
    try:
        found = zotero_pdf(Path(zdir), lad.doi)
    except RuntimeError as exc:
        lad.log("zotero", "", "", "failed", str(exc))
        return None
    if found is None:
        lad.log("zotero", "", "", "no-match", "no PDF attached to this DOI")
        return None
    lad.pdf.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(found, lad.pdf)
    return lad.local_pdf("zotero", "; copied from the local Zotero library")


def openalex(lad: Ladder) -> Optional[str]:
    url = f"https://api.openalex.org/works/doi:{lad.q}"
    lad.work = lad.json_route("openalex", url)
    if not lad.work:
        return None
    locs = [lad.work.get("best_oa_location") or {}] + list(lad.work.get("locations") or [])
    return lad.candidates("openalex", url, [(loc.get("pdf_url") or "", loc.get("version") or "") for loc in locs if loc])


def semantic_scholar(lad: Ladder) -> Optional[str]:
    url = f"https://api.semanticscholar.org/graph/v1/paper/DOI:{lad.q}?fields=openAccessPdf"
    s2 = lad.json_route("semantic-scholar", url)
    return lad.candidates("semantic-scholar", url, [((s2.get("openAccessPdf") or {}).get("url") or "", "")]) if s2 else None


def unpaywall(lad: Ladder) -> Optional[str]:
    email = rosconfig.get("unpaywall_email", lad.env)
    if not email:
        lad.log("unpaywall", "", "", "skipped", "no unpaywall email configured")
        return None
    url = f"https://api.unpaywall.org/v2/{lad.q}?email={urllib.parse.quote(email)}"
    up = lad.json_route("unpaywall", url)
    if not up:
        return None
    locs = [up.get("best_oa_location") or {}] + list(up.get("oa_locations") or [])
    return lad.candidates("unpaywall", url, [(loc.get("url_for_pdf") or "", loc.get("version") or "") for loc in locs if loc])


def core(lad: Ladder) -> Optional[str]:
    api_key = rosconfig.get("core_api_key", lad.env)
    if not api_key:
        lad.log("core", "", "", "skipped", "no core_api_key configured")
        return None
    query = urllib.parse.quote('doi:"' + lad.doi + '"')
    url = f"https://api.core.ac.uk/v3/search/works?q={query}&limit=5"
    data = lad.json_route("core", url, {"Authorization": f"Bearer {api_key}"})  # key in a header, never in the log
    return lad.candidates("core", url, [(r.get("downloadUrl") or "", "") for r in data.get("results") or []]) if data else None


def europe_pmc(lad: Ladder) -> Optional[str]:
    url = f"https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=DOI:%22{lad.q}%22&format=json&resultType=lite"
    data = lad.json_route("europe-pmc", url)
    hits = (data.get("resultList") or {}).get("result") or []
    hit = next((h for h in hits if h.get("pmcid") and h.get("isOpenAccess") == "Y"), None)
    if not hit:
        if data:
            lad.log("europe-pmc", url, 200, "no-oa", "no open-access PMC full text")
        return None
    xml_url = f"https://www.ebi.ac.uk/europepmc/webservices/rest/{hit['pmcid']}/fullTextXML"
    status, body = lad.fetch(xml_url, {"Accept": "application/xml"})
    if status != 200 or "<article" not in body:
        lad.log("europe-pmc", xml_url, status, "failed", "full-text XML not returned")
        return None
    return lad.from_text("europe-pmc", xml_url, xml_to_text(body), f"Europe PMC {hit['pmcid']} full-text XML ({xml_url})")


ROUTES = (zotero, openalex, semantic_scholar, europe_pmc, unpaywall, core)
