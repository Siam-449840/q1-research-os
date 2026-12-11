"""Zero-API-key Zotero 7 local Connector push (`127.0.0.1:23119/connector`).

Strictly stricter than competitor Zotero exporters:
- Loopback-only (`127.0.0.1:23119`, never sends library data to remote hosts).
- FAIL-CLOSED REFUSAL of unverified or retracted references: only entries present in
  `refs/refs.bib` AND verified in `ledgers/REFERENCE_VERIFICATION.csv` (and not retracted)
  may be pushed into the researcher's Zotero library.
- ASCII-safe `X-Metadata` header serialization (`ensure_ascii=True`) prevents HTTP header
  encoding errors on Unicode/CJK/diacritic titles.
- Deterministic SHA-256 `sessionID` handles HTTP 409 idempotently (already present).
- Validates `%PDF-` magic bytes before attaching any local legal PDF (`literature/pdfs/<key>.pdf`).

Stdlib only. Python >= 3.9.
"""
from __future__ import annotations

import hashlib
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

from rosbase import BIB_ENTRY_RE, read_csv, read_text
import rosrefs

CONNECTOR_BASE = "http://127.0.0.1:23119/connector"
CONNECTOR_TIMEOUT_S = 10

PostFn = Callable[[str, bytes, Dict[str, str]], Tuple[int, str]]

_BIB_TYPE_MAP = {
    "article": "journalArticle",
    "inproceedings": "conferencePaper",
    "conference": "conferencePaper",
    "book": "book",
    "incollection": "bookSection",
    "inbook": "bookSection",
    "phdthesis": "thesis",
    "mastersthesis": "thesis",
    "techreport": "report",
    "misc": "preprint",
    "unpublished": "manuscript",
}


def http_post(url: str, data: bytes, headers: Dict[str, str]) -> Tuple[int, str]:
    """POST strictly to local loopback Zotero connector."""
    if not url.startswith(CONNECTOR_BASE + "/"):
        raise ValueError(f"refused non-loopback Zotero connector URL: {url}")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"User-Agent": rosrefs.USER_AGENT, "X-Zotero-Connector-API-Version": "3", **headers},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=CONNECTOR_TIMEOUT_S) as resp:
            return resp.status, resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", "replace") if getattr(exc, "fp", None) else ""
        if getattr(exc, "fp", None) is not None:
            exc.close()
        return exc.code, body
    except (urllib.error.URLError, TimeoutError, OSError):
        return 0, ""


def _parse_authors(raw: str) -> List[Dict[str, str]]:
    creators: List[Dict[str, str]] = []
    if not raw.strip():
        return creators
    for part in re.split(r"\s+and\s+", raw.strip(), flags=re.I):
        p = part.strip()
        if not p:
            continue
        if "," in p:
            last, first = [x.strip() for x in p.split(",", 1)]
        else:
            toks = p.split()
            last = toks[-1]
            first = " ".join(toks[:-1])
        creators.append({"creatorType": "author", "firstName": first, "lastName": last})
    return creators


def bib_to_zotero_item(key: str, entry_type: str, body: str) -> Dict[str, object]:
    f = rosrefs.bib_fields(body)
    doi = rosrefs.norm_doi(f.get("doi") or "")
    ztype = _BIB_TYPE_MAP.get(entry_type.lower(), "journalArticle")
    item_id = hashlib.sha256(f"{key}:{doi}:{f.get('title', '')}".encode("utf-8")).hexdigest()[:16]
    item: Dict[str, object] = {
        "itemType": ztype,
        "id": item_id,
        "title": f.get("title") or key,
        "creators": _parse_authors(f.get("author") or ""),
        "date": f.get("year") or "",
        "DOI": doi,
        "url": f.get("url") or (f"https://doi.org/{doi}" if doi else ""),
        "publicationTitle": f.get("journal") or f.get("booktitle") or "",
        "volume": f.get("volume") or "",
        "issue": f.get("number") or "",
        "pages": f.get("pages") or "",
        "extra": f"Citation Key: {key}",
        "tags": [{"tag": "q1-research-os"}, {"tag": "verified"}],
    }
    return item


def connector_ping(post: PostFn = http_post) -> Tuple[bool, str]:
    status, body = post(f"{CONNECTOR_BASE}/ping", b"{}", {"Content-Type": "application/json"})
    if status == 200:
        return True, body.strip() or "Zotero Connector is running"
    if status == 0:
        return False, "Zotero desktop is not running on 127.0.0.1:23119 (start Zotero 7 first)"
    return False, f"Zotero Connector returned HTTP {status}"


def list_target(post: PostFn = http_post) -> Dict[str, object]:
    status, body = post(f"{CONNECTOR_BASE}/getSelectedCollection", b"{}", {"Content-Type": "application/json"})
    if status != 200:
        raise RuntimeError(
            "Zotero desktop connector unavailable on 127.0.0.1:23119 "
            f"(HTTP {status or 'unreachable'}; make sure Zotero 7 is open)"
        )
    try:
        return json.loads(body)
    except ValueError as exc:
        raise RuntimeError(f"invalid JSON from Zotero connector: {exc}") from exc


def push_references(
    root: Path,
    keys: Optional[List[str]] = None,
    include_pdf: bool = False,
    post: PostFn = http_post,
) -> List[Dict[str, str]]:
    """Push verified refs.bib entries (and optional local legal PDFs) to local Zotero 7."""
    bib_raw = read_text(root / "refs/refs.bib")
    entries = {m.group(2): (m.group(1), m.group(3)) for m in BIB_ENTRY_RE.finditer(bib_raw)}
    if not entries:
        raise RuntimeError("refs/refs.bib has no entries")
    ver_rows = {r.get("citekey", ""): r for r in read_csv(root / rosrefs.LEDGER)}
    target_keys = list(keys) if keys else sorted(entries)
    results: List[Dict[str, str]] = []

    for key in target_keys:
        if key not in entries:
            raise ValueError(f"'{key}' is not in refs/refs.bib")
        vrow = ver_rows.get(key)
        if not vrow:
            raise ValueError(
                f"REFUSED to push '{key}': not verified in {rosrefs.LEDGER} (run `rosctl verify-refs` first)"
            )
        f = rosrefs.bib_fields(entries[key][1])
        same_id = (rosrefs.norm_doi(f["doi"]) == vrow.get("doi")) if f.get("doi") else (f.get("url") == vrow.get("url"))
        if not same_id:
            raise ValueError(
                f"REFUSED to push '{key}': its DOI/URL in refs.bib differs from the one verified in {rosrefs.LEDGER} "
                "(changed after verification); re-run `rosctl verify-refs`"
            )
        st = vrow.get("status", "")
        if st not in (rosrefs.OK_STATUSES | rosrefs.WEAK_OK_STATUSES) or vrow.get("is_retracted") == "yes":
            raise ValueError(
                f"REFUSED to push '{key}': verification status is '{st}' (retracted={vrow.get('is_retracted') or 'unknown'})"
            )

    for key in target_keys:
        etype, body = entries[key]
        item = bib_to_zotero_item(key, etype, body)
        session_id = "q1ros-" + hashlib.sha256(f"{key}:{item['DOI']}:{item['title']}".encode("utf-8")).hexdigest()[:20]
        payload = json.dumps({"sessionID": session_id, "uri": str(item["url"]), "items": [item]}).encode("utf-8")
        status, _ = post(f"{CONNECTOR_BASE}/saveItems", payload, {"Content-Type": "application/json"})
        if status == 0:
            raise RuntimeError("Zotero desktop is not reachable on 127.0.0.1:23119 (start Zotero 7 first)")
        if status == 409:
            outcome = "already_present"
        elif status in (200, 201):
            outcome = "pushed"
        else:
            raise RuntimeError(f"Zotero saveItems failed for '{key}' with HTTP {status}")

        pdf_note = ""
        if include_pdf and outcome == "pushed":
            pdfs_root = (root / "literature/pdfs").resolve()
            pdf_path = (pdfs_root / f"{key}.pdf").resolve()
            if pdfs_root in pdf_path.parents and pdf_path.is_file():
                pdf_bytes = pdf_path.read_bytes()
                if pdf_bytes.startswith(b"%PDF-"):
                    meta = json.dumps(
                        {
                            "id": f"att-{item['id']}",
                            "parentItemID": item["id"],
                            "title": f"{key}.pdf",
                            "url": str(item["url"]),
                            "contentType": "application/pdf",
                        },
                        ensure_ascii=True,
                    )
                    astatus, _ = post(
                        f"{CONNECTOR_BASE}/saveAttachment?sessionID={urllib.parse.quote(session_id)}",
                        pdf_bytes,
                        {"Content-Type": "application/pdf", "X-Metadata": meta, "X-Zotero-Connector-API-Version": "3"},
                    )
                    pdf_note = "pdf_attached" if astatus in (200, 201) else f"pdf_http_{astatus}"
                else:
                    pdf_note = "pdf_invalid_magic"
        results.append({"citekey": key, "status": outcome, "pdf": pdf_note})
    return results
