"""Content checks: numbers, citations, statistics, language, code, outputs, review. Split from rosctl.py in v2 P0 without behaviour change."""

from __future__ import annotations

import argparse
import csv
import getpass
import hashlib
import json
import os
import re
import shutil
import subprocess
import struct
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import rosio
from rosbase import *  # noqa: F401,F403  (layered: base <- proposal <- checks <- stages <- rosctl)
from rosproposal import *  # noqa: F401,F403  (layered: base <- proposal <- checks <- stages <- rosctl)
# --------------------------------------------------------------------------- manuscript checks

def manuscript_files(root: Path) -> List[Path]:
    """The paper's own files; the argument map lies beside them and is never paper text. [C144]"""
    d, plan = root / "manuscript", Path(ARGUMENT_MAP).name.lower()
    return sorted(p for p in d.glob("*.md") if not p.name.startswith("_") and p.name.lower() != plan) if d.exists() else []


def body_without_references(text: str) -> str:
    m = re.search(r"^#{1,3}\s+references\b.*$", text, flags=re.I | re.M)
    return text[: m.start()] if m else text


def manuscript_numbers(text: str) -> List[Tuple[int, str]]:
    """(line_no, token) for every number that needs provenance."""
    out: List[Tuple[int, str]] = []
    clean = strip_code(body_without_references(text))
    for ln, line in enumerate(clean.splitlines(), 1):
        if line.lstrip().startswith("#"):
            continue
        line = re.sub(r"\[@[^\]]*\]|\[Source:[^\]]*\]|\]\([^)]*\)|https?://\S+", " ", line)
        line = REF_STRIP_RE.sub(" ", line)
        found = sorted(list(NUMBER_RE.finditer(line)) + list(LEADING_DOT_RE.finditer(line)), key=lambda m: m.start())
        for m in found:
            tok = m.group(0)
            val = to_float(tok)
            if val is None:
                continue
            before = line[: m.start()]
            is_int = bool(re.fullmatch(r"[-−]?[\d,]+", tok))  # 1e1, 2e3, 5% are not bare integers
            is_count = bool(re.search(r"\b[nN]\s*=\s*$", before))  # "n = 2045" is a sample size, not a year
            if is_int and not is_count and (abs(val) <= SKIP_INT_MAX or 1900 <= val <= 2100):
                continue
            op = re.search(r"([<>≤≥])\s*$", before)
            out.append((ln, (op.group(1) if op else "") + tok))
    return out


def number_matches(token: str, value: str) -> bool:
    (op_a, ta), (op_b, tb) = split_ineq(token), split_ineq(value)
    a, b = to_float(ta), to_float(tb)
    if a is None or b is None or op_a != op_b:
        return False
    return abs(a - b) <= 1e-12 or ta.replace(",", "") == tb.replace(",", "")


def resolve_locator(path: Path, locator: str) -> Optional[str]:
    """Return the exact text a locator points to, or None if it does not resolve uniquely.

    Locators: `line:N` (any text file) · `$.key.0.key` (JSON) · `column` (CSV with one data row) ·
    `keycol=keyval:column` (CSV row selected by a key) · `site=A&year=2020:column` (row selected by several keys).
    """
    loc = locator.strip()
    m = re.fullmatch(r"line:(\d+)", loc)
    if m:
        lines = read_text(path).splitlines()
        n = int(m.group(1))
        return lines[n - 1] if 1 <= n <= len(lines) else None
    if loc.startswith("$.") and path.suffix.lower() == ".json":
        try:
            node = json.loads(read_text(path))
        except ValueError:
            return None
        for part in loc[2:].split("."):
            try:
                node = node[int(part)] if isinstance(node, list) else node[part]
            except (KeyError, IndexError, ValueError, TypeError):
                return None
        return None if isinstance(node, (dict, list)) else str(node)
    if path.suffix.lower() in {".csv", ".tsv"}:
        return _csv_cell(path, loc)
    return None


def _csv_cell(path: Path, loc: str) -> Optional[str]:
    delim = "\t" if path.suffix.lower() == ".tsv" else ","
    with rosio.open_csv(path) as fh:
        rows = list(csv.DictReader(fh, delimiter=delim))
    key, _, col = loc.rpartition(":")
    if key:
        one = key.partition("=")
        many = [part.partition("=") for part in key.split("&")]
        keys = many if all(eq and k in (rows[0] if rows else {}) for k, eq, _ in many) else [one]
        rows = [r for r in rows if all((r.get(k) or "").strip() == v.strip() for k, _, v in keys)]
    if len(rows) != 1 or col not in rows[0]:
        return None
    return rows[0][col]


def value_matches_cell(value: str, cell: str) -> bool:
    """Manuscript value must be a correct rounding of a number in the located cell/line; '<.001' must hold for it."""
    op, value = split_ineq(value)
    target = to_float(value)
    if target is None:
        return False
    if op:
        holds = {"<": lambda x: x < target, "≤": lambda x: x <= target, ">": lambda x: x > target, "≥": lambda x: x >= target}[op]
        whole = to_float(cell.strip())
        return any(holds(x) for x in ([whole] if whole is not None else [to_float(t) for t in NUMBER_RE.findall(cell)]) if x is not None)
    tol = 0.5 * 10 ** (-decimals(value)) + 1e-9
    whole = to_float(cell.strip())
    for tok in ([cell.strip()] if whole is not None else NUMBER_RE.findall(cell)):
        x = to_float(tok)
        # "0.45%" must not match a bare proportion 0.45 (a 100x error): a percent matches x*100, a cell that is
        # itself a percent, or a bare number that cannot be a proportion (|x| > 1, e.g. a "pct" column of 45.2)
        direct = not value.endswith("%") or tok.strip().endswith("%") or abs(x if x is not None else 0) > 1
        if x is not None and ((direct and abs(x - target) <= tol) or (value.endswith("%") and abs(x * 100 - target) <= tol)):
            return True
    return False


def exponent_hint(value: str, text: str) -> str:
    """Q1 OS <= 4.1.2 split '4.2e-16' and recorded its exponent '16' as a traced number: say so, and how to fix it."""
    v = (value or "").strip()
    if not v:  # "" would match the exponent of 1e0
        return ""
    for m in re.finditer(SCI_NUMBER, text or ""):
        if sci_to_e(m.group(0)).split("e")[-1].lstrip("+-").lstrip("0") == v.lstrip("0"):
            return (f" - this row holds the exponent of {m.group(0)!r} (recorded by Q1 OS 4.1.2 or older, which split "
                    f"scientific notation): delete the row, then run `rosctl provenance --apply` [E39]")
    return ""


def _check_provenance_row(root: Path, i: int, row: Dict[str, str], rep: Report) -> None:
    rel = row.get("results_file", "").strip()
    if not rel:
        rep.block(f"NUMBER_PROVENANCE row {i}: results_file '{row.get('results_file')}' not found")
        return
    f = (root / rel).resolve()
    if root.resolve() not in f.parents or not f.is_file():
        rep.block(f"NUMBER_PROVENANCE row {i}: results_file '{row.get('results_file')}' not found inside the project")
        return
    cell = resolve_locator(f, row.get("locator", ""))
    if cell is None:
        rep.block(f"NUMBER_PROVENANCE row {i}: locator {row.get('locator')!r} does not resolve uniquely in "
                  f"{row['results_file']} (use line:N, $.json.path, column, keycol=keyval:column, or key1=a&key2=b:column)")
    elif not value_matches_cell(row.get("value", ""), cell):
        rep.block(f"NUMBER_PROVENANCE row {i}: value {row.get('value')!r} is not a correct rounding of "
                  f"{cell.strip()!r} at {row['results_file']} [{row.get('locator')}]"
                  + exponent_hint(row.get("value", ""), cell))


LOCATION_RE = re.compile(r"^(manuscript/[^:]+\.md):(\d+)$")


def _check_location(root: Path, i: int, row: Dict[str, str], lines: Dict[str, Dict[int, List[str]]], rep: Report) -> None:
    """A `file.md:N` location must still hold the value, so edits cannot leave rows bound to old text. [C60]"""
    m = LOCATION_RE.match((row.get("manuscript_location") or "").strip())
    if not m:
        return
    rel, ln = m.group(1), int(m.group(2))
    if rel not in lines:
        mf = root / rel
        lines[rel] = {}
        for n, tok in manuscript_numbers(read_text(mf)) if mf.is_file() else []:
            lines[rel].setdefault(n, []).append(tok)
    if not any(number_matches(tok, row.get("value", "")) for tok in lines[rel].get(ln, [])):
        src = read_text(root / rel).splitlines() if (root / rel).is_file() else []
        hint = exponent_hint(row.get("value", ""), src[ln - 1]) if 1 <= ln <= len(src) else ""
        rep.block(f"NUMBER_PROVENANCE row {i}: value {row.get('value')!r} is not on {rel}:{ln} "
                  + (hint.lstrip(" -") if hint else "(stale location after an edit?) - re-run `rosctl provenance` or "
                     "`rosctl cite-number` [E39,E102]"))


def check_numbers(root: Path) -> Report:
    rep = Report("numbers")
    prov = read_csv(root / "ledgers/NUMBER_PROVENANCE.csv")
    lines: Dict[str, Dict[int, List[str]]] = {}
    for i, row in enumerate(prov, 2):
        _check_provenance_row(root, i, row, rep)
        _check_location(root, i, row, lines, rep)
        if not row.get("script"):
            rep.block(f"NUMBER_PROVENANCE row {i}: 'script' (generator) is empty")
    values = [r.get("value", "") for r in prov]
    untraced: Dict[str, List[str]] = {}
    files = manuscript_files(root)
    if not files:
        rep.block("no manuscript/*.md files")
    for mf in files:
        mf_rel = mf.relative_to(root).as_posix()
        for ln, tok in manuscript_numbers(read_text(mf)):
            if not any(number_matches(tok, v) for v in values):
                untraced.setdefault(tok, []).append(f"{mf_rel}:{ln}")
        for ln, line in enumerate(body_without_references(read_text(mf)).splitlines(), 1):
            for m in CODE_SPAN_NUMBER_RE.finditer(line):
                rep.block(f"{mf_rel}:{ln} bare number {m.group(0)} in a code span escapes provenance; code spans "
                          f"are for versions/seeds/identifiers with their name inside (e.g. `numpy 2.1`) [E39]")
    for tok, places in untraced.items():  # one row covers a value everywhere, so it is one problem
        more = f" (and {len(places) - 1} more place(s))" if len(places) > 1 else ""
        rep.block(f"{places[0]} number {tok} has no row in ledgers/NUMBER_PROVENANCE.csv{more}")
    return rep


def parse_bib(path: Path) -> Dict[str, str]:
    return {m.group(2): m.group(3) for m in BIB_ENTRY_RE.finditer(read_text(path))}


def _misspelt_in_registry(root: Path, key: str, row: Dict[str, str]) -> bool:
    """Same DOI, title and year, a family name one letter apart, and the fetched paper itself prints the name of refs.bib."""
    ours, theirs, text = row.get("first_author_bib", ""), row.get("first_author_registered", ""), f"literature/text/{key}.txt"
    sha = tracked_outputs(root).get(text)
    fetched = bool(sha) and (output_manifest(root).get(text) or {}).get("sha") == sha
    first_page = rosrefs.norm_title(read_text(root / text)[:6000]).split() if fetched else []
    return (rosrefs.near_name(ours, theirs) and (to_float(row.get("title_similarity") or "") or 0) >= 0.98 and not row.get("published_doi")
            and not rosrefs._year_mismatch(row.get("bib_year", ""), row.get("registered_year", "")) and ours in first_page and theirs not in first_page)


def check_bib(root: Path) -> Report:
    """Every entry needs an identifier AND a current registry verification (rosctl verify-refs)."""
    rep = Report("bibliography")
    bib = parse_bib(root / "refs/refs.bib")
    ledger = {r.get("citekey"): r for r in read_csv(root / rosrefs.LEDGER)}
    for key, body in bib.items():
        f = rosrefs.bib_fields(body)
        if not f.get("doi") and not f.get("url"):
            rep.block(f"refs.bib entry '{key}' has neither doi nor url (cannot be verified)")
            continue
        row = ledger.get(key)
        same_id = row and (rosrefs.norm_doi(f["doi"]) == row.get("doi") if f.get("doi") else f.get("url") == row.get("url"))
        if not same_id:
            rep.block(f"'{key}' not verified against a registry - run `rosctl verify-refs`")
        elif row.get("status") in rosrefs.WEAK_OK_STATUSES:
            rep.warn(f"'{key}' is URL-only (reachable, but title/authors not registry-checked)")
        elif row.get("status") == "preprint_superseded":
            pub = row.get("published_doi") or "peer-reviewed version"
            rep.block(f"'{key}' is a superseded preprint (published peer-reviewed DOI: {pub}) - "
                      f"cite the published version via `rosctl add-ref {pub}` [C134, E152]")
        elif row.get("status") == "openreview_not_accepted":
            rep.block(f"'{key}' links to an OpenReview submission that was not accepted ({row.get('venue_status') or 'rejected/withdrawn'}) "
                      f"while citing a peer-reviewed conference venue - fix or remove it [C134, E152]")
        elif row.get("status") == "metadata_mismatch" and _misspelt_in_registry(root, key, row):
            rep.warn(f"'{key}': the registry spells the first author '{row['first_author_registered']}', the paper itself "
                     f"'{row['first_author_bib']}' (literature/text/{key}.txt): the paper's spelling stands")
        elif row.get("status") == "metadata_mismatch":
            rep.block(f"'{key}' failed registry verification: metadata_mismatch: the registry has first author "
                      f"'{row.get('first_author_registered') or '-'}' and year {row.get('registered_year') or '-'}, refs.bib has "
                      f"'{row.get('first_author_bib') or '-'}' and {row.get('bib_year') or '-'} - fix or remove it")
        elif row.get("status") not in rosrefs.OK_STATUSES:
            rep.block(f"'{key}' failed registry verification: {row.get('status')} "
                      f"(registered title: {row.get('registered_title') or '-'}) - fix or remove it")
    return rep


def normalise_quote(text: str) -> str:
    text = re.sub(r"-\s*\n\s*", "", text.lower())  # re-join hyphenated line breaks from PDF text
    return " ".join(re.findall(r"[a-z0-9%.]+", text))


ACCESS_RE = re.compile(r"^ACCESS:\s*(full-text|abstract-only|partial)\b", re.I)
PREPRINT_COPY_RE = re.compile(r"^VERSION:\s*preprint \(host ([^)\s]+)\)", re.M)  # written by rosaccess.version_label
PREFLIGHT_FAIL_RE = re.compile(r"^PREFLIGHT:\s*FAIL\b(.*)$", re.M)
PREFLIGHT_OCR_RE = re.compile(r"^PREFLIGHT:\s*OCR_NEEDED\b(.*)$", re.M)
CONTENT_BAD_RE = re.compile(r"^CONTENT_MATCH:\s*(MISMATCH|GARBLED|PAYWALL_STUB)\b(.*)$", re.M)


def _check_quotes(root: Path, support: List[Dict[str, str]], cited: List[str], rep: Report) -> None:
    """Fail-closed: every cited source has saved text (first line `ACCESS: full-text|abstract-only|partial`)
    and every recorded quote occurs in it. [E7,E8,E10,E97,E98,C135,E153]"""
    # a work registered as a preprint is labelled as one wherever cited (_check_preprints); no second warning
    registered_preprints = {r.get("citekey") for r in read_csv(root / rosrefs.LEDGER) if r.get("work_type") == "preprint"}
    for key in sorted(set(cited)):
        src = root / "literature/text" / f"{key}.txt"
        text = read_text(src)
        m = ACCESS_RE.match(text)
        if not text:
            rep.block(f"'{key}': no saved source text literature/text/{key}.txt - cannot prove it was read [E8,E10]")
        elif not m:
            rep.block(f"literature/text/{key}.txt: first line must be 'ACCESS: full-text', 'ACCESS: abstract-only' or "
                      f"'ACCESS: partial' (truncated input must be declared) [E7,E98]")
        elif m.group(1).lower() != "full-text":
            rep.warn(f"'{key}' cited from {m.group(1).lower()} text only - reviewers must check claims stay within it [E7]")
        header_block = text.split("\n\n", 1)[0]
        pf_fail = PREFLIGHT_FAIL_RE.search(header_block)
        if pf_fail:
            rep.block(f"literature/text/{key}.txt failed PDF page-count preflight ({pf_fail.group(1).strip()}): "
                      f"replace with an intact legal PDF and re-run `rosctl fetch-text {key}` [C135, E153]")
        pf_ocr = PREFLIGHT_OCR_RE.search(header_block)
        if pf_ocr:
            rep.warn(f"literature/text/{key}.txt appears to be a scanned/OCR-needed PDF ({pf_ocr.group(1).strip()}) [C135]")
        cm_bad = CONTENT_BAD_RE.search(header_block)
        if cm_bad:
            rep.block(f"literature/text/{key}.txt flagged {cm_bad.group(1)} ({cm_bad.group(2).strip()}): "
                      f"downloaded PDF does not cleanly match the cited paper [C135, E153]")
        pre = PREPRINT_COPY_RE.search(text)
        if pre and key not in registered_preprints:
            rep.warn(f"'{key}' was read from a preprint copy ({pre.group(1)}): check the published version says the same "
                     f"before relying on its quotes [E14]")
    for r in support:
        if r.get("citekey") not in cited or not r.get("evidence_quote"):
            continue
        src = root / "literature/text" / f"{r.get('citekey')}.txt"
        if src.is_file() and normalise_quote(r["evidence_quote"]) not in normalise_quote(read_text(src)):
            rep.block(f"CLAIM_SUPPORT {r.get('claim_id')}: quote for '{r.get('citekey')}' not found in "
                      f"literature/text/{r.get('citekey')}.txt - misquotation or wrong source [E4,E10]")


def _check_closest_full_text(root: Path, cited: List[str], rep: Report) -> None:
    """Positioning against overlapping work needs the full paper, not an abstract (pilot: positioning 2/5). [C69, E7]"""
    for r in read_csv(root / "literature/CLOSEST_WORK.csv"):
        key = r.get("citekey", "")
        if key in cited and r.get("overlap_with_us") in {"partial", "direct"}:
            m = ACCESS_RE.match(read_text(root / "literature/text" / f"{key}.txt"))
            if not m or m.group(1).lower() != "full-text":
                rep.block(f"'{key}' overlaps with this study ({r.get('overlap_with_us')}) but was read as "
                          f"{m.group(1).lower() if m else 'no text'}: put a legal PDF at literature/pdfs/{key}.pdf and run "
                          f"`rosctl fetch-text {key}` [C69, E7]")


def _check_preprints(root: Path, lines_by_key: Dict[str, List[str]], rep: Report) -> None:
    """Preprints must be labelled as such wherever they are cited. [E14]"""
    for r in read_csv(root / rosrefs.LEDGER):
        if r.get("work_type") == "preprint":
            for line in lines_by_key.get(r.get("citekey", ""), []):
                if "preprint" not in line.lower():
                    rep.block(f"@{r['citekey']} is a preprint (not peer-reviewed) but is cited without saying so: "
                              f"'{line.strip()[:70]}' [E14]")
                    break


# a new sentence, not "Dr. Rahman" or "J. Smith"; after a citation whatever follows ("mRNA rose", "12 sites")
SENTENCE_START_RE = re.compile(
    r"(?<=[.!?।])" + "".join(rf"(?<!\b{a}\.)" for a in ("Dr", "Mr", "Ms", "Prof", "vs", "al", "Fig", "Eq", "No", "cf", "[A-Z]"))
    + r"\s+(?=[\"“'(*_]*[A-Z\u0980-\u09FF])|(?<=\][.;])\s+")


def claim_words(text: str) -> set:
    return set(re.findall(r"[^\W\d_]{4,}", re.sub(r"\[@[^\]]*\]", " ", text).lower()))


def citation_places(root: Path) -> List[Tuple[str, str, str]]:
    """(file.md:N, citekey, sentence) for every manuscript sentence that cites a work. [C07]"""
    return [(f"{mf.relative_to(root).as_posix()}:{ln}", key, s) for mf in manuscript_files(root)
            for ln, line in enumerate(strip_code(body_without_references(read_text(mf))).splitlines(), 1)
            for s in SENTENCE_START_RE.split(line) for key in dict.fromkeys(CITE_RE.findall(s))]


def unsupported_places(root: Path, support: List[Dict[str, str]]) -> List[Tuple[str, str, str]]:
    """Cited sentences without a row of their own. One row speaks for one sentence at its own file:line, never for
    every later claim that leans on the same paper. [C07, E4]"""
    left = citation_places(root)
    rows = {((r.get("manuscript_location") or "").strip(), r.get("citekey"), " ".join((r.get("claim_text") or "").split()).lower())
            for r in support}
    for loc, key, claim in sorted(rows, key=str):
        loc = loc if loc.startswith("manuscript/") else f"manuscript/{loc}"
        same = [p for p in left if p[:2] == (loc, key)]
        if same:
            left.remove(max(same, key=lambda p: len(claim_words(claim) & claim_words(p[2]))))
    return left


def check_citations(root: Path) -> Report:
    rep = check_bib(root)
    rep.title = "citations"
    bib = parse_bib(root / "refs/refs.bib")
    support = read_csv(root / "ledgers/CLAIM_SUPPORT.csv")
    ok_levels = {"supports", "partially_supports", "contrasts"}
    complete = [r for r in support if r.get("evidence_location") and r.get("evidence_quote") and r.get("support_level") in ok_levels]
    used: Dict[str, str] = {}
    lines_by_key: Dict[str, List[str]] = {}
    for mf in manuscript_files(root):
        mf_rel = mf.relative_to(root).as_posix()
        text = strip_code(body_without_references(read_text(mf)))
        for ln, line in enumerate(text.splitlines(), 1):
            loc = f"{mf_rel}:{ln}"
            for m in list(AUTHOR_YEAR_RE.finditer(line)) + list(LATEX_CITE_RE.finditer(line)):
                rep.block(f"{loc} citation {m.group(0).strip()!r} bypasses verification: cite only as [@citekey] [E1]")
            for m in NUMERIC_CITE_RE.finditer(line):
                if len(re.findall(r"\d+", m.group(0))) == 2 and "," in m.group(0):  # [0, 1] may be an interval
                    rep.warn(f"{loc} {m.group(0)} looks like a numeric citation (cite as [@citekey]) or an interval [E1]")
                else:
                    rep.block(f"{loc} numeric citation {m.group(0)} bypasses verification: cite only as [@citekey] [E1]")
            for key in CITE_RE.findall(line):
                used.setdefault(key, f"{mf_rel}:{ln}")
                lines_by_key.setdefault(key, []).append(line)
    for key, loc in sorted(used.items()):
        if key not in bib:
            rep.block(f"{loc} cites @{key} which is not in refs/refs.bib")
    for loc, key, sentence in unsupported_places(root, complete):
        if key in bib:
            rep.block(f"{loc} cites @{key} without a CLAIM_SUPPORT row for this sentence: '{sentence.strip()[:70]}'. Every claim "
                      f"needs its own words from the source: rosctl cite-claim {key} \"<words of the source>\" --at {loc} [C07]")
    claims_of: Dict[Tuple[str, str], set] = {}
    for r in complete:
        claims_of.setdefault((r.get("citekey", ""), normalise_quote(r["evidence_quote"])), set()).add((r.get("claim_text") or "").strip())
    for (key, quote), claims in sorted(claims_of.items()):
        if len(claims) > 1:
            rep.warn(f"@{key}: the same words \"{quote[:60]}\" back {len(claims)} different claims; read each pair again [C07, E4]")
    for key in sorted(set(bib) - set(used)):
        rep.warn(f"refs.bib entry '{key}' is never cited")
    d = root / "manuscript"
    for f in sorted(d.iterdir()) if d.is_dir() else []:
        if f.suffix.lower() in UNCHECKED_SOURCES:
            rep.block(f"manuscript/{f.name}: numbers and citations in {f.suffix} files are not checked; keep the paper in "
                      f"manuscript/*.md and put converted files in submission/ [E39,E1]")
        elif f.suffix == ".md" and f.name.startswith("_"):
            rep.warn(f"manuscript/{f.name} is not checked (leading underscore): it must not be submitted")
    cited = [k for k in used if k in bib]
    _check_quotes(root, support, cited, rep)
    _check_closest_full_text(root, cited, rep)
    _check_preprints(root, lines_by_key, rep)
    return rep


def check_stats(root: Path) -> Report:
    """Recompute p-values from reported test statistics (t, F, chi2, r, z) in the manuscript."""
    rep = Report("stats")
    n = 0
    for mf in manuscript_files(root):
        for res in rosstats.check_text(strip_code(body_without_references(read_text(mf)))):
            n += 1
            if res.problem:
                rep.block(f"{mf.relative_to(root).as_posix()}:{res.line} '{res.text}' is impossible: {res.problem} [C38]")
            elif not res.consistent:
                kind = "DECISION ERROR (significance flips)" if res.decision_error else "inconsistent"
                rep.block(f"{mf.relative_to(root).as_posix()}:{res.line} '{res.text}' is {kind}: recomputed p in "
                          f"[{res.computed_low:.4g}, {res.computed_high:.4g}]")
    if n == 0:
        rep.warn("no APA-style test results found (e.g. 't(23) = 2.45, p = .021'); nothing to recompute")
    return rep


def check_stats_math(root: Path) -> Report:
    """Exact-rational reported-stats consistency (GRIM, CI containment/order, df vs N). [C136, E154]"""
    rep = Report("stats math")
    for mf in manuscript_files(root):
        rel = mf.relative_to(root).as_posix()
        for f in rosstats.check_math_consistency(strip_code(body_without_references(read_text(mf)))):
            rep.block(f"{rel}:{f.line} {f.message}")
    return rep


def check_splits(root: Path) -> Report:
    """Leakage audit: within each fold, no group may appear in both train and test."""
    rep = Report("splits")
    d = root / "results/splits"
    files = sorted(d.glob("*.csv")) if d.is_dir() else []
    na = d / "NOT_APPLICABLE.md"
    if not files:
        if na.is_file() and words(read_text(na)) >= 40:
            rep.warn("split audit marked NOT_APPLICABLE; reviewers will judge the justification")
        else:
            rep.block("no split manifest: write results/splits/*.csv (fold,split,group) from the CV code, "
                      "or justify in results/splits/NOT_APPLICABLE.md (>= 40 words)")
        return rep
    for f in files:
        _audit_split_file(root, f, rep)
    return rep


_SPLIT_ROLE = {"train": "train", "training": "train", "val": "val", "valid": "val", "validation": "val",
               "dev": "val", "test": "test", "testing": "test", "holdout": "test", "hold-out": "test"}


def _audit_split_file(root: Path, f: Path, rep: Report) -> None:
    rel = f.relative_to(root).as_posix()
    seen: Dict[Tuple[str, str], set] = {}
    with rosio.open_csv(f) as fh:
        reader = csv.DictReader(fh)
        if not {"fold", "split", "group"} <= {c.strip() for c in reader.fieldnames or []}:
            rep.block(f"{rel} needs columns fold,split,group")
            return
        for row in reader:
            row = {(k or "").strip(): (v or "").strip() for k, v in row.items()}
            role = _SPLIT_ROLE.get(row["split"].lower(), row["split"].lower())
            seen.setdefault((row["fold"], role), set()).add(row["group"])
    if not seen:
        rep.block(f"{rel} has a header but no rows: write the real fold/split/group assignment [E25]")
        return
    for fold in sorted({fold for fold, _ in seen}):
        roles = {r: g for (fo, r), g in seen.items() if fo == fold}
        for a, b in (("train", "test"), ("train", "val"), ("val", "test")):  # every pair, not only train/test
            leaked = roles.get(a, set()) & roles.get(b, set())
            if leaked:
                rep.block(f"LEAKAGE in {rel} fold {fold}: groups in both {a} and {b}: "
                          f"{', '.join(sorted(leaked)[:5])}")
        for need in ("train", "test"):
            if not roles.get(need):
                rep.block(f"{rel} fold {fold} has no {need} rows")


AI_HEADING_RE = re.compile(
    r"\b(?:generative ai|ai[- ]assisted|ai use|ai tools?|ai disclosure)\b"
    r"|\b(?:use of|declaration of|statement on|disclosure of)\s+(?:generative\s+)?(?:ai|artificial intelligence|large language models?|llms?)\b"
    r"|\b(?:artificial intelligence|large language models?|llms?)\s+(?:use|declaration|statement|disclosure)\b",
    re.I,
)
AI_ACK_BODY_RE = re.compile(
    r"\b(?:generative ai|ai[- ]assisted|ai tools?|artificial intelligence|llms?|large language models?)\b",
    re.I,
)


def ai_declaration_body(text: str) -> str:
    """Return body text of any publisher-standard AI declaration heading (incl. IEEE Acknowledgments with AI disclosure)."""
    clean = strip_code(text)
    heads = list(re.finditer(r"^(#{1,6})\s+(.+)$", clean, re.M))
    chunks = []
    for i, m in enumerate(heads):
        title = m.group(2)
        is_ai_head = bool(AI_HEADING_RE.search(title))
        if is_ai_head or re.search(r"\backnowledg", title, re.I):
            level = len(m.group(1))
            end = next((h.start() for h in heads[i + 1:] if len(h.group(1)) <= level), len(clean))
            body = clean[m.end():end]
            if is_ai_head or AI_ACK_BODY_RE.search(body):
                chunks.append(body)
    return "\n".join(chunks)


def _joint_availability(heads: str) -> bool:
    """'Code and data availability' (Copernicus and others) is both statements under one heading."""
    return bool(re.search(r"\b(?:code|software) (?:and|&) data availability|\bdata (?:and|&) (?:code|software) availability", heads))


def check_manuscript_structure(root: Path) -> Report:
    rep = Report("manuscript")
    text = "\n".join(read_text(p) for p in manuscript_files(root))
    clean = strip_code(text)
    heads_list = [h.strip() for h in re.findall(r"^#{1,3}\s+(.+)$", clean, re.M)]
    low_heads = " | ".join(h.lower() for h in heads_list)
    for sec in MANUSCRIPT_SECTIONS:
        if sec not in low_heads and not (sec.endswith(" availability") and _joint_availability(low_heads)):
            rep.block(f"manuscript is missing a '{sec}' section heading")
    for ph in placeholders(text):
        rep.block(f"placeholder left in manuscript: {ph!r}")
    abstract = find_section(split_sections(text, 2), "abstract") or ""
    if words(abstract) > MAX_ABSTRACT_WORDS:
        rep.warn(f"abstract has {words(abstract)} words; most Q1 journals cap at 150-300")
    for h in sorted(set(re.findall(r"\bH\d+\b", protocol_core(root)))):
        if not re.search(rf"\b{h}\b", text):
            rep.block(f"pre-registered hypothesis {h} is never reported in the manuscript (dropped or renamed) [E60,E80]")
    lim = heading_body(text, "limitation")
    if words(lim) < MIN_LIMITATION_WORDS:
        rep.block(f"Limitations section has {words(lim)} words (< {MIN_LIMITATION_WORDS}); name specific threats and bias direction [E61]")
    return rep


def heading_body(text: str, keyword: str) -> str:
    """Body under the first heading (any level) containing keyword, up to the next heading of the same or higher level."""
    heads = list(re.finditer(r"^(#{1,6})\s+(.+)$", text, re.M))
    for i, m in enumerate(heads):
        if keyword in m.group(2).lower():
            level = len(m.group(1))
            end = next((h.start() for h in heads[i + 1:] if len(h.group(1)) <= level), len(text))
            return text[m.end():end]
    return ""


# --------------------------------------------------------------------------- v1.2 controls (see core/ERROR_CONTROLS.csv)

def _wrap(title: str, findings: Tuple[List[str], List[str]]) -> Report:
    rep = Report(title)
    for b in findings[0]:
        rep.block(b)
    for w in findings[1]:
        rep.warn(w)
    return rep


def manuscript_text(root: Path) -> str:
    return "\n".join(strip_code(body_without_references(read_text(p))) for p in manuscript_files(root))


def check_language(root: Path) -> Report:
    return _wrap("language", rosqa.check_language("manuscript", manuscript_text(root)))


def analysis_code_files(root: Path) -> List[Path]:
    """Live analysis code for static lint. analysis/archive/ holds verbatim copies of superseded scripts kept as
    provenance: they are never edited (that would break their recorded hashes), so they are not linted; they stay
    hashed as run inputs (analysis_inputs) and in the output manifest."""
    exts = {".py", ".r", ".jl", ".m"}
    out = []
    for p in (root / "analysis").rglob("*") if (root / "analysis").is_dir() else []:
        parts = p.relative_to(root / "analysis").parts
        if p.is_file() and p.suffix.lower() in exts and "tests" not in parts and parts[0] != "archive":
            out.append(p)
    return sorted(out)


def check_code(root: Path) -> Report:
    rep = _wrap("code", rosqa.check_code(analysis_code_files(root), root))
    coded = [r for r in read_csv(root / "data/SCHEMA.csv")
             if r.get("type") == "categorical" and r.get("coded_numeric", "").lower() == "yes"]
    rep.extend(_wrap("factors", rosqa.check_factor_formulas(analysis_code_files(root), root, coded)))
    return rep


def check_schema(root: Path) -> Report:
    rep = _wrap("schema", rosqa.check_schema(root))
    rep.extend(_wrap("privacy", rosqa.check_pii(root)))
    return rep


def check_cleaning_log(root: Path) -> Report:
    """Processed data must come with a cleaning log: what was removed, by which rule and script. [E34]"""
    rep = Report("cleaning")
    processed = [p for p in (root / "data/processed").rglob("*") if p.is_file() and p.name != ".gitkeep"]
    if not processed:
        return rep
    rows = read_csv(root / "ledgers/DATA_CLEANING_LOG.csv")
    if not rows:
        rep.block("data/processed has files but ledgers/DATA_CLEANING_LOG.csv is empty: log every filter, imputation "
                  "and outlier rule with rows_in/rows_out [E34]")
    for i, r in enumerate(rows, 2):
        a, b = to_float(r.get("rows_in", "")), to_float(r.get("rows_out", ""))
        if a is None or b is None or b > a or b < 0:
            rep.block(f"DATA_CLEANING_LOG row {i}: rows_in/rows_out must be non-negative numbers with rows_out <= rows_in [E34]")
        script_rel = r.get("script", "").strip()
        script_path = (root / script_rel).resolve() if script_rel else None
        if not r.get("rule") or not script_path or root.resolve() not in script_path.parents or not script_path.is_file():
            rep.block(f"DATA_CLEANING_LOG row {i}: needs the rule and an existing script [E34]")
    return rep


def check_injection(root: Path, state: dict) -> Report:
    """Text from papers/web pages is data, never instructions; flagged files need a human acknowledgement. [E107]"""
    rep = Report("injection")
    acks = state.get("injection_acks", {})
    scan_dirs = [root / "literature", root / "submission/guide", root / "submission/exemplars", root / "review"]
    for base in scan_dirs:
        if not base.is_dir():
            continue
        for f in sorted(base.rglob("*")):
            if base.name == "review" and f.name.startswith("PACKET_"):
                continue  # OS-generated review packets quote gate blockers verbatim; never self-flag
            if f.is_file() and f.suffix.lower() in {".txt", ".md", ".html", ".json", ".csv"}:
                raw = f.read_text(encoding="utf-8", errors="replace")
                found = rosqa.scan_injection(raw)
                rel = f.relative_to(root).as_posix()
                if found and acks.get(rel) != sha256_file(f):
                    rep.block(f"possible prompt injection in {rel}: {found} - owner must inspect and run "
                              f"`rosctl ack-injection {rel}` [E107]")
    return rep


def check_participant_quotes(root: Path) -> Report:
    sources = [p for p in (root / "data/raw").rglob("*") if p.is_file() and p.suffix.lower() in {".txt", ".md", ".csv"}]
    return _wrap("participant quotes", rosqa.check_participant_quotes(manuscript_text(root), sources))


_SCOPED_AI_TASK = (
    r"(?!\s+(?:to|for|in|during)\s+"
    r"(?:(?:generate|create|alter|produce|edit|fabricate|manipulate|run|conduct|perform|write|draft)\s+)?"
    r"(?:raw\s+|primary\s+|data[- ]bearing\s+|original\s+|statistical\s+|experimental\s+)?"
    r"(?:figures?|images?|plots?|charts?|data(?:\s+(?:analysis|collection|cleaning|processing|generation))?|"
    r"analysis|analyses|results|tables?|code|experiments?|citations?|references?|peer\s+review))"
)
AI_DENIAL_RE = re.compile(
    rf"\bno\s+(?:generative\s+)?(?:ai|llm|artificial\s+intelligence)\s+(?:tools?\s+|technologies?\s+)?(?:was|were)\s+used\b{_SCOPED_AI_TASK}"
    rf"|\b(?:did\s+not|never)\s+use\s+(?:any\s+)?(?:generative\s+)?(?:ai|llms?|chatgpt|claude|gemini|codex)\b{_SCOPED_AI_TASK}"
    r"|\bprepared\s+without\s+(?:any\s+)?(?:generative\s+)?(?:ai|llm)\s+(?:assistance|tools?)\b",
    re.I,
)


def check_ai_log(root: Path) -> Report:
    """AI-assisted steps must be logged (tool, model, version, date, purpose) and never denied. [E75,E108]"""
    rep = Report("ai log")
    rows = [r for r in read_csv(root / "ledgers/AI_USAGE_LOG.csv") if r.get("tool") and r.get("model") and r.get("purpose")]
    if not rows:
        rep.block("ledgers/AI_USAGE_LOG.csv needs >= 1 row with tool, model, model_version, date and purpose [E108]")
    texts = [*manuscript_files(root), root / "submission/COVER_LETTER.md", root / "submission/TITLE_PAGE.md"]
    if rows and any(AI_DENIAL_RE.search(read_text(p)) for p in texts):
        rep.block(
            "the text denies AI use, contradicting ledgers/AI_USAGE_LOG.csv "
            "(never hide logged AI assistance — disclose exact tools and tasks truthfully) [E75, C117]"
        )
    return rep


def output_manifest(root: Path) -> Dict[str, dict]:
    """Latest logged-run record for every output path: {path: {sha, inputs, command, at}}."""
    latest: Dict[str, dict] = {}
    path = root / OUTPUT_MANIFEST
    for line in read_text(path).splitlines():
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        for p, sha in entry.get("outputs", {}).items():
            latest[p] = {"sha": sha, "inputs": entry.get("inputs", {}), "command": entry.get("command"), "at": entry.get("at"),
                         "row": hashlib.sha256(line.encode("utf-8")).hexdigest()}
    return latest


def tracked_outputs(root: Path) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for d in OUTPUT_DIRS:
        for p in (root / d).rglob("*") if (root / d).is_dir() else []:
            if p.is_file() and p.name != ".gitkeep" and p.name not in OS_METADATA_FILES:
                out[p.relative_to(root).as_posix()] = sha256_file(p)
    for rel in OUTPUT_FILES:  # the template ships a header-only copy; only rows need a producing run
        if len([ln for ln in read_text(root / rel).splitlines() if ln.strip()]) > 1:
            out[rel] = sha256_file(root / rel)
    return out


def analysis_inputs(root: Path) -> Dict[str, str]:
    out = {p.relative_to(root).as_posix(): sha256_file(p) for p in (root / "analysis").rglob("*")
           if p.is_file() and "__pycache__" not in p.parts} if (root / "analysis").is_dir() else {}
    flow = root / "manuscript/flowchart.json"
    if flow.is_file():
        out["manuscript/flowchart.json"] = sha256_file(flow)
    return out


RETAINED_RUNS = Path("ledgers/RETAINED_RUNS.jsonl")


def retained_entry_hash(entry: dict) -> str:
    body = {k: v for k, v in entry.items() if k != "hash"}
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def read_retained(root: Path) -> Tuple[List[dict], List[str]]:
    """Entries of the hash-chained RETAINED_RUNS ledger (written only by the owner's `rosctl retain-run`) and every
    problem: broken chain, or an entry with no matching 'retain-run' entry in STAGE_MANIFEST (typed by hand)."""
    entries, problems, prev = [], [], ""
    path = root / RETAINED_RUNS
    lines = read_text(path).splitlines() if path.exists() else []
    if not lines:
        return entries, problems
    chained = set()
    for line in read_text(root / "ledgers/STAGE_MANIFEST.jsonl").splitlines():
        try:
            m = json.loads(line)
        except ValueError:
            continue
        if m.get("event") == "retain-run":
            chained.add(m.get("retained"))
    for n, line in enumerate(lines, 1):
        try:
            entry = json.loads(line)
        except ValueError:
            problems.append(f"{RETAINED_RUNS} line {n} is not valid JSON [E31]")
            break
        if entry.get("seq") != n or entry.get("prev") != prev or entry.get("hash") != retained_entry_hash(entry):
            problems.append(f"{RETAINED_RUNS} line {n} breaks the hash chain (edited, removed or reordered) [E31]")
            break
        if entry["hash"] not in chained:
            problems.append(f"{RETAINED_RUNS} line {n} has no 'retain-run' entry in STAGE_MANIFEST: only the owner's "
                            f"`rosctl retain-run` may write it [E31]")
            break
        entries.append(entry)
        prev = entry["hash"]
    return entries, problems


def check_source_origin(root: Path) -> Report:
    """A source text nobody fetched is invented reading: found where the reading is judged, not first at the analysis. [C63,E8]"""
    rep = Report("source texts")
    manifest = output_manifest(root)
    for path, sha in sorted(tracked_outputs(root).items()):
        if path.startswith("literature/text/") and (manifest.get(path) or {}).get("sha") != sha:
            rep.block(f"{path} was not produced by `rosctl fetch-text` or `rosctl deposit` (hand-written, edited or copied): remove it "
                      f"and fetch the source [C63,E8]")
    return rep


def check_outputs(root: Path) -> Report:
    """Every output file must be byte-identical to what a logged run produced, and not stale. [E31,E49,E50,E102,E128]

    Files of a failed or aborted run that the owner retained with `rosctl retain-run` are a warning while every byte
    matches the retained SHA-256; a changed or missing retained file, or one cited as evidence, blocks."""
    rep = Report("outputs")
    manifest = output_manifest(root)
    for n, line in enumerate(read_text(root / OUTPUT_MANIFEST).splitlines(), 1):
        if not line.strip():
            continue
        try:
            json.loads(line)
        except ValueError:
            rep.block(f"{OUTPUT_MANIFEST} line {n} is not valid JSON (edited by hand?): output provenance cannot be "
                      "verified; restore it from git [E31]")
    scripts = {r.get("results_file"): r.get("script") for r in read_csv(root / "ledgers/NUMBER_PROVENANCE.csv")}
    scripts.update({r.get("figure_file"): r.get("script") for r in read_csv(root / "ledgers/FIGURE_MANIFEST.csv")})
    current_inputs = analysis_inputs(root)
    retained, problems = read_retained(root)
    for msg in problems:
        rep.block(msg)
    kept = {p: (sha, e) for e in retained for p, sha in e.get("files", {}).items()}
    outputs = tracked_outputs(root)
    retained_ok: Dict[str, int] = {}
    for path in sorted(set(kept) - set(outputs)):
        rep.block(f"{path} of retained run {kept[path][1]['folder']} is missing: results are never deleted (Rule 8) [E31]")
    for path, sha in sorted(outputs.items()):
        rec = manifest.get(path)
        if (rec is None or rec["sha"] != sha) and path in kept:
            r_sha, entry = kept[path]
            if r_sha != sha:
                rep.block(f"{path} changed after the owner retained run {entry['folder']} (retained files are read-only) [E31]")
            elif path in scripts:
                rep.block(f"{path} belongs to retained (failed/aborted) run {entry['folder']} and is cited in "
                          f"NUMBER_PROVENANCE/FIGURE_MANIFEST: a retained run is never evidence [E31]")
            else:
                retained_ok[entry["folder"]] = retained_ok.get(entry["folder"], 0) + 1
            continue
        if rec is None or rec["sha"] != sha:
            how = {"literature/text": "`rosctl fetch-text`", "ledgers/RECOMPUTATION_AUDIT.csv": "a logged re-computation script"}
            hint = next((v for k, v in how.items() if path.startswith(k)), "a logged `rosctl run`")
            rep.block(f"{path} was not produced by {hint} (hand-written, edited or copied) [E31,E49,E50]")
            continue
        script = scripts.get(path)
        if script and script in rec["inputs"] and current_inputs.get(script) != rec["inputs"][script]:
            rep.block(f"{path} is STALE: {script} changed after the run that produced it; re-run [E102,E128]")
    for e in retained:
        if retained_ok.get(e["folder"]):
            rep.warn(f"{e['folder']}: {retained_ok[e['folder']]} file(s) of a failed/aborted run retained by the owner "
                     f"({e['at']}): {e['reason']} [E31]")
    return rep


def check_environment(root: Path) -> Report:
    """Pinned environment and registry-verified dependencies. [E57,E105]"""
    rep = Report("environment")
    locks = [p for p in ("uv.lock", "renv.lock", "poetry.lock", "requirements.txt", "environment.lock.yml") if (root / p).is_file()]
    if not locks:
        rep.block("no environment lock file (uv.lock, renv.lock, poetry.lock or pinned requirements.txt) [E57]")
    req = root / "requirements.txt"
    if req.is_file():
        pins = rosrefs.constraint_files(root)
        for f in [req, *pins]:
            for line in read_text(f).splitlines():
                spec = line.split("#")[0].strip()
                if spec and "==" not in spec and not (f == req and any(re.fullmatch(rf"(?:-c|--constraint)[ =]\s*{re.escape(p.name)}", spec) for p in pins)):
                    rep.block(f"{f.name} line '{spec}' is not pinned with '==' [E57]")
    declared = rosrefs.declared_dependencies(root)
    ledger = {(r.get("ecosystem"), r.get("package")): r for r in read_csv(root / rosrefs.DEP_LEDGER)}
    for eco, name in declared:
        row = ledger.get((eco, name))
        if row is None:
            rep.block(f"dependency '{name}' ({eco}) not verified - run `rosctl verify-deps` before installing [E105]")
        elif row.get("status") != "verified":
            rep.block(f"dependency '{name}' failed verification: {row.get('status')} "
                      + ("(the registry gave no usable answer: run `rosctl verify-deps` again) [E105]" if str(row.get("status")).startswith("error_")
                         else "(possible hallucinated or squatted package) [E105]"))
    return rep


def test_files(root: Path) -> Dict[str, str]:
    files: Dict[str, str] = {}
    for d in ("analysis/tests", "analysis/eval"):
        for p in (root / d).rglob("*") if (root / d).is_dir() else []:
            if p.is_file() and "__pycache__" not in p.parts and p.name != ".gitkeep":
                files[p.relative_to(root).as_posix()] = sha256_file(p)
    return files


def check_test_lock(root: Path, state: dict) -> Report:
    """After the analysis stage passes, tests and evaluation code are locked; changing them needs the owner. [E99,E51]"""
    rep = Report("test lock")
    lock = state.get("tests_lock")
    if not lock:
        return rep
    now = test_files(root)
    for path, sha in lock.items():
        if now.get(path) != sha:
            rep.block(f"{path} {'deleted' if path not in now else 'modified'} after the analysis-stage test lock - fixing the code, not "
                      f"the test, is required; owner may run `rosctl relock-tests` with a reason [E99]")
    return rep


MAX_REL_TOLERANCE = 0.05  # a re-computation that only agrees within 5% is not an independent confirmation


def check_recompute(root: Path) -> Report:
    rep = Report("recompute")
    rows = read_csv(root / "ledgers/RECOMPUTATION_AUDIT.csv")
    if not rows:
        rep.block("ledgers/RECOMPUTATION_AUDIT.csv has no rows")
    for i, r in enumerate(rows, 2):
        a, b = to_float(r.get("primary_value", "")), to_float(r.get("independent_value", ""))
        if a is None or b is None:
            rep.block(f"row {i}: primary_value/independent_value not numeric")
            continue
        if r.get("primary_method", "").strip().lower() == r.get("independent_method", "").strip().lower():
            rep.block(f"row {i}: independent_method must differ from primary_method")
        raw_atol = to_float(r.get("abs_tolerance", ""))
        raw_rtol = to_float(r.get("rel_tolerance", ""))
        atol = 1e-6 if raw_atol is None else raw_atol
        rtol = 1e-3 if raw_rtol is None else raw_rtol
        scale = max(abs(a), abs(b))
        if atol < 0 or rtol < 0 or rtol >= MAX_REL_TOLERANCE or (atol > 1e-6 and atol >= MAX_REL_TOLERANCE * scale):
            rep.block(f"row {i} ({r.get('stat_id')}): tolerance abs={atol} rel={rtol} is negative or inflated "
                      f"(must stay below {MAX_REL_TOLERANCE:.0%} of the value); a wide tolerance hides a mismatch [E31]")
            continue
        if abs(a - b) > max(atol, rtol * max(abs(a), abs(b))):
            rep.block(f"row {i} ({r.get('stat_id')}): {a} vs {b} exceeds tolerance - STOP and investigate")
    covered = {r.get("hypothesis_id", "").upper() for r in rows}
    for h in sorted(set(re.findall(r"\bH\d+\b", protocol_core(root)))):
        if h not in covered:
            rep.block(f"hypothesis {h} (from PROTOCOL.md) has no re-computed statistic")
    return rep


def check_review(root: Path) -> Report:
    rep = Report("review")
    scores = {r.get("dimension", "").strip().lower(): r for r in read_csv(root / "review/Q1_SCORECARD.csv")}
    for dim in RUBRIC_DIMENSIONS:
        row = scores.get(dim)
        if row is None:
            rep.block(f"Q1_SCORECARD.csv missing dimension '{dim}'")
            continue
        s = to_float(row.get("score", ""))
        if s is None or not 1 <= s <= 5:
            rep.block(f"dimension '{dim}': score must be 1-5")
        elif s < MIN_RUBRIC_SCORE:
            rep.block(f"dimension '{dim}' scored {s:g} (< {MIN_RUBRIC_SCORE}); fix and re-review")
        if not row.get("evidence"):
            rep.block(f"dimension '{dim}': evidence column empty (scores need justification)")
        if row.get("reviewer", "").strip().lower() in SELF_REVIEWERS:
            rep.block(f"dimension '{dim}': reviewer '{row.get('reviewer')}' is not independent")
    # C71 counts the current opinion of each reviewer role. For each role (REVIEW_<role>_v<N>.md) and each
    # dimension, the score comes from the highest revision N of that role that scored the dimension, so a
    # superseded v1 score does not block forever after a v2 re-review, and a re-review that leaves a dimension
    # out cannot drop that role's earlier (possibly lower) score. A file without _v<N> counts as revision 0.
    latest: Dict[str, Dict[str, Tuple[int, List[float]]]] = {}
    for p in (root / "review").glob("REVIEW_*.md"):
        m = re.match(r"^REVIEW_(.+?)(?:_v(\d+))?\.md$", p.name)
        if not m:
            continue
        role, rev = m.group(1).lower(), int(m.group(2) or 0)
        for dim, val in re.findall(r"^SCORE\|([a-z_]+)\|(\d(?:\.\d)?)\b", read_text(p), re.M):
            cur = latest.setdefault(role, {}).get(dim)
            if cur is None or rev > cur[0]:
                latest[role][dim] = (rev, [float(val)])
            elif rev == cur[0]:
                cur[1].append(float(val))
    given: Dict[str, List[float]] = {}
    for dims in latest.values():
        for dim, (_, vals) in dims.items():
            given.setdefault(dim, []).extend(vals)
    for dim in RUBRIC_DIMENSIONS:
        s_card = to_float((scores.get(dim) or {}).get("score", ""))
        if dim not in given:
            rep.block(f"no reviewer wrote 'SCORE|{dim}|<1-5>|<evidence>' in a REVIEW file: the scorecard must come "
                      f"from reviewers, not be typed [C71]")
        elif s_card is not None and s_card > min(given[dim]):
            rep.block(f"scorecard '{dim}' = {s_card:g} exceeds the lowest reviewer score {min(given[dim]):g} [C71]")
    for role in REVIEW_ROLES:
        reports = list((root / "review").glob(f"REVIEW_{role}*.md"))
        if not reports or max(words(read_text(p)) for p in reports) < MIN_REVIEW_WORDS:
            rep.block(f"missing review/REVIEW_{role}_vN.md (>= {MIN_REVIEW_WORDS} words) from an independent reviewer")
    if not list((root / "review").glob("REVIEW_stats*.md")):
        rep.warn("no statistical auditor has read the paper: rosctl review-run stats --brain <claude|codex|opencode>")
    issues = read_csv(root / "review/ISSUES.csv")
    if not issues:
        rep.block("review/ISSUES.csv is empty - a real adversarial review always finds issues")
    for r in issues:
        if r.get("severity", "").lower() == "major" and r.get("status", "").lower() not in {"resolved", "justified"}:
            rep.block(f"major issue {r.get('issue_id')} is '{r.get('status')}' (must be resolved or justified)")
        elif r.get("status", "").lower() == "open":
            rep.warn(f"minor issue {r.get('issue_id')} still open")
    return rep


