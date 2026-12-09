"""Lightweight 5-minute exploratory mode (`rosctl quick`) + leak guard (`C138`, `E158`).

Allows fast ad-hoc literature search, citation snowballing, and reference verification
WITHOUT initializing a 13-stage Q1 project — while stamping every output with an explicit
`EXPLORATORY_STATUS: UNGATED_EXPLORATORY` watermark and SHA-256 manifest so exploratory
notes can never bypass literature/manuscript gates silently.

`rosctl quick promote <quick_dir> --to <project_dir>` copies verified raw JSON search
outputs into a real Q1 project's `literature/search_raw/` and appends to
`ledgers/SEARCH_LOG.csv` (purpose=`exploratory-promoted`), still requiring full stage gates.

Stdlib only. Python >= 3.9.
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Dict, List, Mapping, Optional, Tuple

import rosauto
import rosbase
import rosrefs
import rossearch
import rossnowball

Fetch = Callable[[str, Dict[str, str]], Tuple[int, str]]

EXPLORATORY_MARKER = "EXPLORATORY_STATUS: UNGATED_EXPLORATORY"
QUICK_MANIFEST = "QUICK_MANIFEST.json"
_QUICK_LEAK_RE = re.compile(
    r"EXPLORATORY_STATUS:\s*UNGATED_EXPLORATORY|QUICK_MANIFEST\.json|q1-research-os[/\\]quick[/\\]",
    re.I,
)


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def default_quick_root(env: Optional[Mapping[str, str]] = None) -> Path:
    env = os.environ if env is None else env
    base = env.get("XDG_CACHE_HOME") or str(Path(env.get("HOME") or Path.home()) / ".cache")
    return Path(base) / "q1-research-os" / "quick"


def _prepare_session_dir(kind: str, label: str, out_dir: Optional[Path], env: Optional[Mapping[str, str]]) -> Path:
    if out_dir is not None:
        target = Path(out_dir).expanduser().resolve()
        target.mkdir(parents=True, exist_ok=True)
        return target
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    slug = rosauto.slug(label, n=32)
    target = (default_quick_root(env) / f"{stamp}_{kind}_{slug}").resolve()
    target.mkdir(parents=True, exist_ok=True)
    return target


def _write_manifest(session: Path, kind: str, meta: Dict[str, object], tracked_files: List[Path]) -> Path:
    files: Dict[str, str] = {}
    for p in tracked_files:
        if p.is_file():
            files[p.relative_to(session).as_posix()] = _sha256_file(p)
    payload = {
        "marker": EXPLORATORY_MARKER,
        "kind": kind,
        "created_utc": _now_utc(),
        "meta": meta,
        "files": files,
    }
    manifest = session / QUICK_MANIFEST
    manifest.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return manifest


def quick_search(
    query: str,
    *,
    source: str = "openalex",
    year_from: str = "",
    limit: int = 25,
    out_dir: Optional[Path] = None,
    fetch: Fetch = rosrefs.http_fetch,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, object]:
    """Run an ad-hoc legal scholarly search outside any Q1 project."""
    src = source.strip().lower()
    if src in rossearch.BLOCKED_SEARCH_SOURCES:
        raise ValueError(
            f"source '{source}' is refused (shadow libraries and ToS-violating scraping are forbidden); "
            f"use a legal open API: {', '.join(rossearch.BUILTIN_SOURCES)}"
        )
    if src not in rossearch.BUILTIN_SOURCES:
        raise ValueError(f"unsupported quick source '{source}'; built-in legal APIs: {', '.join(rossearch.BUILTIN_SOURCES)}")

    if src == "openalex":
        status, body = rosauto.openalex_search(query, fetch, year_from, per_page=limit)
        if status != 200:
            raise RuntimeError(f"OpenAlex returned HTTP {status}; nothing saved")
        data = json.loads(body)
        total = int((data.get("meta") or {}).get("count") or 0)
        data["total"] = total
        data["papers"] = rossearch.normalize_openalex(data)
    else:
        data = rossearch.PROVIDERS[src](query, fetch, year_from, limit)
        total = int(data.get("total", len(data.get("papers") or [])))

    session = _prepare_session_dir("search", f"{src}_{query}", out_dir, env)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
    raw_path = session / f"{stamp}_{src}_{rosauto.slug(query)}.json"
    raw_path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")

    papers = list(data.get("papers") or [])
    lines = [
        f"<!-- {EXPLORATORY_MARKER} -->",
        f"# Quick Search Summary (`{src}`)",
        "",
        f"> **{EXPLORATORY_MARKER}** — Not stage-gated. Promote into a real Q1 project via "
        f"`rosctl quick promote {session} --to <project_dir>` and pass `rosctl gate literature` before citing.",
        "",
        f"- **Query:** `{query}`",
        f"- **Source:** `{src}`",
        f"- **Year from:** `{year_from or 'any'}`",
        f"- **Total hits reported:** `{total}` (`{len(papers)}` returned)",
        "",
        "| # | Year | Citations | DOI | Title |",
        "|---:|---:|---:|---|---|",
    ]
    for i, p in enumerate(papers, 1):
        title = str(p.get("title") or "").replace("|", "/")[:100]
        doi = str(p.get("doi") or "")
        lines.append(f"| {i} | {p.get('year', '')} | {p.get('citations', 0)} | `{doi}` | {title} |")
    summary_path = session / "SUMMARY.md"
    summary_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    manifest = _write_manifest(
        session,
        "search",
        {"query": query, "source": src, "year_from": year_from, "total": total, "raw_file": raw_path.name},
        [raw_path, summary_path],
    )
    return {
        "session_dir": str(session),
        "raw_file": str(raw_path),
        "summary_file": str(summary_path),
        "manifest": str(manifest),
        "source": src,
        "total": total,
        "returned": len(papers),
        "papers": papers,
    }


def quick_snowball(
    seeds: List[str],
    *,
    direction: str = "both",
    limit: int = 15,
    out_dir: Optional[Path] = None,
    fetch: Fetch = rosrefs.http_fetch,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, object]:
    """Run an ad-hoc forward/backward citation snowball from one or more seed DOIs."""
    if direction not in rossnowball.VALID_DIRECTIONS:
        raise ValueError(f"direction must be one of {rossnowball.VALID_DIRECTIONS}")
    clean_seeds = [rosrefs.norm_doi(s) for s in seeds if s and s.strip()]
    clean_seeds = [d for d in clean_seeds if d.startswith("10.")]
    if not clean_seeds:
        raise ValueError("provide at least one valid seed DOI (starting with 10.)")

    all_edges: List[Dict[str, object]] = []
    seed_hits: Dict[str, set] = {}
    by_key: Dict[str, Dict[str, object]] = {}
    for doi in clean_seeds:
        edges, _ = rossnowball._oa_snowball(doi, direction, limit, fetch)
        if not edges:
            edges, _ = rossnowball._s2_snowball(doi, direction, limit, fetch)
        for e in edges:
            all_edges.append(e)
            ck = (str(e.get("doi") or "").lower()) or f"title:{str(e.get('title') or '').lower()[:80]}"
            seed_hits.setdefault(ck, set()).add(doi)
            if ck not in by_key:
                by_key[ck] = dict(e)
    if not all_edges:
        raise RuntimeError("no snowball edges retrieved from OpenAlex or Semantic Scholar; nothing saved")

    session = _prepare_session_dir("snowball", clean_seeds[0], out_dir, env)
    raw_path = session / "snowball_raw.json"
    ranked = sorted(
        by_key.items(),
        key=lambda kv: (-len(seed_hits[kv[0]]), -int(kv[1].get("citations") or 0), str(kv[1].get("title") or "")),
    )
    papers_payload = [{**rec, "seed_hits": len(seed_hits[ck])} for ck, rec in ranked]
    raw_path.write_text(
        json.dumps({"seeds": clean_seeds, "direction": direction, "papers": papers_payload}, indent=1) + "\n",
        encoding="utf-8",
    )
    csv_path = session / "CANDIDATES.csv"
    cols = ["seed_hits", "direction", "doi", "year", "citations", "venue", "title"]
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, lineterminator="\n")
        w.writeheader()
        for rec in papers_payload:
            w.writerow({c: rec.get(c, "") for c in cols})

    summary_path = session / "SUMMARY.md"
    summary_path.write_text(
        f"<!-- {EXPLORATORY_MARKER} -->\n# Quick Snowball Summary\n\n"
        f"> **{EXPLORATORY_MARKER}** — Promote into a Q1 project before citing.\n\n"
        f"- **Seeds:** {', '.join(clean_seeds)}\n"
        f"- **Direction:** `{direction}`\n"
        f"- **Unique candidates:** `{len(papers_payload)}` (from `{len(all_edges)}` edges)\n",
        encoding="utf-8",
    )
    manifest = _write_manifest(
        session,
        "snowball",
        {"seeds": clean_seeds, "direction": direction, "unique": len(papers_payload), "raw_file": raw_path.name},
        [raw_path, csv_path, summary_path],
    )
    return {
        "session_dir": str(session),
        "raw_file": str(raw_path),
        "csv_file": str(csv_path),
        "summary_file": str(summary_path),
        "manifest": str(manifest),
        "unique": len(papers_payload),
        "fetched": len(all_edges),
    }


def quick_verify(
    targets: List[str],
    *,
    out_dir: Optional[Path] = None,
    fetch: Fetch = rosrefs.http_fetch,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, object]:
    """Verify DOIs or a standalone .bib file via Q1 OS's hardened dual-registry verifier."""
    entries: Dict[str, str] = {}
    for idx, t in enumerate(targets, 1):
        p = Path(t)
        if p.is_file() and p.suffix.lower() == ".bib":
            text = p.read_text(encoding="utf-8", errors="replace")
            for m in rosbase.BIB_ENTRY_RE.finditer(text):
                entries[m.group(2).strip()] = m.group(3)
        else:
            doi = rosrefs.norm_doi(t)
            if not doi.startswith("10."):
                raise ValueError(f"target {t!r} is neither an existing .bib file nor a DOI (10.xxxx/...)")
            entries[f"doi_{idx}"] = f"doi = {{{doi}}}"
    if not entries:
        raise ValueError("no DOIs or BibTeX entries supplied to verify")

    rows = rosrefs.verify_bib(entries, fetch=fetch, pause_s=0)
    bad = [r for r in rows if r.get("status") not in rosrefs.OK_STATUSES]

    session = _prepare_session_dir("verify", targets[0], out_dir, env)
    csv_path = session / "VERIFICATION.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=rosrefs.COLUMNS, lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)

    lines = [
        f"<!-- {EXPLORATORY_MARKER} -->",
        "# Quick Reference Verification",
        "",
        f"> **{EXPLORATORY_MARKER}** — {len(rows) - len(bad)}/{len(rows)} passed (`{len(bad)}` failed/retracted/superseded).",
        "",
        "| Citekey | Status | Retracted | DOI | Note |",
        "|---|---|---|---|---|",
    ]
    for r in rows:
        lines.append(
            f"| `{r.get('citekey', '')}` | `{r.get('status', '')}` | `{r.get('is_retracted', '')}` "
            f"| `{r.get('doi', '')}` | {str(r.get('note', '')).replace('|', '/')} |"
        )
    summary_path = session / "SUMMARY.md"
    summary_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    manifest = _write_manifest(
        session,
        "verify",
        {"total": len(rows), "failed": len(bad)},
        [csv_path, summary_path],
    )
    return {
        "session_dir": str(session),
        "csv_file": str(csv_path),
        "summary_file": str(summary_path),
        "manifest": str(manifest),
        "ok": len(bad) == 0,
        "total": len(rows),
        "failed": len(bad),
        "rows": rows,
    }


def promote_quick(quick_dir: Path, project_root: Path) -> Dict[str, object]:
    """Promote tamper-checked exploratory search/snowball raw JSON into a real Q1 project.

    Copies verified raw JSON into `literature/search_raw/` and appends to `ledgers/SEARCH_LOG.csv`
    with `purpose=exploratory-promoted`. NEVER modifies `refs/refs.bib`, `manuscript/`,
    `.ros/state.json`, or `STAGE_MANIFEST.jsonl` (literature gate still decides).
    """
    qdir = Path(quick_dir).expanduser().resolve()
    proj = Path(project_root).expanduser().resolve()
    if not (proj / rosbase.STATE_FILE).is_file():
        raise ValueError(f"{proj} is not a Q1 Research OS project (missing {rosbase.STATE_FILE})")
    mpath = qdir / QUICK_MANIFEST
    if not mpath.is_file():
        raise ValueError(f"{qdir} has no {QUICK_MANIFEST}")
    manifest = json.loads(mpath.read_text(encoding="utf-8"))
    if manifest.get("marker") != EXPLORATORY_MARKER:
        raise ValueError("invalid quick manifest marker")
    kind = str(manifest.get("kind") or "")
    if kind not in {"search", "snowball"}:
        raise ValueError(f"quick session kind '{kind}' cannot be promoted into SEARCH_LOG (only search/snowball); "
                         "use `rosctl add-ref <DOI>` for references")
    files = manifest.get("files") or {}
    if not isinstance(files, dict) or not files:
        raise ValueError("quick manifest tracks no files")

    for rel, expected_sha in files.items():
        fpath = (qdir / rel).resolve()
        if qdir not in fpath.parents:
            raise ValueError(f"refused path traversal in quick manifest: {rel}")
        if not fpath.is_file():
            raise ValueError(f"tracked quick file missing: {rel}")
        if _sha256_file(fpath) != expected_sha:
            raise ValueError(f"tampered quick file detected (SHA-256 mismatch): {rel}")

    meta = manifest.get("meta") or {}
    raw_name = str(meta.get("raw_file") or "")
    if not raw_name or raw_name not in files:
        raise ValueError("quick manifest missing tracked raw_file")
    src_raw = (qdir / raw_name).resolve()
    raw_dir = (proj / "literature/search_raw").resolve()
    raw_dir.mkdir(parents=True, exist_ok=True)
    dest_name = f"promoted_{qdir.name}_{src_raw.name}"
    dest_name = re.sub(r"[^A-Za-z0-9._-]+", "_", dest_name)[:140]
    if not dest_name.endswith(".json"):
        dest_name += ".json"
    dest_raw = (raw_dir / dest_name).resolve()
    if dest_raw.parent != raw_dir:
        raise ValueError("refused destination outside literature/search_raw")
    shutil.copyfile(src_raw, dest_raw)

    if kind == "search":
        source_val = str(meta.get("source") or "openalex")
        query_val = str(meta.get("query") or "")
        hits_val = str(meta.get("total") or "0")
        filters_val = f"from {meta.get('year_from')}" if meta.get("year_from") else ""
    else:
        source_val = "openalex"
        query_val = "snowball:" + ",".join(meta.get("seeds") or [])
        hits_val = str(meta.get("unique") or "0")
        filters_val = f"direction={meta.get('direction', 'both')}"

    row = {
        "date": rosauto.today(),
        "source": source_val,
        "query": query_val,
        "filters": filters_val,
        "purpose": "exploratory-promoted",
        "hits": hits_val,
        "screened": "",
        "included": "",
        "raw_output": dest_raw.relative_to(proj).as_posix(),
        "notes": f"promoted from quick explore ({qdir.name}, sha256={files[raw_name][:12]}); ungated until literature passes",
    }
    rosauto.append_row(proj / "ledgers/SEARCH_LOG.csv", rosauto.SEARCH_HEADER, row)
    return {"promoted_raw": row["raw_output"], "search_log_row": row}


def check_quick_leak(root: Path, rep: Optional[rosbase.Report] = None) -> rosbase.Report:
    """Block unpromoted UNGATED_EXPLORATORY quick outputs inside manuscript/ or submission/. [C138, E158]"""
    rep = rep or rosbase.Report("quick-leak")
    checked = 0
    for folder in ("manuscript", "submission"):
        base = root / folder
        if not base.is_dir():
            continue
        for p in sorted(base.rglob("*")):
            if not p.is_file() or p.suffix.lower() not in {".md", ".tex", ".txt", ".csv", ".json", ".bib"}:
                continue
            checked += 1
            text = p.read_text(encoding="utf-8", errors="replace")
            m = _QUICK_LEAK_RE.search(text)
            if m:
                rep.block(
                    f"[C138, E158] {p.relative_to(root).as_posix()} contains unpromoted exploratory quick-mode "
                    f"marker/path ({m.group(0)!r}); promote via `rosctl quick promote` and pass literature gates instead"
                )
    return rep
