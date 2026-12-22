"""Lightweight 5-minute exploratory mode (`rosctl quick`) + leak guard (`C138`, `E158`).

Allows fast ad-hoc literature search, citation snowballing, and reference verification
WITHOUT initializing a 13-stage Q1 project — while stamping EVERY generated output
(JSON, CSV, Markdown, manifest) with `EXPLORATORY_STATUS: UNGATED_EXPLORATORY` and a
SHA-256 manifest so exploratory notes can never bypass literature/manuscript gates silently.

`rosctl quick promote <quick_dir> --to <project_dir>` copies verified raw JSON search
outputs into a real Q1 project's `literature/search_raw/` and appends to
`ledgers/SEARCH_LOG.csv` (purpose=`exploratory-promoted`), refusing duplicates, symlinks,
tampered payloads, or invalid sources, while still requiring full stage gates.

Stdlib only. Python >= 3.9.
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import secrets
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Dict, List, Mapping, Optional, Tuple

import rosauto
import rosbase
import rosrefs
import rossearch
import rossnowball

Fetch = Callable[[str, Dict[str, str]], Tuple[int, str]]

DOI_EXISTS = "doi_exists"  # quick verify of a bare DOI
EXPLORATORY_MARKER = "EXPLORATORY_STATUS: UNGATED_EXPLORATORY"
QUICK_MANIFEST = "QUICK_MANIFEST.json"
MAX_LEAK_SCAN_BYTES = 5_000_000
_STRICT_DOI_RE = re.compile(r"^10\.\d{4,9}/\S+$")
_QUICK_LEAK_RE = re.compile(
    r"EXPLORATORY_STATUS:\s*UNGATED_EXPLORATORY|UNGATED_EXPLORATORY|QUICK_MANIFEST\.json|q1-research-os[/\\]quick[/\\]",
    re.I,
)
_FORMULA_NUM_RE = re.compile(r"^[-+]?\d+(?:\.\d+)?$")


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _csv_safe(val: object) -> str:
    s = str(val if val is not None else "").replace("\r", " ").replace("\n", " ")
    if s and s[0] in ("=", "+", "-", "@", "\t") and not _FORMULA_NUM_RE.fullmatch(s):
        return "'" + s
    return s


def _clamp_limit(limit: int, maximum: int = 100) -> int:
    try:
        n = int(limit)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"invalid limit {limit!r}") from exc
    if n <= 0:
        raise ValueError(f"limit must be >= 1 (got {n})")
    return min(n, maximum)


def default_quick_root(env: Optional[Mapping[str, str]] = None) -> Path:
    env = os.environ if env is None else env
    base = (
        env.get("XDG_CACHE_HOME")
        or env.get("LOCALAPPDATA")
        or (str(Path(env["HOME"]) / ".cache") if env.get("HOME") else "")
        or (str(Path(env["USERPROFILE"]) / ".cache") if env.get("USERPROFILE") else "")
        or str(Path.home() / ".cache")
    )
    return Path(base) / "q1-research-os" / "quick"


def _inside_q1_project(path: Path) -> bool:
    for p in (path, *path.parents):
        if (p / rosbase.STATE_FILE).is_file():
            return True
    return False


def _prepare_session_dir(kind: str, label: str, out_dir: Optional[Path], env: Optional[Mapping[str, str]]) -> Path:
    if out_dir is not None:
        raw_target = Path(out_dir).expanduser()
        if raw_target.is_symlink():
            raise ValueError(f"refused symlink quick output directory: {out_dir}")
        target = raw_target.resolve()
        if _inside_q1_project(target):
            raise ValueError(
                f"refused quick output directory inside an active Q1 project ({target}); "
                "write quick outputs outside the project and use `rosctl quick promote`"
            )
        target.mkdir(parents=True, exist_ok=True)
        return target
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    nonce = secrets.token_hex(3)
    slug = rosauto.slug(label, n=32)
    target = (default_quick_root(env) / f"{stamp}_{nonce}_{kind}_{slug}").resolve()
    target.mkdir(parents=True, exist_ok=True)
    return target


def _write_manifest(session: Path, kind: str, meta: Dict[str, object], tracked_files: List[Path]) -> Path:
    files: Dict[str, str] = {}
    for p in tracked_files:
        if p.is_file() and not p.is_symlink():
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
    lim = _clamp_limit(limit, 100)
    src = source.strip().lower()
    if src in rossearch.BLOCKED_SEARCH_SOURCES:
        raise ValueError(
            f"source '{source}' is refused (shadow libraries and ToS-violating scraping are forbidden); "
            f"use a legal open API: {', '.join(rossearch.BUILTIN_SOURCES)}"
        )
    if src not in rossearch.BUILTIN_SOURCES:
        raise ValueError(f"unsupported quick source '{source}'; built-in legal APIs: {', '.join(rossearch.BUILTIN_SOURCES)}")

    if src == "openalex":
        status, body = rosauto.openalex_search(query, fetch, year_from, per_page=lim)
        if status != 200:
            raise RuntimeError(f"OpenAlex returned HTTP {status}; nothing saved")
        data = json.loads(body)
        total = int((data.get("meta") or {}).get("count") or 0)
        data["total"] = total
        data["papers"] = rossearch.normalize_openalex(data)
    else:
        data = rossearch.PROVIDERS[src](query, fetch, year_from, lim)
        total = int(data.get("total", len(data.get("papers") or [])))

    data["exploratory_status"] = EXPLORATORY_MARKER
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
        title = str(p.get("title") or "").replace("|", "/").replace("\n", " ")[:100]
        doi = str(p.get("doi") or "").replace("\n", " ")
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
    lim = _clamp_limit(limit, 100)
    if direction not in rossnowball.VALID_DIRECTIONS:
        raise ValueError(f"direction must be one of {rossnowball.VALID_DIRECTIONS}")
    clean_seeds = [rosrefs.norm_doi(s) for s in seeds if s and s.strip()]
    clean_seeds = [d for d in clean_seeds if _STRICT_DOI_RE.fullmatch(d)]
    if not clean_seeds:
        raise ValueError("provide at least one valid seed DOI (e.g. 10.1111/ecog.02881)")

    all_edges: List[Dict[str, object]] = []
    used_sources: set = set()
    seed_hits: Dict[str, set] = {}
    by_key: Dict[str, Dict[str, object]] = {}
    for doi in clean_seeds:
        edges, _ = rossnowball._oa_snowball(doi, direction, lim, fetch)
        if edges:
            used_sources.add("openalex")
        else:
            edges, _ = rossnowball._s2_snowball(doi, direction, lim, fetch)
            if edges:
                used_sources.add("semantic_scholar")
        for e in edges:
            all_edges.append(e)
            ck = (str(e.get("doi") or "").lower()) or f"title:{str(e.get('title') or '').lower()[:80]}"
            seed_hits.setdefault(ck, set()).add(doi)
            if ck not in by_key:
                by_key[ck] = dict(e)
    if not all_edges:
        raise RuntimeError("no snowball edges retrieved from OpenAlex or Semantic Scholar; nothing saved")

    actual_source = "openalex" if "openalex" in used_sources else "semantic_scholar"
    session = _prepare_session_dir("snowball", clean_seeds[0], out_dir, env)
    raw_path = session / "snowball_raw.json"
    ranked = sorted(
        by_key.items(),
        key=lambda kv: (-len(seed_hits[kv[0]]), -int(kv[1].get("citations") or 0), str(kv[1].get("title") or "")),
    )
    papers_payload = [{**rec, "seed_hits": len(seed_hits[ck])} for ck, rec in ranked]
    raw_path.write_text(
        json.dumps({
            "exploratory_status": EXPLORATORY_MARKER,
            "source": actual_source,
            "seeds": clean_seeds,
            "direction": direction,
            "total": len(papers_payload),
            "papers": papers_payload,
        }, indent=1, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    csv_path = session / "CANDIDATES.csv"
    cols = ["exploratory_status", "seed_hits", "direction", "doi", "year", "citations", "venue", "title"]
    with rosbase.atomic_open(csv_path) as fh:
        w = csv.DictWriter(fh, fieldnames=cols, lineterminator="\n")
        w.writeheader()
        for rec in papers_payload:
            row = {c: _csv_safe(rec.get(c, "")) for c in cols if c != "exploratory_status"}
            row["exploratory_status"] = EXPLORATORY_MARKER
            w.writerow(row)

    summary_path = session / "SUMMARY.md"
    summary_path.write_text(
        f"<!-- {EXPLORATORY_MARKER} -->\n# Quick Snowball Summary\n\n"
        f"> **{EXPLORATORY_MARKER}** — Promote into a Q1 project before citing.\n\n"
        f"- **Source:** `{actual_source}`\n"
        f"- **Seeds:** {', '.join(clean_seeds)}\n"
        f"- **Direction:** `{direction}`\n"
        f"- **Unique candidates:** `{len(papers_payload)}` (from `{len(all_edges)}` edges)\n",
        encoding="utf-8",
    )
    manifest = _write_manifest(
        session,
        "snowball",
        {
            "source": actual_source,
            "seeds": clean_seeds,
            "direction": direction,
            "total": len(papers_payload),
            "unique": len(papers_payload),
            "raw_file": raw_path.name,
        },
        [raw_path, csv_path, summary_path],
    )
    return {
        "session_dir": str(session),
        "raw_file": str(raw_path),
        "csv_file": str(csv_path),
        "summary_file": str(summary_path),
        "manifest": str(manifest),
        "source": actual_source,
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
    bare = set()
    for idx, t in enumerate(targets, 1):
        p = Path(t).expanduser()
        if p.is_file() and p.suffix.lower() == ".bib":
            text = p.read_text(encoding="utf-8", errors="replace")
            for m in rosbase.BIB_ENTRY_RE.finditer(text):
                base_k = m.group(2).strip()
                k = base_k
                n = 2
                while k in entries:
                    k = f"{base_k}_{n}"
                    n += 1
                entries[k] = m.group(3)
        else:
            doi = rosrefs.norm_doi(t)
            if not _STRICT_DOI_RE.fullmatch(doi):
                raise ValueError(f"target {t!r} is neither an existing .bib file nor a valid DOI (10.xxxx/...)")
            entries[f"doi_{idx}"] = f"doi = {{{doi}}}"
            bare.add(f"doi_{idx}")
    if not entries:
        raise ValueError("no DOIs or BibTeX entries supplied to verify")

    rows = rosrefs.verify_bib(entries, fetch=fetch, pause_s=0)
    for r in rows:
        # A bare DOI brings no title to compare, so it is neither a mismatch nor "verified": the reader compares.
        if r["citekey"] in bare and r["status"] == "title_mismatch" and r["registered_title"]:
            r["status"] = "preprint_superseded" if r["published_doi"] else DOI_EXISTS
            r["title_similarity"] = ""
    bad = [r for r in rows if r.get("status") not in rosrefs.OK_STATUSES | {DOI_EXISTS}]

    session = _prepare_session_dir("verify", targets[0], out_dir, env)
    csv_path = session / "VERIFICATION.csv"
    vcols = ["exploratory_status", *rosrefs.COLUMNS]
    with rosbase.atomic_open(csv_path) as fh:
        w = csv.DictWriter(fh, fieldnames=vcols, lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        for r in rows:
            out_r = {c: _csv_safe(r.get(c, "")) for c in rosrefs.COLUMNS}
            out_r["exploratory_status"] = EXPLORATORY_MARKER
            w.writerow(out_r)

    lines = [
        f"<!-- {EXPLORATORY_MARKER} -->",
        "# Quick Reference Verification",
        "",
        f"> **{EXPLORATORY_MARKER}** — {len(rows) - len(bad)}/{len(rows)} passed (`{len(bad)}` failed/retracted/superseded).",
        "",
        f"`{DOI_EXISTS}`: the DOI is real; no title was given, so compare the registered title yourself.",
        "",
        "| Citekey | Status | Retracted | DOI | Title / Detail |",
        "|---|---|---|---|---|",
    ]
    for r in rows:
        detail = str(r.get("registered_title") or r.get("venue_status") or r.get("published_doi") or "").replace("|", "/")[:90]
        lines.append(
            f"| `{r.get('citekey', '')}` | `{r.get('status', '')}` | `{r.get('is_retracted', '')}` "
            f"| `{r.get('doi', '')}` | {detail} |"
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

    Copies verified raw JSON (stripping exploratory_status after SHA-256 verification) into
    `literature/search_raw/` and appends ONE row to `ledgers/SEARCH_LOG.csv` with
    `purpose=exploratory-promoted`. Refuses duplicates, symlinks, tampered payloads, or invalid
    sources. NEVER modifies `refs/refs.bib`, `manuscript/`, `.ros/state.json`, or `STAGE_MANIFEST.jsonl`.
    """
    raw_qdir = Path(quick_dir).expanduser()
    if raw_qdir.is_symlink() or not raw_qdir.is_dir():
        raise ValueError(f"not a regular quick session directory: {quick_dir}")
    qdir = raw_qdir.resolve()
    proj = Path(project_root).expanduser().resolve()
    if not (proj / rosbase.STATE_FILE).is_file():
        raise ValueError(f"{proj} is not a Q1 Research OS project (missing {rosbase.STATE_FILE})")
    mpath = qdir / QUICK_MANIFEST
    if mpath.is_symlink() or not mpath.is_file():
        raise ValueError(f"{qdir} has no regular {QUICK_MANIFEST}")
    try:
        manifest = json.loads(mpath.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise ValueError(f"malformed {QUICK_MANIFEST}: {exc}") from exc
    if not isinstance(manifest, dict) or manifest.get("marker") != EXPLORATORY_MARKER:
        raise ValueError("invalid quick manifest marker or structure")
    kind = str(manifest.get("kind") or "")
    if kind not in {"search", "snowball"}:
        raise ValueError(
            f"quick session kind '{kind}' cannot be promoted into SEARCH_LOG (only search/snowball); "
            "use `rosctl add-ref <DOI>` for references"
        )
    files = manifest.get("files")
    if not isinstance(files, dict) or not files:
        raise ValueError("quick manifest tracks no files")
    meta = manifest.get("meta")
    if not isinstance(meta, dict):
        raise ValueError("quick manifest meta must be a JSON object")

    for rel, expected_sha in files.items():
        if not isinstance(rel, str) or Path(rel).is_absolute():
            raise ValueError(f"refused invalid path in quick manifest: {rel!r}")
        raw_fp = qdir / rel
        if raw_fp.is_symlink():
            raise ValueError(f"refused symlink in quick manifest: {rel}")
        fpath = raw_fp.resolve()
        if qdir not in fpath.parents:
            raise ValueError(f"refused path traversal in quick manifest: {rel}")
        if not fpath.is_file():
            raise ValueError(f"tracked quick file missing: {rel}")
        if _sha256_file(fpath) != expected_sha:
            raise ValueError(f"tampered quick file detected (SHA-256 mismatch): {rel}")

    raw_name = str(meta.get("raw_file") or "")
    if not raw_name or raw_name not in files:
        raise ValueError("quick manifest missing tracked raw_file")
    src_raw = (qdir / raw_name).resolve()
    try:
        raw_payload = json.loads(src_raw.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise ValueError(f"tracked quick raw_file is malformed JSON: {exc}") from exc
    if not isinstance(raw_payload, dict):
        raise ValueError("tracked quick raw_file must be a JSON object")

    source_val = str(meta.get("source") or ("openalex" if kind == "snowball" else "")).strip().lower()
    if source_val in rossearch.BLOCKED_SEARCH_SOURCES or source_val not in rossearch.BUILTIN_SOURCES:
        raise ValueError(f"refused unsupported or blocked quick source '{source_val}'")

    raw_total = raw_payload.get("total")
    expected_total = meta.get("total", meta.get("unique"))
    if raw_total is None or str(raw_total) != str(expected_total):
        raise ValueError(f"raw_file total ({raw_total}) disagrees with manifest count ({expected_total})")

    raw_sha = str(files[raw_name])
    existing_log = rosbase.read_csv(proj / "ledgers/SEARCH_LOG.csv")
    if any(f"sha256={raw_sha[:12]}" in (r.get("notes") or "") for r in existing_log):
        raise ValueError(f"quick session {qdir.name} (sha256={raw_sha[:12]}) was already promoted into SEARCH_LOG.csv")

    raw_dir = (proj / "literature/search_raw").resolve()
    raw_dir.mkdir(parents=True, exist_ok=True)
    dest_name = f"promoted_{qdir.name}_{src_raw.name}"
    dest_name = re.sub(r"[^A-Za-z0-9._-]+", "_", dest_name)[:140]
    if not dest_name.endswith(".json"):
        dest_name += ".json"
    raw_dest = raw_dir / dest_name
    if raw_dest.is_symlink():
        raise ValueError(f"refused symlink destination in literature/search_raw: {dest_name}")
    dest_raw = raw_dest.resolve()
    if dest_raw.parent != raw_dir:
        raise ValueError("refused destination outside literature/search_raw")
    if dest_raw.exists():
        raise ValueError(f"promoted output already exists: {dest_raw.relative_to(proj).as_posix()}")

    # Remove exploratory watermark from the verified promoted JSON copy placed in literature/search_raw/
    promoted_payload = {k: v for k, v in raw_payload.items() if k != "exploratory_status"}
    promoted_payload["promoted_from_quick"] = {"session": qdir.name, "source_sha256": raw_sha}
    dest_raw.write_text(json.dumps(promoted_payload, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")

    if kind == "search":
        query_val = _csv_safe(meta.get("query") or "")
        hits_val = str(int(raw_total))
        filters_val = f"from {meta.get('year_from')}" if meta.get("year_from") else ""
    else:
        query_val = _csv_safe("snowball:" + ",".join(meta.get("seeds") or []))
        hits_val = str(int(raw_total))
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
        "notes": f"promoted from quick explore ({qdir.name}, sha256={raw_sha[:12]}); ungated until literature passes",
    }
    rosauto.append_row(proj / "ledgers/SEARCH_LOG.csv", rosauto.SEARCH_HEADER, row)
    return {"promoted_raw": row["raw_output"], "search_log_row": row}


_PACKET_NAME_RE = re.compile(r"review/PACKET_[a-z_]+\.md")
_PACKET_FP_RE = re.compile(r"<!-- packet-fingerprint: [0-9a-f]{64} -->")


def check_quick_leak(root: Path, rep: Optional[rosbase.Report] = None) -> rosbase.Report:
    """Block unpromoted UNGATED_EXPLORATORY quick outputs inside gated project folders. [C138, E158]"""
    rep = rep or rosbase.Report("quick-leak")
    scan_exts = {".md", ".tex", ".txt", ".csv", ".json", ".bib"}
    scan_targets: List[Path] = []
    prop = root / "PROPOSAL.md"
    if prop.is_file() and not prop.is_symlink():
        scan_targets.append(prop)
    for folder in ("manuscript", "submission", "literature", "understanding", "protocol", "review"):
        base = root / folder
        if not base.is_dir() or base.is_symlink():
            continue
        for p in sorted(base.rglob("*")):
            if p.is_symlink() or not p.is_file():
                continue
            if p.name == QUICK_MANIFEST or p.suffix.lower() in scan_exts:
                scan_targets.append(p)

    for p in scan_targets:
        rel = p.relative_to(root).as_posix()
        if p.name == QUICK_MANIFEST:
            rep.block(
                f"[C138, E158] {rel} is an unpromoted quick-mode manifest inside the project; "
                "remove it and promote via `rosctl quick promote` instead"
            )
            continue
        try:
            with p.open("rb") as fh:
                raw = fh.read(MAX_LEAK_SCAN_BYTES)
        except OSError as exc:
            rep.block(f"[C138, E158] {rel} cannot be read for the quick-leak scan ({exc}); fix its permissions")
            continue
        text = raw.decode("utf-8", errors="replace")
        if _PACKET_NAME_RE.fullmatch(rel) and _PACKET_FP_RE.search(text):
            continue  # an OS-written review packet only quotes blockers (incl. this one); scanning it self-blocks forever
        m = _QUICK_LEAK_RE.search(text)
        if m:
            rep.block(
                f"[C138, E158] {rel} contains unpromoted exploratory quick-mode "
                f"marker/path ({m.group(0)!r}); promote via `rosctl quick promote` and pass literature gates instead"
            )
    return rep
