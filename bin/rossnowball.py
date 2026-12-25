"""First-class forward and backward citation-graph snowballing for `rosctl snowball`.

Traverses OpenAlex (`referenced_works` backward, `cites:<id>` forward) with automatic
Semantic Scholar Graph v1 fallback when OpenAlex returns no edges. Supports multiple seeds
(DOIs or `@citekey` entries from `refs/refs.bib`), deduplicates across runs while tracking
co-citation frequency (`seed_hits`), annotates whether each candidate is already in
`refs/refs.bib` or `ledgers/SCREENING_LOG.csv`, preserves raw JSON under
`literature/search_raw/`, and appends an audit row (`purpose=snowball`) to
`ledgers/SEARCH_LOG.csv`.

Stdlib only. Python >= 3.9.
"""
from __future__ import annotations

import csv
import json
import re
import time
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Dict, List, Optional, Set, Tuple

import rosio
import rosbase
import rosauto
import rosconfig
import rosrefs

Fetch = Callable[[str, Dict[str, str]], Tuple[int, str]]

SNOWBALL_LEDGER = Path("ledgers/SNOWBALL_CANDIDATES.csv")
SNOWBALL_HEADER = [
    "candidate_id", "title", "doi", "year", "venue", "citations", "directions",
    "seed_hits", "seed_sources", "in_refs_bib", "screening_decision", "source_api", "url",
]
VALID_DIRECTIONS = ("both", "citing", "references")
_OA_SELECT = "id,doi,display_name,publication_year,cited_by_count,primary_location,referenced_works"


def _bib_maps(root: Path) -> Tuple[Dict[str, str], set]:
    """Return (citekey -> norm_doi, set of all norm_dois in refs/refs.bib)."""
    path = root / "refs/refs.bib"
    if not path.is_file():
        return {}, set()
    raw = path.read_text(encoding="utf-8", errors="replace")
    key_to_doi: Dict[str, str] = {}
    dois: set = set()
    for m in re.finditer(r"@(\w+)\s*\{\s*([^,\s]+)\s*,(.*?)(?=\n@\w+\s*\{|\Z)", raw, re.S):
        key = m.group(2).strip()
        doi = rosrefs.norm_doi(rosrefs.bib_fields(m.group(3)).get("doi", ""))
        if doi:
            key_to_doi[key] = doi
            dois.add(doi)
    return key_to_doi, dois


def _screening_map(root: Path) -> Dict[str, str]:
    path = root / "ledgers/SCREENING_LOG.csv"
    if not path.is_file():
        return {}
    out: Dict[str, str] = {}
    with rosio.open_csv(path) as fh:
        for row in csv.DictReader(fh):
            doi = rosrefs.norm_doi(row.get("doi") or "")
            if doi:
                out[doi] = (row.get("decision") or "").strip()
    return out


def resolve_seed_doi(root: Path, seed: str) -> str:
    """Accept a DOI, doi.org URL, or `@citekey`/citekey from refs/refs.bib."""
    s = seed.strip()
    if s.startswith("@"):
        s = s[1:]
    key_to_doi, _ = _bib_maps(root)
    if s in key_to_doi:
        return key_to_doi[s]
    doi = rosrefs.norm_doi(s)
    if re.match(r"^10\.\d{4,9}/\S+$", doi):
        return doi
    raise ValueError(f"seed '{seed}' is neither a valid DOI nor a citekey with a DOI in refs/refs.bib")


def _oa_work_record(w: dict, direction: str) -> Optional[Dict[str, object]]:
    if not isinstance(w, dict):
        return None
    title = " ".join(str(w.get("display_name") or w.get("title") or "").split())
    doi = rosrefs.norm_doi(str(w.get("doi") or "")) if w.get("doi") else ""
    oa_id = str(w.get("id") or "")
    if not title and not doi and not oa_id:
        return None
    loc = w.get("primary_location") or {}
    src = (loc.get("source") or {}) if isinstance(loc, dict) else {}
    return {
        "title": title or "(untitled work)",
        "doi": doi,
        "year": str(w.get("publication_year") or ""),
        "venue": " ".join(str(src.get("display_name") or "").split()),
        "citations": int(w.get("cited_by_count") or 0),
        "direction": direction,
        "source_api": "openalex",
        "url": f"https://doi.org/{doi}" if doi else oa_id,
    }


def _fetch_json(url: str, fetch: Fetch, headers: Optional[Dict[str, str]] = None) -> Tuple[int, Optional[dict]]:
    status, body = fetch(url, {"Accept": "application/json", **(headers or {})})
    if status != 200:
        return status, None
    try:
        data = json.loads(body)
        return status, data if isinstance(data, dict) else None
    except ValueError:
        return status, None


def _oa_snowball(doi: str, direction: str, limit: int, fetch: Fetch) -> Tuple[List[Dict[str, object]], dict]:
    seed_url = f"https://api.openalex.org/works/doi:{urllib.parse.quote(doi)}?select={_OA_SELECT}"
    status, seed_obj = _fetch_json(seed_url, fetch)
    if status != 200 or not seed_obj:
        return [], {"seed_status": status}
    oa_id = str(seed_obj.get("id") or "").rsplit("/", 1)[-1]
    records: List[Dict[str, object]] = []
    cut: List[Tuple[int, str, str]] = []  # (fetched, there are, direction): a list that was not read to its end
    raw: dict = {"seed": seed_obj, "citing": [], "references": [], "cut": cut}

    if direction in ("both", "citing") and oa_id:
        total, page = int(seed_obj.get("cited_by_count") or 0), 1
        while len(raw["citing"]) < limit:
            query = {"filter": f"cites:{oa_id}", "per-page": str(min(limit, 100)), "select": _OA_SELECT}
            if page > 1:
                query["page"] = str(page)
            cs, cdata = _fetch_json("https://api.openalex.org/works?" + urllib.parse.urlencode(query), fetch)
            batch = (cdata or {}).get("results") or []
            if cs != 200 or not batch:
                break
            total = int((cdata.get("meta") or {}).get("count") or 0)
            raw["citing"].extend(batch[:limit - len(raw["citing"])])
            if len(batch) < int(query["per-page"]):
                break
            page += 1
        for w in raw["citing"]:
            rec = _oa_work_record(w, "citing")
            if rec:
                records.append(rec)
        if len(raw["citing"]) < total:
            cut.append((len(raw["citing"]), str(total), "citing"))

    if direction in ("both", "references"):
        all_refs = [str(u).rsplit("/", 1)[-1] for u in (seed_obj.get("referenced_works") or []) if u]
        ref_ids, asked = all_refs[:limit], 0
        for i in range(0, len(ref_ids), 25):
            chunk = ref_ids[i:i + 25]
            r_url = (
                "https://api.openalex.org/works?"
                + urllib.parse.urlencode({"filter": "openalex:" + "|".join(chunk), "per-page": "25", "select": _OA_SELECT})
            )
            rs, rdata = _fetch_json(r_url, fetch)
            if rs == 200 and rdata:
                asked += len(chunk)
                batch = rdata.get("results") or []
                raw["references"].extend(batch)
                for w in batch:
                    rec = _oa_work_record(w, "references")
                    if rec:
                        records.append(rec)
        if asked < len(all_refs):
            cut.append((asked, str(len(all_refs)), "references"))
    return records, raw


def _s2_snowball(doi: str, direction: str, limit: int, fetch: Fetch) -> Tuple[List[Dict[str, object]], dict]:
    headers: Dict[str, str] = {}
    api_key = rosconfig.get("s2_api_key")
    if api_key:
        headers["x-api-key"] = api_key
    fields = "title,year,venue,citationCount,externalIds,url"
    records: List[Dict[str, object]] = []
    cut: List[Tuple[int, str, str]] = []
    raw: dict = {"cut": cut}
    edges = []
    if direction in ("both", "citing"):
        edges.append(("citations", "citingPaper", "citing"))
    if direction in ("both", "references"):
        edges.append(("references", "citedPaper", "references"))
    for endpoint, key_name, dir_label in edges:
        url = (
            f"https://api.semanticscholar.org/graph/v1/paper/DOI:{urllib.parse.quote(doi)}/{endpoint}"
            f"?fields={urllib.parse.quote(fields)}&limit={min(limit, 1000)}"
        )
        st, data = _fetch_json(url, fetch, headers)
        if st != 200 or not data:
            cut.append((0, "an unknown number", dir_label))
            continue
        items = data.get("data") or []
        if data.get("next"):
            cut.append((len(items), "more", dir_label))
        raw[endpoint] = items
        for row in items:
            paper = (row.get(key_name) or {}) if isinstance(row, dict) else {}
            if not isinstance(paper, dict):
                continue
            ext = paper.get("externalIds") or {}
            cdoi = rosrefs.norm_doi(str(ext.get("DOI") or "")) if ext.get("DOI") else ""
            title = " ".join(str(paper.get("title") or "").split())
            if not title and not cdoi:
                continue
            records.append({
                "title": title or "(untitled work)",
                "doi": cdoi,
                "year": str(paper.get("year") or ""),
                "venue": " ".join(str(paper.get("venue") or "").split()),
                "citations": int(paper.get("citationCount") or 0),
                "direction": dir_label,
                "source_api": "semantic_scholar",
                "url": f"https://doi.org/{cdoi}" if cdoi else str(paper.get("url") or ""),
            })
    return records, raw


def _dedup_key(rec: Dict[str, object]) -> str:
    doi = str(rec.get("doi") or "").strip().lower()
    if doi:
        return f"doi:{doi}"
    title = rosrefs.norm_title(str(rec.get("title") or ""))
    year = str(rec.get("year") or "").strip()
    return f"title:{title}:{year}"


def _load_existing(root: Path) -> Dict[str, Dict[str, object]]:
    path = root / SNOWBALL_LEDGER
    if not path.is_file():
        return {}
    out: Dict[str, Dict[str, object]] = {}
    with rosio.open_csv(path) as fh:
        for row in csv.DictReader(fh):
            rec: Dict[str, object] = {
                "candidate_id": row.get("candidate_id") or "",
                "title": row.get("title") or "",
                "doi": rosrefs.norm_doi(row.get("doi") or ""),
                "year": row.get("year") or "",
                "venue": row.get("venue") or "",
                "citations": int(row.get("citations") or 0) if str(row.get("citations") or "").isdigit() else 0,
                "directions": {d for d in (row.get("directions") or "").split(";") if d},
                "seed_sources": {s for s in (row.get("seed_sources") or "").split(";") if s},
                "source_api": row.get("source_api") or "openalex",
                "url": row.get("url") or "",
            }
            out[_dedup_key(rec)] = rec
    return out


CUT = re.compile(r"(\d+) of ([\w ]+?) (citing|references) of (\S+?)(?=; |$)")


def still_cut(log: List[Dict[str, str]]) -> List[str]:
    """Citation lists the newest run over that paper did not read to their end (from the notes of SEARCH_LOG)."""
    open_: Dict[Tuple[str, str], str] = {}
    for row in log:
        m = re.match(r"snowball\((\w+)\): (.*)", row.get("query") or "")
        if not m:
            continue
        for seed in m.group(2).split("; "):
            for way in ("citing", "references") if m.group(1) == "both" else (m.group(1),):
                open_.pop((seed, way), None)
        for got, total, way, seed in CUT.findall(row.get("notes") or ""):
            open_[(seed, way)] = f"{got} of {total} {way} of {seed}"
    return list(open_.values())


def snowball_seeds(
    root: Path,
    seeds: List[str],
    direction: str = "both",
    limit: int = 25,
    fetch: Fetch = rosrefs.http_fetch,
    pause_s: float = 0.0,
) -> Dict[str, object]:
    """Run snowballing over one or more seeds, merge into SNOWBALL_CANDIDATES.csv, and log to SEARCH_LOG.csv."""
    if direction not in VALID_DIRECTIONS:
        raise ValueError(f"direction must be one of {', '.join(VALID_DIRECTIONS)}")
    if not seeds:
        raise ValueError("at least one seed DOI or @citekey is required")
    resolved_seeds = [resolve_seed_doi(root, s) for s in seeds]
    _, bib_dois = _bib_maps(root)
    screen_map = _screening_map(root)
    merged = _load_existing(root)

    all_raw: Dict[str, object] = {"direction": direction, "seeds": resolved_seeds, "results": {}}
    new_hits = 0
    total_fetched = 0
    max_sb = 0
    for r in merged.values():
        m_sb = re.fullmatch(r"SB(\d+)", str(r.get("candidate_id") or "").strip())
        if m_sb:
            max_sb = max(max_sb, int(m_sb.group(1)))
    any_ok = False
    used: Set[str] = set()
    cuts: List[str] = []
    for idx, sdoi in enumerate(resolved_seeds):
        if idx > 0 and pause_s > 0:
            time.sleep(pause_s)
        recs, oa_raw = _oa_snowball(sdoi, direction, limit, fetch)
        s2_raw: dict = {}
        if not recs:
            recs, s2_raw = _s2_snowball(sdoi, direction, limit, fetch)
        if recs or oa_raw.get("seed"):
            any_ok = True
            from_s2 = bool(recs) and any(k in s2_raw for k in ("citations", "references"))
            used.add("semantic_scholar" if from_s2 else "openalex")
            cuts += [f"{got} of {total} {way} of {sdoi}" for got, total, way in (s2_raw if from_s2 else oa_raw).get("cut", [])]
        all_raw["results"][sdoi] = {"openalex": oa_raw, "semantic_scholar": s2_raw}
        total_fetched += len(recs)
        for rec in recs:
            if rec.get("doi") == sdoi:
                continue  # never emit the seed paper as its own snowball candidate
            dk = _dedup_key(rec)
            if dk in merged:
                cur = merged[dk]
                cur["directions"].add(str(rec["direction"]))  # type: ignore[union-attr]
                cur["seed_sources"].add(sdoi)  # type: ignore[union-attr]
                cur["citations"] = max(int(cur["citations"]), int(rec["citations"]))
                if not cur.get("venue") and rec.get("venue"):
                    cur["venue"] = rec["venue"]
            else:
                new_hits += 1
                max_sb += 1
                merged[dk] = {
                    "candidate_id": f"SB{max_sb:04d}",
                    "title": rec["title"],
                    "doi": rec["doi"],
                    "year": rec["year"],
                    "venue": rec["venue"],
                    "citations": rec["citations"],
                    "directions": {str(rec["direction"])},
                    "seed_sources": {sdoi},
                    "source_api": rec["source_api"],
                    "url": rec["url"],
                }

    if not any_ok:
        raise RuntimeError(
            f"snowball failed for all seed(s) ({', '.join(resolved_seeds)}) across OpenAlex and Semantic Scholar; nothing logged"
        )

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
    raw_path = root / "literature/search_raw" / f"{stamp}_snowball_{rosauto.slug('_'.join(resolved_seeds))}.json"
    raw_path.parent.mkdir(parents=True, exist_ok=True)
    # Emit canonical `papers` list so `rosctl screen import` ingests snowball results cleanly too
    ranked = sorted(
        merged.values(),
        key=lambda r: (-len(r["seed_sources"]), -int(r["citations"]), str(r["title"]).lower()),  # type: ignore[arg-type]
    )
    all_raw["total"] = total_fetched
    all_raw["papers"] = [
        {"title": r["title"], "doi": r["doi"], "year": r["year"], "venue": r["venue"],
         "citations": r["citations"], "url": r["url"], "source": f"snowball:{r['source_api']}"}
        for r in ranked
    ]
    rosio.atomic_write_text(raw_path, json.dumps(all_raw, indent=1))

    ledger_path = root / SNOWBALL_LEDGER
    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    with rosbase.atomic_open(ledger_path) as fh:
        w = csv.DictWriter(fh, fieldnames=SNOWBALL_HEADER, lineterminator="\n")
        w.writeheader()
        for r in ranked:
            doi = str(r["doi"])
            w.writerow({
                "candidate_id": r["candidate_id"],
                "title": r["title"],
                "doi": doi,
                "year": r["year"],
                "venue": r["venue"],
                "citations": str(r["citations"]),
                "directions": ";".join(sorted(r["directions"])),  # type: ignore[arg-type]
                "seed_hits": str(len(r["seed_sources"])),  # type: ignore[arg-type]
                "seed_sources": ";".join(sorted(r["seed_sources"])),  # type: ignore[arg-type]
                "in_refs_bib": "yes" if (doi and doi in bib_dois) else "no",
                "screening_decision": screen_map.get(doi, ""),
                "source_api": r["source_api"],
                "url": r["url"],
            })

    rosauto.append_row(
        root / "ledgers/SEARCH_LOG.csv",
        rosauto.SEARCH_HEADER,
        {
            "date": rosauto.today(),
            "source": "+".join(sorted(used)) + "_snowball",
            "query": f"snowball({direction}): " + "; ".join(resolved_seeds),
            "filters": f"limit={limit}",
            "purpose": "snowball",
            "hits": str(total_fetched),
            "screened": "",
            "included": "",
            "raw_output": raw_path.relative_to(root).as_posix(),
            "notes": "; ".join([f"new_candidates={new_hits}", f"total_unique={len(ranked)}", *cuts]),
        },
    )
    return {
        "seeds": resolved_seeds,
        "direction": direction,
        "fetched": total_fetched,
        "cut": cuts,
        "new_candidates": new_hits,
        "total_unique": len(ranked),
        "raw_output": raw_path.relative_to(root).as_posix(),
        "ledger": SNOWBALL_LEDGER.as_posix(),
    }
