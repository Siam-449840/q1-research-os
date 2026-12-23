"""Discipline registry, domain coverage, controlled knowledge updates and project lessons (v2.0 phase P3)."""

from __future__ import annotations

import csv
import difflib
import io
import json
import re
import shutil
from pathlib import Path
from typing import Callable, Dict, List, Tuple

import rosio
from rosbase import *  # noqa: F401,F403  (layered: base <- proposal <- checks <- know <- stages <- rosctl)
from rosproposal import *  # noqa: F401,F403
from roschecks import *  # noqa: F401,F403
import rosrefs

DISCIPLINE_COLUMNS = ["id", "name", "group", "tier", "reporting_guidelines", "databases", "design_risks",
                      "source_url", "url_status", "url_checked"]
REQUIRED_DISCIPLINE_FIELDS = DISCIPLINE_COLUMNS[:8]
PACK_FILES = ["DOMAIN.md", "DATASETS.md", "METHODS.md", "PITFALLS.md", "REPORTING.md", "JOURNALS.md"]
WEAK_PACK_CHECKED = ["METHODS.md", "PITFALLS.md", "REPORTING.md"]
WEAK_MARKER = "TODO(literature)"
BLANK_PACK = "_template"
DISCIPLINES_TARGET = "core/DISCIPLINES.csv"
MIN_KNOWLEDGE_WORDS = 10
MIN_LESSON_WORDS = 5
LESSONS = "ledgers/LESSONS.csv"
LESSON_HEADER = ["id", "date_utc", "lesson", "evidence"]
DOI_IN_TEXT = re.compile(r"\b10\.\d{4,9}/[^\s,;)\]]+")


# ------------------------------------------------------------------ registry
def load_disciplines(fw: Path, text: str = "") -> Dict[str, Dict[str, str]]:
    """core/DISCIPLINES.csv, validated; a malformed registry stops rosctl instead of guessing. [C87]"""
    raw = text or read_text(fw / DISCIPLINES_TARGET)
    reader = csv.DictReader(io.StringIO(raw))
    if reader.fieldnames != DISCIPLINE_COLUMNS:
        raise SystemExit(f"error: {DISCIPLINES_TARGET} columns must be {','.join(DISCIPLINE_COLUMNS)}")
    out: Dict[str, Dict[str, str]] = {}
    for row in reader:
        did = row.get("id") or ""
        if not re.fullmatch(r"[a-z][a-z0-9-]*", did) or did in out:
            raise SystemExit(f"error: {DISCIPLINES_TARGET}: id '{did}' must be unique, lower-case, a-z0-9-")
        empty = [k for k in REQUIRED_DISCIPLINE_FIELDS if not (row.get(k) or "").strip()]
        if empty:
            raise SystemExit(f"error: {DISCIPLINES_TARGET}: '{did}' has empty {', '.join(empty)}")
        if not row["source_url"].startswith("https://"):
            raise SystemExit(f"error: {DISCIPLINES_TARGET}: '{did}' source_url must be https")
        has_pack = (fw / "domains" / did).is_dir()
        if row["tier"] not in {"A", "B"} or (row["tier"] == "A") != has_pack:
            raise SystemExit(f"error: {DISCIPLINES_TARGET}: '{did}' tier must be A exactly when domains/{did}/ exists")
        out[did] = row
    return out


def url_resolved(row: Dict[str, str]) -> bool:
    status = row.get("url_status") or ""
    return status.isdigit() and 200 <= int(status) < 400


def domain_coverage(fw: Path, state: dict) -> str:
    """deep (hand-checked pack), weak (registry skeleton the agent fills) or none (blank template)."""
    domain = state.get("domain") or BLANK_PACK
    if domain == BLANK_PACK:
        return "none"
    return "deep" if (fw / "domains" / domain).is_dir() else "weak"


COVERAGE_TEXT = {
    "deep": "deep (tier A pack, hand-checked)",
    "weak": "weak (registry skeleton only: the literature gate requires .ros/domain METHODS, PITFALLS and REPORTING "
            "filled from verified references)",
    "none": "none (generic template: run `rosctl domain init <discipline>`; `rosctl domain list` shows them)",
}


def unknown_discipline(fw: Path, did: str) -> str:
    near = difflib.get_close_matches(did, load_disciplines(fw), n=3)
    return f"error: unknown discipline '{did}'" + (f" (did you mean {', '.join(near)}?)" if near else "") + \
        ". `rosctl domain list` shows all."


def write_weak_pack(row: Dict[str, str], dest: Path) -> None:
    """A tier B discipline gets a skeleton built only from its registry row; every gap is marked, nothing invented."""
    dest.mkdir(parents=True, exist_ok=True)
    status = row.get("url_status") or "not checked"
    rosio.atomic_write_text(dest / "DOMAIN.md",
        f"# Domain pack: {row['name']}\n\n"
        f"**Coverage: weak.** This pack was generated from one row of core/DISCIPLINES.csv. The names below are\n"
        f"pointers written by the maintainers (INFERRED); only the source URL was machine-checked\n"
        f"(HTTP {status} on {row.get('url_checked') or 'never'}). Confirm each one at the literature stage.\n\n"
        f"- Discipline id: `{row['id']}` (group: {row['group']})\n"
        f"- Reporting guidelines: {row['reporting_guidelines']}\n"
        f"- Main databases: {row['databases']}\n"
        f"- Typical design risks: {row['design_risks']}\n"
        f"- Source: {row['source_url']}\n\n"
        f"Fill METHODS.md, PITFALLS.md and REPORTING.md from verified references (each must cite at least one\n"
        f"`@citekey` or DOI that is in refs/refs.bib) and delete every `{WEAK_MARKER}` line. The literature gate\n"
        f"checks this.\n")
    prompts = {
        "DATASETS.md": "open datasets used in this discipline, each with its URL, licence and access conditions",
        "METHODS.md": "standard methods and the baselines reviewers expect, each with a verified reference",
        "PITFALLS.md": f"validity traps reviewers attack, starting from: {row['design_risks']}",
        "REPORTING.md": f"the reporting guideline(s) that apply, starting from: {row['reporting_guidelines']}",
        "JOURNALS.md": "venues; quartiles must be re-verified at submission",
    }
    for name, what in prompts.items():
        rosio.atomic_write_text(dest / name, f"# {name[:-3].title()}: {row['name']}\n\n{WEAK_MARKER}: list {what}.\n")


def pack_is_blank(fw: Path, pack: Path) -> bool:
    """True while .ros/domain is still the untouched generic template (safe to replace)."""
    tpl = fw / "domains" / BLANK_PACK
    return all(read_text(pack / n) == read_text(tpl / n) for n in PACK_FILES)


def install_pack(fw: Path, row: Dict[str, str], dest: Path) -> None:
    if row["tier"] == "A":
        shutil.copytree(fw / "domains" / row["id"], dest, dirs_exist_ok=True)
    else:
        write_weak_pack(row, dest)


def cited_refs(text: str, bib: Dict[str, str]) -> Tuple[set, set]:
    """(verified, unverified) citations in text: @citekeys and DOIs, matched against refs.bib."""
    dois = {rosrefs.norm_doi(rosrefs.bib_fields(body).get("doi", "")) for body in bib.values()}
    keys = set(CITE_RE.findall(text))
    found = set(extract_dois(text))
    return (keys & set(bib)) | (found & dois), (keys - set(bib)) | (found - dois)


def check_weak_pack(fw: Path, root: Path, state: dict) -> Report:
    """A weak (registry-only) pack must be filled from verified references before literature passes. [C88]"""
    rep = Report("domain coverage")
    if domain_coverage(fw, state) != "weak":
        return rep
    bib = parse_bib(root / "refs/refs.bib")
    for name in WEAK_PACK_CHECKED:
        text = read_text(root / ".ros/domain" / name)
        verified, unverified = cited_refs(text, bib)
        if WEAK_MARKER in text:
            rep.block(f".ros/domain/{name} still has '{WEAK_MARKER}' lines: fill them from verified sources [C88]")
        if not verified:
            rep.block(f".ros/domain/{name} cites no reference from refs/refs.bib (@citekey or DOI) [C88]")
        for ref in sorted(unverified):
            rep.block(f".ros/domain/{name} cites {ref}, which is not in refs/refs.bib [C88]")
    return rep


# ------------------------------------------------------------------ knowledge updates
def knowledge_dir(fw: Path) -> Path:
    return fw / "knowledge"


def knowledge_target_error(fw: Path, target: str) -> str:
    """Only domain packs and the discipline registry may change through proposals; core rules never do. [C89]"""
    if target == DISCIPLINES_TARGET:
        return ""
    parts = Path(target).parts
    if len(parts) == 3 and parts[0] == "domains" and parts[1] != BLANK_PACK and parts[2] in PACK_FILES \
            and (fw / "domains" / parts[1]).is_dir():
        return ""
    return (f"'{target}' cannot change through a knowledge proposal. Allowed: {DISCIPLINES_TARGET} or "
            f"domains/<tier A pack>/<{'|'.join(PACK_FILES)}>. Core rules (constitution, controls, stages, code, "
            f"skills) change only through a reviewed pull request.")


def source_url(source: str) -> str:
    if re.fullmatch(r"10\.\d{4,9}/\S+", source):
        return f"https://doi.org/{source}"
    return source if source.startswith("https://") else ""


def updated_content(fw: Path, target: str, text: str, source: str, kid: str) -> str:
    current = read_text(fw / target)
    if target != DISCIPLINES_TARGET:
        return f"{current.rstrip()}\n\n{text.strip()}\n\nSource: {source} (knowledge {kid})\n"
    new_row = next(csv.DictReader(io.StringIO(",".join(DISCIPLINE_COLUMNS) + "\n" + text.strip() + "\n")), None)
    if not new_row:
        raise SystemExit("error: a registry proposal must be one CSV row with the DISCIPLINES.csv columns")
    rows = [r for r in csv.DictReader(io.StringIO(current)) if r["id"] != new_row["id"]] + [new_row]
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=DISCIPLINE_COLUMNS, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    load_disciplines(fw, buf.getvalue())  # the proposed registry must still be valid
    return buf.getvalue()


def _proposals(fw: Path) -> List[Path]:
    return sorted((knowledge_dir(fw) / "proposals").glob("K*.json"))


def load_proposal(fw: Path, kid: str) -> dict:
    path = knowledge_dir(fw) / "proposals" / f"{kid}.json"
    if not path.is_file():
        raise SystemExit(f"error: no knowledge proposal {kid}")
    return json.loads(read_text(path))


def save_proposal(fw: Path, prop: dict) -> None:
    path = knowledge_dir(fw) / "proposals" / f"{prop['id']}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    rosio.atomic_write_text(path, json.dumps(prop, indent=2) + "\n")


def propose_knowledge(fw: Path, target: str, text: str, source: str,
                      fetch: Callable = None) -> dict:
    """Record a proposal after checking its target, its text and that its source resolves. Changes nothing. [C89]"""
    err = knowledge_target_error(fw, target)
    if err:
        raise SystemExit(f"error: {err}")
    if target != DISCIPLINES_TARGET and len(text.split()) < MIN_KNOWLEDGE_WORDS:
        raise SystemExit(f"error: the proposed text needs >= {MIN_KNOWLEDGE_WORDS} words")
    url = source_url(source)
    if not url:
        raise SystemExit("error: --source must be a DOI (10.xxxx/...) or an https URL")
    # the registry answers for every DOI; the publisher's page behind it refuses programs (Wiley: HTTP 403, 2026-12-23)
    status = (fetch or rosrefs.http_fetch)(url.replace("https://doi.org/", "https://doi.org/api/handles/", 1), {})[0]
    if not 200 <= status < 400:
        raise SystemExit(f"error: source {url} did not resolve (HTTP {status or 'no answer'}); nothing recorded")
    nums = [int(p.stem[1:]) for p in _proposals(fw) if p.stem[1:].isdigit()]
    kid = f"K{(max(nums) if nums else 0) + 1:04d}"
    updated_content(fw, target, text, source, kid)  # fail now, not at accept, if the result would be invalid
    prop = {"id": kid, "target": target, "text": text.strip(), "source": source, "source_status": status,
            "status": "proposed", "proposed_at": now_utc(), "target_sha256": sha256_file(fw / target)}
    save_proposal(fw, prop)
    return prop


def _bump(fw: Path, action: str, prop: dict) -> int:
    kdir = knowledge_dir(fw)
    version = int((read_text(kdir / "VERSION").strip() or "0")) + 1
    rosio.atomic_write_text(kdir / "VERSION", f"{version}\n")
    rosio.append_text(kdir / "CHANGELOG.md", f"- v{version} {now_utc()} {action} {prop['id']}: {prop['target']} (source {prop['source']})\n")
    return version


def accept_knowledge(fw: Path, kid: str) -> int:
    """Apply a proposal (human only, enforced by the caller), keeping the old bytes for rollback. [C89]"""
    prop = load_proposal(fw, kid)
    if prop["status"] != "proposed":
        raise SystemExit(f"error: {kid} is {prop['status']}, not proposed")
    target = fw / prop["target"]
    if sha256_file(target) != prop["target_sha256"]:
        raise SystemExit(f"error: {prop['target']} changed after {kid} was proposed; propose it again")
    new = updated_content(fw, prop["target"], prop["text"], prop["source"], kid)
    history = knowledge_dir(fw) / "history"
    history.mkdir(parents=True, exist_ok=True)
    rosio.atomic_copy(target, history / f"{kid}.orig")
    rosio.atomic_write_text(target, new)
    prop.update(status="accepted", accepted_at=now_utc(), after_sha256=sha256_file(target))
    save_proposal(fw, prop)
    return _bump(fw, "accept", prop)


def rollback_knowledge(fw: Path, kid: str) -> int:
    """Restore the bytes from before an accepted proposal, only if nothing changed the file since. [C89]"""
    prop = load_proposal(fw, kid)
    if prop["status"] != "accepted":
        raise SystemExit(f"error: {kid} is {prop['status']}; only accepted proposals can be rolled back")
    target = fw / prop["target"]
    if sha256_file(target) != prop["after_sha256"]:
        raise SystemExit(f"error: {prop['target']} changed after {kid} was accepted; roll back the later change first")
    rosio.atomic_copy(knowledge_dir(fw) / "history" / f"{kid}.orig", target)
    prop.update(status="rolled_back", rolled_back_at=now_utc())
    save_proposal(fw, prop)
    return _bump(fw, "rollback", prop)


def list_proposals(fw: Path) -> List[dict]:
    return [json.loads(read_text(p)) for p in _proposals(fw)]


# ------------------------------------------------------------------ lessons
def lesson_evidence_error(root: Path, evidence: str) -> str:
    """A lesson is kept only with checkable evidence: a project file, or a reference in refs.bib. [C90]"""
    if evidence.startswith("@") or DOI_IN_TEXT.fullmatch(evidence):
        verified, _ = cited_refs(evidence, parse_bib(root / "refs/refs.bib"))
        return "" if verified else f"{evidence} is not in refs/refs.bib (`rosctl add-ref` it first)"
    path = (root / evidence).resolve()
    if root.resolve() not in path.parents or not path.is_file():
        return f"{evidence} is not a file in this project"
    return ""
