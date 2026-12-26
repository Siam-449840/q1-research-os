"""Dataset discovery for `rosctl search-data` (P13): DataCite, Zenodo and a Dataverse installation. [C103]

Every source's raw answer is kept under data/search_raw/ and logged in ledgers/DATA_SEARCH_LOG.csv; candidates go to
data/DATA_CANDIDATES.csv. A candidate is a lead, not a verified dataset: the licence and access terms are read on the
landing page before `rosctl fetch`. A failed source is logged and the others still run.
"""
from __future__ import annotations

import json
import re
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Dict, List, Mapping, Optional, Tuple

import rosio
import rosconfig

Fetch = Callable[[str, Dict[str, str]], Tuple[int, str]]

SEARCH_LOG = "ledgers/DATA_SEARCH_LOG.csv"
SEARCH_HEADER = ["timestamp_utc", "source", "query", "hits", "raw_output", "outcome", "note"]
CANDIDATES = "data/DATA_CANDIDATES.csv"
CANDIDATE_HEADER = ["source", "query", "identifier", "title", "year", "license", "url"]
RAW_DIR = "data/search_raw"
DEFAULT_DATAVERSE = "https://dataverse.harvard.edu"
PER_SOURCE = 10
NO_LICENSE = "not in search result: read the landing page"
FALLBACK = """No candidate dataset was found. Before changing the study:
  - search again with synonyms, broader terms, the variable names and the region (`rosctl search-data "<query>"`);
  - check the data availability statements of the closest works (literature/CLOSEST_WORK.csv) and ask their authors;
  - check domain repositories and national statistics or agency portals named in .ros/domain/;
  - if no suitable public data exists, plan collection: set 'Data source: own' (or both) in PROPOSAL.md and write
    data/COLLECTION_PROTOCOL.md (what, where, when, sample size, ethics, ownership); record it as a suggestion
    (area dataset) in proposal/SUGGESTIONS.csv so the owner decides."""


OPERATOR_RE = re.compile(r'\b(?:AND|OR|NOT)\b|["()]')


def all_terms(query: str) -> str:
    """Every word must match. Zenodo and Dataverse otherwise match ANY word (live check 2026-11-29: a nonsense query
    containing 'term' returned 8,099 and 12,980 'hits'), which hides a real absence of data. Queries that already use
    operators or quotes are sent as written."""
    words = query.split()
    return query if OPERATOR_RE.search(query) or len(words) < 2 else " AND ".join(words)


def _datacite(query: str, base: str) -> str:
    return (f"https://api.datacite.org/dois?query={urllib.parse.quote(query)}&resource-type-id=dataset"
            f"&page%5Bsize%5D={PER_SOURCE}")


def _zenodo(query: str, base: str) -> str:
    return f"https://zenodo.org/api/records?q={urllib.parse.quote(query)}&type=dataset&size={PER_SOURCE}"


def _dataverse(query: str, base: str) -> str:
    return f"{base.rstrip('/')}/api/search?q={urllib.parse.quote(query)}&type=dataset&per_page={PER_SOURCE}"


def _parse_datacite(data: dict) -> Tuple[int, List[Dict[str, str]]]:
    rows = []
    for item in data.get("data") or []:
        a = item.get("attributes") or {}
        rights = next((r.get("rightsIdentifier") or r.get("rights") for r in a.get("rightsList") or []
                       if r.get("rightsIdentifier") or r.get("rightsUri")), "")
        rows.append({"identifier": f"doi:{a.get('doi', '')}", "title": ((a.get("titles") or [{}])[0]).get("title", ""),
                     "year": str(a.get("publicationYear") or ""), "license": rights or NO_LICENSE,
                     "url": a.get("url") or f"https://doi.org/{a.get('doi', '')}"})
    return int((data.get("meta") or {}).get("total") or 0), rows


def _parse_zenodo(data: dict) -> Tuple[int, List[Dict[str, str]]]:
    hits = data.get("hits") or {}
    rows = []
    for h in hits.get("hits") or []:
        m = h.get("metadata") or {}
        rows.append({"identifier": f"doi:{h['doi']}" if h.get("doi") else f"zenodo:{h.get('id', '')}",
                     "title": m.get("title", ""), "year": (m.get("publication_date") or "")[:4],
                     "license": (m.get("license") or {}).get("id") or NO_LICENSE,
                     "url": (h.get("links") or {}).get("self_html") or (h.get("links") or {}).get("html", "")})
    return int(hits.get("total") or 0), rows


def _parse_dataverse(data: dict) -> Tuple[int, List[Dict[str, str]]]:
    body = data.get("data") or {}
    rows = [{"identifier": i.get("global_id", ""), "title": i.get("name", ""), "year": (i.get("published_at") or "")[:4],
             "license": NO_LICENSE, "url": i.get("url", "")} for i in body.get("items") or []]
    return int(body.get("total_count") or 0), rows


def _omicsdi(query: str, base: str) -> str:
    only_data = f'{query} NOT repository:"biostudies-literature"'  # two of three hits there are papers (live check 2026-12-23)
    return f"https://www.omicsdi.org/ws/dataset/search?query={urllib.parse.quote(only_data)}&start=0&size={PER_SOURCE}"


def _parse_omicsdi(data: dict) -> Tuple[int, List[Dict[str, str]]]:
    rows = [{"identifier": f"{d.get('source', '')}:{d.get('id', '')}", "title": d.get("title") or "", "license": NO_LICENSE,
             "year": str(d.get("publicationDate") or "")[:4],
             "url": f"https://www.omicsdi.org/dataset/{d.get('source', '')}/{d.get('id', '')}"} for d in data.get("datasets") or []]
    return int(data.get("count") or 0), rows


SOURCES = {"datacite": (_datacite, _parse_datacite), "zenodo": (_zenodo, _parse_zenodo),
           "dataverse": (_dataverse, _parse_dataverse), "omicsdi": (_omicsdi, _parse_omicsdi)}
ON_REQUEST = {"omicsdi"}  # gene, protein and microbe data (GEO, ArrayExpress, PRIDE, MetaboLights): noise for other questions


def search(root: Path, query: str, fetch: Fetch, sources: Optional[List[str]] = None,
           env: Optional[Mapping[str, str]] = None) -> List[Dict[str, str]]:
    """Query each source, keep its raw answer, log it, record candidates. Returns one log row per source."""
    import rosauto  # rosauto owns the CSV helpers
    if not query.strip():
        raise ValueError("empty query")
    base = rosconfig.get("dataverse_url", env) or DEFAULT_DATAVERSE
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
    log = []
    for name in sources or [s for s in SOURCES if s not in ON_REQUEST]:
        build, parse = SOURCES[name]
        url = build(all_terms(query), base)
        status, body = fetch(url, {"Accept": "application/json"})
        row = {"timestamp_utc": stamp, "source": name, "query": query, "hits": "", "raw_output": "", "outcome": "failed",
               "note": f"HTTP {status}" if status else "network error"}
        try:
            data = json.loads(body) if status == 200 else None
        except json.JSONDecodeError:
            data, row["note"] = None, "response is not JSON"
        if isinstance(data, dict):
            total, found = parse(data)
            raw = root / RAW_DIR / f"{stamp}_{name}_{rosauto.slug(query)}.json"
            raw.parent.mkdir(parents=True, exist_ok=True)
            rosio.atomic_write_text(raw, json.dumps(data, indent=1))
            row.update(hits=str(total), raw_output=raw.relative_to(root).as_posix(), outcome="ok", note=url)
            for c in found:
                rosauto.append_row(root / CANDIDATES, CANDIDATE_HEADER, {"source": name, "query": query, **c})
        rosauto.append_row(root / SEARCH_LOG, SEARCH_HEADER, row)
        log.append(row)
    return log
