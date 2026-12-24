"""Automation helpers that write ledgers correctly so neither the researcher nor the agent hand-crafts rows.

Stdlib only. Network calls go through rosrefs.http_fetch (injectable for tests). Every helper is
conservative: when a result is ambiguous it reports candidates instead of guessing.
"""

from __future__ import annotations

import csv
import io
import json
import re
import shutil
import subprocess
import urllib.parse
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import rosio
import rosbase
import rosaccess
import rosrefs

Fetch = Callable[[str, Dict[str, str]], Tuple[int, str]]
SEARCH_HEADER = ["date", "source", "query", "filters", "purpose", "hits", "screened", "included", "raw_output", "notes"]
PROV_HEADER = ["dataset_id", "name", "source_url", "version_or_access_date", "license", "path", "sha256", "size_bytes", "notes",
               "origin", "ethics"]  # origin/ethics appended in v2 so v1 ledgers keep their column positions
ORIGINS = ("public", "owner-collected", "restricted")
ETHICS_RE = re.compile(r"^\s*(approval|approved|exempt(ion)?|waiver|not applicable)\b\s*[:\-]?\s*\S.{4,}", re.I)
IGNORED_FILES = {".DS_Store", "Thumbs.db", "desktop.ini"}  # OS metadata, not data
NUM_HEADER = ["number_id", "value", "manuscript_location", "results_file", "locator", "script", "notes"]
CLAIM_HEADER = ["claim_id", "manuscript_location", "claim_text", "citekey", "evidence_location", "evidence_quote",
                "support_level", "checked_by"]
AI_HEADER = ["timestamp_utc", "tool", "model", "model_version", "purpose", "prompt_ref", "output_ref", "notes"]


def today() -> str:
    return days_ago(0)


def days_ago(n: int) -> str:
    return (datetime.now(timezone.utc) - timedelta(days=n)).strftime("%Y-%m-%d")


def append_row(path: Path, header: List[str], row: Dict[str, str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.exists() or path.stat().st_size == 0
    if not new:
        header = _upgrade_header(path, header)
    fh = io.StringIO()
    w = csv.DictWriter(fh, fieldnames=header, lineterminator="\n", extrasaction="ignore")
    if new:
        w.writeheader()
    w.writerow({k: row.get(k, "") for k in header})
    rosio.append_text(path, fh.getvalue())


def _upgrade_header(path: Path, header: List[str]) -> List[str]:
    """A ledger written by an older version gains the new columns (appended, values kept) before a row is added."""
    with rosio.open_csv(path) as fh:
        reader = csv.DictReader(fh)
        old = list(reader.fieldnames or [])
        rows = list(reader)
    missing = [c for c in header if c not in old]
    if not missing:
        return old
    full = old + missing
    with rosbase.atomic_open(path) as fh:
        w = csv.DictWriter(fh, fieldnames=full, lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    return full


def dataset_files(path: Path) -> List[Path]:
    return sorted(f for f in path.rglob("*") if f.is_file() and f.name not in IGNORED_FILES) if path.is_dir() else [path]


# git rewrites these on read-only commands (`git status` refreshes .git/index; fetch/merge/reset write the rest), so
# they are bookkeeping, not data. HEAD, refs, packed-refs, objects and every tracked file stay in the hash. [E104]
VOLATILE_GIT_FILES = {"index", "FETCH_HEAD", "ORIG_HEAD"}
VOLATILE_GIT_DIRS = {"logs"}


def volatile_git_file(rel: Path) -> bool:
    """True for git bookkeeping inside a .git directory of a cloned dataset: .git/index, .git/FETCH_HEAD,
    .git/ORIG_HEAD and anything under .git/logs/ (reflogs)."""
    parts = rel.parts
    for i, part in enumerate(parts[:-1]):
        if part == ".git":
            rest = parts[i + 1:]
            return (len(rest) == 1 and rest[0] in VOLATILE_GIT_FILES) or rest[0] in VOLATILE_GIT_DIRS
    return False


def dataset_hash(path: Path, sha256: Callable[[Path], str]) -> str:
    """sha256 of a file, or of a folder's sorted 'relative-path TAB file-sha256' lines (so any changed, added or
    removed file changes the hash). Volatile git bookkeeping files of a cloned repository are left out."""
    if path.is_file():
        return sha256(path)
    import hashlib
    lines = "".join(f"{f.relative_to(path).as_posix()}\t{sha256(f)}\n" for f in dataset_files(path)
                    if not volatile_git_file(f.relative_to(path)))
    return hashlib.sha256(lines.encode("utf-8")).hexdigest()


def dataset_size(path: Path) -> int:
    return sum(f.stat().st_size for f in dataset_files(path))


def provenance_problems(row: Dict[str, str], protocol_words: int) -> List[str]:
    """Origin-specific requirements of one DATA_PROVENANCE row (an empty origin means a v1 row: public). [C77]"""
    did = row.get("dataset_id", "?")
    origin = (row.get("origin") or "public").strip().lower()
    src, ethics = row.get("source_url", "").strip(), row.get("ethics", "").strip()
    out = []
    if origin not in ORIGINS:
        return [f"{did}: origin must be one of {', '.join(ORIGINS)}"]
    if not row.get("license", "").strip():
        out.append(f"{did}: license is empty (owner data: state the terms, e.g. 'owner, CC-BY-4.0 on publication')")
    if origin == "public" and not src.startswith(("http://", "https://")):
        out.append(f"{did}: a public dataset needs its http(s) source_url; your own data uses origin=owner-collected")
    if origin != "public":
        if not src:
            out.append(f"{did}: source_url must say where the data came from (collection campaign, agreement reference)")
        if not ETHICS_RE.match(ethics):
            out.append(f"{did}: ethics must be 'approval <committee and reference>', 'exempt: <reason>' or "
                       f"'not applicable: <reason>' [C77,E124]")
    if origin == "owner-collected" and protocol_words < 150:
        out.append(f"{did}: data/COLLECTION_PROTOCOL.md needs >= 150 words (who collected what, when, where, with which "
                   f"instrument, sampling, consent, quality control) [C77]")
    return out


def _record_raw(root: Path, target: Path, row: Dict[str, str]) -> None:
    """The provenance row of a new raw file; without the row the new copy goes too, so the same command works again."""
    try:
        append_row(root / "ledgers/DATA_PROVENANCE.csv", PROV_HEADER, row)
    except OSError:
        shutil.rmtree(target) if target.is_dir() else target.unlink()
        raise


def add_local_dataset(root: Path, src: Path, dataset_id: str, origin: str, license_: str, ethics: str, source: str,
                      name: str, sha256: Callable[[Path], str]) -> Dict[str, str]:
    """Copy the researcher's own or restricted data into data/raw/<id>/, hash it, record provenance, make files
    read-only. Nothing is overwritten. [C77]"""
    if not src.exists():
        raise RuntimeError(f"{src} does not exist")
    if not re.match(r"^[A-Za-z][\w-]{0,30}$", dataset_id):
        raise RuntimeError("--id must be a short identifier such as D1")
    target = root / "data/raw" / dataset_id / src.name
    if target.exists():
        raise RuntimeError(f"{target.relative_to(root)} exists; raw data is never overwritten")
    row = {"dataset_id": dataset_id, "name": name or src.name, "source_url": source, "origin": origin,
           "version_or_access_date": f"added {today()}", "license": license_, "ethics": ethics,
           "path": target.relative_to(root).as_posix(), "notes": "added by rosctl add-data"}
    problems = [m for m in provenance_problems(row, 150) if "COLLECTION_PROTOCOL" not in m]
    if problems:
        raise RuntimeError("; ".join(problems))
    target.parent.mkdir(parents=True, exist_ok=True)
    rosio.atomic_copy(src, target)
    row.update(sha256=dataset_hash(target, sha256), size_bytes=str(dataset_size(target)))
    _record_raw(root, target, row)
    for f in dataset_files(target):
        f.chmod(0o444)
    return row


def slug(text: str, n: int = 40) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:n] or "query"


# ----------------------------------------------------------------------------- search (E81, E86, E15)

OPENALEX_FIELDS = "id,doi,display_name,publication_year,cited_by_count,type,primary_location,authorships"


def openalex_search(query: str, fetch: Fetch, year_from: str = "", per_page: int = 25, attempts: int = 3) -> Tuple[int, str]:
    """Search OpenAlex with a small field selection; retry when a chunked response arrives truncated."""
    params = {"search": query, "per-page": str(per_page), "select": OPENALEX_FIELDS}
    if year_from:
        params["filter"] = f"from_publication_date:{year_from}-01-01"
    url = "https://api.openalex.org/works?" + urllib.parse.urlencode(params)
    status, body = 0, ""
    for _ in range(attempts):
        status, body = fetch(url, {"Accept": "application/json"})
        if status != 200:
            return status, body
        try:
            json.loads(body)
            return status, body
        except ValueError:
            continue  # truncated transfer: retry, never parse a partial body
    raise RuntimeError(f"OpenAlex response stayed truncated after {attempts} attempts; nothing logged")


def run_search(root: Path, query: str, source: str, purpose: str, year_from: str, fetch: Fetch, limit: int = 25) -> Dict[str, str]:
    """Run one search, keep the raw output, and log it. Returns the SEARCH_LOG row (or raises on failure)."""
    import rossearch

    src = source.strip().lower()
    if src in rossearch.BLOCKED_SEARCH_SOURCES:
        raise ValueError(
            f"source '{source}' is refused (shadow libraries and ToS-violating scraping are forbidden); "
            f"use a legal open API: {', '.join(rossearch.BUILTIN_SOURCES)}"
        )
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,40}", src):
        raise ValueError(f"invalid search source name {source!r} (allowed: letters, digits, underscores, hyphens)")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
    raw_dir = (root / "literature/search_raw").resolve()
    raw = (raw_dir / f"{stamp}_{src}_{slug(query)}.json").resolve()
    if raw.parent != raw_dir:
        raise ValueError(f"refused search output path outside literature/search_raw: {raw}")
    raw.parent.mkdir(parents=True, exist_ok=True)
    if src == "openalex":
        status, body = openalex_search(query, fetch, year_from, limit)
        if status != 200:
            raise RuntimeError(f"OpenAlex returned HTTP {status}; nothing logged")
        data = json.loads(body)
        total = int(data.get("meta", {}).get("count", 0))
        data["total"] = total
        data["papers"] = rossearch.normalize_openalex(data)
        rosio.atomic_write_text(raw, json.dumps(data, indent=1))
    elif src in rossearch.PROVIDERS:
        data = rossearch.PROVIDERS[src](query, fetch, year_from, limit)
        total = int(data.get("total", len(data.get("papers", []))))
        rosio.atomic_write_text(raw, json.dumps(data, indent=1))
    else:
        exe = shutil.which("paper-search")
        if not exe:
            raise RuntimeError(
                f"source '{source}' is not built in ({', '.join(rossearch.BUILTIN_SOURCES)}) and needs "
                "the optional paper-search CLI (uv tool install paper-search-mcp); nothing logged"
            )
        cmd = [exe, "search", query, "-n", str(limit), "-s", src] + (["-y", f"{year_from}-"] if year_from else [])
        out = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
        start = out.stdout.find("{")
        if out.returncode != 0 or start < 0:
            raise RuntimeError(f"paper-search failed (exit {out.returncode}); nothing logged")
        data = json.loads(out.stdout[start:])
        if data.get("errors") and not data.get("papers"):
            raise RuntimeError(f"paper-search reported error(s): {data['errors']}; nothing logged")
        total = int(data.get("total", len(data.get("papers", []))))
        rosio.atomic_write_text(raw, json.dumps(data, indent=1))
    filters = [f"from {year_from}"] if year_from else []
    if data.get("sent", query) != query:
        filters.append(f"sent as {data['sent']}")
    row = {"date": today(), "source": src, "query": query, "filters": "; ".join(filters),
           "purpose": purpose, "hits": str(total), "screened": "", "included": "",
           "raw_output": raw.relative_to(root.resolve()).as_posix(), "notes": "logged by rosctl search"}
    append_row(root / "ledgers/SEARCH_LOG.csv", SEARCH_HEADER, row)
    return row


# ----------------------------------------------------------------------------- references (E1-E3, E14, E16)

def make_citekey(bibtex: str, existing: List[str]) -> str:
    f = rosrefs.bib_fields(bibtex.split(",", 1)[1] if "," in bibtex else bibtex)
    family = rosrefs.first_author(f.get("author", "")) or "anon"
    word = next((w for w in re.findall(r"[a-z]{4,}", f.get("title", "").lower())
                 if w not in {"with", "from", "into", "using", "their", "this", "that", "under", "between"}), "work")
    base = f"{family}{f.get('year', 'nd')}{word}"
    key, n = base, 2
    while key in existing:
        key, n = f"{base}{chr(96 + n)}", n + 1
    return key


def clean_bibtex(raw: str) -> str:
    """Registry BibTeX carries web markup: "Business &amp; Economic" breaks LaTeX, and "CO<sub>2</sub>" arrives as
    "CO", a line break, "2". Only markup is repaired; the registered words stay as they are."""
    text = re.sub(r"</?(?:i|b|em|strong|sub|sup|scp|mml:\w+)\b[^>]*>", "", raw.strip())
    text = re.sub(r"(?<=[A-Za-z])[ \t]*\n\s+(?=\d)", "", text)
    text = text.replace("&amp;", r"\&").replace("&lt;", "<").replace("&gt;", ">")
    text = re.sub(r"(\bauthor\s*=\s*[{\"])\s*(?:and\s+)+", r"\1", text)  # a group author without a family name leaves an empty first name
    return re.sub(r"\s*\n\s*", " ", text)


def add_reference(root: Path, doi: str, fetch: Fetch, key: str = "") -> Tuple[str, Dict[str, str]]:
    """Fetch registry BibTeX for a DOI, append it with a stable citekey, and verify it immediately."""
    doi = rosrefs.norm_doi(doi)
    if not re.fullmatch(r"10\.\d{4,9}/\S+", doi):
        raise RuntimeError(f"'{doi}' is not a DOI (it looks like 10.1111/ecog.02881): not added")
    bib_path = root / "refs/refs.bib"
    text = bib_path.read_text(encoding="utf-8") if bib_path.exists() else ""
    entries = {m.group(2): m.group(3) for m in re.finditer(r"@(\w+)\s*\{\s*([^,\s]+)\s*,(.*?)(?=\n@\w+\s*\{|\Z)", text, re.S)}
    for k, body in entries.items():
        if rosrefs.norm_doi(rosrefs.bib_fields(body).get("doi", "")) == doi:
            return k, {"status": "already_present"}
    status, bibtex = fetch(f"https://doi.org/{urllib.parse.quote(doi, safe='/')}", {"Accept": "application/x-bibtex"})
    if status != 200 or "@" not in bibtex:
        raise RuntimeError(f"doi.org returned HTTP {status} for {doi}: not added (never type BibTeX by hand)")
    fields = rosrefs.bib_fields(bibtex.split(",", 1)[-1])
    missing = [f for f in ("title", "author") if not fields.get(f) and not (f == "author" and fields.get("editor"))]
    if missing:
        raise RuntimeError(f"the registry record of {doi} has no {' and no '.join(missing)}, so it cannot be cited from the "
                           "registry: not added. Open https://doi.org/" + doi + ", check the paper, and use another source "
                           "or ask the researcher to add it through Zotero")
    key = key or make_citekey(bibtex, list(entries))
    # some registries send a whole title with spaces as the key; anything up to the first comma is the key
    bibtex = re.sub(r"@(\w+)\s*\{[^,={}]*,", lambda m: f"@{m.group(1)}{{{key},", clean_bibtex(bibtex), count=1)
    bib_path.parent.mkdir(parents=True, exist_ok=True)
    bib_path.touch()
    rosio.append_text(bib_path, ("\n" if text and not text.endswith("\n") else "") + bibtex + "\n")
    body = bibtex.split(",", 1)[1]
    row = rosrefs.verify_bib({key: body}, fetch=fetch, pause_s=0)[0]
    upsert_ledger(root, row)
    return key, row


def upsert_ledger(root: Path, row: Dict[str, str]) -> None:
    path = root / rosrefs.LEDGER
    rows: List[Dict[str, str]] = []
    if path.exists():
        with rosio.open_csv(path) as fh:
            rows = [r for r in csv.DictReader(fh) if r.get("citekey") != row["citekey"]]
    rows.append(row)
    rosrefs.write_ledger(root, [{c: r.get(c, "") for c in rosrefs.COLUMNS} for r in rows])


# ----------------------------------------------------------------------------- source text (E7, E8, E10, E98)

def abstract_from_openalex(work: dict) -> str:
    inv = work.get("abstract_inverted_index") or {}
    pos = sorted((i, w) for w, idx in inv.items() for i in idx)
    text = " ".join(w for _, w in pos)
    return "" if len(text.split()) < 60 and re.search(r"\bVol\.?\s*\d+.*\bpp?\.\s*\d+", text) else text  # a citation line, no abstract


def abstract_from_crossref(doi: str, fetch: Fetch) -> str:
    status, body = fetch(f"https://api.crossref.org/works/{urllib.parse.quote(doi)}", {"Accept": "application/json"})
    try:
        found = json.loads(body)["message"].get("abstract") if status == 200 else ""
    except (ValueError, KeyError, TypeError, AttributeError):
        found = ""
    return rosaccess.xml_to_text(str(found or ""))


def fetch_text(root: Path, key: str, fetch: Fetch, get_bytes=None, env=None) -> str:
    """Save literature/text/<key>.txt with an honest ACCESS header after climbing the legal access ladder
    (rosaccess); the OpenAlex abstract is the last resort. Every attempt is logged in literature/ACCESS_LOG.csv."""
    bib = (root / "refs/refs.bib").read_text(encoding="utf-8")
    m = re.search(rf"@\w+\s*\{{\s*{re.escape(key)}\s*,(.*?)(?=\n@\w+\s*\{{|\Z)", bib, re.S)
    if not m:
        raise RuntimeError(f"'{key}' is not in refs/refs.bib (add it with rosctl add-ref first)")
    fields = rosrefs.bib_fields(m.group(1))
    doi = rosrefs.norm_doi(fields.get("doi", ""))
    expected_title = fields.get("title", "")
    expected_author = rosrefs.first_author(fields.get("author", ""))
    level, work = rosaccess.run(
        root, key, doi, fetch, get_bytes, env,
        expected_title=expected_title, expected_author=expected_author,
    )
    if level:
        return level
    if not doi:
        raise RuntimeError(f"'{key}' has no DOI and no local PDF at literature/pdfs/{key}.pdf")
    abstract, origin = abstract_from_openalex(work), "OpenAlex"
    if not abstract:
        abstract, origin = abstract_from_crossref(doi, fetch), "Crossref"
    if not abstract:
        old = f"literature/text/{key}.txt"
        stays = f"; {old} from an earlier run stays as it was: read it, and delete it if it is no abstract" if (root / old).is_file() else ""
        raise RuntimeError(f"no abstract available for '{key}' and no legal full text found; see {rosaccess.ACCESS_LOG}{stays}")
    out = root / "literature/text" / f"{key}.txt"
    out.parent.mkdir(parents=True, exist_ok=True)
    rosio.atomic_write_text(out, f"ACCESS: abstract-only\nSOURCE: {origin} abstract for doi:{doi} ({today()})\nVERSION: unknown\n\n{abstract}\n")
    return "abstract-only"


# ----------------------------------------------------------------------------- data download (E25, E26, E32)

def download_filename(url: str, dataset_id: str) -> str:
    """Readable file name: URL basename, plus a safe extension inferred from a `format=` query when missing."""
    parsed = urllib.parse.urlparse(url)
    raw_name = Path(urllib.parse.unquote(parsed.path)).name
    name = re.sub(r"[^A-Za-z0-9._-]", "_", raw_name).strip(".") or dataset_id
    if not Path(name).suffix:
        fmt_raw = (urllib.parse.parse_qs(parsed.query).get("format") or [""])[0].lower()
        fmt = re.sub(r"[^a-z0-9]", "", fmt_raw)[:12]
        name = f"{dataset_id}_{name}.{fmt or 'dat'}"
    return name


_SAFE_FILENAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,120}\.[A-Za-z0-9]{1,10}$")


def download_dataset(root: Path, url: str, dataset_id: str, license_: str, name: str, fetch_bytes: Callable[[str], bytes],
                     sha256: Callable[[Path], str]) -> Dict[str, str]:
    if not url.startswith(("http://", "https://")):
        raise RuntimeError("only http(s) sources are accepted")
    if not license_.strip():
        raise RuntimeError("--license is required: read it on the source page; never guess")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,60}", dataset_id):
        raise RuntimeError("invalid --id (use letters, digits, dots, dashes or underscores)")
    cand_name = (name or "").strip()
    if cand_name and ".." not in cand_name and _SAFE_FILENAME_RE.fullmatch(cand_name):
        filename = cand_name
    else:
        filename = download_filename(url, dataset_id)
    root_res = root.resolve()
    raw_root = (root_res / "data/raw").resolve()
    target = (raw_root / dataset_id / filename).resolve()
    if raw_root not in target.parents:
        raise RuntimeError("refused path outside data/raw/")
    if target.exists():
        raise RuntimeError(f"{target.relative_to(root_res)} exists; raw data is never overwritten")
    target.parent.mkdir(parents=True, exist_ok=True)
    rosio.atomic_write_bytes(target, fetch_bytes(url))
    row = {"dataset_id": dataset_id, "name": name or filename, "source_url": url, "origin": "public",
           "version_or_access_date": f"accessed {today()}", "license": license_,
           "path": target.relative_to(root_res).as_posix(), "sha256": sha256(target), "size_bytes": str(target.stat().st_size),
           "notes": "downloaded by rosctl fetch"}
    _record_raw(root, target, row)
    target.chmod(0o444)
    return row


# ----------------------------------------------------------------------------- number provenance (E38, E39, E65)

def locator_candidates(root: Path, value: str, matches: Callable[[str, str], bool], files: List[Path],
                       cells: Optional[List[Tuple[str, str, str]]] = None) -> List[Tuple[str, str]]:
    """All (results_file, locator) cells whose content correctly rounds to `value`. Pass `cells` from
    locator_cells() when looking up many values, so each results file is read and parsed once, not once per value."""
    return [(rel, loc) for rel, loc, cell in (locator_cells(root, files) if cells is None else cells) if matches(value, cell)]


def same_words(value: str, line: str, protocol_line: str) -> bool:
    """The value stands next to the same word in both lines: '24 months', '95% interval', 'below 90%'."""
    def beside(text: str) -> set:
        out = set()
        for m in re.finditer(r"(?<![\w.])" + re.escape(value) + r"(?![\w%]|\.\d)", text):
            before, after = re.search(r"([A-Za-z]{3,})\W{1,3}$", text[:m.start()]), re.match(r"[\W_]{1,3}([A-Za-z]{3,})", text[m.end():])
            out |= {("before", before.group(1).lower())} if before else set()
            out |= {("after", after.group(1).lower().rstrip("s"))} if after else set()
        return out - {("before", w) for w in ("the", "and", "with", "was", "were", "for")}
    return bool(beside(line) & beside(protocol_line))


def locator_cells(root: Path, files: List[Path]) -> List[Tuple[str, str, str]]:
    """(results_file, locator, cell text) for every addressable cell: CSV/TSV cells, JSON leaves, text lines."""
    out: List[Tuple[str, str, str]] = []
    for f in files:
        rel = f.relative_to(root).as_posix()
        suffix = f.suffix.lower()
        if suffix in {".csv", ".tsv"}:
            out += _csv_cells(f, rel)
        elif suffix == ".json":
            try:
                out += [(rel, loc, str(v)) for loc, v in _json_leaves(json.loads(f.read_text(encoding="utf-8")), "$")]
            except ValueError:
                continue
        elif suffix in {".txt", ".log", ".md"}:
            out += [(rel, f"line:{i}", line)
                    for i, line in enumerate(f.read_text(encoding="utf-8", errors="replace").splitlines(), 1)]
    return out


def _csv_cells(f: Path, rel: str) -> List[Tuple[str, str, str]]:
    delim = "\t" if f.suffix.lower() == ".tsv" else ","
    with rosio.open_csv(f) as fh:
        rows = list(csv.DictReader(fh, delimiter=delim))
    if not rows:
        return []
    # the row key is the first column, or the first two or three together in a long table (station, horizon, value)
    names = list(rows[0])
    for width in (1, 2, 3):
        keys = names[:width]
        if len({tuple(r[k] for k in keys) for r in rows}) == len(rows):
            break
    else:
        return []  # no unique locator can address a cell here
    out = []
    for r in rows:
        where = "" if len(rows) == 1 else "&".join(f"{k}={r[k]}" for k in keys) + ":"
        for col, cell in r.items():
            if cell is not None and (len(rows) == 1 and col != names[0] or len(rows) > 1 and col not in keys):
                out.append((rel, where + str(col), cell))
    return out


def _json_leaves(node, path):
    if isinstance(node, dict):
        for k, v in node.items():
            yield from _json_leaves(v, f"{path}.{k}")
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from _json_leaves(v, f"{path}.{i}")
    else:
        yield path, node
