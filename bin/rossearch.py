"""Built-in stdlib multi-source scholarly search providers for `rosctl search`.

Every provider uses official legal open scholarly APIs only (never shadow libraries or
browser DOM scraping), preserves raw provider metadata alongside a canonical `papers`
list for downstream screening/dedup, and fails closed on HTTP/HTML-error responses.

Stdlib only. Python >= 3.9.
"""
from __future__ import annotations

import json
import re
import urllib.parse
import xml.etree.ElementTree as ET
from typing import Callable, Dict, List, Optional, Tuple

import rosconfig
import rosrefs

Fetch = Callable[[str, Dict[str, str]], Tuple[int, str]]

BUILTIN_SOURCES = (
    "openalex",
    "crossref",
    "semantic_scholar",
    "arxiv",
    "pubmed",
    "europe_pmc",
    "dblp",
    "hal",
    "core",
)

BLOCKED_SEARCH_SOURCES = {
    "sci-hub", "scihub", "libgen", "annas-archive", "annas_archive",
    "z-lib", "zlib", "google_scholar", "google-scholar", "gscholar",
}

DBLP_HOSTS = ("https://dblp.org/search/publ/api", "https://dblp.uni-trier.de/search/publ/api")
_ARXIV_NS = {"atom": "http://www.w3.org/2005/Atom", "opensearch": "http://a9.com/-/spec/opensearch/1.1/"}


def _clean_text(text: str) -> str:
    return " ".join(re.sub(r"<[^>]+>", " ", str(text or "")).split())


def _year_int(val: object) -> Optional[int]:
    m = re.search(r"\b(1[89]\d{2}|20\d{2})\b", str(val or ""))
    return int(m.group(1)) if m else None


def _looks_like_html(body: str) -> bool:
    head = body[:600].lstrip().lower()
    if head.startswith("<?xml") or "<feed" in head[:300]:
        return False
    return head.startswith("<!doctype html") or head.startswith("<html") or "<head>" in head or "<body" in head


def _parse_json_safe(body: str, label: str) -> dict:
    if _looks_like_html(body):
        raise RuntimeError(f"{label} returned an HTML error page instead of JSON; nothing logged")
    try:
        data = json.loads(body)
    except ValueError as exc:
        raise RuntimeError(f"{label} returned malformed JSON ({exc}); nothing logged") from exc
    if not isinstance(data, dict):
        raise RuntimeError(f"{label} returned unexpected JSON root; nothing logged")
    return data


def normalize_openalex(data: dict) -> List[Dict[str, object]]:
    papers: List[Dict[str, object]] = []
    for w in data.get("results") or []:
        if not isinstance(w, dict):
            continue
        loc = w.get("primary_location") or {}
        src = (loc.get("source") or {}) if isinstance(loc, dict) else {}
        doi = rosrefs.norm_doi(str(w.get("doi") or "")) if w.get("doi") else ""
        papers.append({
            "title": _clean_text(w.get("display_name") or ""),
            "doi": doi,
            "year": str(w.get("publication_year") or ""),
            "authors": "",
            "venue": _clean_text(src.get("display_name") or ""),
            "url": str(w.get("id") or ""),
            "citations": int(w.get("cited_by_count") or 0),
            "source": "openalex",
        })
    return papers


def search_crossref(query: str, fetch: Fetch, year_from: str = "", limit: int = 25) -> dict:
    params = {"query": query, "rows": str(limit)}
    if year_from and year_from.strip().isdigit():
        params["filter"] = f"from-pub-date:{year_from.strip()}-01-01"
    url = "https://api.crossref.org/works?" + urllib.parse.urlencode(params)
    status, body = fetch(url, {"Accept": "application/json"})
    if status != 200:
        raise RuntimeError(f"Crossref returned HTTP {status}; nothing logged")
    data = _parse_json_safe(body, "Crossref")
    msg = data.get("message") or {}
    items = msg.get("items") or []
    total = int(msg.get("total-results") or len(items))
    papers: List[Dict[str, object]] = []
    for it in items:
        if not isinstance(it, dict):
            continue
        raw_t = it.get("title") or [""]
        title = _clean_text(raw_t[0] if isinstance(raw_t, list) and raw_t else raw_t)
        doi = rosrefs.norm_doi(str(it.get("DOI") or "")) if it.get("DOI") else ""
        year = ""
        for dk in ("issued", "published-print", "published-online", "created"):
            parts = (it.get(dk) or {}).get("date-parts") or [[None]]
            if parts and parts[0] and parts[0][0]:
                year = str(parts[0][0])
                break
        authors = ", ".join(
            f"{a.get('family', '')}".strip() for a in (it.get("author") or [])[:5] if isinstance(a, dict) and a.get("family")
        )
        venue_raw = it.get("container-title") or [""]
        venue = _clean_text(venue_raw[0] if isinstance(venue_raw, list) and venue_raw else venue_raw)
        papers.append({
            "title": title, "doi": doi, "year": year, "authors": authors, "venue": venue,
            "url": str(it.get("URL") or (f"https://doi.org/{doi}" if doi else "")),
            "citations": int(it.get("is-referenced-by-count") or 0), "source": "crossref",
        })
    return {"source": "crossref", "total": total, "papers": papers, "raw": data}


def search_semantic_scholar(query: str, fetch: Fetch, year_from: str = "", limit: int = 25) -> dict:
    params = {
        "query": query,
        "limit": str(min(limit, 100)),
        "fields": "paperId,title,year,authors,venue,citationCount,externalIds,openAccessPdf,url",
    }
    if year_from and year_from.strip().isdigit():
        params["year"] = f"{year_from.strip()}-"
    headers = {"Accept": "application/json"}
    api_key = rosconfig.get("s2_api_key")
    if api_key:
        headers["x-api-key"] = api_key
    url = "https://api.semanticscholar.org/graph/v1/paper/search?" + urllib.parse.urlencode(params)
    status, body = fetch(url, headers)
    if status != 200:
        raise RuntimeError(f"Semantic Scholar returned HTTP {status}; nothing logged")
    data = _parse_json_safe(body, "Semantic Scholar")
    items = data.get("data") or []
    total = int(data.get("total") or len(items))
    papers: List[Dict[str, object]] = []
    for it in items:
        if not isinstance(it, dict):
            continue
        ext = it.get("externalIds") or {}
        doi = rosrefs.norm_doi(str(ext.get("DOI") or "")) if ext.get("DOI") else ""
        if not doi and ext.get("ArXiv"):
            doi = f"10.48550/arxiv.{str(ext['ArXiv']).strip().lower()}"
        authors = ", ".join(
            str(a.get("name") or "").strip() for a in (it.get("authors") or [])[:5] if isinstance(a, dict) and a.get("name")
        )
        papers.append({
            "title": _clean_text(it.get("title") or ""), "doi": doi,
            "year": str(it.get("year") or ""), "authors": authors,
            "venue": _clean_text(it.get("venue") or ""),
            "url": str(it.get("url") or ""), "citations": int(it.get("citationCount") or 0),
            "source": "semantic_scholar",
        })
    return {"source": "semantic_scholar", "total": total, "papers": papers, "raw": data}


def search_arxiv(query: str, fetch: Fetch, year_from: str = "", limit: int = 25) -> dict:
    params = {"search_query": f"all:{query}", "start": "0", "max_results": str(limit)}
    url = "https://export.arxiv.org/api/query?" + urllib.parse.urlencode(params)
    status, body = fetch(url, {"Accept": "application/atom+xml, application/xml"})
    if status != 200:
        raise RuntimeError(f"arXiv returned HTTP {status}; nothing logged")
    if _looks_like_html(body) or "<feed" not in body[:600].lower():
        raise RuntimeError("arXiv returned a non-Atom HTTP 200 response (rate limit or error page); nothing logged")
    try:
        root_el = ET.fromstring(body)
    except ET.ParseError as exc:
        raise RuntimeError(f"arXiv returned malformed Atom XML ({exc}); nothing logged") from exc
    total_el = root_el.find("opensearch:totalResults", _ARXIV_NS)
    total = int(total_el.text.strip()) if (total_el is not None and (total_el.text or "").strip().isdigit()) else 0
    min_year = int(year_from.strip()) if (year_from and year_from.strip().isdigit()) else None
    papers: List[Dict[str, object]] = []
    for entry in root_el.findall("atom:entry", _ARXIV_NS):
        entry_id = _clean_text(entry.findtext("atom:id", "", _ARXIV_NS))
        title = _clean_text(entry.findtext("atom:title", "", _ARXIV_NS))
        pub = _clean_text(entry.findtext("atom:published", "", _ARXIV_NS))
        yr = _year_int(pub)
        if min_year is not None and yr is not None and yr < min_year:
            continue
        m_id = re.search(r"/abs/([0-9]{4}\.[0-9]{4,5}|[a-z-]+/[0-9]{7})", entry_id, re.I)
        doi = f"10.48550/arxiv.{m_id.group(1).lower()}" if m_id else ""
        authors = ", ".join(
            _clean_text(a.findtext("atom:name", "", _ARXIV_NS))
            for a in entry.findall("atom:author", _ARXIV_NS)[:5]
        )
        papers.append({
            "title": title, "doi": doi, "year": str(yr or ""), "authors": authors,
            "venue": "arXiv", "url": entry_id, "citations": 0, "source": "arxiv",
        })
    if min_year is not None:
        total = len(papers)
    return {"source": "arxiv", "total": total or len(papers), "papers": papers}


def search_pubmed(query: str, fetch: Fetch, year_from: str = "", limit: int = 25) -> dict:
    params = {"db": "pubmed", "term": query, "retmax": str(limit), "retmode": "json"}
    if year_from and year_from.strip().isdigit():
        params["mindate"] = year_from.strip()
        params["datetype"] = "pdat"
    esearch_url = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?" + urllib.parse.urlencode(params)
    status, body = fetch(esearch_url, {"Accept": "application/json"})
    if status != 200:
        raise RuntimeError(f"PubMed esearch returned HTTP {status}; nothing logged")
    es_data = _parse_json_safe(body, "PubMed esearch")
    es_res = es_data.get("esearchresult") or {}
    pmids = [str(p) for p in (es_res.get("idlist") or [])]
    total = int(es_res.get("count") or len(pmids))
    papers: List[Dict[str, object]] = []
    raw_summary: dict = {}
    if pmids:
        sum_url = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?" + urllib.parse.urlencode({
            "db": "pubmed", "id": ",".join(pmids), "retmode": "json",
        })
        s2, b2 = fetch(sum_url, {"Accept": "application/json"})
        if s2 != 200:
            raise RuntimeError(f"PubMed esummary returned HTTP {s2}; nothing logged")
        raw_summary = _parse_json_safe(b2, "PubMed esummary")
        res_map = raw_summary.get("result") or {}
        for pmid in pmids:
            rec = res_map.get(pmid)
            if not isinstance(rec, dict):
                continue
            doi = ""
            for aid in rec.get("articleids") or []:
                if isinstance(aid, dict) and aid.get("idtype") == "doi" and aid.get("value"):
                    doi = rosrefs.norm_doi(str(aid["value"]))
                    break
            authors = ", ".join(
                str(a.get("name") or "").strip() for a in (rec.get("authors") or [])[:5] if isinstance(a, dict)
            )
            yr = _year_int(rec.get("pubdate"))
            papers.append({
                "title": _clean_text(rec.get("title") or "").rstrip("."), "doi": doi,
                "year": str(yr or ""), "authors": authors,
                "venue": _clean_text(rec.get("fulljournalname") or rec.get("source") or ""),
                "url": f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/", "citations": 0, "source": "pubmed",
            })
    return {"source": "pubmed", "total": total, "papers": papers, "esearch": es_data, "esummary": raw_summary}


def search_europe_pmc(query: str, fetch: Fetch, year_from: str = "", limit: int = 25) -> dict:
    q = f"({query}) AND PUB_YEAR:[{year_from.strip()} TO 9999]" if (year_from and year_from.strip().isdigit()) else query
    params = {"query": q, "format": "json", "pageSize": str(limit), "resultType": "lite"}
    url = "https://www.ebi.ac.uk/europepmc/webservices/rest/search?" + urllib.parse.urlencode(params)
    status, body = fetch(url, {"Accept": "application/json"})
    if status != 200:
        raise RuntimeError(f"Europe PMC returned HTTP {status}; nothing logged")
    data = _parse_json_safe(body, "Europe PMC")
    total = int(data.get("hitCount") or 0)
    hits = (data.get("resultList") or {}).get("result") or []
    papers: List[Dict[str, object]] = []
    for it in hits:
        if not isinstance(it, dict):
            continue
        doi = rosrefs.norm_doi(str(it.get("doi") or "")) if it.get("doi") else ""
        pmid = str(it.get("pmid") or "")
        url_rec = f"https://doi.org/{doi}" if doi else (f"https://europepmc.org/article/MED/{pmid}" if pmid else "")
        papers.append({
            "title": _clean_text(it.get("title") or "").rstrip("."), "doi": doi,
            "year": str(it.get("pubYear") or ""), "authors": _clean_text(it.get("authorString") or ""),
            "venue": _clean_text(it.get("journalTitle") or ""), "url": url_rec,
            "citations": int(it.get("citedByCount") or 0), "source": "europe_pmc",
        })
    return {"source": "europe_pmc", "total": total or len(papers), "papers": papers, "raw": data}


def search_dblp(query: str, fetch: Fetch, year_from: str = "", limit: int = 25) -> dict:
    """Query DBLP with automatic dual-host failover and HTML-as-200 error detection."""
    params = {"q": query, "format": "json", "h": str(limit)}
    qs = urllib.parse.urlencode(params)
    last_err = "DBLP unreachable"
    data: Optional[dict] = None
    used_host = ""
    for base in DBLP_HOSTS:
        status, body = fetch(f"{base}?{qs}", {"Accept": "application/json"})
        if status != 200:
            last_err = f"{base} returned HTTP {status}"
            continue
        if _looks_like_html(body):
            last_err = f"{base} returned HTML error page with HTTP 200"
            continue
        try:
            parsed = json.loads(body)
        except ValueError as exc:
            last_err = f"{base} returned malformed JSON ({exc})"
            continue
        if isinstance(parsed, dict) and "result" in parsed:
            data = parsed
            used_host = base
            break
        last_err = f"{base} missing expected result payload"
    if data is None:
        raise RuntimeError(f"DBLP search failed across all hosts ({last_err}); nothing logged")
    hits_obj = (data.get("result") or {}).get("hits") or {}
    total = int(hits_obj.get("@total") or 0)
    raw_hits = hits_obj.get("hit") or []
    if isinstance(raw_hits, dict):
        raw_hits = [raw_hits]
    min_year = int(year_from.strip()) if (year_from and year_from.strip().isdigit()) else None
    papers: List[Dict[str, object]] = []
    for h in raw_hits:
        info = (h.get("info") or {}) if isinstance(h, dict) else {}
        yr = _year_int(info.get("year"))
        if min_year is not None and yr is not None and yr < min_year:
            continue
        doi = rosrefs.norm_doi(str(info.get("doi") or "")) if info.get("doi") else ""
        auth_obj = (info.get("authors") or {}).get("author") or []
        if isinstance(auth_obj, dict):
            auth_obj = [auth_obj]
        elif isinstance(auth_obj, str):
            auth_obj = [{"text": auth_obj}]
        authors = ", ".join(
            _clean_text(a.get("text") if isinstance(a, dict) else a) for a in auth_obj[:5]
        )
        papers.append({
            "title": _clean_text(info.get("title") or "").rstrip("."), "doi": doi,
            "year": str(yr or ""), "authors": authors,
            "venue": _clean_text(info.get("venue") or ""),
            "url": str(info.get("ee") or info.get("url") or ""), "citations": 0, "source": "dblp",
        })
    if min_year is not None:
        total = len(papers)
    return {"source": "dblp", "host": used_host, "total": total or len(papers), "papers": papers, "raw": data}


def search_hal(query: str, fetch: Fetch, year_from: str = "", limit: int = 25) -> dict:
    """Search HAL (Hyper Articles en Ligne) legal open-access archive (no API key needed)."""
    q = f"({query}) AND producedDateY_i:[{year_from.strip()} TO *]" if (year_from and year_from.strip().isdigit()) else query
    params = {
        "q": q,
        "wt": "json",
        "rows": str(min(limit, 100)),
        "fl": "docid,title_s,doiId_s,authFullName_s,producedDateY_i,journalTitle_s,uri_s,fileMain_s",
    }
    url = "https://api.archives-ouvertes.fr/search/?" + urllib.parse.urlencode(params)
    status, body = fetch(url, {"Accept": "application/json"})
    if status != 200:
        raise RuntimeError(f"HAL returned HTTP {status}; nothing logged")
    data = _parse_json_safe(body, "HAL")
    resp = data.get("response") or {}
    docs = resp.get("docs") or []
    total = int(resp.get("numFound") or len(docs))
    papers: List[Dict[str, object]] = []
    for d in docs:
        if not isinstance(d, dict):
            continue
        raw_t = d.get("title_s") or [""]
        title = _clean_text(raw_t[0] if isinstance(raw_t, list) and raw_t else raw_t)
        doi = rosrefs.norm_doi(str(d.get("doiId_s") or "")) if d.get("doiId_s") else ""
        auth_raw = d.get("authFullName_s") or []
        if isinstance(auth_raw, str):
            auth_raw = [auth_raw]
        authors = ", ".join(_clean_text(a) for a in auth_raw[:5] if a)
        papers.append({
            "title": title,
            "doi": doi,
            "year": str(d.get("producedDateY_i") or ""),
            "authors": authors,
            "venue": _clean_text(d.get("journalTitle_s") or "HAL"),
            "url": str(d.get("uri_s") or d.get("fileMain_s") or ""),
            "pdf_url": str(d.get("fileMain_s") or ""),
            "citations": 0,
            "source": "hal",
        })
    return {"source": "hal", "total": total, "papers": papers, "raw": data}


def search_core(query: str, fetch: Fetch, year_from: str = "", limit: int = 25) -> dict:
    """Search CORE legal open-access aggregator (requires configured core_api_key)."""
    api_key = rosconfig.get("core_api_key")
    if not api_key:
        raise RuntimeError(
            "CORE search requires a free API key; set it via `rosctl config set core_api_key <KEY>` "
            "or CORE_API_KEY env var; nothing logged"
        )
    q = f"({query}) AND yearPublished>={year_from.strip()}" if (year_from and year_from.strip().isdigit()) else query
    url = "https://api.core.ac.uk/v3/search/works?" + urllib.parse.urlencode({"q": q, "limit": str(min(limit, 50))})
    status, body = fetch(url, {"Accept": "application/json", "Authorization": f"Bearer {api_key}"})
    if status != 200:
        raise RuntimeError(f"CORE returned HTTP {status}; nothing logged")
    data = _parse_json_safe(body, "CORE")
    items = data.get("results") or []
    total = int(data.get("totalHits") or len(items))
    papers: List[Dict[str, object]] = []
    for it in items:
        if not isinstance(it, dict):
            continue
        doi = rosrefs.norm_doi(str(it.get("doi") or "")) if it.get("doi") else ""
        auth_raw = it.get("authors") or []
        authors = ", ".join(
            _clean_text(a.get("name") if isinstance(a, dict) else a) for a in auth_raw[:5] if a
        )
        journals = it.get("journals") or []
        venue = ""
        if isinstance(journals, list) and journals and isinstance(journals[0], dict):
            venue = _clean_text(journals[0].get("title") or "")
        papers.append({
            "title": _clean_text(it.get("title") or ""),
            "doi": doi,
            "year": str(it.get("yearPublished") or ""),
            "authors": authors,
            "venue": venue or _clean_text(it.get("publisher") or "CORE"),
            "url": str(it.get("downloadUrl") or (f"https://doi.org/{doi}" if doi else "")),
            "pdf_url": str(it.get("downloadUrl") or ""),
            "citations": int(it.get("citationCount") or 0),
            "source": "core",
        })
    return {"source": "core", "total": total, "papers": papers, "raw": data}


PROVIDERS: Dict[str, Callable[[str, Fetch, str, int], dict]] = {
    "crossref": search_crossref,
    "semantic_scholar": search_semantic_scholar,
    "arxiv": search_arxiv,
    "pubmed": search_pubmed,
    "europe_pmc": search_europe_pmc,
    "dblp": search_dblp,
    "hal": search_hal,
    "core": search_core,
}
