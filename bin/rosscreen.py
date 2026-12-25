"""Structured literature screening ledger and exact PRISMA 2020 integrity gate [C133, E151].

Eliminates undocumented exclusions and fabricated PRISMA counts:
- Imports candidates deterministically from `literature/search_raw/*.json` and
  `ledgers/SNOWBALL_CANDIDATES.csv` with a DOI + title-compatibility dedup guard
  (two records sharing a supplement/erratum DOI with dissimilar titles are NEVER silently merged).
- Requires an explicit `exclusion_reason` on every `exclude` row and validates controlled
  `decision`, `stage_screened`, and `evidence_tier` vocabularies.
- Computes exact PRISMA 2020 arithmetic directly from `ledgers/SCREENING_LOG.csv`
  (`identified - duplicates = screened = included + excluded + pending`) and verifies
  `literature/PRISMA_FLOW.md` against the ledger SHA-256 and counts.

Stdlib only. Python >= 3.9.
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
import urllib.parse
from collections import Counter
from pathlib import Path
from typing import Dict, List, Tuple

import rosauto
import rosio
from rosbase import Report, atomic_open, now_utc, read_csv, read_text, sha256_file
import rosrefs
from roschecks import parse_bib

SCREENING_LEDGER = Path("ledgers/SCREENING_LOG.csv")
PRISMA_DOC = Path("literature/PRISMA_FLOW.md")
SCREENING_HEADER = [
    "record_id", "title", "doi", "year", "source", "stage_screened",
    "decision", "exclusion_reason", "evidence_tier", "notes",
]
VALID_DECISIONS = {"pending", "include", "exclude", "duplicate"}
VALID_STAGES = {"title_abstract", "full_text", "dedup"}
VALID_TIERS = {"", "primary_empirical", "systematic_review", "methods_theory", "preprint", "grey_regional", "other"}
DOI_TITLE_COMPAT_MIN = 0.55


def _write_rows(path: Path, rows: List[Dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with atomic_open(path) as fh:
        w = csv.DictWriter(fh, fieldnames=SCREENING_HEADER, lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({col: (r.get(col) or "").strip() for col in SCREENING_HEADER})


def init_screening(root: Path) -> Path:
    path = root / SCREENING_LEDGER
    if not path.is_file():
        _write_rows(path, [])
    return path


def _extract_raw_papers(data: object, fallback_source: str) -> List[Dict[str, str]]:
    if not isinstance(data, dict):
        return []
    out: List[Dict[str, str]] = []
    if isinstance(data.get("papers"), list):
        for p in data["papers"]:
            if not isinstance(p, dict):
                continue
            title = " ".join(str(p.get("title") or "").split())
            doi = rosrefs.norm_doi(str(p.get("doi") or "")) if p.get("doi") else ""
            if title or doi:
                out.append({
                    "title": title, "doi": doi,
                    "year": str(p.get("year") or ""),
                    "source": str(p.get("source") or fallback_source),
                })
        return out
    if isinstance(data.get("results"), list):
        for w in data["results"]:
            if not isinstance(w, dict):
                continue
            title = " ".join(str(w.get("display_name") or w.get("title") or "").split())
            doi = rosrefs.norm_doi(str(w.get("doi") or "")) if w.get("doi") else ""
            if title or doi:
                out.append({
                    "title": title, "doi": doi,
                    "year": str(w.get("publication_year") or w.get("year") or ""),
                    "source": fallback_source,
                })
    return out


def raw_papers(path: Path, source: str) -> List[Dict[str, str]]:
    """The title, DOI and year of every record in one saved search answer."""
    return _extract_raw_papers(json.loads(read_text(path)), source)


def _is_duplicate(cand: Dict[str, str], existing: List[Dict[str, str]]) -> Tuple[bool, str, str]:
    """Return (is_dup, matched_record_id, note) using DOI + title-compatibility guard."""
    c_doi = rosrefs.norm_doi(cand.get("doi") or "")
    c_title = cand.get("title") or ""
    c_norm = rosrefs.norm_title(c_title)
    c_year = (cand.get("year") or "").strip()
    mismatch_note = ""
    for row in existing:
        if row.get("decision") == "duplicate":
            continue
        rid = row.get("record_id") or ""
        r_doi = rosrefs.norm_doi(row.get("doi") or "")
        r_title = row.get("title") or ""
        if c_doi and r_doi and c_doi == r_doi:
            if c_title and r_title:
                sim = rosrefs.title_similarity(c_title, r_title)
                if sim < DOI_TITLE_COMPAT_MIN:
                    if not mismatch_note:
                        mismatch_note = f"shared DOI with {rid} but dissimilar title (sim={sim:.2f}; kept separate)"
                    continue
            return True, rid, f"duplicate DOI of {rid}"
        if c_norm and r_title:
            r_norm = rosrefs.norm_title(r_title)
            if c_norm == r_norm:
                r_year = (row.get("year") or "").strip()
                if not (c_year.isdigit() and r_year.isdigit()) or abs(int(c_year) - int(r_year)) <= 1:
                    return True, rid, f"duplicate title+year of {rid}"
    return False, "", mismatch_note


def import_candidates(root: Path) -> Dict[str, int]:
    """Import raw search outputs and snowball candidates into SCREENING_LOG.csv with guarded dedup."""
    path = init_screening(root)
    rows = read_csv(path)
    raw_dir = root / "literature/search_raw"
    incoming: List[Dict[str, str]] = []
    if raw_dir.is_dir():
        for jf in sorted(raw_dir.glob("*.json")):
            try:
                data = json.loads(jf.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            src_name = str(data.get("source") or jf.stem) if isinstance(data, dict) else jf.stem
            incoming.extend(_extract_raw_papers(data, src_name))
    sb_path = root / "ledgers/SNOWBALL_CANDIDATES.csv"
    if sb_path.is_file():
        for r in read_csv(sb_path):
            incoming.append({
                "title": r.get("title") or "",
                "doi": rosrefs.norm_doi(r.get("doi") or ""),
                "year": r.get("year") or "",
                "source": f"snowball:{r.get('source_api') or 'openalex'}",
            })

    added_unique = added_dup = again = 0
    # A record that two searches returned stands twice in the ledger (PRISMA counts both), yet a second import adds nothing:
    # each one is skipped only as often as it is already there.
    logged = Counter(
        (rosrefs.norm_doi(r.get("doi") or ""), rosrefs.norm_title(r.get("title") or ""), (r.get("source") or "").strip())
        for r in rows
    )
    seen: Counter = Counter()
    max_id = 0
    for r in rows:
        m_id = re.fullmatch(r"R(\d+)", (r.get("record_id") or "").strip())
        if m_id:
            max_id = max(max_id, int(m_id.group(1)))
    # Only rows that share the candidate's DOI or normalised title can be duplicates, so index them once (O(N))
    # instead of re-normalising every existing row for every candidate (O(N^2)); order of rows is preserved.
    by_key: Dict[str, List[int]] = {}

    def index(i: int, row: Dict[str, str]) -> None:
        for k in (f"doi:{rosrefs.norm_doi(row.get('doi') or '')}", f"title:{rosrefs.norm_title(row.get('title') or '')}"):
            if not k.endswith(":"):
                by_key.setdefault(k, []).append(i)

    for i, r in enumerate(rows):
        index(i, r)
    for cand in incoming:
        c_title = rosrefs.norm_title(cand["title"])
        fp = (cand["doi"], c_title, cand["source"])
        seen[fp] += 1
        # every snowball file repeats the whole list so far, so there a second sight is not a second find
        if seen[fp] <= logged[fp] or (seen[fp] > 1 and cand["source"].startswith("snowball:")):
            continue
        near = sorted(set(by_key.get(f"doi:{rosrefs.norm_doi(cand['doi'] or '')}", []) + by_key.get(f"title:{c_title}", [])))
        is_dup, match_id, note = _is_duplicate(cand, [rows[i] for i in near])
        max_id += 1
        rid = f"R{max_id:05d}"
        if is_dup:
            added_dup += 1
            again += logged[fp] > 0
            rows.append({
                "record_id": rid, "title": cand["title"], "doi": cand["doi"], "year": cand["year"],
                "source": cand["source"], "stage_screened": "dedup", "decision": "duplicate",
                "exclusion_reason": f"duplicate of {match_id}", "evidence_tier": "", "notes": note,
            })
        else:
            added_unique += 1
            rows.append({
                "record_id": rid, "title": cand["title"], "doi": cand["doi"], "year": cand["year"],
                "source": cand["source"], "stage_screened": "title_abstract", "decision": "pending",
                "exclusion_reason": "", "evidence_tier": "", "notes": note,
            })
        index(len(rows) - 1, rows[-1])
    _write_rows(path, rows)
    return {"added_unique": added_unique, "added_duplicates": added_dup, "found_again": again, "total_rows": len(rows)}


def expand_ids(spec: str, known: List[str]) -> List[str]:
    """'R00001,R00004-R00006' -> the listed records, in ledger order. A range covers only records that exist."""
    wanted = set()
    for part in filter(None, (p.strip() for p in spec.split(","))):
        first, dash, last = (x.strip() for x in part.partition("-"))
        for rid in (first, last) if dash else (first,):
            if rid not in known:
                raise ValueError(f"record_id '{rid}' not found in {SCREENING_LEDGER}")
        lo = known.index(first)
        hi = known.index(last) if dash else lo
        if hi < lo:
            raise ValueError(f"range '{part}' runs backwards")
        wanted.update(known[lo:hi + 1])
    return [k for k in known if k in wanted]


def record_decisions(
    root: Path,
    record_ids: str,
    decision: str,
    stage_screened: str = "title_abstract",
    exclusion_reason: str = "",
    evidence_tier: str = "",
    notes: str = "",
) -> List[Dict[str, str]]:
    """Give one or more screening records the same decision; nothing is written if any part is wrong."""
    dec = decision.strip().lower()
    st = stage_screened.strip().lower()
    tier = evidence_tier.strip().lower()
    reason = exclusion_reason.strip()
    if dec not in VALID_DECISIONS:
        raise ValueError(f"decision must be one of {sorted(VALID_DECISIONS)}")
    if st not in VALID_STAGES:
        raise ValueError(f"stage_screened must be one of {sorted(VALID_STAGES)}")
    if tier not in VALID_TIERS:
        raise ValueError(f"evidence_tier must be one of {sorted(t for t in VALID_TIERS if t)}")
    if dec == "exclude" and st not in {"title_abstract", "full_text"}:
        raise ValueError("excluding a record requires stage_screened in {'title_abstract', 'full_text'} [C133]")
    if dec == "exclude" and len(reason) < 3:
        raise ValueError("excluding a record requires a non-empty --reason (at least 3 characters) [C133]")
    if dec == "duplicate" and not reason:
        reason = "duplicate record"
    path = root / SCREENING_LEDGER
    rows = read_csv(path)
    chosen = expand_ids(record_ids, [r.get("record_id") or "" for r in rows])
    if not chosen:
        raise ValueError("no record given")
    targets = [r for r in rows if r.get("record_id") in chosen]
    twins = [r["record_id"] for r in targets if r.get("decision") == "duplicate"] if dec in {"include", "exclude"} and len(targets) > 1 else []
    if twins:
        raise ValueError(f"{', '.join(twins[:5])} is marked as a duplicate: leave it out of the list, or decide it alone if that mark is wrong [C133]")
    for target in targets:
        target["decision"] = dec
        target["stage_screened"] = st
        target["exclusion_reason"] = reason if dec in {"exclude", "duplicate"} else ""
        if tier:
            target["evidence_tier"] = tier
        if notes.strip():
            target["notes"] = notes.strip()
    _write_rows(path, rows)
    return targets


SHOW_AT_ONCE, ABSTRACT_WORDS = 25, 150


def shorten(text: str, rid: str, limit: int) -> str:
    """A long abstract keeps its start and its end, where the result stands."""
    cut, half = text.split(), limit // 2
    if len(cut) <= limit:
        return " ".join(cut) or "no abstract at OpenAlex: open the paper's page before you exclude it"
    return f"{' '.join(cut[:half])} [... {len(cut) - 2 * half} words left out; all of it: rosctl screen show --id {rid}] {' '.join(cut[-half:])}"


def abstracts(root: Path, record_ids: str, fetch: rosrefs.Fetch) -> List[Tuple[Dict[str, str], str]]:
    """The records with their abstracts from OpenAlex, one request for all: no search source hands its abstracts over."""
    rows = read_csv(root / SCREENING_LEDGER)
    chosen = expand_ids(record_ids, [r.get("record_id") or "" for r in rows]) if record_ids else \
        [r["record_id"] for r in rows if r.get("decision") == "pending"]
    picked = [r for r in rows if r.get("record_id") in set(chosen)][:SHOW_AT_ONCE]
    dois = [rosrefs.norm_doi(r["doi"]) for r in picked if r.get("doi") and not re.search(r"[|,\s]", r["doi"])]
    found: Dict[str, str] = {}
    if dois:
        url = "https://api.openalex.org/works?" + urllib.parse.urlencode(
            {"filter": "doi:" + "|".join(dois), "per-page": str(SHOW_AT_ONCE), "select": "doi,abstract_inverted_index"})
        status, body = fetch(url, {"Accept": "application/json"})
        if status != 200:
            raise RuntimeError(f"OpenAlex answered HTTP {status}: no abstract could be fetched; run it again")
        for work in json.loads(body).get("results") or []:
            found[rosrefs.norm_doi(work.get("doi") or "")] = rosauto.abstract_from_openalex(work)
    return [(r, found.get(rosrefs.norm_doi(r.get("doi") or ""), "")) for r in picked]


def prisma_counts(root: Path) -> Dict[str, object]:
    """Compute exact PRISMA 2020 flow counts directly from ledgers/SCREENING_LOG.csv."""
    path = root / SCREENING_LEDGER
    rows = read_csv(path)
    identified = len(rows)
    duplicates = sum(1 for r in rows if r.get("decision") == "duplicate")
    screened = identified - duplicates
    ta_excluded = sum(1 for r in rows if r.get("decision") == "exclude" and r.get("stage_screened") == "title_abstract")
    ft_excluded = sum(1 for r in rows if r.get("decision") == "exclude" and r.get("stage_screened") == "full_text")
    other_excluded = sum(
        1 for r in rows if r.get("decision") == "exclude" and r.get("stage_screened") not in {"title_abstract", "full_text"}
    )
    excluded_total = ta_excluded + ft_excluded + other_excluded
    included = sum(1 for r in rows if r.get("decision") == "include")
    pending = sum(1 for r in rows if r.get("decision") == "pending")
    ft_assessed = sum(1 for r in rows if r.get("decision") in {"include", "exclude"} and r.get("stage_screened") == "full_text")
    reasons = Counter(
        (r.get("exclusion_reason") or "").strip()
        for r in rows if r.get("decision") == "exclude" and (r.get("exclusion_reason") or "").strip()
    )
    ledger_sha = sha256_file(path) if path.is_file() else ""
    return {
        "identified": identified,
        "duplicates": duplicates,
        "screened": screened,
        "ta_excluded": ta_excluded,
        "ft_assessed": ft_assessed,
        "ta_included": sum(1 for r in rows if r.get("decision") == "include" and r.get("stage_screened") != "full_text"),
        "ft_excluded": ft_excluded,
        "excluded_total": excluded_total,
        "included": included,
        "pending": pending,
        "reasons": dict(sorted(reasons.items(), key=lambda kv: (-kv[1], kv[0]))),
        "ledger_sha256": ledger_sha,
    }


def write_prisma_flow(root: Path) -> Tuple[Path, Dict[str, object]]:
    """Generate literature/PRISMA_FLOW.md from exact SCREENING_LOG.csv counts."""
    counts = prisma_counts(root)
    reason_lines = [f"| {k} | {v} |" for k, v in counts["reasons"].items()] or ["| (none) | 0 |"]  # type: ignore[union-attr]
    lines = [
        "# PRISMA 2020 Screening Flow (Generated from ledgers/SCREENING_LOG.csv)",
        "",
        f"- Generated UTC: {now_utc()}",
        f"- Ledger: `{SCREENING_LEDGER.as_posix()}`",
        f"- Ledger sha256: `{counts['ledger_sha256']}`",
        "",
        "## Verified Flow Counts",
        "",
        "| Stage | Metric | Count |",
        "|---|---|---:|",
        f"| Identification | Records identified | {counts['identified']} |",
        f"| Identification | Duplicates removed | {counts['duplicates']} |",
        f"| Screening | Records screened | {counts['screened']} |",
        f"| Screening | Title/abstract excluded | {counts['ta_excluded']} |",
        f"| Eligibility | Full-text assessed | {counts['ft_assessed']} |",
        f"| Eligibility | Full-text excluded | {counts['ft_excluded']} |",
        f"| Included | Studies included | {counts['included']} |",
        f"| Included | Of these, without a full-text assessment | {counts['ta_included']} |",
        f"| Pending | Unscreened records | {counts['pending']} |",
        "",
        "## Exclusion Reasons",
        "",
        "| Reason | Count |",
        "|---|---:|",
        *reason_lines,
        "",
        "```mermaid",
        "flowchart TD",
        f'  ID["Records identified (n = {counts["identified"]})"] --> DEDUP["Duplicates removed (n = {counts["duplicates"]})"]',
        f'  ID --> SCR["Records screened (n = {counts["screened"]})"]',
        f'  SCR --> TAEX["Title/abstract excluded (n = {counts["ta_excluded"]})"]',
        f'  SCR --> FT["Full-text assessed (n = {counts["ft_assessed"]})"]',
        f'  FT --> FTEX["Full-text excluded (n = {counts["ft_excluded"]})"]',
        f'  FT --> INC["Studies included after full text (n = {counts["included"] - counts["ta_included"]})"]',
        *([f'  SCR --> TAIN["Included without a full-text assessment (n = {counts["ta_included"]})"]'] if counts["ta_included"] else []),
        "```",
        "",
    ]
    out = root / PRISMA_DOC
    out.parent.mkdir(parents=True, exist_ok=True)
    rosio.atomic_write_text(out, "\n".join(lines))
    return out, counts


def check_screening(root: Path, approved: bool = False) -> Report:
    """Fail-closed verifier for SCREENING_LOG.csv and PRISMA_FLOW.md arithmetic integrity. [C133, E151]"""
    rep = Report("literature screening")
    ledger = root / SCREENING_LEDGER
    prisma = root / PRISMA_DOC
    known = {(r.get(f) or "").strip().lower() for r in (read_csv(ledger) if ledger.is_file() else []) for f in ("doi", "title")}
    unseen = [r for r in read_csv(root / "ledgers/SNOWBALL_CANDIDATES.csv") if not (r.get("screening_decision") or "").strip()
              and (r.get("in_refs_bib") or "").strip().lower() != "yes" and (r.get("doi") or r.get("title") or "").strip().lower() not in known]
    if unseen:
        rep.warn(f"{len(unseen)} paper(s) found through citations have no decision (first: '{(unseen[0].get('title') or '')[:70]}'): one of them may be "
                 f"your study. rosctl screen import (it takes every saved search result too), then decide each [C133,E17]")
    if not ledger.is_file():
        if prisma.is_file():
            rep.block(f"{PRISMA_DOC} exists without {SCREENING_LEDGER}: PRISMA counts must come from the screening ledger [C133, E151]")
        elif read_csv(root / "ledgers/SEARCH_LOG.csv"):
            rep.warn(f"searches were run, but there is no screening log: nobody can see which papers were left out, and why. "
                     f"rosctl screen import, then decide each [C133,E17]")
        return rep

    with rosio.open_csv(ledger) as fh:
        reader = csv.DictReader(fh)
        header = [c.strip() for c in (reader.fieldnames or []) if c]
        rows = [{k.strip(): (v or "").strip() for k, v in r.items() if k} for r in reader]

    missing_cols = [c for c in SCREENING_HEADER if c not in header]
    if missing_cols:
        rep.block(f"{SCREENING_LEDGER} missing columns: {', '.join(missing_cols)} [C133, E151]")
        return rep

    seen_ids: set = set()
    pending: List[str] = []
    for idx, r in enumerate(rows, 2):
        rid = r.get("record_id", "")
        if not rid:
            rep.block(f"{SCREENING_LEDGER}:{idx} missing record_id [C133, E151]")
        elif rid in seen_ids:
            rep.block(f"{SCREENING_LEDGER}:{idx} duplicate record_id '{rid}' [C133, E151]")
        seen_ids.add(rid)

        dec = r.get("decision", "").lower()
        st = r.get("stage_screened", "").lower()
        tier = r.get("evidence_tier", "").lower()
        if dec not in VALID_DECISIONS:
            rep.block(f"{SCREENING_LEDGER}:{idx} ({rid}) invalid decision '{dec}' (must be pending|include|exclude|duplicate) [C133, E151]")
        if st not in VALID_STAGES:
            rep.block(f"{SCREENING_LEDGER}:{idx} ({rid}) invalid stage_screened '{st}' (must be title_abstract|full_text|dedup) [C133, E151]")
        if tier not in VALID_TIERS:
            rep.block(f"{SCREENING_LEDGER}:{idx} ({rid}) invalid evidence_tier '{tier}' [C133, E151]")
        if dec == "exclude" and len(r.get("exclusion_reason", "")) < 3:
            rep.block(f"{SCREENING_LEDGER}:{idx} ({rid}) excluded without an exclusion_reason [C133, E151]")
        if dec == "pending":
            pending.append(rid)

    if pending:
        shown = ", ".join(pending[:5]) + (f" and {len(pending) - 5} more" if len(pending) > 5 else "")
        rep.block(f"{SCREENING_LEDGER}: {len(pending)} record(s) still pending ({shown}); decide include/exclude/duplicate "
                  "before closing screening: rosctl screen decide --id R00001,R00010-R00025 --decision exclude --reason \"...\" [C133, E151]")

    titles = [r.get("record_id", "") for r in rows if r.get("decision", "").lower() == "exclude"
              and r.get("stage_screened", "").lower() == "title_abstract"
              and re.search(r"^titles?\b|\btitles? (?:only|alone)\b", r.get("exclusion_reason", "").strip() + "\n" + r.get("notes", "").strip(), re.I)]
    if titles:
        rep.warn(f"{SCREENING_LEDGER}: {len(titles)} record(s) excluded on the title alone ({', '.join(titles[:3])}...): read the abstract of "
                 f"every one that comes near your question, and say in the methods that the others were judged by title [C133]")

    first: Dict[str, Dict[str, str]] = {}
    for r in rows:
        if r.get("decision", "").lower() not in {"include", "exclude"}:
            continue
        doi, title = rosrefs.norm_doi(r.get("doi", "")), rosrefs.norm_title(r.get("title", ""))
        for k in filter(None, (doi, f"{title}|{r.get('year', '')}" if title else "")):
            other = first.setdefault(k, r)
            if k == doi and rosrefs.title_similarity(other.get("title", ""), r.get("title", "")) < DOI_TITLE_COMPAT_MIN:
                continue  # a supplement or an erratum under the DOI of its paper
            if other is not r and (r["decision"].lower(), other["decision"].lower()) != ("exclude", "exclude"):
                # an approval given before this rule existed is shown, not reopened
                (rep.warn if approved else rep.block)(f"{SCREENING_LEDGER}: {other['record_id']} ({other['decision']}) and {r['record_id']} ({r['decision']}) are the same paper: "
                          f"keep one decision and mark the other record as duplicate [C133, E151]")
                break

    saved = {rosrefs.norm_doi(rosrefs.bib_fields(e).get("doi", "")) for k, e in parse_bib(root / "refs/refs.bib").items()
             if read_text(root / f"literature/text/{k}.txt").startswith("ACCESS: full-text")}
    unread = [r["record_id"] for r in rows if r.get("stage_screened", "").lower() == "full_text" and r.get("decision", "").lower() in {"include", "exclude"}
              and rosrefs.norm_doi(r.get("doi", "")) not in saved]
    if unread:
        rep.warn(f"{SCREENING_LEDGER}: {len(unread)} record(s) judged on a full text that is not saved here ({', '.join(unread[:4])}): `rosctl fetch-text <key>`, "
                 f"or set them back to title_abstract unless a person read the paper elsewhere. The flow counts them as read in full [C133]")

    counts = prisma_counts(root)
    if counts["ta_included"]:
        rep.warn(f"{SCREENING_LEDGER}: {counts['ta_included']} study(ies) are included on title and abstract only. Read the full text, then: rosctl screen "
                 f"decide --id <id> --decision include --stage-screened full_text; otherwise the paper says how many were not read in full [C133]")
    if counts["screened"] != counts["included"] + counts["excluded_total"] + counts["pending"]:
        rep.block(f"{SCREENING_LEDGER}: PRISMA arithmetic mismatch (screened != included + excluded + pending) [C133, E151]")

    if prisma.is_file():
        ptext = read_text(prisma)
        sha_m = re.search(r"Ledger sha256:\s*`([0-9a-f]{64})`", ptext)
        if not sha_m or sha_m.group(1) != counts["ledger_sha256"]:
            rep.block(f"{PRISMA_DOC} is stale or does not match {SCREENING_LEDGER} sha256; regenerate with `rosctl screen prisma` [C133, E151]")
        expected_rows = [
            ("Records identified", counts["identified"]),
            ("Duplicates removed", counts["duplicates"]),
            ("Records screened", counts["screened"]),
            ("Title/abstract excluded", counts["ta_excluded"]),
            ("Full-text assessed", counts["ft_assessed"]),
            ("Full-text excluded", counts["ft_excluded"]),
            ("Of these, without a full-text assessment", counts["ta_included"]),
            ("Studies included", counts["included"]),
        ]
        for label, expected in expected_rows:
            m = re.search(rf"\|\s*{re.escape(label)}\s*\|\s*(\d+)\s*\|", ptext)
            if not m or int(m.group(1)) != expected:
                # an approval given before the full-text rows were compared is shown, not reopened
                (rep.warn if approved and "full-text assess" in label.lower() else rep.block)(f"{PRISMA_DOC}: count for '{label}' disagrees with {SCREENING_LEDGER} (expected {expected}); regenerate with `rosctl screen prisma` [C133, E151]")
    return rep
