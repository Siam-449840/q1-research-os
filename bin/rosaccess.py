"""Legal full-text access ladder for `rosctl fetch-text` (P11). [C69, E7]

Order: local PDF -> local Zotero (optional) -> OpenAlex OA locations -> Semantic Scholar -> Europe PMC full text
-> PubMed Central (NCBI) -> Unpaywall (needs a configured email) -> CORE (needs a configured key) -> abstract only + human handoff
(institutional login, Research4Life, author request). Every attempt is one row in literature/ACCESS_LOG.csv,
with emails and keys redacted. Shadow libraries are refused by host, whatever route suggested them.
"""
from __future__ import annotations

import hashlib
import html
import http.client
import json
import os
import re
import shutil
import sqlite3
import subprocess
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Dict, List, Mapping, Optional, Tuple

import rosio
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
           "literature/pdfs/{key}.pdf and re-run `rosctl fetch-text {key}`, or register a downloaded file with "
           "`rosctl deposit <file> --key {key}` (step-by-step: `rosctl access-help {key}`)")
ZOTERO_SQL = """
SELECT ia.path, att.key FROM items i
JOIN itemData d ON d.itemID = i.itemID JOIN fields f ON f.fieldID = d.fieldID
JOIN itemDataValues v ON v.valueID = d.valueID
JOIN itemAttachments ia ON ia.parentItemID = i.itemID JOIN items att ON att.itemID = ia.itemID
WHERE f.fieldName = 'DOI' AND lower(trim(v.value)) IN (?, ?, ?, ?, ?, ?) AND ia.contentType = 'application/pdf'
"""


def redact(url: str) -> str:
    return SECRET_PARAM_RE.sub(r"\1<redacted>", url)


# Hosts that serve preprints only: a copy from them is a preprint whatever a registry says. [E14]
PREPRINT_HOSTS = ("arxiv.org", "biorxiv.org", "medrxiv.org", "chemrxiv.org", "ssrn.com", "osf.io")
SOURCE_VERSIONS = {"submittedversion": "preprint", "acceptedversion": "accepted", "publishedversion": "published"}
UNKNOWN_VERSION = "unknown"

_STOPWORDS = {
    "about", "above", "after", "against", "among", "analysis", "approach", "based", "between",
    "data", "during", "effect", "effects", "evaluation", "from", "impact", "into", "method",
    "methods", "model", "models", "over", "paper", "results", "review", "study", "system",
    "that", "their", "there", "these", "this", "through", "under", "using", "with", "within",
}
_PROSE_WORDS = {
    "the", "and", "of", "in", "to", "for", "with", "that", "this", "from", "are", "was",
    "were", "is", "by", "on", "as", "we", "an", "be", "at", "or", "abstract", "introduction",
    "methods", "results", "discussion", "conclusion", "study", "data", "table", "figure",
}
_PAYWALL_RE = re.compile(
    r"sign in to access|purchase pdf|buy this article|subscription required|"
    r"institutional login|verify you are human|attention required!\s*\|\s*cloudflare|"
    r"access through your institution|get access to full text|rent this article",
    re.I,
)
_PAGE1_DOI_RE = re.compile(r"(?:doi[:\s]+|doi\.org/)(10\.\d{4,9}/[^\s,;\"'`<>]+)", re.I)
_PDF_PAGES_COUNT_RE = re.compile(rb"/Type\s*/Pages\b[^>]{0,400}?/Count\s+(\d+)|/Count\s+(\d+)[^>]{0,400}?/Type\s*/Pages\b", re.S)
_PDF_PAGE_LEAF_RE = re.compile(rb"/Type\s*/Page(?![sA-Za-z])")


def pdf_page_preflight(data: bytes, extracted_text: str) -> Tuple[str, str]:
    """3-signal pure-stdlib PDF read-integrity preflight: declared /Count vs enumerated /Page leaves
    vs pdftotext form-feeds, plus OCR-needed detection for scanned PDFs. [C135, E153]"""
    counts = [int(m.group(1) or m.group(2)) for m in _PDF_PAGES_COUNT_RE.finditer(data)]
    declared = max(counts) if counts else 0
    leaves = len(_PDF_PAGE_LEAF_RE.findall(data))
    ff_pages = extracted_text.count("\x0c")
    n_words = len(extracted_text.split())
    if declared < 2:
        return "UNCHECKED", "no multi-page PDF tree"
    if leaves > 0 and abs(declared - leaves) > max(2, int(0.25 * declared)):
        return "FAIL", f"PDF page tree mismatch (declared {declared} vs enumerated {leaves} pages)"
    if declared >= 4 and ff_pages > 0 and ff_pages < max(1, declared // 2):
        return "FAIL", f"PDF text extraction truncated ({ff_pages} extracted vs {declared} declared pages)"
    if n_words < min(150, declared * 20):
        return "OCR_NEEDED", f"likely scanned/image-only PDF ({n_words} words across {declared} pages)"
    return "PASS", f"{declared} pages verified"


def _page1(text: str) -> str:
    """Page 1 without white space, to look a DOI up in: a narrow column breaks it over two lines."""
    return re.sub(r"\s+", "", text[:3500]).lower()


def check_extracted_quality(
    text: str,
    expected_title: str = "",
    expected_author: str = "",
    expected_doi: str = "",
) -> Tuple[str, str]:
    """Detect garbled encodings, paywall/login stubs, and wrong-paper OA redirects. [C135, E153]"""
    if not text or not text.strip():
        return "EMPTY", "no extracted text"
    sample = text[:12000]
    cid_hits = len(re.findall(r"\(cid:\d+\)", sample))
    bad_chars = sum(1 for ch in sample if ch == "\ufffd" or (ord(ch) < 32 and ch not in "\n\r\t\x0c"))
    if cid_hits >= 20 or (bad_chars / max(1, len(sample))) > 0.12:
        return "GARBLED", f"corrupted font/CID encoding (cid={cid_hits}, bad_ratio={bad_chars / max(1, len(sample)):.2f})"

    n_words = len(text.split())
    head_paywall = text[:2500]
    pm = _PAYWALL_RE.search(head_paywall)
    if pm and n_words < FULL_TEXT_MIN_WORDS:
        return "PAYWALL_STUB", f"paywall/access wall text ('{pm.group(0)}')"

    head = text[:6000]
    head_low = head.lower()
    exp_doi = rosrefs.norm_doi(expected_doi) if expected_doi else ""
    if exp_doi and exp_doi not in _page1(text):
        p1_dois = []
        for m in _PAGE1_DOI_RE.finditer(text[:3500]):
            d = m.group(1).rstrip(".,;:)]>").lower()
            if d and d != exp_doi:
                p1_dois.append(d)
        if p1_dois:
            note = f"page-1 DOI '{p1_dois[0]}' disagrees with expected '{exp_doi}'"
            if "zenodo." in exp_doi and "zenodo." in p1_dois[0]:
                note += (f"; a Zenodo record has one DOI for all versions and one for each version: cite the one printed on the "
                         f"paper: {p1_dois[0]}")
            return "MISMATCH", note

    title_toks = [w for w in re.findall(r"[a-z0-9]{4,}", expected_title.lower()) if w not in _STOPWORDS]
    if len(title_toks) >= 3:
        prose_hits = {w for w in re.findall(r"[a-z]{2,}", head_low) if w in _PROSE_WORDS}
        if len(prose_hits) >= 12:
            head_toks = set(re.findall(r"[a-z0-9]{4,}", head_low))
            overlap = [t for t in title_toks if t in head_toks]
            author_ok = bool(expected_author and expected_author.lower() in head_low)
            if not overlap and not author_ok:
                return "MISMATCH", f"extracted prose matches 0/{len(title_toks)} title terms and omits first author '{expected_author}'"
    return "OK", ""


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


def _sanitize_url(url: str) -> str:
    """Percent-encode spaces and unsafe characters in URL path/query/fragment without double-encoding."""
    parts = urllib.parse.urlsplit(url.strip())
    path = urllib.parse.quote(parts.path, safe="/:@!$&'()*+,;=-._~%")
    query = urllib.parse.quote(parts.query, safe="=&/:@!$'()*+,;?-._~%")
    frag = urllib.parse.quote(parts.fragment, safe="/:?@!$&'()*+,;=-._~%")
    return urllib.parse.urlunsplit((parts.scheme, parts.netloc, path, query, frag))


BAD_CERTIFICATE = b"bad certificate"
MAX_SECONDS = 180


def http_get_bytes(url: str, headers: Dict[str, str]) -> Tuple[int, bytes]:
    """GET a file with an honest User-Agent and a size cap. Status 0 on network failure (the body is BAD_CERTIFICATE when
    the site's certificate is why; the check itself is never switched off). Never retries a 403 or shadow redirect."""
    url = _sanitize_url(url)
    if not _is_http(url) or is_blocked(url):
        return 403, b""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": rosrefs.USER_AGENT, **headers})
    except ValueError:
        return 0, b""
    opener = urllib.request.build_opener(_NoBlockedRedirect)
    try:
        with opener.open(req, timeout=60) as resp:
            if not _is_http(resp.geturl()) or is_blocked(resp.geturl()):
                return 403, b""
            data, end = b"", time.monotonic() + MAX_SECONDS  # `timeout` is per read: a server that drips would hold us for hours
            while len(data) <= MAX_PDF_BYTES:
                part = resp.read1(1 << 20)
                if not part:
                    break
                data += part
                if time.monotonic() > end:
                    return 0, b""
            return (resp.status, data) if len(data) <= MAX_PDF_BYTES else (413, b"")
    except urllib.error.HTTPError as exc:
        code = exc.code
        if getattr(exc, "fp", None) is not None:
            exc.close()
        return code, b""
    except (urllib.error.URLError, http.client.InvalidURL, http.client.HTTPException, TimeoutError, OSError, ValueError) as exc:
        return 0, BAD_CERTIFICATE if "CERTIFICATE" in repr(exc).upper() else b""


def pdf_to_text(data: bytes) -> str:
    """'' when pdftotext is missing, crashes or hangs: callers then treat the PDF as unreadable (never as read)."""
    if not shutil.which("pdftotext"):
        return ""
    try:
        return _pdf_to_text(data)
    except (subprocess.TimeoutExpired, OSError):
        return ""


def _pdf_to_text(data: bytes) -> str:
    # reading order, not "-layout": side by side, a two-column paper mixes two sentences on every line, so neither an
    # AI nor the quote check can read it
    r = subprocess.run(["pdftotext", "-", "-"], input=data, capture_output=True, timeout=300)
    text = r.stdout.decode("utf-8", "replace")
    if r.returncode == 0 and text.strip():
        return text
    # Some Windows/MiKTeX pdftotext builds fail on binary PDF streams piped via "-"; fall back to a private temp dir.
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td) / "in.pdf"
        out_txt = Path(td) / "out.txt"
        tmp.write_bytes(data)
        r2 = subprocess.run(["pdftotext", str(tmp), "-"], capture_output=True, timeout=300)
        if r2.returncode == 0 and r2.stdout.strip():
            return r2.stdout.decode("utf-8", "replace")
        r3 = subprocess.run(["pdftotext", str(tmp), str(out_txt)], capture_output=True, timeout=300)
        if r3.returncode == 0 and out_txt.is_file():
            return out_txt.read_text(encoding="utf-8", errors="replace")
    return text


def xml_to_text(xml: str) -> str:
    """Plain text with one line per paragraph or title, so that a quote can be named by its line."""
    parts = re.split(r"</(?:p|title|article-title|abstract|td|caption)>", re.sub(r"<tex-math.*?</tex-math>", " ", re.sub(r"\s+", " ", xml)))
    lines = (re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", part))).strip() for part in parts)
    return "\n".join(ln for ln in lines if ln)


def zotero_pdf(data_dir: Path, doi: str) -> Optional[Path]:
    """The PDF attached to the item with this DOI in a local Zotero library, opened read-only (Zotero may be running)."""
    db = data_dir / "zotero.sqlite"
    if not db.is_file():
        raise RuntimeError(f"{db} not found")
    keys = (doi, f"https://doi.org/{doi}", f"doi:{doi}", f"http://doi.org/{doi}", f"https://dx.doi.org/{doi}",
            f"http://dx.doi.org/{doi}")

    def query(path: Path) -> list:
        # mode=ro, never immutable=1: Zotero 7 keeps new items in the -wal file until a checkpoint, and an
        # "immutable" reader ignores it (missed attachments, or "database disk image is malformed")
        with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=2.0)) as con:
            con.execute("PRAGMA busy_timeout = 2000")
            return con.execute(ZOTERO_SQL, keys).fetchall()
    try:
        rows = query(db)
    except sqlite3.Error:
        try:  # locked by a running Zotero: read a private snapshot (database + WAL) instead
            with tempfile.TemporaryDirectory(prefix="ros-zotero-") as tmp:
                for suffix in ("", "-wal"):
                    if Path(f"{db}{suffix}").is_file():
                        shutil.copy2(f"{db}{suffix}", Path(tmp) / f"zotero.sqlite{suffix}")
                rows = query(Path(tmp) / "zotero.sqlite")
        except (sqlite3.Error, OSError) as exc:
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
                 env: Optional[Mapping[str, str]], expected_title: str = "", expected_author: str = ""):
        self.root, self.key, self.doi, self.fetch, self.get_bytes, self.env = root, key, doi, fetch, get_bytes, env
        self.expected_title, self.expected_author = expected_title, expected_author
        self.pdf = root / "literature/pdfs" / f"{key}.pdf"
        self.out = root / "literature/text" / f"{key}.txt"
        self.seen: set = set()
        self.partial: Optional[Tuple[str, str, str, str, str]] = None  # (text, source, version, preflight, match)
        self._pending_preflight: str = ""
        self.q = urllib.parse.quote(doi)
        self.work: dict = {}
        self.down: List[str] = []  # services that did not answer: the paper may still be open there

    def log(self, route: str, url: str, status: object, outcome: str, note: str = "") -> None:
        import rosauto  # rosauto imports this module; the CSV helper lives there
        if outcome == "failed" and route not in self.down and (status in (0, 429) or isinstance(status, int) and status >= 500):
            self.down.append(route)
        rosauto.append_row(self.root / ACCESS_LOG, ACCESS_HEADER, {
            "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "citekey": self.key,
            "doi": self.doi, "route": route, "url": redact(url), "http_status": str(status), "outcome": outcome,
            "note": note})

    def write(self, access: str, source: str, text: str, version: str = UNKNOWN_VERSION,
              preflight: str = "", content_match: str = "") -> str:
        self.out.parent.mkdir(parents=True, exist_ok=True)
        extra = ""
        if preflight:
            extra += f"PREFLIGHT: {preflight}\n"
        if content_match:
            extra += f"CONTENT_MATCH: {content_match}\n"
        rosio.atomic_write_text(self.out, f"ACCESS: {access}\nSOURCE: {source}\nVERSION: {version}\n{extra}\n{text}")
        return access

    def write_partial(self) -> str:
        text, source, version, preflight, content_match = self.partial
        return self.write("partial", source, text, version, preflight, content_match)

    def from_text(self, route: str, url: str, text: str, source: str, version: str = UNKNOWN_VERSION,
                  preflight: str = "", content_match: str = "") -> Optional[str]:
        """Full text when long enough; a short extraction is kept as a fallback and the ladder goes on."""
        pf = preflight or self._pending_preflight
        self._pending_preflight = ""
        n = len(text.split())
        if n >= FULL_TEXT_MIN_WORDS:
            self.log(route, url, 200, "full-text", f"{n} words")
            return self.write("full-text", source, text, version, pf, content_match)
        self.log(route, url, 200, "partial", f"only {n} words extracted")
        if self.partial is None or n > len(self.partial[0].split()):
            self.partial = (text, f"{source} (only {n} words extracted)", version, pf, content_match)
        return None

    def local_pdf(self, route: str, note: str) -> Optional[str]:
        raw_bytes = self.pdf.read_bytes()
        text = pdf_to_text(raw_bytes)
        rel = self.pdf.relative_to(self.root).as_posix()
        if not text:
            self.log(route, rel, "", "no-text", "pdftotext missing or scanned PDF")
            return None
        pf_status, pf_note = pdf_page_preflight(raw_bytes, text)
        q_status, q_note = check_extracted_quality(text, self.expected_title, self.expected_author, self.doi)
        pf_hdr = f"{pf_status} ({pf_note})" if pf_status in {"PASS", "FAIL", "OCR_NEEDED"} else ""
        cm_hdr = f"{q_status} ({q_note})" if q_status in {"MISMATCH", "GARBLED", "PAYWALL_STUB"} else ""
        if pf_status == "FAIL":
            self.log(route, rel, "", "preflight-fail", pf_note)
        if q_status in {"MISMATCH", "GARBLED", "PAYWALL_STUB"}:
            self.log(route, rel, "", q_status.lower(), q_note)
        source = f"{rel} ({text.count(chr(12))} pages, pdftotext{note})"
        return self.from_text(route, rel, text, source, preflight=pf_hdr, content_match=cm_hdr)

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
        if data == BAD_CERTIFICATE:
            self.log(route, url, status, "failed", f"the certificate of {urllib.parse.urlparse(url).hostname} could not be checked: "
                     f"open this address in your browser, save the PDF, then `rosctl deposit <file> --key {self.key}`")
            return None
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
        q_status, q_note = check_extracted_quality(text, self.expected_title, self.expected_author, self.doi)
        if q_status in {"GARBLED", "PAYWALL_STUB", "MISMATCH"}:
            self.log(route, url, status, q_status.lower().replace("_", "-"), q_note)
            return None
        pf_status, pf_note = pdf_page_preflight(data, text)
        if pf_status == "FAIL":
            self.log(route, url, status, "preflight-fail", pf_note)
            return None
        pf_hdr = f"{pf_status} ({pf_note})" if pf_status in {"PASS", "OCR_NEEDED"} else ""
        if len(text.split()) >= FULL_TEXT_MIN_WORDS:
            self.pdf.parent.mkdir(parents=True, exist_ok=True)
            rosio.atomic_write_bytes(self.pdf, data)  # later runs and the closest-work check read the local copy
            origin = f"literature/pdfs/{self.key}.pdf"
        else:
            origin = redact(url)
        source = (f"{origin} ({text.count(chr(12))} pages, pdftotext; from {redact(url)} via {route}"
                  f"{', version ' + version if version else ''})")
        self._pending_preflight = pf_hdr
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
        env: Optional[Mapping[str, str]] = None, expected_title: str = "",
        expected_author: str = "") -> Tuple[Optional[str], dict]:
    """Climb the ladder. Returns (access level or None, the OpenAlex work for the abstract fallback)."""
    lad = Ladder(root, key, doi, fetch, get_bytes, env, expected_title=expected_title, expected_author=expected_author)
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
    later = f"{', '.join(lad.down)} did not answer now: run this again later first. " if lad.down else ""
    lad.log("human-handoff", "", "", "pending", later + HANDOFF.format(key=key))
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
    rosio.atomic_copy(found, lad.pdf)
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
    key = rosconfig.get("s2_api_key", lad.env)
    s2 = lad.json_route("semantic-scholar", url, {"x-api-key": key} if key else None)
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


def pubmed_central(lad: Ladder) -> Optional[str]:
    """The article itself from NCBI, author manuscripts included. NCBI leaves the body out where the publisher forbids it."""
    url = f"https://pmc.ncbi.nlm.nih.gov/tools/idconv/api/v1/articles/?ids={urllib.parse.quote(lad.doi, safe='')}&format=json"
    data = lad.json_route("pubmed-central", url)
    pmcid = next((str(r["pmcid"]) for r in data.get("records") or [] if isinstance(r, dict) and r.get("pmcid")), "")
    if not re.fullmatch(r"PMC\d+", pmcid):
        if data:
            lad.log("pubmed-central", url, 200, "no-oa", "not in PubMed Central")
        return None
    xml_url = f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pmc&id={pmcid[3:]}"
    status, body = lad.fetch(xml_url, {"Accept": "application/xml"})
    if status != 200 or "<article" not in body:
        lad.log("pubmed-central", xml_url, status, "failed", "no usable response")
        return None
    own = re.search(r'<article-id pub-id-type="doi">([^<]+)<', body)
    if own and rosrefs.norm_doi(own[1]) != rosrefs.norm_doi(lad.doi):
        lad.log("pubmed-central", xml_url, status, "mismatch", f"another article came back ({own[1][:80]})")
        return None
    if "<body" not in body:
        lad.log("pubmed-central", xml_url, status, "no-oa", "the publisher does not allow the full text here")
        return None
    return lad.from_text("pubmed-central", xml_url, xml_to_text(body), f"PubMed Central {pmcid} full-text XML ({xml_url})")


def hal(lad: Ladder) -> Optional[str]:
    """Legal open-access PDF lookup via HAL (archives-ouvertes.fr; no API key required)."""
    safe_doi = lad.doi.replace("\\", "\\\\").replace('"', '\\"')
    q = urllib.parse.quote(f'doiId_s:"{safe_doi}"')
    url = f"https://api.archives-ouvertes.fr/search/?q={q}&wt=json&rows=3&fl=fileMain_s,uri_s,docType_s"
    data = lad.json_route("hal", url)
    docs = (data.get("response") or {}).get("docs") or []
    locs: List[Tuple[str, str]] = []
    for d in docs:
        if not isinstance(d, dict):
            continue
        fm = d.get("fileMain_s")
        furl = str(fm[0] if isinstance(fm, list) and fm else (fm or "")).strip()
        if not furl:
            continue
        dtype = str(d.get("docType_s") or "").upper()
        ver = "submittedVersion" if dtype in {"UNDEFINED", "REPORT", "OTHER"} else ""
        locs.append((furl, ver))
    return lad.candidates("hal", url, locs) if data else None


def zenodo(lad: Ladder) -> Optional[str]:
    """Legal open-access PDF lookup for Zenodo DOI records (10.5281/zenodo.<id>)."""
    m = re.fullmatch(r"10\.5281/zenodo\.(\d+)", lad.doi.strip().lower())
    if not m:
        return None
    url = f"https://zenodo.org/api/records/{m.group(1)}"
    data = lad.json_route("zenodo", url)
    if not data:
        return None
    meta = data.get("metadata") or {}
    access_right = str(meta.get("access_right") or "").strip().lower()
    invenio_files_access = str((data.get("access") or {}).get("files") or "").strip().lower()
    is_open = (access_right == "open") or (not access_right and invenio_files_access == "public")
    if not is_open:
        lad.log("zenodo", url, 200, "restricted", f"Zenodo record not open (access_right={access_right or 'missing'}, files={invenio_files_access or 'missing'})")
        return None
    rtype = meta.get("resource_type") or {}
    subtype = str(rtype.get("subtype") or rtype.get("id") or "").lower() if isinstance(rtype, dict) else ""
    ver = "publishedVersion" if subtype in {"article", "publication-article", "conferencepaper", "publication-conferencepaper"} else (
        "submittedVersion" if "preprint" in subtype else ""
    )
    locs: List[Tuple[str, str]] = []
    for fobj in data.get("files") or []:
        if not isinstance(fobj, dict):
            continue
        fname = str(fobj.get("key") or "").lower()
        link = str((fobj.get("links") or {}).get("self") or "")
        if fname.endswith(".pdf") and link:
            locs.append((link, ver))
    return lad.candidates("zenodo", url, locs)


ROUTES = (zotero, openalex, semantic_scholar, europe_pmc, pubmed_central, hal, zenodo, unpaywall, core)


# ----------------------------------------------------------------------------- legal smart deposit & access help (v4.1)

_SAFE_KEY_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,79}$")
_WIN_RESERVED = {
    "con", "prn", "aux", "nul",
    *(f"com{i}" for i in range(1, 10)),
    *(f"lpt{i}" for i in range(1, 10)),
}
_BIB_ENTRY_RE = re.compile(r"@(\w+)\s*\{\s*([^,\s]+)\s*,(.*?)(?=\n@\w+\s*\{|\Z)", re.S)


def _validate_safe_citekey(key: str) -> str:
    clean = (key or "").strip().lstrip("@")
    if (
        not _SAFE_KEY_RE.fullmatch(clean)
        or ".." in clean
        or clean.endswith(".")
        or clean.split(".", 1)[0].lower() in _WIN_RESERVED
    ):
        raise ValueError(f"invalid or cross-platform-unsafe citekey {key!r}")
    return clean


def _load_bib_index(root: Path) -> Dict[str, Dict[str, str]]:
    bib = root / "refs/refs.bib"
    if not bib.is_file():
        return {}
    text = bib.read_text(encoding="utf-8", errors="replace")
    out: Dict[str, Dict[str, str]] = {}
    for m in _BIB_ENTRY_RE.finditer(text):
        key = m.group(2).strip()
        fields = rosrefs.bib_fields(m.group(3))
        fields["doi_norm"] = rosrefs.norm_doi(fields.get("doi", "")) if fields.get("doi") else ""
        fields["first_author"] = rosrefs.first_author(fields.get("author", ""))
        out[key] = fields
    return out


def _match_pdf_to_bib(text: str, bib_index: Dict[str, Dict[str, str]]) -> Tuple[str, str]:
    """Match an extracted PDF text uniquely to a refs/refs.bib citekey using page 1–2 header/DOI or title+author.

    Never matches DOIs buried in the References section of an unrelated citing paper.
    """
    p1_low = _page1(text)
    head_low = text[:8000].lower()
    p1_doi_hits = [k for k, f in bib_index.items() if f["doi_norm"] and f["doi_norm"] in p1_low]
    if len(p1_doi_hits) == 1:
        return p1_doi_hits[0], "page1-doi"
    if len(p1_doi_hits) > 1:
        raise ValueError(f"ambiguous PDF: page 1 matches multiple DOIs in refs.bib ({', '.join(sorted(p1_doi_hits))}); pass --key")

    # If page 1 carries its own explicit DOI that is NOT in refs.bib, never falsely match a cited DOI later!
    p1_found_dois = {m.group(1).rstrip(".,;:)]>").lower() for m in _PAGE1_DOI_RE.finditer(text[:3500])}
    known_dois = {f["doi_norm"] for f in bib_index.values() if f["doi_norm"]}
    if p1_found_dois and not (p1_found_dois & known_dois):
        raise ValueError(f"PDF page-1 DOI ({next(iter(sorted(p1_found_dois)))}) is not in refs/refs.bib")

    head_toks = set(re.findall(r"[a-z0-9]{4,}", head_low))
    scored: List[Tuple[float, str]] = []
    for k, f in bib_index.items():
        title_toks = [w for w in re.findall(r"[a-z0-9]{4,}", f.get("title", "").lower()) if w not in _STOPWORDS]
        if len(title_toks) < 3:
            continue
        overlap = sum(1 for w in title_toks if w in head_toks) / len(title_toks)
        author_ok = bool(f["first_author"] and f["first_author"].lower() in head_low)
        if overlap >= 0.70 and author_ok:
            scored.append((overlap, k))
    scored.sort(reverse=True)
    if len(scored) == 1:
        return scored[0][1], "title-author"
    if len(scored) > 1 and scored[0][0] - scored[1][0] >= 0.2:
        return scored[0][1], "title-author"
    if len(scored) > 1:
        raise ValueError(f"ambiguous PDF title match ({', '.join(k for _, k in scored[:4])}); pass --key")
    raise ValueError("could not match PDF uniquely to any refs/refs.bib entry; pass --key <citekey>")


def _deposit_verified_bytes(
    root: Path,
    src_name: str,
    raw: bytes,
    text: str,
    bib_index: Dict[str, Dict[str, str]],
    key: str = "",
    *,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, str]:
    pf_status, pf_note = pdf_page_preflight(raw, text)
    if pf_status == "FAIL":
        raise ValueError(f"PDF preflight failed for {src_name}: {pf_note}")

    matched_by = "explicit"
    if key:
        key = _validate_safe_citekey(key)
        if key not in bib_index:
            raise ValueError(f"citekey '{key}' is not in refs/refs.bib")
    else:
        matched_key, matched_by = _match_pdf_to_bib(text, bib_index)
        key = _validate_safe_citekey(matched_key)

    fields = bib_index[key]
    q_status, q_note = check_extracted_quality(
        text,
        expected_title=fields.get("title", ""),
        expected_author=fields.get("first_author", ""),
        expected_doi=fields.get("doi_norm", ""),
    )
    if q_status in {"GARBLED", "PAYWALL_STUB", "MISMATCH"}:
        raise ValueError(f"refused deposit for @{key} ({q_status}): {q_note}")

    pdf_dir = (root / "literature/pdfs").resolve()
    pdf_dir.mkdir(parents=True, exist_ok=True)
    raw_dest = pdf_dir / f"{key}.pdf"
    if raw_dest.is_symlink():
        raise ValueError(f"refused symlink destination in literature/pdfs: {raw_dest.name}")
    dest = raw_dest.resolve()
    if dest.parent != pdf_dir:
        raise ValueError(f"refused destination outside literature/pdfs: {dest}")

    had_existing = dest.is_file()
    prev_bytes = dest.read_bytes() if had_existing else None
    rosio.atomic_write_bytes(dest, raw)
    digest = hashlib.sha256(raw).hexdigest()

    lad = Ladder(
        root, key, fields.get("doi_norm", ""),
        fetch=lambda _u, _h: (0, ""), get_bytes=None, env=env,
        expected_title=fields.get("title", ""), expected_author=fields.get("first_author", ""),
    )
    access = lad.local_pdf("deposit", f"; legal deposit sha256={digest[:12]} ({matched_by})")
    if not access:
        access = lad.write_partial() if lad.partial else ""
    if not access:
        if had_existing and prev_bytes is not None:
            rosio.atomic_write_bytes(dest, prev_bytes)
        else:
            dest.unlink(missing_ok=True)
        raise RuntimeError(f"failed to extract and write literature/text/{key}.txt; deposit rolled back")
    return {
        "citekey": key,
        "matched_by": matched_by,
        "pdf": dest.relative_to(root.resolve()).as_posix(),
        "text": (root / "literature/text" / f"{key}.txt").relative_to(root).as_posix(),
        "access": access,
        "preflight": pf_status,
        "sha256": digest,
        "overwrote": "yes" if had_existing else "no",
    }


def deposit_pdf(
    root: Path,
    pdf_path: Path,
    key: str = "",
    *,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, str]:
    """Verify and legally deposit a researcher-obtained PDF into literature/pdfs/<key>.pdf [C135].

    Refuses symlinks, non-PDF bytes, oversized PDFs, corrupted/truncated PDFs, paywall stubs,
    garbled fonts, ambiguous auto-matches, and DOI/title mismatches before touching literature/pdfs/.
    """
    src = Path(pdf_path)
    if src.is_symlink() or not src.is_file():
        raise ValueError(f"not a regular PDF file: {src}")
    if src.stat().st_size > MAX_PDF_BYTES:
        raise ValueError(f"PDF exceeds {MAX_PDF_BYTES} byte limit: {src.name}")
    raw = src.read_bytes()
    if not raw.startswith(b"%PDF"):
        raise ValueError(f"{src.name} is not a valid PDF (missing %PDF magic header)")

    text = pdf_to_text(raw)
    if not text or not text.strip():
        raise ValueError(f"no text extracted from {src.name} (pdftotext missing or image-only scanned PDF)")

    bib_index = _load_bib_index(root)
    if not bib_index:
        raise ValueError("refs/refs.bib has no entries; add references with `rosctl add-ref` first")
    return _deposit_verified_bytes(root, src.name, raw, text, bib_index, key=key, env=env)


def deposit_from_dir(
    root: Path,
    folder: Path,
    *,
    env: Optional[Mapping[str, str]] = None,
    max_files: int = 200,
) -> Dict[str, list]:
    """Scan a folder (e.g. ~/Downloads) non-recursively and legally deposit matching missing PDFs."""
    src_dir = Path(folder)
    if not src_dir.is_dir():
        raise ValueError(f"not a directory: {src_dir}")
    bib_index = _load_bib_index(root)
    if not bib_index:
        raise ValueError("refs/refs.bib has no entries; add references with `rosctl add-ref` first")

    deposited: List[Dict[str, str]] = []
    skipped: List[Dict[str, str]] = []
    rejected: List[Dict[str, str]] = []
    pdfs = sorted(p for p in src_dir.iterdir() if p.suffix.lower() == ".pdf")[:max_files]
    for pdf in pdfs:
        if pdf.is_symlink() or not pdf.is_file():
            skipped.append({"file": pdf.name, "reason": "symlink or non-regular file"})
            continue
        if pdf.stat().st_size > MAX_PDF_BYTES:
            rejected.append({"file": pdf.name, "reason": f"exceeds {MAX_PDF_BYTES} byte limit"})
            continue
        try:
            raw = pdf.read_bytes()
            if not raw.startswith(b"%PDF"):
                rejected.append({"file": pdf.name, "reason": "missing %PDF magic header"})
                continue
            text = pdf_to_text(raw)
            if not text.strip():
                skipped.append({"file": pdf.name, "reason": "no extracted text"})
                continue
            key, _ = _match_pdf_to_bib(text, bib_index)
            key = _validate_safe_citekey(key)
        except ValueError as exc:
            skipped.append({"file": pdf.name, "reason": str(exc)})
            continue
        if (root / "literature/pdfs" / f"{key}.pdf").is_file():
            skipped.append({"file": pdf.name, "reason": f"literature/pdfs/{key}.pdf already exists"})
            continue
        try:
            res = _deposit_verified_bytes(root, pdf.name, raw, text, bib_index, key=key, env=env)
            deposited.append(res)
        except (ValueError, RuntimeError) as exc:
            rejected.append({"file": pdf.name, "citekey": key, "reason": str(exc)})
    return {"deposited": deposited, "skipped": skipped, "rejected": rejected}


def _one_line(text: str) -> str:
    return " ".join(str(text or "").replace("\r", " ").replace("\n", " ").split())


def access_help(
    root: Path,
    key: str,
    *,
    env: Optional[Mapping[str, str]] = None,
    write_draft: bool = True,
) -> Dict[str, str]:
    """Build legal institutional/proxy/reprint access steps for a paywalled citekey (never shadow libraries)."""
    key = _validate_safe_citekey(key)
    bib_index = _load_bib_index(root)
    if key not in bib_index:
        raise ValueError(f"citekey '{key}' is not in refs/refs.bib")
    f = bib_index[key]
    doi = f.get("doi_norm", "")
    title = _one_line(f.get("title", "") or "(untitled)")
    year = _one_line(f.get("year", "") or "n.d.")
    author = _one_line(f.get("author", "") or "Corresponding Author")
    raw_url = _one_line(f.get("url") or "")
    if doi:
        doi_url = f"https://doi.org/{doi}"
    elif raw_url and _is_http(raw_url) and not is_blocked(raw_url):
        doi_url = raw_url
    else:
        doi_url = ""
    proxy_prefix = rosconfig.get("institution_proxy_prefix", env)
    proxy_url = ""
    if proxy_prefix and doi_url:
        proxy_prefix = rosconfig.validate("institution_proxy_prefix", proxy_prefix)
        sep = urllib.parse.quote(doi_url, safe="") if proxy_prefix.endswith("=") else doi_url
        proxy_url = proxy_prefix + sep

    draft_text = (
        f"Subject: Request for author copy / reprint — {title} ({year})\n"
        f"To: <look up corresponding author email on publisher page: {doi_url or 'N/A'}>\n\n"
        f"Dear Dr. {_one_line(f.get('first_author', 'Author')).title() or 'Author'},\n\n"
        f"I am conducting a scholarly research study and would like to read your paper:\n"
        f"  Title: {title}\n"
        f"  Authors: {author}\n"
        f"  Year: {year}\n"
        f"  DOI: {doi or 'N/A'}\n\n"
        f"My institution does not currently have subscription access to the published PDF, and no open-access\n"
        f"copy was found via OpenAlex, Europe PMC, PubMed Central, HAL, or Unpaywall. If permitted by your publisher agreement,\n"
        f"would you be willing to share an accepted manuscript or personal reprint copy for research review?\n\n"
        f"Thank you for your time,\n"
        f"<Your Name & Affiliation>\n"
    )
    draft_rel = ""
    if write_draft:
        out_dir = (root / "literature/reprint_requests").resolve()
        out_dir.mkdir(parents=True, exist_ok=True)
        raw_out = out_dir / f"{key}.txt"
        if raw_out.is_symlink():
            raise ValueError(f"refused symlink target: {raw_out.name}")
        out = raw_out.resolve()
        if out.parent != out_dir:
            raise ValueError("refused reprint draft outside literature/reprint_requests")
        rosio.atomic_write_text(out, draft_text)
        draft_rel = out.relative_to(root.resolve()).as_posix()
    return {
        "citekey": key,
        "doi": doi,
        "doi_url": doi_url,
        "institution_proxy_url": proxy_url,
        "unpaywall_url": f"https://api.unpaywall.org/v2/{urllib.parse.quote(doi)}" if doi else "",
        "research4life_url": "https://portal.research4life.org/",
        "deposit_command": f"rosctl deposit <downloaded.pdf> --key {key}",
        "reprint_draft": draft_rel,
        "reprint_text": draft_text,
    }
