"""Stage gates (order in core/STAGES.csv), cumulative gate runner and human-control loading. Split from rosctl.py in v2 P0 without behaviour change."""

from __future__ import annotations

import argparse
import contextlib
import contextvars
import copy
import csv
import fnmatch
import hashlib
import json
import os
import re
import shutil
import subprocess
import struct
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import rosio
from rosbase import *  # noqa: F401,F403  (layered: base <- proposal <- checks <- stages <- rosctl)
from rosproposal import *  # noqa: F401,F403  (layered: base <- proposal <- checks <- stages <- rosctl)
from roschecks import *  # noqa: F401,F403  (layered: base <- proposal <- checks <- stages <- rosctl)
from roschecks import _wrap  # noqa: F401
from rosknow import *  # noqa: F401,F403
import rosattrib  # noqa: E402  (no credit to AI, nothing internal in a package)
import rosowner  # noqa: E402  (the researcher's signature)
import rosreview  # noqa: E402  (who wrote each review)
import rosloop  # noqa: E402  (proposal loop; imports roschecks, below this layer)
import rosmanu  # noqa: E402  (v3.2 manuscript architecture)
import rosv4  # noqa: E402  (v4.0 fail-closed integrity & presentation gates)
import roshermes  # noqa: E402  (v4.0 local learning agent)
import roshuman  # noqa: E402  (v4.0 human_review stage & deep revision loop)
import roslatex  # noqa: E402  (v4.0 LaTeX-first submission & Aries EM 2025 compliance)
import roscontext  # noqa: E402  (v4.0 read-before-work context manifest & verbatim summary gate)
import rosscope  # noqa: E402  (v4.0 scope-creep, analysis hygiene, output/secret hygiene gates)
import roslang  # noqa: E402  (v4.0 Stage 0 writing_profile & academic language linter)
import rosscreen  # noqa: E402  (v4.1 structured literature screening & PRISMA 2020 gate)
import rossnowball  # noqa: E402  (v4.1 citation tracing)
import rosquick  # noqa: E402  (v4.1 5-min exploratory mode & quick-leak guard)
import rospdfimg  # noqa: E402  (v4.1 Poppler PDF figure extraction & manifest check)
import rosgraph  # noqa: E402  (v4.1 offline citation graph & derived Obsidian export)
import roseval  # noqa: E402  (v4.1 multi-LLM behavioral eval harness)
from rosloop import check_proposal_lock, proposal_findings, track_problems  # noqa: E402,F401  (named in core/CONTROLS.csv)
from roshermes import check_hermes_rules  # noqa: E402,F401  (named in core/CONTROLS.csv)
from roshuman import check_human_review_lock  # noqa: E402,F401  (named in core/CONTROLS.csv)
from roslatex import check_blind_review, check_latex_submission  # noqa: E402,F401  (named in core/CONTROLS.csv)
from roscontext import check_context_summary  # noqa: E402,F401  (named in core/CONTROLS.csv)
from roslang import check_academic_language, check_writing_profile  # noqa: E402,F401  (named in core/CONTROLS.csv)
from rosscreen import check_screening  # noqa: E402,F401  (named in core/CONTROLS.csv)
from rosquick import check_quick_leak  # noqa: E402,F401  (named in core/CONTROLS.csv)
from rospdfimg import check_extracted_figures  # noqa: E402,F401  (named in core/CONTROLS.csv)
from rosgraph import check_graph_sync  # noqa: E402,F401  (named in core/CONTROLS.csv)
from roseval import check_eval_integrity  # noqa: E402,F401  (named in core/CONTROLS.csv)
from rosscope import (  # noqa: E402,F401  (named in core/CONTROLS.csv)
    check_analysis_hygiene,
    check_output_hygiene,
    check_scope_creep,
)
from rosv4 import (  # noqa: E402,F401  (named in core/CONTROLS.csv)
    check_captions,
    check_cleaning_truth,
    check_figure_consistency,
    check_ledger_integrity,
    check_reference_completeness,
    check_stats_rigor,
    sync_captions,
)
# --------------------------------------------------------------------------- stage checks

def require_file(root: Path, rel: str, rep: Report, min_words: int = 1) -> str:
    text = read_text(root / rel)
    if not text:
        rep.block(f"{rel} missing")
    elif words(text) < min_words:
        rep.block(f"{rel} has {words(text)} words (< {min_words})")
    for ph in placeholders(text):
        rep.block(f"{rel}: placeholder {ph!r}")
    return text


def stage_intake(root: Path, state: dict) -> Report:
    if rosloop.project_track(state) == "A":  # the draft proposal is checked at `rosctl approve proposal` [C102]
        rep = rosloop.check_brief(root)
        source = copied_from(root, "\n".join(rosloop.heading_body(read_text(root / rosloop.BRIEF), p) for p in rosloop.BRIEF_PARTS))
        if source.startswith("notes/"):
            rep.warn(f"{rosloop.BRIEF} stands word for word in {source}: the researcher says the chosen idea in their own words [C104]")
        rep.extend(check_claude_settings(root))
        for p in rosloop.track_problems(root, state, read_manifest(root)[0]):
            rep.block(p)
        return rep
    rep = lint_proposal(root / "PROPOSAL.md")
    rep.extend(_wrap("neutral questions", rosqa.check_neutral_questions(read_text(root / "PROPOSAL.md"))))
    rep.extend(check_claude_settings(root))
    if proposal_paths(read_text(root / "PROPOSAL.md"))[0] == "own":
        require_file(root, OWNER_METHOD, rep, MIN_OWNER_METHOD_WORDS)  # an intake input: edits make approvals stale [C84]
    for p in rosloop.track_problems(root, state, read_manifest(root)[0]):
        rep.block(p)
    return rep


def check_gap_grounded(root: Path) -> Report:
    """The proposal's gap must rest on works the literature stage verified, not on memory. [C85, E17]"""
    rep = Report("proposal gap")
    gap = find_section(split_sections(read_text(root / "PROPOSAL.md")), "gap") or ""
    bib = parse_bib(root / "refs/refs.bib")
    dois = {rosrefs.norm_doi(rosrefs.bib_fields(body).get("doi", "")) for body in bib.values()}
    for doi in sorted(set(extract_dois(gap))):
        if doi not in dois:
            rep.block(f"the proposal's gap cites {doi}, which is not in refs/refs.bib: verify it (`rosctl add-ref {doi}`) or, "
                      f"if it does not hold up, revise the gap and run `rosctl change PROPOSAL.md --reason ...` [C85]")
    for key in sorted(set(CITE_RE.findall(gap)) - set(bib)):
        rep.block(f"the proposal's gap cites @{key}, which is not in refs/refs.bib [C85]")
    return rep


def check_claude_settings(root: Path) -> Report:
    """Claude Code enforces these in-tool; removing them re-opens raw-data edits and self-approval. [E99,E104,E106]"""
    rep = Report("agent permissions")
    path = root / ".claude/settings.json"
    try:
        deny = set(json.loads(read_text(path)).get("permissions", {}).get("deny", []))
    except ValueError:
        deny = set()
    missing = [r for r in CLAUDE_REQUIRED_DENY if r not in deny]
    if missing:
        rep.block(f".claude/settings.json is missing deny rules {missing} (restore from the framework template) [E104,E106]")
    return rep


UNDERSTANDING = "understanding/UNDERSTANDING.md"
MIN_CONCEPTS = 10
MIN_OWN_WORDS = 300
MIN_UNKNOWNS = 3
MIN_EXAM_QUESTIONS = 5


def _bullets(body: str) -> List[str]:
    return [ln for ln in body.splitlines() if re.match(r"^\s*([-*]|\d+[.)]|\|(?![\s:|-]+\|\s*$))", ln)]


MIN_REAL_WORDS = 3


def copied_from(root: Path, own: str, beside: str = "") -> str:
    """The file that holds at least half of the text's runs of eight words, or ''. `beside`: the other sections of its own file."""
    def runs(text: str) -> set:
        w = re.findall(r"\w+", re.sub(r"\[@[^\]]*\]", " ", text.lower()))
        return {tuple(w[i:i + 8]) for i in range(len(w) - 7)}
    mine = runs(own)
    if mine and len(mine & runs(beside)) * 2 >= len(mine):
        return "another section of the same file"
    for p in [root / "PROPOSAL.md", *sorted((root / "notes").rglob("*.md")), *sorted((root / "literature").glob("*.md")),
              *sorted((root / "review").glob("GAP_HUNT*.md")), *sorted((root / "literature/text").glob("*.txt"))] if mine else []:
        if len(mine & runs(read_text(p))) * 2 >= len(mine):
            return p.relative_to(root).as_posix()
    return ""


def stage_understanding(root: Path, state: dict) -> Report:
    """The owner must understand the field before the study is designed: cited core concepts, an explanation in
    their own words, honest unknowns, and an independent examiner's questions and verdict. [C81, E136, E132]"""
    rep = Report("understanding")
    text = require_file(root, UNDERSTANDING, rep, MIN_OWN_WORDS)
    if not text:
        return rep
    sections = split_sections(text)
    concepts = [b for b in _bullets(find_section(sections, "core concepts") or "") if CITE_RE.search(b)]
    if len(concepts) < MIN_CONCEPTS:
        rep.block(f"{UNDERSTANDING}: '## Core concepts' needs >= {MIN_CONCEPTS} entries, each with a [@citekey] to a "
                  f"verified source (found {len(concepts)}) [C81]")
    bib = parse_bib(root / "refs/refs.bib")
    for key in sorted({k for b in concepts for k in CITE_RE.findall(b)} - set(bib)):
        rep.block(f"{UNDERSTANDING}: @{key} is not in refs/refs.bib; add it with `rosctl add-ref <DOI>` [C81]")
    own = find_section(sections, "in my own words") or find_section(split_sections(text, level=3), "in my own words") or ""
    if words(own) < MIN_OWN_WORDS:
        rep.block(f"{UNDERSTANDING}: '## In my own words' has {words(own)} words (< {MIN_OWN_WORDS}); the owner explains "
                  f"the problem, the main methods and the open debate without copying [C81]")
    newer = rep.warn if "understanding" in state.get("approvals", {}) else rep.block  # approved before: shown, not reopened
    source = copied_from(root, own, text.replace(own, " ") if own else "")
    if source:
        newer(f"{UNDERSTANDING}: at least half of '## In my own words' stands word for word in {source}: close it and explain the "
              f"subject the way you would to a friend [C81]")
    rep.extend(check_source_origin(root))
    unread = [k for k in sorted(set(cited_refs(text, parse_bib(root / "refs/refs.bib"))[0])) if not (root / f"literature/text/{k}.txt").is_file()]
    if unread:
        rep.warn(f"{UNDERSTANDING}: {len(unread)} cited source(s) have no saved text ({', '.join(unread[:5])}): nobody can show that what stands "
                 f"here is in them. `rosctl fetch-text <key>`, or cite a source you have read [C81]")
    thin = [k for k in sorted(set(cited_refs(text, parse_bib(root / "refs/refs.bib"))[0]))
             if read_text(root / f"literature/text/{k}.txt").startswith("ACCESS: abstract-only")]
    if thin:
        rep.warn(f"{UNDERSTANDING}: {len(thin)} cited source(s) were read as abstracts only ({', '.join(thin)}): what stands here must be in "
                 f"the abstract, or somebody has to read the paper [C81]")
    only = re.compile(r"\babstract (?:read )?only\b|\bonly the abstract\b", re.I)
    said = [s for s in re.split(r"(?<=[.;])\s+|\n", text) if only.search(s)]  # the bracket that says it, else its sentence
    stale = [k for s in said for part in ([b for b in re.findall(r"\[[^\]]*\]", s) if only.search(b) and CITE_RE.search(b)] or [s]) for k in CITE_RE.findall(part)
             if read_text(root / f"literature/text/{k}.txt").startswith("ACCESS: full-text")]
    if stale:
        rep.warn(f"{UNDERSTANDING}: says that only the abstract of {', '.join(dict.fromkeys(stale))} was read, but its full text is saved now: read it [C81]")
    unknowns = [b for b in _bullets(find_section(sections, "what i do not know yet") or "") if words(b) >= MIN_REAL_WORDS]
    if len(unknowns) < MIN_UNKNOWNS:
        rep.block(f"{UNDERSTANDING}: '## What I do not know yet' needs >= {MIN_UNKNOWNS} honest gaps in your knowledge, "
                  f"each a sentence of >= {MIN_REAL_WORDS} words [C81]")
    rep.extend(check_pre_review(root, "understanding"))
    exam = read_text(root / "review/PRE_REVIEW_understanding.md")
    qs = len(re.findall(r"^\s*(?:[-*]\s*)?(?:#{1,4}\s*)?\*{0,2}(?:Q\d*|Question\s*\d*)\*{0,2}\s*[:.]", exam, re.M | re.I))
    ans = len(re.findall(r"^\s*(?:[-*]\s*)?(?:#{1,4}\s*)?\*{0,2}(?:A\d*|Answer\s*\d*)\*{0,2}\s*[:.]", exam, re.M | re.I))
    said = re.split(r"^\s*(?:[-*]\s*)?(?:#{1,4}\s*)?\*{0,2}(Q\d*|Question\s*\d*|A\d*|Answer\s*\d*)\*{0,2}\s*[:.]", exam, flags=re.M | re.I)
    longest: Dict[str, int] = {}  # the examiner may judge each answer ("A1: Good."): the longest text under a mark counts
    for i, (mark, a) in enumerate(zip(said[1::2], said[2::2])):
        if mark[0] in "Aa":
            key = re.sub(r"\D", "", mark) or f"no number {i}"
            longest[key] = max(longest.get(key, 0), words(a.split("\n#")[0]))
    short = [k for k, n in longest.items() if n < MIN_REAL_WORDS]
    if short:
        newer(f"review/PRE_REVIEW_understanding.md: {len(short)} answer(s) have fewer than {MIN_REAL_WORDS} words: one word does not "
              f"show that you understand [C81]")
    if exam and min(qs, ans) < MIN_EXAM_QUESTIONS:
        rep.block(f"review/PRE_REVIEW_understanding.md needs >= {MIN_EXAM_QUESTIONS} examiner questions ('Q:') each answered "
                  f"by the owner ('A:'); found {qs} Q and {ans} A [C81]")
    return rep


def stage_literature(root: Path, state: dict) -> Report:
    rep = Report("literature")
    require_file(root, "literature/SEARCH_PROTOCOL.md", rep, 80)
    log = read_csv(root / "ledgers/SEARCH_LOG.csv")
    sources = {r.get("source", "").lower() for r in log if r.get("source")}
    if len(log) < MIN_SEARCH_ROWS or len(sources) < MIN_SEARCH_SOURCES:
        rep.block(f"SEARCH_LOG needs >= {MIN_SEARCH_ROWS} queries over >= {MIN_SEARCH_SOURCES} sources (has {len(log)}/{len(sources)})")
    closest = read_csv(root / "literature/CLOSEST_WORK.csv")
    if len(closest) < MIN_CLOSEST_WORK:
        rep.block(f"CLOSEST_WORK.csv needs >= {MIN_CLOSEST_WORK} rows (has {len(closest)})")
    bib = parse_bib(root / "refs/refs.bib")
    for r in closest:
        if r.get("overlap_with_us") not in {"none", "partial", "direct"}:
            rep.block(f"CLOSEST_WORK '{r.get('citekey')}': overlap_with_us must be none|partial|direct")
        if r.get("citekey") not in bib:
            rep.block(f"CLOSEST_WORK '{r.get('citekey')}' not in refs/refs.bib")
        if r.get("overlap_with_us") == "direct":
            rep.warn(f"DIRECT overlap with {r.get('citekey')} - owner must judge before approving literature")
    if rosloop.project_track(state) != "A":  # Track A drafts the proposal after this stage: checked at approval
        rep.extend(check_gap_grounded(root))
    rep.extend(check_weak_pack(FRAMEWORK_ROOT, root, state))
    rep.extend(check_gap_hunt(root, "literature"))
    verdict = require_file(root, "literature/NOVELTY_VERDICT.md", rep, MIN_VERDICT_WORDS)
    for need in ("contrary evidence", "search limitation"):
        if not heading_body(verdict, need).strip():
            rep.block(f"NOVELTY_VERDICT.md needs a '{need.title()}' section [E17,E18,E86]")
    # a verdict the owner approved before this rule existed is shown, not reopened
    newer = rep.warn if "literature" in state.get("approvals", {}) else rep.block
    unknown = sorted(cited_refs(verdict, bib)[1])
    if unknown:
        newer(f"NOVELTY_VERDICT.md rests on {', '.join(unknown[:5])}, not in refs/refs.bib: `rosctl add-ref <DOI>`, or drop "
              f"the claim [C20,E17]")
    contrary = heading_body(verdict, "contrary evidence")
    if contrary.strip() and not any(cited_refs(contrary, bib)) and rosloop.NONE_FOUND not in contrary.lower():
        newer(f"NOVELTY_VERDICT.md: 'Contrary evidence' names no source: cite the work that speaks against the gap "
              f"([@citekey]), or write '{rosloop.NONE_FOUND}' and the queries that looked for it [C20,E86]")
    _check_verdict(root, verdict, closest, rep, newer)
    _check_search_log(root, log, rep, newer)
    _check_closest_numbers(root, closest, rep)
    rep.extend(check_screening(root, "literature" in state.get("approvals", {})))
    rep.extend(check_quick_leak(root))
    rep.extend(check_extracted_figures(root))
    rep.extend(check_graph_sync(root))
    rep.extend(check_bib(root))
    rep.extend(check_injection(root, state))
    rep.extend(check_source_origin(root))
    rep.extend(check_pre_review(root, "literature"))
    return rep


SEARCH_MAX_AGE_DAYS = 365


def numbers_not_in(claim: str, source: str) -> List[str]:
    """Numbers of the claim, in figures or words, that the source text does not hold. Years and single digits are not judged, nor
    a number whose computation the claim gives."""
    if re.search(r"\b(?:computed|calculated) (?:here|by us|from)\b", claim, re.I):
        return []
    claim = re.sub(r"(\d\s*[-+*/x\u00d7\u2212]\s*\d[\d.,]*\s*=\s*)\d[\d.,]*", r"\1", claim)
    source, claim = source.replace(",", ""), re.sub(r"\b(?:1[5-9]|20)\d\d\b", " ", claim.replace(",", ""))
    spelled = number_words(source)
    return [n for n in re.findall(r"\d+\.\d+|\d{2,}", claim) + [w for w in number_words(claim) if w != "2"]
            if n not in spelled and not re.search(rf"(?<![\d.]){re.escape(n)}(?!\d)", source)]


FIRST_EVER = re.compile(r"\b(?:the )?first (?:ever|stud(?:y|ies)|work|paper|research)\b|\b(?:nobody|no one|no study|no paper|no work)\b[^.\n]{0,30}\b(?:has|have|had|ever)\b"
                        r"|\bnever (?:been )?(?:studied|done|tested|examined)\b", re.I)


def _check_verdict(root: Path, verdict: str, closest: List[Dict[str, str]], rep: Report, newer: Callable[[str], None]) -> None:
    """The verdict and the table of the closest works tell the same story, and 'first' is said only as far as the search reaches."""
    overlap = {r.get("citekey"): r.get("overlap_with_us") for r in closest}
    hidden = [k for k in dict.fromkeys(CITE_RE.findall(heading_body(verdict, "closest work"))) if overlap.get(k, "none") == "none"]
    if hidden:
        newer(f"NOVELTY_VERDICT.md calls {', '.join('@' + k for k in hidden[:4])} closest work, but CLOSEST_WORK.csv has no row for it or says "
              f"overlap 'none': one of the two is wrong [E17]")
    odd = []
    for s in re.split(r"(?<=[.!?])\s+|\n", verdict):
        texts = [read_text(root / f"literature/text/{k}.txt") for k in {*CITE_RE.findall(s), *re.findall(r"literature/text/([\w:.\-]+?)\.txt", s)}]
        odd += [f"{n} ('{s.strip()[:60]}')" for n in numbers_not_in(re.sub(r"literature/\S+|\b(?:lines?|pp?\.|pages?) ?\d[\d\u2013-]*|@\S+", " ", s), "\n".join(texts))] if texts and all(texts) else []
    if odd:
        rep.warn(f"NOVELTY_VERDICT.md: {len(odd)} number(s) are not in the saved text of the source cited beside them: {'; '.join(odd[:3])}. Open it and "
                 f"copy the number, or say how it was computed [E4]")
    for sentence in re.split(r"(?<=[.!?])\s+|\n", verdict):
        said = FIRST_EVER.search(sentence)
        if said and not re.search(r"to (?:our|my) knowledge|search|we found|I found|did not find", sentence, re.I):
            newer(f"NOVELTY_VERDICT.md says '{said[0]}' as a fact: a search cannot prove it. Write what was searched and not found [E17,E18]")
            break


def _check_closest_numbers(root: Path, closest: List[Dict[str, str]], rep: Report) -> None:
    thin = [r["citekey"] for r in closest if r.get("overlap_with_us") in {"partial", "direct"}
            and re.match(r"ACCESS: (?:abstract-only|partial)", read_text(root / f"literature/text/{r.get('citekey')}.txt"))]
    if thin:
        rep.warn(f"CLOSEST_WORK: only the abstract of {', '.join(thin)} was read, and each overlaps with this study: ask the researcher for the "
                 f"legal PDF now (`rosctl access-help <key>`); until then what you call new stays provisional [E17]")
    for r in closest:
        text = read_text(root / "literature/text" / f"{r.get('citekey')}.txt")
        if not text and r.get("overlap_with_us") in {"partial", "direct"}:
            rep.warn(f"CLOSEST_WORK '{r.get('citekey')}' overlaps with this study and nobody has read it here (no literature/text/"
                     f"{r.get('citekey')}.txt): get its text, or what you call new stays provisional, in the paper too [E17]")
        odd = numbers_not_in(r.get("key_result", ""), text) if text else []
        if odd:
            rep.warn(f"CLOSEST_WORK '{r.get('citekey')}': {', '.join(odd[:4])} in key_result is not in the saved text of that paper: "
                     f"open it and copy the number, or say how it was computed [E4]")


def _check_search_log(root: Path, log: List[Dict[str, str]], rep: Report, newer: Callable[[str], None]) -> None:
    newest = max((r.get("date", "")[:10] for r in log), default="")
    if newest and newest < rosauto.days_ago(SEARCH_MAX_AGE_DAYS):
        rep.warn(f"the newest literature search is from {newest}, more than {SEARCH_MAX_AGE_DAYS} days ago: repeat the "
                 "main queries, or newer work is missed [E13]")
    empty = [r for r in log if r.get("hits", "").strip() == "0" and words(r.get("query", "")) > 5]
    if empty:
        rep.warn(f"{len(empty)} logged search(es) with a long query found nothing ('{empty[0]['query'][:60]}'): most sources want every word, "
                 f"so this shows no gap. Repeat with 2 to 4 words [E13,E86]")
    cut = rossnowball.still_cut(log)
    if cut:
        rep.warn(f"{len(cut)} citation list(s) were not read to the end ({', '.join(cut)}): a paper that did the same may be in the rest. "
                 f"Repeat `rosctl snowball` for that paper with a higher --limit, or say in SEARCH_PROTOCOL.md that you stopped there [E81,E86]")
    purposes = " ".join(r.get("purpose", "").lower() for r in log)
    if "counter" not in purposes:
        rep.block("SEARCH_LOG needs >= 1 query with purpose 'counter-evidence' (search against your own hypothesis) [E86]")
    grey_ok = re.search(r"grey|gray|regional|thesis|institutional", purposes)
    if not grey_ok and words(heading_body(read_text(root / "literature/SEARCH_PROTOCOL.md"), "grey")) < 40:
        rep.block("search grey/regional literature (purpose 'grey' or 'regional') or justify its omission under a "
                  "'Grey literature' heading in SEARCH_PROTOCOL.md [E15]")
    raws = {p.relative_to(root).as_posix() for p in (root / "literature/search_raw").glob("*.json")}
    unlogged = sorted(raws - {r.get("raw_output", "") for r in log})
    if unlogged:
        newer(f"{len(unlogged)} search output(s) have no row in ledgers/SEARCH_LOG.csv ({', '.join(unlogged[:3])}): every search that "
              f"was run stays in the log; restore the row from git [E81]")
    for i, r in enumerate(log, 2):
        raw = root / r.get("raw_output", "")
        if not r.get("raw_output") or not raw.is_file() or raw.stat().st_size == 0:
            rep.block(f"SEARCH_LOG row {i}: raw_output file missing - keep the tool's raw output as evidence [E81]")
            continue
        if raw.suffix == ".json":
            try:
                total = json.loads(read_text(raw)).get("total")
            except (ValueError, AttributeError):
                total = None
            if total is not None and str(total) != r.get("hits", "").strip():
                rep.block(f"SEARCH_LOG row {i}: hits {r.get('hits')} != total {total} in {r['raw_output']} [E81]")


def stage_protocol(root: Path, state: dict) -> Report:
    rep = Report("protocol")
    text = require_file(root, "protocol/PROTOCOL.md", rep, 300)
    low_heads = " | ".join(h.lower() for h in re.findall(r"^##\s+(.+)$", text, re.M))
    for sec in PROTOCOL_SECTIONS:
        if sec not in low_heads:
            rep.block(f"PROTOCOL.md missing '## ...{sec}...' section")
    core = protocol_core(root)
    hyps = set(re.findall(r"\bH\d+\b", core))
    if not hyps:
        rep.block("PROTOCOL.md defines no hypotheses H1..")
    if core.lower().count("decision rule") < len(hyps):
        rep.block("every hypothesis needs an explicit 'Decision rule'")
    rep.extend(_wrap("method requirements", rosqa.check_protocol_requirements(core)))
    frozen = state.get("protocol_hash")
    if not frozen and not re.search(r"\bA\d+\b", core):
        rep.block("label every pre-registered analysis A1, A2, ... (primary, baselines, robustness, diagnostics, "
                  "multiplicity) so its execution can be checked [E67,E80]")
    if frozen and frozen != protocol_hash(root):
        rep.block("PROTOCOL.md changed after freeze. Revert it; record changes ONLY under '## Deviations'")
    if proposal_paths(read_text(root / "PROPOSAL.md"))[0] == "own" and OWNER_METHOD not in core:
        rep.block(f"Method source is own: the frozen protocol must implement and cite {OWNER_METHOD} [C84]")
    rep.extend(rosloop.check_proposal_lock(root, state, read_manifest(root)[0]))
    rep.extend(check_pre_review(root, "protocol"))
    rep.extend(check_journal_profile(root))
    if "primary-data" in state.get("modes", []) and not (root / "ledgers/DATA_PROVENANCE.csv").is_file() or (
            "primary-data" in state.get("modes", []) and not read_csv(root / "ledgers/DATA_PROVENANCE.csv")):
        rep.warn("data from people or animals: get the ethics committee's approval (or exemption) with this protocol BEFORE you "
                 "collect anything, and write it in data/ETHICS.md; the data gate asks for its reference [C80]")
    return rep


def check_journal_profile(root: Path) -> Report:
    """Journal requirements are fixed from the official guide before the manuscript is written. [C72]"""
    rep = Report("journal profile")
    text = require_file(root, rosjournal.PROFILE, rep, 80)
    guides = rosreq.guide_files(root)
    if not text:
        return rep
    rep.extend(_wrap("journal profile", rosjournal.check_profile(text, read_text(root / "PROPOSAL.md"), bool(guides))))
    readable = rosreq.readable_texts(root, guides)
    if readable:
        for msg in rosjournal.limits_missing_from_guide(text, "\n".join(readable.values())):
            rep.block(msg)
    elif guides:
        rep.warn("the guide for authors is a PDF, so profile limits cannot be cross-checked; also save it as "
                 "submission/GUIDE_FOR_AUTHORS.txt or .html, or as pages under submission/guide/ [C72]")
    rep.extend(check_journal_requirements(root))
    return rep


def check_journal_requirements(root: Path) -> Report:
    """Every journal rule comes from a saved guide page: required, optional and prohibited rules are quoted
    verbatim; not-applicable ones are quoted or verified absent from the guide and the exemplars. [C105]"""
    rep = Report("journal requirements")
    guides = rosreq.guide_files(root)
    readable = rosreq.readable_texts(root, guides)
    unreadable = [g.relative_to(root).as_posix() for g in guides if g.relative_to(root).as_posix() not in readable
                  and not any(g.with_suffix(s).relative_to(root).as_posix() in readable for s in rosreq.READABLE)]
    for msg in rosreq.check_requirements(read_csv(root / rosreq.REQUIREMENTS), readable, unreadable,
                                         rosreq.exemplar_texts(root), rosreq.load_elements()):
        rep.block(msg)
    return rep


def check_journal_declarations(root: Path) -> Report:
    """Statements the journal requires (REQUIREMENTS.csv) are manuscript sections; CRediT roles are exact. The AI
    declaration is left out: the researcher writes it in human_review (check_ai_declaration). [C108]"""
    rep = Report("journal declarations")
    text = "\n".join(read_text(p) for p in manuscript_files(root))
    title_page = read_text(root / "submission/TITLE_PAGE.md") if roslatex.is_double_blind(root) else None
    for msg in rosreq.check_declarations(read_csv(root / rosreq.REQUIREMENTS), text, rosreq.load_elements(), title_page,
                                         skip=(AI_ELEMENT,)):
        rep.block(msg)
    return rep


def check_guideline_versions(root: Path, rel: str, text: str) -> Report:
    """A reporting checklist never follows a superseded guideline version (core/GUIDELINES.csv). [C106]"""
    rep = Report("guideline versions")
    for msg in rosreq.superseded_named(text, rosreq.load_guidelines()):
        rep.block(f"{rel} {msg}")
    return rep


def main_manuscript_text(root: Path) -> str:
    """Main-body manuscript text (excluding supplement/appendix files), stripped of code/comments/references."""
    supp = set(supplement_files(root))
    main_files = [p for p in manuscript_files(root) if p not in supp]
    files = main_files or manuscript_files(root)
    return "\n".join(strip_code(body_without_references(read_text(p))) for p in files)


def check_journal_conformance(root: Path) -> Report:
    """The manuscript meets the target journal's formal limits (sections, words, abstract, keywords, ...). [C73]"""
    profile = read_text(root / rosjournal.PROFILE)
    if not profile:
        rep = Report("journal conformance")
        rep.block(f"{rosjournal.PROFILE} missing (protocol stage) [C72]")
        return rep
    return _wrap("journal conformance", rosjournal.check_conformance(
        profile, main_manuscript_text(root), read_text(root / rosjournal.HIGHLIGHTS)))


def check_presentation(root: Path) -> Report:
    """Captions on every figure and table, embedded images that exist, well-formed display equations. [C93]"""
    figures = [r.get("figure_file", "") for r in read_csv(root / "ledgers/FIGURE_MANIFEST.csv") if r.get("figure_file")]
    text = manuscript_text(root)
    rep = _wrap("presentation", rosjournal.check_presentation(text, figures))
    for path in sorted(set(rosjournal.IMAGE_RE.findall(text))):
        if not ((root / "manuscript" / path).is_file() or (root / path).is_file()):
            rep.block(f"embedded image '{path}' does not exist (paths are relative to manuscript/) [C93]")
    return rep


RENDER_REPORT = "submission/RENDER_REPORT.md"
RENDER_HEAD_RE = re.compile(r"^- (PDF|PDF sha256|Manuscript sha256|Pages): (.+)$", re.M)
RENDER_PAGE_RE = re.compile(r"^\| (\d+) \| [\d.]+ \| (.*?) \| (OK|FLAG) \|$", re.M)
RENDER_FAIL_RE = re.compile(r"^\| ([^|]+?) \| [^|]* \| [^|]* \| FAIL: (.*?) \|$", re.M)


def presentation_fingerprint(root: Path) -> str:
    """Hash of everything that changes the rendered pages: the manuscript text and the figure files."""
    files = manuscript_files(root) + sorted(
        p for p in (root / "manuscript/figures").glob("*")
        if p.is_file() and p.name != ".gitkeep" and p.name not in OS_METADATA_FILES
    )
    return hashlib.sha256("".join(f"{p.relative_to(root).as_posix()}:{sha256_file(p)}\n" for p in files).encode()).hexdigest()


def _cell(text: str) -> str:
    return " ".join(str(text).split()).replace("|", "/")[:160]


def write_render_report(root: Path, pdf: Path, pages: List[Dict[str, object]], pdf_text: str) -> Tuple[int, int]:
    """Compliance matrix (one row per requirement) + one row per page. Returns (failed requirements, flagged pages)."""
    prof = rosjournal.parse_profile(read_text(root / rosjournal.PROFILE))
    text = main_manuscript_text(root)
    try:
        rows = rosjournal.compliance_rows(prof, text, read_text(root / rosjournal.HIGHLIGHTS))
    except ValueError as exc:
        rows = [("Journal profile", rosjournal.PROFILE, "unreadable", [f"unreadable value {exc} [C72]"])]
    figs = stage_figures(root, {})
    rows.append(("Figures (dpi, width, fonts, palette)", "journal profile", f"{len(figs.blockers)} problem(s)", figs.blockers))
    pres = check_presentation(root)
    rows.append(("Captions, tables, equations", "every item captioned", f"{len(pres.blockers)} problem(s)", pres.blockers))
    flat = re.sub(r"\s+", " ", pdf_text).lower()
    # LaTeX numbers sections itself ("1 Introduction"), so the typed "1." is not part of what must be there
    missing = [h for h, _ in rosjournal.level2_sections(text)
               if re.sub(r"\s+", " ", re.sub(r"^\d+(?:\.\d+)*\.?\s+", "", h)).lower() not in flat]
    rows.append(("PDF matches the manuscript", "every ## heading in the PDF", f"{len(missing)} missing",
                 [f"heading '{h}' is not in the PDF: it was made from another version" for h in missing]))
    out = ["# Render report", "",
           f"<!-- Written by `rosctl render`; do not edit. The submission gate checks it against the PDF and the "
           f"manuscript (C94). Page previews: submission/out/pages/. -->", "",
           f"- PDF: {pdf.relative_to(root).as_posix()}", f"- PDF sha256: {sha256_file(pdf)}",
           f"- Manuscript sha256: {presentation_fingerprint(root)}", f"- Pages: {len(pages)}", f"- Rendered: {now_utc()}",
           "", "## Compliance matrix", "", "| Requirement | Journal | Manuscript | Status |", "|---|---|---|---|"]
    out += [f"| {_cell(r)} | {_cell(j)} | {_cell(m)} | {'FAIL: ' + _cell('; '.join(p)) if p else 'PASS'} |"
            for r, j, m, p in rows]
    out += ["", "## Pages", "", "| Page | Ink % | Issues | Status |", "|---|---|---|---|"]
    out += [f"| {pg['page']} | {100 * float(pg['ink']):.1f} | {_cell('; '.join(pg['issues'])) or '-'} | "
            f"{'FLAG' if pg['issues'] else 'OK'} |" for pg in pages]
    rosio.atomic_write_text(root / RENDER_REPORT, "\n".join(out) + "\n")
    return sum(1 for r in rows if r[3]), sum(1 for pg in pages if pg["issues"])


def render_steps(root: Path) -> str:
    """The commands that rebuild the submission PDF for this journal (LaTeX-first or Word)."""
    if roslatex.detect_submission_format(root)[0] == "latex":
        return "`rosctl export-latex --compile` then `rosctl render`"
    return "`rosctl export-docx` then `rosctl render`"


def check_render_report(root: Path) -> Report:
    """The submitted PDF was rendered from the current manuscript, every page was checked, none is flagged. [C94]"""
    rep = Report("render")
    text = read_text(root / RENDER_REPORT)
    if not text:
        rep.block(f"{RENDER_REPORT} missing: run {render_steps(root)} and fix every flagged page [C94]")
        return rep
    head = dict(RENDER_HEAD_RE.findall(text))
    pdf = (root / head.get("PDF", "")).resolve()
    if not head.get("PDF") or not pdf.is_relative_to(root.resolve()) or not pdf.is_file():
        rep.block(f"{RENDER_REPORT}: rendered PDF '{head.get('PDF', '')}' not found in the project; re-run `rosctl render` [C94]")
    elif sha256_file(pdf) != head.get("PDF sha256"):
        rep.block(f"{head['PDF']} changed after it was rendered; re-run `rosctl render` [C94]")
    if head.get("Manuscript sha256") != presentation_fingerprint(root):
        rep.block(f"the manuscript or a figure changed after the render; run {render_steps(root)} again [C94]")
    pages = RENDER_PAGE_RE.findall(text)
    count = int(head["Pages"]) if head.get("Pages", "").isdigit() else -1
    if count < 1 or [int(n) for n, _, _ in pages] != list(range(1, count + 1)):
        rep.block(f"{RENDER_REPORT} does not list every page 1..{count} exactly once; re-run `rosctl render` [C94]")
    for n, issues, status in pages:
        if status == "FLAG":
            rep.block(f"rendered page {n}: {issues} [C94]")
    for req, problems in RENDER_FAIL_RE.findall(text):
        rep.block(f"compliance matrix: {req} fails: {problems} [C94]")
    return rep


def main_manuscript(root: Path) -> Optional[Path]:
    """The article itself: manuscript/manuscript.md, else the first manuscript file that is not a supplement."""
    files = manuscript_files(root)
    named = [p for p in files if p.stem.lower() == "manuscript"]
    rest = [p for p in files if not re.search(r"supp|appendix", p.stem, re.I)]
    return (named or rest or [None])[0]


def check_readability(root: Path) -> Report:
    """Reader-facing text: internal-ID density, length, paragraphs, captions in the main text; leak words in every
    manuscript file. [C109, C110, C111, C112]"""
    rep = Report("readability")
    main = main_manuscript(root)
    limit = None
    profile = read_text(root / rosjournal.PROFILE)
    if profile:
        try:
            limit = rosjournal.parse_limit(rosjournal.parse_profile(profile).get("main text word limit", "none"))
        except ValueError:
            limit = None  # check_journal_conformance reports the unreadable value
    if main is not None:
        rel = main.relative_to(root).as_posix()
        body = strip_code(body_without_references(read_text(main)))
        rep.extend(_wrap(rel, rosqa.check_readability(rel, body, limit)))
        rep.extend(_wrap(rel, rosmanu.check_repetition(rel, body)))
        rep.extend(_wrap(rel, rosmanu.check_id_key(rel, body, supplement_key(root))))
        rep.extend(_wrap(rel, rosmanu.check_abbreviations(rel, body)))
    for p in manuscript_files(root):
        rel = p.relative_to(root).as_posix()
        rep.extend(_wrap(rel, rosqa.check_leaks(rel, strip_code(body_without_references(read_text(p))))))
    tables = root / "manuscript/tables"
    for p in sorted(tables.glob("*")) if tables.is_dir() else []:
        if p.suffix.lower() in {".md", ".csv", ".tsv"}:
            rel = p.relative_to(root).as_posix()
            rep.extend(_wrap(rel, rosqa.check_leaks(rel, read_text(p))))
    return rep




def _evidence_problem(root: Path, token: str, numbers: Dict[str, str]) -> str:
    """'' when a pointer of the argument map leads to a number_id, a verified source or a project file. [C144]"""
    if token in numbers:
        return ""
    token = token.split()[0] if token.startswith("@") else re.split(r"#| \[", token)[0]
    if token.lower().endswith(".md") and token.lower().startswith("manuscript/"):
        return f"{token} is the paper itself, which cannot prove its own claims"
    err = lesson_evidence_error(root, token)
    return f"{err}, and no number_id in ledgers/NUMBER_PROVENANCE.csv" if err and not re.search(r"[@/]", token) else err


def check_argument_map(root: Path) -> Report:
    """The chain gap -> question -> method -> result -> meaning -> limit exists for every hypothesis and research question
    of the frozen protocol, every claim points to evidence that exists, and the paper still says those numbers. [C144]"""
    rep = Report("argument map")
    text = read_text(root / ARGUMENT_MAP)
    if not text.strip():
        rep.block(f"{ARGUMENT_MAP} missing: run `rosctl argument-map`, which writes the form with your protocol's questions, "
                  f"and fill it before writing the paper [C144]")
        return rep
    open_parts = placeholders(text)
    if open_parts:
        rep.block(f"{ARGUMENT_MAP}: {len(open_parts)} part(s) not filled in, e.g. {open_parts[0]!r} [C144]")
        return rep
    chains, gives = rosmanu.read_map(text)
    main = main_manuscript(root)
    paper = strip_code(body_without_references(read_text(main))) if main else ""
    said = [tok for _, tok in manuscript_numbers(paper)]
    numbers = {r["number_id"]: r.get("value", "") for r in read_csv(root / "ledgers/NUMBER_PROVENANCE.csv") if r.get("number_id")}
    missing = [i for i in rosmanu.map_ids(protocol_core(root)) if not any(i in c["ids"] for c in chains)]
    if missing:
        rep.block(f"{ARGUMENT_MAP}: no '## ...' heading names {', '.join(missing)} of the frozen protocol [C144]")
    for chain in chains:
        where = f"{ARGUMENT_MAP} ({chain['title']})"
        for item in chain["loose"]:
            rep.block(f"{where}: '{item[:60]}' has no step: begin it with {', '.join(rosmanu.MAP_STEPS)} and a colon [C144]")
        have = {step for step, _, _ in chain["steps"]}
        for step in rosmanu.MAP_STEPS:
            if step not in have:
                rep.block(f"{where}: the step '{step}' is missing [C144]")
        for step, claim, proof in chain["steps"]:
            if words(claim) < rosmanu.MIN_CLAIM_WORDS:
                rep.block(f"{where}: '{step}' states no claim (at least {rosmanu.MIN_CLAIM_WORDS} words) [C144]")
            if not proof:
                rep.block(f"{where}: '{step}: {claim[:60]}' has no evidence: end the line with 'Evidence: <pointer>' [C144]")
            for token in proof:
                problem = _evidence_problem(root, token, numbers)
                if problem:
                    rep.block(f"{where}: {step}: {problem} [C144]")
            if step == "Gap" and proof and not any(CITE_RE.search(t) or extract_dois(t) for t in proof):
                rep.block(f"{where}: Gap needs a @citekey: a gap is a claim about the literature [C144]")
            if step == "Result" and proof and not any(t in numbers or t.startswith("results/") for t in proof):
                rep.block(f"{where}: Result needs a number_id or a results/ file [C144]")
            for token in proof if step == "Result" and paper else []:
                if token in numbers and not any(number_matches(tok, numbers[token]) for tok in said):
                    rep.block(f"{where}: the paper no longer gives {numbers[token]} ({token}), on which this result rests: put "
                              f"the number back, or change the map [C144]")
    if not 1 <= len(gives) <= rosmanu.MAX_CONTRIBUTIONS:
        rep.block(f"{ARGUMENT_MAP}: '## Contributions' needs 1 to {rosmanu.MAX_CONTRIBUTIONS} lines '- <what the paper adds> "
                  f"Results part: <heading>' (found {len(gives)}) [C144]")
    results = rosmanu.sections_about(rosmanu.split_abstract(paper)[1], RESULTS_HEAD)
    heads = [h for title, body in results for h in [title, *re.findall(r"^#{2,6}\s+(.+?)\s*$", body, re.M)]]
    known = set().union(*(rosmanu.heading_names(h) for h in heads))
    for claim, part in gives:
        if words(claim) < rosmanu.MIN_CLAIM_WORDS or not part:
            rep.block(f"{ARGUMENT_MAP}: contribution '{(claim or part)[:60]}' needs a sentence and 'Results part: <heading>' [C144]")
        elif paper and not rosmanu.heading_names(part) & known:
            rep.block(f"{ARGUMENT_MAP}: contribution '{claim[:60]}' points to '{part}', which is no heading under Results "
                      f"({'; '.join(heads[:6]) or 'none found'}) [C144]")
    return rep


RESULTS_HEAD = r"\bresults?\b|\bfindings\b"
METHODS_HEAD = r"\bmethod|\bmaterials?\b|\bdata\b|\bdesign\b|\bexperiment|\bset-?up\b"


CONFIDENCE_LEVEL = re.compile(r"\b(?:50|68|80|89|9\d(?:\.\d+)?)\s?%\s*-?(?=(?:bootstrap(?:ped)?|simultaneous|Bayesian|posterior|robust|"
                              r"percentile|profile|two-sided|one-sided|highest[- ](?:posterior[- ])?density|HPD|[tz])?[-\s]*(?:CI|CrI|HDI|HPD|intervals?|(?:confidence|credible|prediction|"
                              r"uncertainty)\s+(?:intervals?|limits?|levels?|bounds?|regions?))s?\b)", re.I)
SPACED_THOUSANDS = re.compile(r"(?<![\d.,])\d{1,3}(?:[ \u00a0\u2009\u202f]\d{3})+(?![\d])")
SCALES = {"thousand": 1e3, "million": 1e6, "billion": 1e9}


def result_numbers(text: str, spaced: bool = False) -> List[str]:
    """Numbers as a reader compares them: 'fell by 12 percent' and '-12%' are one result, '95% CI' names an interval."""
    text = CONFIDENCE_LEVEL.sub("", re.sub(r"(?<=\d)\s*per\s?cent\b", "%", text))
    if spaced:
        text = SPACED_THOUSANDS.sub(lambda m: re.sub(r"\s", "", m.group(0)), text)
    return [re.sub(r"^[-−](?=[\d.])", "", tok) for _, tok in manuscript_numbers(text)]


ONES = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen "
        "nineteen").split()
TENS = "twenty thirty forty fifty sixty seventy eighty ninety".split()
_BELOW_100 = rf"(?:(?:{'|'.join(TENS)})(?:[- ](?:{'|'.join(ONES[1:10])}))?|(?:{'|'.join(ONES[1:][::-1])}))"
_BELOW_1000 = rf"(?:(?:{'|'.join(ONES[1:10])})[- ]hundred(?:(?: and)?[- ]{_BELOW_100})?|{_BELOW_100})"
NUMBER_WORD = re.compile(rf"\b{_BELOW_1000}(?:[- ]million)?(?:[- ]thousand)?(?:(?<=thousand),?(?: and)? {_BELOW_1000})?\b", re.I)


def number_words(text: str) -> List[str]:
    """'Twenty-four plots' -> ['24']: a sentence may not begin with a figure. Not 'one' alone, which is an ordinary word."""
    out = []
    for m in NUMBER_WORD.finditer(text):
        total = now = 0
        for w in re.findall(r"[a-z]+", m[0].lower()):
            if w in ONES or w in TENS:
                now += ONES.index(w) if w in ONES else 20 + 10 * TENS.index(w)
            elif w == "hundred":
                now *= 100
            elif w != "and":
                total, now = total + now * int(SCALES[w]), 0
        out.append(str(total + now))
    return [n for n in out if n != "1"]


def says_number(tok: str, among: List[str], context: str = "") -> bool:
    """`tok` is one of these numbers, correctly rounded; a share may stand as 0.45 or 45%, a size as '1.2 million'."""
    scale = re.search(rf"(?<![\d.]){re.escape(tok)}\s+({'|'.join(SCALES)})\b", context, re.I)
    if scale:
        among = among + [repr(x / SCALES[scale.group(1).lower()]) for x in map(to_float, among) if x is not None]
    among = among + [repr(x / 100) for x in (to_float(t) for t in among if t.endswith("%")) if x is not None]
    return any(number_matches(tok, t) or value_matches_cell(tok, t) for t in among)


def check_abstract(root: Path) -> Report:
    """The abstract reports no number that Results does not have. A number only in Methods is a size or a setting; one only
    in the background or discussion is shown to the researcher. [C145]"""
    rep = Report("abstract")
    main = main_manuscript(root)
    if main is None:
        return rep
    rel = main.relative_to(root).as_posix()
    paper = body_without_references(read_text(main))
    abstract, rest = rosmanu.split_abstract(paper)
    if not abstract.strip():
        return rep  # check_manuscript_structure names the missing abstract
    tables = root / "manuscript/tables"
    tabled = "\n".join(read_text(p) for p in sorted(tables.glob("*"))
                       if p.suffix.lower() in {".md", ".csv", ".tsv"}) if tables.is_dir() else ""

    def numbers_of(text: str) -> List[str]:  # '1 234' may be one number or two
        return result_numbers(text) + result_numbers(text, spaced=True) + number_words(text)

    def under(pattern: str) -> List[str]:
        return numbers_of("\n".join(body for _, body in rosmanu.sections_about(rest, pattern)))
    found, sizes, anywhere = under(RESULTS_HEAD) + numbers_of(tabled), under(METHODS_HEAD), numbers_of(rest)
    joined = SPACED_THOUSANDS.sub(lambda m: whole if says_number(whole := re.sub(r"\s", "", m.group(0)), anywhere) else m.group(0),
                                  abstract)
    for tok in dict.fromkeys(result_numbers(joined)):
        if says_number(tok, found + sizes, joined):
            continue
        if re.fullmatch(r"1[5-9]\d\d", tok) and not re.search(rf"\bn\s*=\s*{tok}\b", joined, re.I):
            rep.warn(f"{rel}: the abstract gives {tok}, which stands nowhere else in the paper: a year, or a result? [C145]")
        elif says_number(tok, anywhere, joined):
            rep.warn(f"{rel}: the abstract gives {tok}, which stands in the text but not in Results or Methods: is it a finding "
                     f"of this study? [C145]")
        else:
            rep.block(f"{rel}: the abstract gives {tok}, which the paper itself never reports: report it in Results or take it "
                      f"out of the abstract [C145]")
    rep.extend(_wrap(rel, rosmanu.check_abstract_content(rel, abstract, rosmanu.last_intro_paragraph(paper))))
    return rep


COLD_READER_FIX = ("`rosctl cold-reader --brain <claude|codex|opencode>` runs one; `rosctl cold-reader` alone writes a text to "
                   "paste into a new chat or give to a person")


def latest_cold_read(root: Path) -> Tuple[int, Optional[Path]]:
    found = [(int(m.group(1)), p) for p in (root / "review").glob("COLD_READER_v*.md")
             if (m := re.fullmatch(r"COLD_READER_v(\d+)\.md", p.name))]
    return max(found, default=(0, None))


def check_cold_reader(root: Path) -> Report:
    """Somebody in a fresh session who saw only the title, the abstract and the Introduction's last paragraph could say what
    the study is about. The report belongs to exactly this text. [C146]"""
    rep = Report("cold reader")
    main = main_manuscript(root)
    text, missing = rosmanu.cold_text(read_text(main) if main else "")
    if missing:
        rep.block(f"a cold reader needs the paper's {', '.join(missing)}, which {'is' if len(missing) == 1 else 'are'} missing "
                  f"[C146]")
        return rep
    path = latest_cold_read(root)[1]
    if path is None:
        rep.block(f"nobody outside this work has read the title, abstract and last paragraph of the Introduction yet: "
                  f"{COLD_READER_FIX} [C146]")
        return rep
    rel, report = path.relative_to(root).as_posix(), read_text(path)
    runs = {e.get("file"): e for e in read_manifest(root)[0] if e.get("event") == rosreview.EVENT}
    run = runs.get(rel)
    if run is None or run.get("sha256") != sha256_file(path):
        rep.block(f"{rel} is not what a recorded reading wrote ({'changed since' if run else 'no record'}): {COLD_READER_FIX} "
                  f"[C146]")
        return rep
    if run.get("text_sha256") != rosmanu.cold_digest(text):
        rep.block(f"the title, abstract or last paragraph of the Introduction changed after {rel}: a new reader reads the present "
                  f"text. {COLD_READER_FIX} [C146]")
        return rep
    if not run.get("session"):
        rep.warn(f"{rel}: read by {run.get('model')}; {rosreview.UNVERIFIED}: only you know whether this was a fresh reader [C146]")
    elif any(e.get("session") == run["session"] for f, e in runs.items() if f != rel):
        rep.block(f"{rel} comes from the session that also wrote another review: a cold reader needs a fresh one [C146]")
    answers = rosmanu.cold_answers(report)
    for n, question in enumerate(rosmanu.COLD_QUESTIONS, 1):
        answer = answers.get(n, "")
        if re.match(rf"\W*{rosmanu.NOT_STATED}\b", answer):
            rep.block(f"{rel}: the reader could not tell '{question}' ({' '.join(answer.split())[:120]}): rewrite the text so that "
                      f"it says this, then ask a new reader [C146]")
        elif words(answer) < MIN_COLD_WORDS:
            rep.block(f"{rel}: no answer to '## {n}. {question}' (at least {MIN_COLD_WORDS} words) [C146]")
        elif rosmanu.NOT_STATED in answer:
            also = " ".join(answer.split(rosmanu.NOT_STATED, 1)[1].lstrip(": ").split())[:160]
            rep.warn(f"{rel}: under '{question}' the reader also misses: {also} [C146]")
    shown, told = result_numbers(text), result_numbers(answers.get(4, ""))
    strange = [tok for tok in told if not says_number(tok, shown, answers[4])]
    if shown and answers.get(4) and not [tok for tok in told if tok not in strange]:
        rep.block(f"{rel}: the reader names no number of the abstract under 4: the main result is not clear enough [C146]")
    if strange:
        rep.warn(f"{rel}: the reader reports {', '.join(strange[:5])}, which the text does not say: was it misread? [C146]")
    return rep


MIN_COLD_WORDS = 6


def supplement_files(root: Path) -> List[Path]:
    return [p for p in manuscript_files(root) if SUPP_NAME_RE.search(p.stem)]


def supplement_key(root: Path) -> set:
    """Codes that a name-to-code table in the supplement explains. [C119]"""
    return rosmanu.id_key(read_text(p) for p in supplement_files(root))


def check_flowchart(root: Path) -> Report:
    """Study flowchart right before Methods (or opening it), vector, low-text. [C116]"""
    rep = Report("study flowchart")
    main = main_manuscript(root)
    if main is None:
        return rep
    rel = main.relative_to(root).as_posix()
    text = read_text(main)
    words = None
    m = next((m for m in rosmanu.IMAGE.finditer(text) if rosmanu.FLOW_WORDS.search(m.group("alt"))
              or re.search(r"flow", m.group("src"), re.I)), None)
    if m and m.group("src").lower().endswith(".svg"):
        words = rosmanu.svg_text((main.parent / m.group("src")).resolve())
    return _wrap(rel, rosmanu.check_flowchart(rel, text, words))


def check_ai_wording(root: Path) -> Report:
    """No 'the AI wrote this' text in any file the journal receives. [C117]"""
    rep = Report("ai declaration wording")
    files = [*manuscript_files(root), *(root / r for r in SUBMISSION_TEXTS)]
    for p in files:
        text = read_text(p)
        if text:
            rep.extend(_wrap(p.relative_to(root).as_posix(), rosmanu.check_declaration_wording(p.relative_to(root).as_posix(), text)))
    return rep


# The AI declaration is the researcher's own text: nothing of it before human_review, required from then on. [C43, C117]
AI_ELEMENT = "ai-disclosure"
NO_DECLARATION = "submission/AI_DECLARATION_NOT_NEEDED.md"
DECLARATION_HEAD = re.compile(r"declar|disclos|statement|\bin (?:the )?(?:writing|manuscript|preparation)", re.I)


def models_under_study(root: Path) -> List[str]:
    """AI models that are the subject or a method of the study, declared in the protocol ('- Model | version | developer')."""
    names = re.findall(r"^\s*[-*]\s*([^|<\n]+?)\s*\|[^|\n]+\|[^|\n]+$", heading_body(read_text(root / "protocol/PROTOCOL.md"),
                                                                              "ai models under study"), re.M)
    return [n.strip() for n in names]


def declaration_open(root: Path, state: dict) -> bool:
    """Has the researcher's stage (human_review) begun, now or before a change reopened earlier stages?"""
    return "review" in state.get("approvals", {}) or any(
        e.get("event") == "approve" and e.get("stage") in {"review", "human_review"} for e in read_manifest(root)[0])


def ai_declaration_text(root: Path) -> str:
    """The researcher's declaration, from the manuscript and (double-blind journals) the title page."""
    return "\n".join(ai_declaration_body(read_text(p)) for p in [*manuscript_files(root), root / "submission/TITLE_PAGE.md"]).strip()


def _without_studied(root: Path, text: str) -> str:
    for name in models_under_study(root):
        text = re.sub(re.escape(name), " ", text, flags=re.I)
    return text


def check_no_early_declaration(root: Path, state: dict) -> Report:
    """Before human_review the paper holds nothing about AI help: no heading, placeholder, draft or tool name. [C43, C117]"""
    rep = Report("AI declaration")
    if declaration_open(root, state):
        return rep
    studied = models_under_study(root)
    for p in manuscript_files(root):
        rel = p.relative_to(root).as_posix()
        clean = strip_code(body_without_references(read_text(p)))
        for n, line in enumerate(clean.splitlines(), 1):
            head = re.match(r"#{1,6}\s+(.+)", line)
            if head and AI_HEADING_RE.search(head.group(1)) and (not studied or DECLARATION_HEAD.search(head.group(1))):
                rep.block(f"{rel}:{n} '{head.group(1)}': an AI declaration is written only by the researcher, in human_review. "
                          f"Remove it now, heading included [C117]")
                continue
            m = rosattrib.CLEAR_RE.search(_without_studied(root, line))
            if m:
                rep.block(f"{rel}:{n} names '{m.group(0)}'. If it is a subject or method of the study, declare it in "
                          f"protocol/PROTOCOL.md under 'AI Models Under Study'; if it helped with the work, remove it: the "
                          f"researcher declares that in human_review [C117]")
    return rep


def ai_policy_quotes(root: Path) -> List[Tuple[str, str]]:
    """(source, sentence) of the saved journal guide about AI: the checked rule first, then other sentences that name AI."""
    guides = rosreq.readable_texts(root, rosreq.guide_files(root))
    names_ai = re.compile(r"\b(?:AI|artificial intelligence|LLMs?|(?:large )?language models?|ChatGPT)\b", re.I)
    out = [(r.get("source", ""), r["quote"]) for r in read_csv(root / rosreq.REQUIREMENTS)
           if r.get("element", "").strip() == AI_ELEMENT and r.get("quote", "").strip()]
    for source, text in sorted(guides.items()):
        for sentence in re.split(r"(?<=[.!?;])\s+|\n+", text):
            if len(sentence.split()) >= rosreq.MIN_QUOTE_WORDS and names_ai.search(sentence):
                if not any(rosreq.flat(sentence) in rosreq.flat(q) or rosreq.flat(q) in rosreq.flat(sentence) for _, q in out):
                    out.append((source, " ".join(sentence.split())))
    return out


def ai_declaration_brief(root: Path) -> List[str]:
    """What the researcher needs to write the declaration: the facts and the journal's words, never a sentence to paste."""
    rows = [r for r in read_csv(root / "ledgers/AI_USAGE_LOG.csv") if r.get("tool")]
    used: Dict[str, List[str]] = {}
    for r in rows:
        label = " ".join(x for x in (r.get("tool", ""), r.get("model", ""), r.get("model_version", "")) if x)
        used.setdefault(label, [])
        if r.get("purpose") and r["purpose"] not in used[label]:
            used[label].append(r["purpose"])
    publisher = rosmanu.detect_publisher(read_text(root / rosjournal.PROFILE))
    quotes = ai_policy_quotes(root)
    lines = ["You write this text yourself, before your sign-off; no AI and no command writes or changes it. / এই অংশ শুধু আপনি "
             "লিখবেন, sign-off-এর আগে; কোনো AI বা command লিখবে না।",
             "What the journal says (word for word) / জার্নাল যা বলে (হুবহু):"]
    lines += [f"\"{q}\" ({s})" for s, q in quotes[:8]] or [
        "nothing about AI was found in the saved guide: save the journal's AI policy page under submission/guide/ first"]
    lines.append(f"Usual place for this publisher ({publisher}; the guide above decides) / সাধারণত কোথায়: "
                 f"{rosmanu.PLACEMENT.get(publisher, rosmanu.PLACEMENT['generic'])[1]}")
    for word, where in ((r"\bmethods?\b", "the Methods section"), (r"\b(?:captions?|legends?)\b", "figure captions")):
        hit = next((q for _, q in quotes if re.search(word, q, re.I)), "")
        if hit:
            lines.append(f"WARNING / সতর্কতা: the guide names {where} for AI use; you write that too: \"{hit[:300]}\"")
    lines.append("What the log records / লগে যা আছে:")
    lines += [f"{tool}: {'; '.join(purposes[:12])}" for tool, purposes in used.items()] or ["no AI use is logged"]
    lines.append(f"No declaration needed? Write {NO_DECLARATION} with the lines 'Source: submission/guide/<file>' and "
                 f"'Quote: <the guide's exact words>'. / লাগবে না হলে ওই ফাইলে guide-এর হুবহু কথা লিখুন।")
    return lines


def check_ai_declaration(root: Path) -> Report:
    """From human_review on: the researcher has written the declaration, true to the log, or has documented with the
    guide's own words that the journal wants none. [C43, C108, C117]"""
    rep = Report("AI declaration")
    rows = [r for r in read_csv(root / "ledgers/AI_USAGE_LOG.csv") if r.get("tool") and r.get("model") and r.get("purpose")]
    text = ai_declaration_text(root)
    rule = next((r for r in read_csv(root / rosreq.REQUIREMENTS) if r.get("element", "").strip() == AI_ELEMENT), {})
    note = read_text(root / NO_DECLARATION)
    if text:
        low = text.lower()
        for tool in sorted({r["tool"] for r in rows}):
            if tool.lower() not in low:
                rep.block(f"AI tool '{tool}' is in the usage log but not named in the AI declaration: the researcher adds "
                          f"it [E75]")
        if rule.get("status", "").strip().lower() == "prohibited":
            rep.block(f"the journal does not allow an AI declaration section ({rosreq.REQUIREMENTS} {rule.get('rule_id')}) [C108]")
    elif note:
        fields = {k.lower(): v.strip().strip('"“”') for k, v in re.findall(r"^(Source|Quote):\s*(.+)$", note, re.M | re.I)}
        guides = rosreq.readable_texts(root, rosreq.guide_files(root))
        problem = rosreq._quote_problem(fields, guides, [])
        if problem:
            rep.block(f"{NO_DECLARATION} {problem} [C117]")
        elif rule.get("status", "").strip().lower() == "required":
            rep.block(f"{NO_DECLARATION} contradicts {rosreq.REQUIREMENTS} {rule.get('rule_id')}: the journal requires a "
                      f"declaration [C108]")
    else:
        rep.block(f"the AI declaration is not written yet. Only the researcher writes it, in their own editor, before the "
                  f"sign-off: `rosctl declare-ai` (typed by the researcher) shows the journal's words, the place and the log. "
                  f"If the journal wants none: {NO_DECLARATION} with its exact words [C117]")
    return rep


SENT_TEXTS = ("submission/COVER_LETTER.md", "submission/TITLE_PAGE.md", "submission/HIGHLIGHTS.md",
              "submission/REPORTING_CHECKLIST.md", "review/RESPONSE_TO_REVIEWERS.md")
BUILD_FILES = {".aux", ".log", ".fls", ".fdb_latexmk", ".blg", ".toc", ".spl", ".synctex", ".out", ".gz"}


def check_attribution(root: Path) -> Report:
    """Everything that leaves the project, inside and in its metadata: no AI credited as author, maker or helper, no
    workflow words, and no internal file in the package. [C111, C142]"""
    rep = Report("attribution")
    own = ai_declaration_text(root)
    out, pack = root / "submission/out", root / "submission/out/pack"
    figures = root / "manuscript/figures"
    files = [*manuscript_files(root), *(root / r for r in SENT_TEXTS)]
    for folder in (figures, out, root / "submission/graphical_abstract"):
        files += [p for p in sorted(folder.rglob("*")) if p.is_file() and p.suffix.lower() not in BUILD_FILES
                  and not p.name.startswith(".")] if folder.is_dir() else []
    for p in files:
        if not p.is_file():
            continue
        rel = p.relative_to(root).as_posix()
        in_pack, built = pack in p.parents, out in p.parents
        if built and not in_pack and (p.name in roslatex.EM_SKIP_NAMES or p.name.startswith(("INTERNAL_", "_"))):
            continue  # notes for the researcher, never uploaded
        if in_pack and rosattrib.is_internal(p.relative_to(pack).as_posix()):
            rep.block(f"{rel}: an internal file must not be in the submission package [C142]")
        data = p.read_bytes()
        for where, kind, words in rosattrib.scan_file(rel, data, own, package=built):
            if kind == "internal":
                rep.block(f"{where}: an internal file must not be in the submission package [C142]")
            elif kind == "metadata":
                rep.block(f"{where}: its metadata names '{words}': rebuild the file without it [C142]")
            elif kind == "credit":
                rep.block(f"{where} credits an AI ('{words}'): the contribution is the authors'. Use of a tool belongs only in "
                          f"the declaration the researcher writes [C142]")
            else:
                rep.warn(f"{where}: not checked for AI credit ({words}) [C142]")
        if built or rel == "review/RESPONSE_TO_REVIEWERS.md":  # the other texts get this check in their own stage
            for where, kind, text in rosattrib.read_parts(rel, data):
                if kind == "text" and not where.lower().endswith((".cls", ".sty", ".bst", ".bbl", ".bib")):
                    for b in rosqa.check_leaks(where, text)[0]:
                        if "[C111]" in b:
                            rep.block(b)
    return rep


def graphical_abstract_text(root: Path) -> str:
    parts = []
    for d in (root / "submission", root / "submission/graphical_abstract"):
        for p in sorted(d.glob("*")) if d.is_dir() else []:
            if not re.search(r"graphical", p.name, re.I) and d.name != "graphical_abstract":
                continue
            if p.suffix.lower() == ".svg":
                parts.append(rosmanu.svg_text(p) or "")
            elif p.suffix.lower() == ".md":
                parts.append(read_text(p))
            elif p.suffix.lower() == ".pdf":
                parts.append(figure_text(p) or "")
    return "\n".join(parts)


def check_scope(root: Path) -> Report:
    """Scope qualifiers agree across Abstract, Highlights, graphical abstract and cover letter. [C115]"""
    main = main_manuscript(root)
    abstract = rosmanu.abstract_of(read_text(main)) if main else ""
    others = {"submission/HIGHLIGHTS.md": read_text(root / "submission/HIGHLIGHTS.md"),
              "graphical abstract": graphical_abstract_text(root),
              "submission/COVER_LETTER.md": read_text(root / "submission/COVER_LETTER.md")}
    groups = rosmanu.scope_groups(read_text(root / "submission/SCOPE_TERMS.txt"))
    return _wrap("scope consistency", rosmanu.check_scope(abstract, others, groups))


def check_separation(root: Path) -> Report:
    """Separate journal parts; bulk tables go to the archive; internal builds are labelled. [C118]"""
    main = main_manuscript(root)
    return _wrap("separated files", rosmanu.check_separation(
        root, main.relative_to(root).as_posix() if main else None, [p.relative_to(root).as_posix() for p in supplement_files(root)]))


FIGURE_TEXT_SUFFIXES = {".pdf", ".svg"}


def figure_text(path: Path) -> Optional[str]:
    """Text drawn in a vector figure (pdftotext); None when the tool is missing or fails."""
    tool = shutil.which("pdftotext")
    if not tool:
        return None
    try:
        out = subprocess.run([tool, "-layout", str(path), "-"], capture_output=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    if out.returncode == 0:
        return out.stdout.decode("utf-8", "replace")
    return None


def check_figure_text(root: Path) -> Report:
    """Words inside figures get the same leak rules as the text, and internal IDs are refused. [C113]"""
    rep = Report("figure text")
    key = supplement_key(root)
    figs = sorted(p for d in ("manuscript/figures", "submission") for p in (root / d).glob("*")
                  if p.is_file() and p.suffix.lower() in FIGURE_TEXT_SUFFIXES
                  and (d == "manuscript/figures" or re.search(r"graphical", p.name, re.I)))
    for p in figs:
        rel = p.relative_to(root).as_posix()
        text = rosmanu.svg_text(p) if p.suffix.lower() == ".svg" else figure_text(p)
        if text is None:
            rep.warn(f"{rel}: text could not be read (install poppler's pdftotext: `rosctl doctor`); figure words "
                     f"not checked [C113]")
            continue
        blockers, warnings = rosqa.check_leaks(rel, text)
        for b in blockers:
            rep.block(b.replace("[C110]", "[C110,C113]").replace("[C111]", "[C111,C113]"))
        for w in warnings:
            rep.warn(w)
        ids = sorted(set(rosqa.internal_ids(text)) - {""} - key)  # codes the supplement key explains are allowed [C119]
        if ids and re.match(r"Figure_?S\d", p.name, re.I):  # supplement figures may use codes the key explains
            rep.warn(f"{rel}: internal IDs in a supplementary figure ({', '.join(ids[:10])}); the supplement needs a "
                     f"name-to-code key [C109,C113]")
        elif ids:
            rep.block(f"{rel}: internal IDs drawn in the figure: {', '.join(ids[:10])}. Use plain labels [C109,C113]")
    return rep


def check_style(root: Path) -> Report:
    """No chatbot residue, truncated sections or stock LLM phrasing in the manuscript. [C74, C75]"""
    return _wrap("style", rosqa.check_style("manuscript", "\n".join(strip_code(read_text(p)) for p in manuscript_files(root))))


def stage_data(root: Path, state: dict) -> Report:
    rep = Report("data")
    require_file(root, "data/DATA_CARD.md", rep, 120)
    rows = read_csv(root / "ledgers/DATA_PROVENANCE.csv")
    if not rows:
        rep.block("ledgers/DATA_PROVENANCE.csv has no rows")
    protocol_words = words(read_text(root / "data/COLLECTION_PROTOCOL.md"))
    for r in rows:
        did = r.get("dataset_id", "?")
        path = root / r.get("path", "")
        for msg in rosauto.provenance_problems(r, protocol_words):
            rep.block(msg)
        if not r.get("path", "").startswith("data/raw/") or not path.exists():
            rep.block(f"{did}: path '{r.get('path')}' must exist under data/raw/")
        elif r.get("sha256") != rosauto.dataset_hash(path, sha256_file):
            rep.block(f"{did}: sha256 mismatch - {r['path']} was modified (raw data is read-only; a folder's hash covers every file "
                      f"in it): restore it from git or your backup, or add the new version under a new name with `rosctl add-data` "
                      f"[C78,E104]")
    rep.extend(check_schema(root))
    rep.extend(check_cleaning_log(root))
    rep.extend(check_cleaning_truth(root))
    rep.extend(check_hermes_rules(root, stage="data"))
    if "primary-data" in project_modes(state):
        rep.extend(check_participant_ethics(root, rows))
    return rep


NO_CONSENT = re.compile(r"\b(?:no|without(?: any)?)\s+(?:\w+\s+){0,2}consent\b|\bconsent\s+(?:was|were|is|has been)\s+(?:not|never)\b"
                        r"|\b(?:did|do|does)\s+not\s+(?:\w+\s+){0,2}consent\b", re.I)


# "No interview took place without consent", "if a person did not consent, ...": the rule was kept
CONSENT_RULE = re.compile(r"\b(?:no|none|nobody|never|not|nor|neither)\b[^|]*\|without\b|\b(?:if|when|who|whoever|unless|those|anyone)\b[^|]*\|(?:did|do|does)\b", re.I)


def check_participant_ethics(root: Path, rows: List[Dict[str, str]]) -> Report:
    """Human or animal participants: an approval or exemption reference and a consent procedure. [C80, E124]"""
    rep = Report("participant ethics")
    for r in rows:
        if not (r.get("origin") or "").strip():
            rep.block(f"{r.get('dataset_id', '?')}: say in ledgers/DATA_PROVENANCE.csv where the data come from (origin): in "
                      f"primary-data mode an empty cell is not 'public' [C80,E124]")
        elif r["origin"] != "public" and not re.match(r"^\s*(approval|approved|exempt)", r.get("ethics", ""), re.I):
            rep.block(f"{r.get('dataset_id', '?')}: primary-data mode needs an ethics approval or exemption reference, "
                      f"not '{r.get('ethics', '') or 'empty'}' [C80,E124]")
    text = require_file(root, "data/ETHICS.md", rep, 120)
    if text and not re.search(r"\bconsent\b", text, re.I):
        rep.block("data/ETHICS.md must describe how consent was obtained and recorded (or why it was waived) [C80]")
    denied = next((m for part in re.split(r"(?<=[.!?])\s+|\n\s*\n", text) for m in NO_CONSENT.finditer(part)
                   if not CONSENT_RULE.search(part[:m.start()] + "|" + m.group(0))), None)
    if denied and not re.search(r"\bwaive[rd]?\b|\bexempt", text, re.I):
        rep.block(f"data/ETHICS.md says '{denied.group(0)}' and names no waiver or exemption: data from people cannot be used "
                  f"without one of them [C80,E124]")
    return rep


def stage_analysis(root: Path, state: dict) -> Report:
    rep = Report("analysis")
    frozen_at = state.get("protocol_frozen_at", "")
    # data acquisition (`rosctl fetch` / `rosctl add-data`) is logged here too, but it is not an analysis run: a
    # failed download must not fail the analysis, and a successful one must not count as an analysis run
    runs = [r for r in read_csv(root / "ledgers/RUN_LOG.csv") if r.get("timestamp_utc", "") >= frozen_at
            and not re.match(r"\s*rosctl\s+(?:fetch|add-data)\b", r.get("command", ""))]
    if not any(r.get("exit_code") == "0" for r in runs):
        rep.block("no successful `rosctl run` after the protocol freeze")
    if not any(r.get("exit_code") == "0" and re.search(r"pytest|unittest|testthat", r.get("command", "")) for r in runs):
        rep.block("no passing test run logged (rosctl run -- python -m pytest analysis/tests)")
    if not list((root / "analysis/tests").glob("test_*")):
        rep.block("analysis/tests/ has no test_* files")
    results = [p for p in (root / "results").rglob("*") if p.is_file() and p.name != ".gitkeep"]
    if not results:
        rep.block("results/ is empty")
    last = runs[-1] if runs else None
    if last and last.get("exit_code") != "0":
        rep.block(f"last logged run FAILED: {last.get('command')} - fix the root cause, never fake output")
    rep.extend(check_splits(root))
    rep.extend(check_code(root))
    rep.extend(check_environment(root))
    rep.extend(check_outputs(root))
    from rosbridge import check_bridge  # it builds on this module
    rep.extend(check_bridge(root))
    rep.extend(check_test_lock(root, state))
    rep.extend(check_gap_hunt(root, "analysis"))
    rep.extend(check_stats_rigor(root))
    rep.extend(check_analysis_hygiene(root))
    rep.extend(check_output_hygiene(root))
    rep.extend(check_scope_creep(root, "analysis"))
    rep.extend(check_hermes_rules(root, stage="analysis"))
    return rep


def stage_recompute(root: Path, state: dict) -> Report:
    return check_recompute(root)


def stage_figures(root: Path, state: dict) -> Report:
    rep = Report("figures")
    manifest = {r.get("figure_file", ""): r for r in read_csv(root / "ledgers/FIGURE_MANIFEST.csv")}
    figs = [p for p in (root / "manuscript/figures").glob("*") if p.suffix.lower() in RASTER_SUFFIXES | {".pdf", ".svg", ".eps"}]
    if not figs:
        rep.block("manuscript/figures/ has no figures")
    widths, min_pt = _figure_rules(root, rep)
    for p in figs:
        rel = p.relative_to(root).as_posix()
        row = manifest.get(rel)
        if row is None:
            rep.block(f"{rel} not in ledgers/FIGURE_MANIFEST.csv")
            continue
        if not (root / row.get("script", "")).is_file():
            rep.block(f"{rel}: generating script '{row.get('script')}' not found")
        if row.get("colorblind_safe", "").lower() != "yes":
            rep.block(f"{rel}: colorblind_safe must be 'yes'")
        if p.suffix.lower() in RASTER_SUFFIXES:
            _check_raster_dpi(p, rel, row, rep)
        _check_figure_script(read_text(root / row.get("script", "")), rel, row.get("script", ""), min_pt, rep, root)
        if widths:
            check_figure_width(p, rel, widths, rep)
        if row.get("error_bars", "").strip().lower() not in {"none", "sd", "se", "ci95", "ci", "iqr", "range", "pi95"}:
            rep.block(f"{rel}: error_bars must be declared (none|SD|SE|CI95|IQR|range|PI95) [E44,E126]")
    rep.extend(check_figure_text(root))
    rep.extend(check_figure_consistency(root, supplement_key(root)))
    rep.extend(check_hermes_rules(root, stage="figures"))
    return rep


RASTER_SUFFIXES = {".png", ".tif", ".tiff", ".jpg", ".jpeg"}
MIN_DPI = 300
DPI_TOLERANCE = 1.0  # pHYs stores pixels per metre, so 300 dpi reads back as 299.9994


FIG_WIDTH_TOLERANCE = 0.05  # a figure is drawn at one of the journal's widths; 5 % allows for rounding and trimming


def _figure_rules(root: Path, rep: Report) -> Tuple[Optional[List[float]], Optional[float]]:
    """Column widths (mm) and minimum font size (pt) from the journal profile; None where it states none. [C92]"""
    prof = rosjournal.parse_profile(read_text(root / rosjournal.PROFILE))
    try:
        return (rosjournal.parse_widths(prof.get("figure widths (mm)", "none")),
                rosjournal.parse_points(prof.get("minimum font size (pt)", "none")))
    except ValueError as exc:
        rep.block(f"{rosjournal.PROFILE}: unreadable figure rule {exc}; fix it (protocol gate) [C72]")
        return None, None


SVG_FONT_RE = re.compile(r'font-size\s*=\s*["\'](\d+(?:\.\d+)?)(?:pt|px)?["\']', re.I)


def _is_rosmanu_flowchart(root: Optional[Path], rel: str, script_rel: str) -> bool:
    if root is None or not rel.lower().endswith(".svg") or not script_rel.lower().endswith(".json"):
        return False
    rec = output_manifest(root).get(rel)
    cmd = str((rec or {}).get("command") or "")
    return "rosmanu.py" in cmd and " draw " in f" {cmd} "


def _check_figure_script(script: str, rel: str, script_rel: str, min_pt: Optional[float], rep: Report,
                         root: Optional[Path] = None) -> None:
    """The palette and the font sizes are read from the generating script, not taken from the ledger. [C92, E126]"""
    if not script:
        return
    if _is_rosmanu_flowchart(root, rel, script_rel):
        svg_text = read_text(root / rel) if root is not None else ""
        for msg in rosfig.palette_problems(svg_text):
            rep.block(f"{rel}: generated SVG {msg} [C92]")
        svg_sizes = [float(x) for x in SVG_FONT_RE.findall(svg_text)]
        small = sorted({sz for sz in svg_sizes if min_pt is not None and sz < min_pt})
        if small:
            rep.block(f"{rel}: generated SVG sets font size(s) {', '.join(f'{s:g}' for s in small)} pt; the journal's "
                      f"minimum is {min_pt:g} pt [C92]")
        return
    for msg in rosfig.palette_problems(script):
        rep.block(f"{rel}: {script_rel} {msg} [C92]")
    small = sorted({s for s in rosfig.font_sizes(script) if min_pt is not None and s < min_pt})
    if small:
        rep.block(f"{rel}: {script_rel} sets font size(s) {', '.join(f'{s:g}' for s in small)} pt; the journal's "
                  f"minimum is {min_pt:g} pt [C92]")


def check_figure_width(path: Path, rel: str, widths: List[float], rep: Report) -> None:
    """Printed width measured from the file must be one of the journal's figure widths. [C92]"""
    try:
        width = rosfig.width_mm(path)
    except (OSError, struct.error, IndexError, ZeroDivisionError, ValueError):
        width = None
    if width is None:
        if path.suffix.lower() not in RASTER_SUFFIXES:  # a raster without dpi is already blocked by C79
            rep.block(f"{rel}: the file records no physical width; save it at the journal's size (e.g. figsize in "
                      "inches, or an SVG width in mm) [C92]")
        return
    if not any(abs(width - w) <= w * FIG_WIDTH_TOLERANCE for w in widths):
        rep.block(f"{rel}: printed width is {width:.0f} mm; the journal's figure widths are "
                  f"{'; '.join(f'{w:g}' for w in widths)} mm. Re-draw it at one of them (figsize=(w_mm/25.4, h)) [C92]")


def _check_raster_dpi(path: Path, rel: str, row: Dict[str, str], rep: Report) -> None:
    """Resolution is measured from the file header; the manifest's dpi must agree with it. [C79, E126]"""
    try:
        width, _h, dpi = rosfig.image_info(path)
    except (OSError, struct.error, IndexError, ZeroDivisionError):
        width, dpi = None, None
    if width is None:  # no pixel size means the header could not be parsed (truncated or not an image)
        rep.block(f"{rel}: image header unreadable; re-save the figure from its script [C79]")
        return
    if dpi is None:
        rep.block(f"{rel}: the file records no resolution; save it with dpi (e.g. savefig(..., dpi=600)) [C79]")
        return
    if dpi + DPI_TOLERANCE < MIN_DPI:
        rep.block(f"{rel}: measured {dpi:.0f} dpi (< {MIN_DPI}); re-render at higher resolution [C79]")
    declared = to_float(row.get("dpi", ""))
    if declared is not None and abs(declared - dpi) > DPI_TOLERANCE:
        rep.block(f"{rel}: manifest says {declared:g} dpi but the file has {dpi:.0f} [C79]")


def newer_rule(root: Path, rep: Report, stage: str, file: str) -> Report:
    """A stage that passed before this rule existed is shown the finding, not reopened. Every pass and approval lists its
    input files in the hash chain, and since the rule none is recorded without `file`: an entry of `stage` that lacks it is
    older. Anybody can append a chained line, so it counts only below a later signature of the owner that vouches for it:
    `owner-key adopt`, or an approval from review on, which no unfinished paper gets. [C82]"""
    if rep.ok:
        return rep
    entries = read_manifest(root)[0]
    vouches = [i for i, e in enumerate(entries) if e.get("event") == rosowner.ADOPT or e.get("event") == "approve"
               and e.get("stage") in STAGES[STAGES.index("review"):]]
    last = next((i for i in reversed(vouches) if rosowner.signed_by_owner(entries[i], entries)), -1)
    if any(e.get("event") in {"pass", "approve"} and e.get("stage") == stage and e.get("inputs")
           and not any(rel.lower().startswith(file.lower()) for rel in e["inputs"]) for e in entries[:last + 1]):
        rep.warnings = [f"{b} (this stage passed before the rule existed: advice, not a blocker)" for b in rep.blockers] + rep.warnings
        rep.blockers = []
    return rep


def stage_manuscript(root: Path, state: dict) -> Report:
    rep = check_manuscript_structure(root)
    rep.title = "manuscript"
    rep.extend(newer_rule(root, check_argument_map(root), "manuscript", ARGUMENT_MAP))
    rep.extend(newer_rule(root, check_abstract(root), "manuscript", ARGUMENT_MAP))
    rep.extend(check_numbers(root))
    rep.extend(check_metric_split(root))
    rep.extend(check_execution(root, state))
    rep.extend(check_citations(root))
    rep.extend(check_stats(root))
    rep.extend(check_stats_math(root))
    rep.extend(check_language(root))
    rep.extend(check_academic_language(root, state))
    rep.extend(check_style(root))
    rep.extend(check_readability(root))
    rep.extend(check_flowchart(root))
    rep.extend(check_ai_wording(root))
    rep.extend(check_journal_conformance(root))
    rep.extend(check_presentation(root))
    rep.extend(check_ai_log(root))
    rep.extend(check_no_early_declaration(root, state))
    rep.extend(check_journal_declarations(root))
    rep.extend(check_participant_quotes(root))
    rep.extend(check_reporting_checklist(root))
    rep.extend(check_captions(root))
    rep.extend(check_figure_consistency(root, supplement_key(root)))
    rep.extend(check_stats_rigor(root, strict_ci=True))
    rep.extend(check_ledger_integrity(root))
    rep.extend(check_output_hygiene(root))
    rep.extend(check_quick_leak(root))
    rep.extend(check_scope_creep(root, "manuscript"))
    rep.extend(check_hermes_rules(root, stage="manuscript"))
    return rep


GUIDELINE_RE = re.compile(
    r"\b(?:TRIPOD(?:\+AI|-AI)?|REFORMS|STROBE|RECORD|PRISMA|MIAPPE|ODD|CHEERS|CONSORT|SPIRIT|ARRIVE|"
    r"STARD|COREQ|SRQR|CLAIM|SQUIRE|REMARK|TIDieR|GATHER|STREGA|MIAME|MINSEQE|MIQE|STROME-ID|MIxS|"
    r"COBIDAS|STRENDA|ADEMP|APA JARS|MOOSE|TREND|REFLECT|ODMAP|ROSES|STRANGE|PROBAST|BIDS|"
    r"FAIR|AEA|DA-RT)\b"
    r"|(?i:\b(?:ACL Responsible NLP|ISO 1404[04]|ISO 14155|ISO 19115|Menlo Report|"
    r"ACM artifact|NeurIPS|What Works Clearinghouse|Empirical Standards|"
    r"no single reporting guideline|minimum reporting)\b)"
)
MIN_CHECKLIST_ITEMS = 8


def check_reporting_checklist(root: Path) -> Report:
    """The domain reporting guideline is completed item by item, each pointing to where the paper answers it. [C70]"""
    rep = Report("reporting checklist")
    rel = "submission/REPORTING_CHECKLIST.md"
    text = require_file(root, rel, rep, 40)
    if not text:
        return rep
    if not GUIDELINE_RE.search(text):
        rep.block(f"{rel} must name the reporting guideline it follows (see .ros/domain/REPORTING.md) [C70]")
    rep.extend(check_guideline_versions(root, rel, text))
    rows = [ln for ln in text.splitlines() if ln.strip().startswith("|") and not re.match(r"^\s*\|[\s:|-]+\|\s*$", ln)]
    items = rows[1:]  # first table row is the header
    if len(items) < MIN_CHECKLIST_ITEMS:
        rep.block(f"{rel} has {len(items)} items (need >= {MIN_CHECKLIST_ITEMS}): one row per guideline item [C70]")
    for ln in items:
        where = ln.strip().strip("|").split("|")[-1].strip()
        if not where or where.lower() in {"-", "n/a", "na", "todo", "tbd"}:
            rep.block(f"{rel}: item '{ln.strip()[:60]}' does not say where the manuscript reports it [C70]")
    return rep


NO_DEVIATION_RE = re.compile(r"\bno deviations?\b|\bwithout (any )?deviations?\b|\bdid not deviate\b", re.I)


def check_execution(root: Path, state: dict) -> Report:
    """Every pre-registered analysis A# was executed (result produced by a logged run) or recorded as a deviation. [E67,E80,E60,E103]"""
    rep = Report("protocol execution")
    ids = sorted(set(re.findall(r"\bA\d+\b", protocol_core(root))), key=lambda x: int(x[1:]))
    rows = {r.get("analysis_id", "").strip(): r for r in read_csv(root / "ledgers/PROTOCOL_EXECUTION.csv")}
    if not ids:
        if state.get("protocol_hash") and not rows:
            rep.block("frozen protocol has no A# labels: list every pre-registered analysis in ledgers/PROTOCOL_EXECUTION.csv "
                      "(analysis_id, description, status, results_file, locator, notes) [E67]")
        ids = sorted(rows)
    manifest = output_manifest(root)
    deviations = read_text(root / "protocol/PROTOCOL.md")[len(protocol_core(root)):]
    for aid in rows:
        if aid and aid not in ids and not (rows[aid].get("status", "").strip().lower() == "deviation" and aid in deviations):
            rep.block(f"{aid} is not in the frozen protocol, so it was not pre-registered: set its status to 'deviation' and "
                      "explain under '## Deviations' in PROTOCOL.md why it was added [E80,E103]")
    any_deviation = False
    for aid in ids:
        row = rows.get(aid)
        if row is None:
            rep.block(f"pre-registered analysis {aid} has no row in ledgers/PROTOCOL_EXECUTION.csv (was it run?) [E67,E80]")
            continue
        status = row.get("status", "").strip().lower()
        if status == "done":
            f = row.get("results_file", "")
            if f not in manifest or manifest[f]["sha"] != (sha256_file(root / f) if (root / f).is_file() else ""):
                rep.block(f"{aid} marked done but '{f}' is not the output of a logged run [E67]")
            elif row.get("locator") and resolve_locator(root / f, row["locator"]) is None:
                rep.block(f"{aid}: locator {row['locator']!r} does not resolve in {f} [E67]")
        elif status == "deviation":
            any_deviation = True
            if aid not in deviations:
                rep.block(f"{aid} marked deviation but not explained under '## Deviations' in PROTOCOL.md [E80]")
        else:
            rep.block(f"{aid}: status must be 'done' or 'deviation' [E67]")
    text = manuscript_text(root)
    if any_deviation and NO_DEVIATION_RE.search(text):
        rep.block("manuscript claims there were no deviations, but the execution ledger records some [E67]")
    return rep


_TRAIN_SOURCE_RE = re.compile(
    r"(?<![a-z])(?:train(?:ing)?)(?:[\s_-]?(?:set|data|split|fold|score|loss|fit))?(?![a-z])"
    r"(?![\s_/-]*(?:test|val|validation|holdout|hold-out|eval))", re.I)
_NOT_TRAIN_RE = re.compile(r"\b(?:(?:after|before)\s+|post[- ]?|pre[- ]?)training\b|\btrained\s+on\b|\bheld[- ]out\b", re.I)


def _from_training(r: Dict[str, str]) -> bool:
    blob = " ".join([r.get("locator", ""), r.get("results_file", ""), r.get("notes", "")])
    return bool(_TRAIN_SOURCE_RE.search(_NOT_TRAIN_RE.sub(" ", blob)))


def check_metric_split(root: Path) -> Report:
    """A performance number may not be traced only to training-set results. [E47]

    Provenance rows are matched by their manuscript_location (file:line) first, so a training value that happens to
    equal a held-out value elsewhere neither blocks the held-out line nor hides a training-set metric."""
    rep = Report("metric split")
    prov = read_csv(root / "ledgers/NUMBER_PROVENANCE.csv")
    for mf in manuscript_files(root):
        rel = mf.relative_to(root).as_posix()
        for lineno, line in enumerate(body_without_references(read_text(mf)).splitlines(), 1):
            if not METRIC_RE.search(line):
                continue
            here = f"{rel}:{lineno}"
            for tok in NUMBER_RE.findall(line) + LEADING_DOT_RE.findall(line):
                rows = [r for r in prov if number_matches(tok, r.get("value", ""))]
                located = [r for r in rows if r.get("manuscript_location", "").strip() == here]
                rows = located or rows
                if rows and all(_from_training(r) for r in rows):
                    rep.block(f"{here}: performance value {tok} comes from training data ('{line.strip()[:60]}'); "
                              "report held-out results [E47]")
    return rep


def stage_review(root: Path, state: dict) -> Report:
    rep = check_review(root)
    rep.extend(check_reviewer_diversity(root))
    rep.extend(newer_rule(root, check_cold_reader(root), "review", "review/COLD_READER_v"))
    rep.extend(check_gap_hunt(root, "review"))
    rep.extend(check_eval_integrity(root))
    return rep


PRE_REVIEW_FOCUS = {"understanding": "whether the owner understands the field's core concepts, methods and debates",
                    "literature": "novelty, gap and positioning against the closest work",
                    "protocol": "design, validation strategy, baselines and analysis plan"}


GAP_CATEGORIES = ["confounder", "assumption", "contradiction", "negative result", "edge case", "statistical risk",
                  "unexplored connection"]
GAP_LABEL_RE = re.compile(r"\[(VERIFIED|INFERRED|HYPOTHESIS|UNKNOWN)(?::\s*([^\]]*))?\]")
GAP_ITEM_RE = re.compile(r"^\s*(?:[-*]|\d+[.)])\s+(.+)$", re.M)
MIN_SEARCHED_WORDS = 15


def check_gap_hunt(root: Path, stage: str) -> Report:
    """review/GAP_HUNT_<stage>.md hunts hidden gaps in seven categories; every item carries evidence or an honest
    HYPOTHESIS/UNKNOWN label, and an empty category must say how it was searched. [C91, E78, E86]"""
    rep = Report(f"{stage} gap hunt")
    rel = f"review/GAP_HUNT_{stage}.md"
    text = read_text(root / rel)
    if not text.strip():
        rep.block(f"{rel} missing: hunt for hidden gaps in all {len(GAP_CATEGORIES)} categories "
                  f"(template: review/GAP_HUNT_TEMPLATE.md) [C91]")
        return rep
    open_items = 0
    for cat in GAP_CATEGORIES:
        body = heading_body(text, cat)
        items = GAP_ITEM_RE.findall(body)
        if not items:
            searched = re.search(r"^Searched:\s*(.+)$", body, re.M | re.I)
            if not re.search(r"\bnone found\b", body, re.I) or not searched \
                    or len(searched.group(1).split()) < MIN_SEARCHED_WORDS:
                rep.block(f"{rel}: '{cat}' needs items, or 'None found.' plus 'Searched: <how you looked, "
                          f">= {MIN_SEARCHED_WORDS} words>' [C91]")
            continue
        for item in items:
            labels = GAP_LABEL_RE.findall(item)
            if len(labels) != 1:
                rep.block(f"{rel} ({cat}): label each item with exactly one of [VERIFIED: evidence], [INFERRED: evidence], "
                          f"[HYPOTHESIS], [UNKNOWN]: '{item[:60]}' [C91]")
                continue
            kind, evidence = labels[0]
            if kind in {"HYPOTHESIS", "UNKNOWN"}:
                open_items += 1
                continue
            tokens = [t.strip() for t in re.split(r"[;,]", evidence) if t.strip()]
            if not tokens:
                rep.block(f"{rel} ({cat}): [{kind}] needs evidence (@citekey, DOI in refs.bib, or a project file): "
                          f"'{item[:60]}' [C91]")
            for tok in tokens:
                err = lesson_evidence_error(root, tok.split("#")[0])
                if err:
                    rep.block(f"{rel} ({cat}): evidence {err} [C91]")
            cited = CITE_RE.findall(evidence)
            texts = [read_text(root / f"literature/text/{k}.txt") for k in cited]
            odd = numbers_not_in(item.split("[" + kind)[0], "\n".join(texts)) if cited and len(cited) == len(tokens) and all(texts) else []
            if odd:
                rep.warn(f"{rel} ({cat}): {', '.join(odd[:4])} is not in the saved text of @{', @'.join(cited[:3])}: open it and copy the "
                         f"number, or say how it was computed: '{item[:60]}' [E4]")
    if open_items:
        rep.warn(f"{rel}: {open_items} HYPOTHESIS/UNKNOWN item(s) remain open; the owner must see them before deciding")
    return rep


def _norm_model(name: str) -> str:
    clean = re.sub(r"\([^)]*\)|\[[^\]]*\]|[-_@]20\d{6}\b", "", name)  # '[1m]' and the release date name no other model
    return re.sub(r"[\s._-]+", "", clean.strip().lower())


def _no_vendor(key: str) -> str:
    return re.sub(r"^(?:anthropic|claude|openai|google)+", "", key)


def _model_keys(rows: List[Dict[str, str]]) -> set:
    keys = set()
    for r in rows:
        m = _norm_model(r.get("model", ""))
        v = _norm_model(r.get("model_version", ""))
        if m:
            keys.add(m)
            if v:
                keys.add(m + v)
    return keys


_REVIEWER_LINE_RE = re.compile(r"^\s*(?:[-*]\s*)?(?:#{1,4}\s*)?\*{0,2}Reviewer\*{0,2}\s*:\*{0,2}\s*(.+)$", re.M | re.I)
_VERDICT_LINE_RE = re.compile(r"^\s*(?:[-*]\s*)?(?:#{1,4}\s*)?\*{0,2}Verdict\s*:\*{0,2}\s*(\w+)", re.M | re.I)
_PRE_REVIEW_DATE_RE = re.compile(r"^\s*(?:[-*]\s*)?\*{0,2}Date\s*:\*{0,2}\s*(\d{4}-\d{2}-\d{2})", re.M | re.I)
_INDEPENDENT_REVIEW_PURPOSE_RE = re.compile(
    r"\b(?:independent\s+(?:review|reviewer|examiner|editor|domain|methods?|reproduc\w*)|pre-?review)\b", re.I
)


_AUTHORING_PURPOSE_RE = re.compile(
    r"\b(?:draft\w*|writ\w*|implement\w*|cod\w*|script\w*|analy\w*|fix\w*|polish\w*|rework\w*|build\w*|upgrad\w*|edit\w*)\b",
    re.I,
)


_REVIEW_OBJECT_RE = re.compile(
    r"\b(?:analy\w*|review\w*|critique\w*|assess\w*|check\w*|audit\w*|evaluat\w*)\s+(?:of|on)\s+(?:the\s+|a\s+)?"
    r"(?:draft\w*|manuscript|code|scripts?|analysis|analyses|writing|text|paper)\b", re.I)


def _authoring_ai_rows(root: Path) -> List[Dict[str, str]]:
    """AI_USAGE_LOG rows representing non-review authoring work (never trusts editable file dates)."""
    out: List[Dict[str, str]] = []
    for r in read_csv(root / "ledgers/AI_USAGE_LOG.csv"):
        purpose = r.get("purpose", "") or ""
        # Logging an independent reviewer per E75 must never retroactively disqualify that same independent review [C68].
        # "review and analysis of the draft" names what was reviewed, not authoring work: drop such object phrases first.
        doing = _REVIEW_OBJECT_RE.sub(" ", purpose)
        if _INDEPENDENT_REVIEW_PURPOSE_RE.search(purpose) and not _AUTHORING_PURPOSE_RE.search(doing):
            continue
        out.append(r)
    return out


MIN_DIFFERENT_WORDS = 30


def check_pre_review(root: Path, stage: str) -> Report:
    """Independent review before the owner approves understanding, literature (novelty) and protocol (design), when
    changes are still cheap. The pilot's weakest points (positioning, baselines) were only found at review. [C68, E17, E89]"""
    rep = Report(f"{stage} pre-review")
    rel = f"review/PRE_REVIEW_{stage}.md"
    text = read_text(root / rel)
    if words(text) < MIN_REVIEW_WORDS:
        rep.block(f"{rel} missing or < {MIN_REVIEW_WORDS} words: an independent reviewer (human or a different model) must "
                  f"assess {PRE_REVIEW_FOCUS[stage]} before approval [C68]")
        return rep
    if len(set(text.lower().split())) < MIN_DIFFERENT_WORDS:
        rep.block(f"{rel} repeats a few words: it is no review (fewer than {MIN_DIFFERENT_WORDS} different words) [C68]")
    who = _REVIEWER_LINE_RE.search(text)
    all_ai = read_csv(root / "ledgers/AI_USAGE_LOG.csv")
    used = _model_keys(_authoring_ai_rows(root))
    signer = _norm_model(who.group(1)) if who else ""
    used |= {short for k in used if len(short := _no_vendor(k)) > 4}  # 'Opus 5.6' is claude-opus-5-6
    tools = {_norm_model(r.get("tool", "")) for r in _authoring_ai_rows(root)}
    if not who:
        rep.block(f"{rel} must state 'Reviewer: <model id or human name>' [C68]")
    elif any(re.search(re.escape(k) + r"(?!\d)", signer) for k in used if len(k) > 4 or k in {signer, _no_vendor(signer)}) or signer in tools:
        rep.block(f"{rel}: reviewer '{who.group(1).strip()}' already worked on this project (AI_USAGE_LOG); use a human "
                  f"or another model [C68, E89]")
    elif not all_ai:
        rep.warn("AI_USAGE_LOG is empty: log the working models (`rosctl log-ai`) so reviewer independence is checkable")
    verdict = _VERDICT_LINE_RE.search(text)
    rounds = [v.lower() for v in _VERDICT_LINE_RE.findall(re.sub(r"^\s*>+ ?", "", text, flags=re.M))]
    if len(set(rounds)) > 1:
        rep.warn(f"{rel} holds {len(rounds)} verdicts, from top to bottom: {', '.join(rounds)}. The first one outside a quotation counts: "
                 f"check that it is the newest before you approve [C68]")
    if not verdict or verdict.group(1).lower() != "proceed":
        rep.block(f"{rel} needs 'Verdict: proceed' from the reviewer (got "
                  f"{verdict.group(1) if verdict else 'none'}); revise and re-review [C68]")
    elif re.search(r"\bmust (?:be )?(?:change|fix)", text, re.I):
        rep.warn(f"{rel} says 'proceed' and also what must change: read those points before you approve [C68]")
    return rep


def check_reviewer_diversity(root: Path) -> Report:
    """At least one current review from a person or another model family; what `rosctl` did not record itself is shown as
    not verified; copied reviews and shared sessions block. [E89, E135]"""
    rep = Report("reviewer diversity")
    for p in sorted((root / "review").glob("REVIEW_*.md")):
        if not _REVIEWER_LINE_RE.search(read_text(p)):  # same forms as check_pre_review: '**Reviewer:**', '- Reviewer:'
            rep.block(f"{p.relative_to(root).as_posix()} must state 'Reviewer: <model id or human name>' [E89]")
    blockers, warnings = rosreview.problems(root, read_manifest(root)[0], rosreview.drafting_models(root))
    rep.blockers += blockers
    rep.warnings += warnings
    return rep


def stage_human_review(root: Path, state: dict) -> Report:
    """Human-only review & multi-round deep revision stage before submission. [C126, H30]"""
    rep = Report("human_review")
    rep.extend(check_human_review_lock(root, state))
    rounds = read_csv(root / roshuman.ROUNDS_REL)
    if not rounds:
        rep.block(
            f"{roshuman.ROUNDS_REL} has no analysed round yet: review {roshuman.BRIEF_REL}, make any edits in your "
            f"editor, and run `rosctl human-review analyse` before signing off [C126]"
        )
    rep.extend(check_ai_declaration(root))
    # Re-verify manuscript integrity after human edits so accidental breaks are caught before sign-off
    rep.extend(check_numbers(root))
    rep.extend(check_citations(root))
    rep.extend(check_captions(root))
    rep.extend(check_figure_consistency(root, supplement_key(root)))
    rep.extend(check_stats_rigor(root, strict_ci=True))
    rep.extend(check_stats_math(root))
    rep.extend(check_ledger_integrity(root))
    rep.extend(check_ai_wording(root))
    rep.extend(check_academic_language(root, state))
    rep.extend(check_quick_leak(root))
    rep.extend(check_hermes_rules(root, stage="human_review"))
    return rep


def stage_submission(root: Path, state: dict) -> Report:
    rep = Report("submission")
    if state.get("human_review_freeze"):
        rep.extend(check_human_review_lock(root, state))
    for f in sorted((root / "manuscript").glob("_*.md")):
        rep.block(f"manuscript/{f.name} was never checked (leading underscore): merge it into a checked file or remove it "
                  f"before submission [E39,E1]")
    require_file(root, "submission/COVER_LETTER.md", rep, 150)
    checklist = require_file(root, "submission/SUBMISSION_CHECKLIST.md", rep, 20)
    if re.search(r"^\s*[-*]\s*\[ \]", checklist, re.M):
        rep.block("SUBMISSION_CHECKLIST.md has unchecked '- [ ]' items")
    journals = read_csv(root / "submission/JOURNAL_CHECK.csv")
    verified_rows = [r for r in journals if r.get("owner_verified", "").lower() == "yes" and r.get("quartile_source") and r.get("checked_date")]
    if not verified_rows:
        rep.block("JOURNAL_CHECK.csv needs a row with quartile_source, checked_date and owner_verified=yes")
    elif not any(re.match(r"^https://", (r.get("ai_policy_url") or "").strip(), re.I) for r in verified_rows):
        rep.block("JOURNAL_CHECK.csv needs a verifiable https:// ai_policy_url on the owner_verified=yes row (with checked_date) [E75, C117]")
    if not rosreq.guide_files(root):
        rep.block("download the journal's current guide for authors to submission/GUIDE_FOR_AUTHORS.(pdf|html|txt) or "
                  "as pages under submission/guide/ - never rely on remembered guidelines [E72]")
    rep.extend(check_render_report(root))
    rep.extend(check_separation(root))
    rep.extend(check_reference_completeness(root))
    rep.extend(check_latex_submission(root))
    rep.extend(check_blind_review(root))
    rep.extend(check_scope(root))
    rep.extend(check_ai_declaration(root))
    rep.extend(check_attribution(root))
    rep.extend(check_ai_wording(root))
    rep.extend(check_academic_language(root, state))
    rep.extend(check_output_hygiene(root))
    rep.extend(check_quick_leak(root))
    rep.extend(check_scope_creep(root, "submission"))
    rep.extend(check_hermes_rules(root, stage="submission"))
    for rel in SUBMISSION_TEXTS:
        text = read_text(root / rel)
        if text:
            rep.extend(_wrap(rel, rosqa.check_leaks(rel, strip_code(text))))
    for ph in placeholders(read_text(root / "submission/TITLE_PAGE.md")):  # scaffolded: unfilled is not uploadable
        rep.block(f"submission/TITLE_PAGE.md: placeholder {ph!r} [C118]")
    return rep


SUBMISSION_TEXTS = ("submission/COVER_LETTER.md", "submission/TITLE_PAGE.md", "submission/HIGHLIGHTS.md",
                    "submission/REPORTING_CHECKLIST.md")


def stage_revision(root: Path, state: dict) -> Report:
    rep = Report("revision")
    require_file(root, "review/DECISION_LETTER.md", rep, 20)  # the journal's letter, pasted verbatim: what is answered
    text = require_file(root, "review/RESPONSE_TO_REVIEWERS.md", rep, 50)
    comments = len(re.findall(r"^\*\*Comment", text, re.M))
    responses = len(re.findall(r"^\*\*Response", text, re.M))
    if comments == 0 or responses < comments:
        rep.block(f"every '**Comment' needs a '**Response' ({responses}/{comments})")
    for p in clarification_problems(text):
        rep.block(f"{p} [C96]")
    rep.extend(_wrap("rebuttal truth", rosqa.check_rebuttal_changes(text, "\n".join(read_text(p) for p in manuscript_files(root)))))
    rep.extend(check_hermes_rules(root, stage="revision"))  # accepted lessons apply to the revised manuscript too [C125]
    rep.extend(check_ai_declaration(root))
    rep.extend(check_attribution(root))
    return rep


READING_RE = re.compile(r"^\s*[-*]\s*Reading\s+([A-Z])\s*:\s*(\S.*)$", re.M)
DECISION_RE = re.compile(r"^\s*[-*]\s*Decision\s*:\s*(.*)$", re.M)
CHOSE_RE = re.compile(r"^owner chose reading ([A-Z])\b", re.I)
ASKED_RE = re.compile(r"^asked the editor\s*:\s*(.+)$", re.I)
MIN_EDITOR_QUESTION_WORDS = 6


def clarification_problems(text: str) -> List[str]:
    """Clarification protocol: an ambiguous reviewer comment is never answered on a guess. Its block lists >= 2
    readings and a decision: the owner chose one, or the editor was asked a question. [C96]"""
    out = []
    for block in re.split(r"(?m)^(?=\*\*Comment)", text):
        if not re.search(r"^\*\*Clarification", block, re.M):
            continue
        m = re.match(r"\*\*Comment\s*([^:*]*)", block)
        name = f"clarification for comment {m.group(1).strip() if m else '?'}"
        readings = {m.group(1) for m in READING_RE.finditer(block)}
        decision = DECISION_RE.search(block)
        chose = CHOSE_RE.match(decision.group(1).strip()) if decision else None
        asked = ASKED_RE.match(decision.group(1).strip()) if decision else None
        if len(readings) < 2:
            out.append(f"{name}: list >= 2 possible readings as '- Reading A: ...', '- Reading B: ...'")
        if chose and chose.group(1).upper() not in readings:
            out.append(f"{name}: the owner chose Reading {chose.group(1)}, which is not listed")
        elif not chose and not (asked and words(asked.group(1)) >= MIN_EDITOR_QUESTION_WORDS):
            out.append(f"{name}: needs '- Decision: owner chose Reading <X>' or '- Decision: asked the editor: "
                       f"<question of >= {MIN_EDITOR_QUESTION_WORDS} words>'; never answer an ambiguous comment on a guess")
    return out


STAGE_CHECKS: Dict[str, Callable[[Path, dict], Report]] ={r["id"]: globals()[r["gate"]] for r in STAGE_ROWS}


# --------------------------------------------------------------------------- change impact and stage manifest (v2 P1b)

MANIFEST = "ledgers/STAGE_MANIFEST.jsonl"
CHANGE_LOG = "ledgers/CHANGE_LOG.csv"
CHANGE_HEADER = ["timestamp_utc", "by", "reason", "changed", "passes_reset", "approvals_reset", "manifest"]
STAGE_INPUTS = {r["id"]: [p for p in r.get("inputs", "").split(";") if p] for r in STAGE_ROWS}
SKIPPED_INPUT_NAMES = OS_METADATA_FILES | {".gitkeep"}
RULE_FILES = ["AGENTS.md", "CLAUDE.md", "GEMINI.md", ".ros/core/CONTROLS.csv", ".ros/core/STAGES.csv"]


def stages_reading(rel: str, excluded: Optional[set] = None) -> List[str]:
    """Stages whose registered inputs include `rel`. Patterns are fnmatch globs, so `*` also crosses folders.
    `excluded`: inputs that do not count for the project's proposal track (rosloop.excluded_inputs)."""
    if rel in (excluded or set()):
        return []
    return [st for st in STAGES if any(fnmatch.fnmatchcase(rel, p) for p in STAGE_INPUTS[st])]


def current_stage(state: dict) -> str:
    for st in STAGES:
        if st not in state.get("passed", {}):
            return st
    return "DONE"


def decision_letter(root: Path) -> bool:
    """The journal has answered: until then nobody may change the text the researcher signed. [C126]"""
    text = read_text(root / "review/DECISION_LETTER.md")
    return words(text) >= 20 and "<the decision letter, pasted unchanged>" not in text  # the letter's own <address> or 'TBD' is no blank


def owned_by_later_stage(root: Path, state: dict, stage: str, rel: str) -> bool:
    """True when `rel` is also an input of a stage after `stage` that the project has already reached: that later
    stage now owns the file (human_review owns manuscript/*.md after review is approved; revision owns it once the
    submission is approved and the journal's letter is there), so an edit there is judged by the later stage's own gate, approval and freeze, and does not make
    `stage`'s earlier pass or approval stale. Files no later reached stage reads (data/, analysis/, results/,
    figures, review/...) still invalidate `stage` at once."""
    cur = current_stage(state)
    reached = len(STAGES) if cur == "DONE" else STAGES.index(cur)
    # a failed gate drops the later passes but not the owner's approvals: the stage after an approved one stays reached
    reached = max([reached, *(STAGES.index(s) + 1 for s in state.get("approvals", {}))])
    after = STAGES.index(stage) + 1
    return any(STAGES.index(st) <= reached and (st != "revision" or decision_letter(root))
               for st in stages_reading(rel) if STAGES.index(st) >= after)


def unowned_changes(root: Path, state: dict, stage: str, changed: List[str]) -> List[str]:
    return [rel for rel in changed if not owned_by_later_stage(root, state, stage, rel)]


def _walk_files(root: Path, base: str) -> List[str]:
    """Every file under root/base as a posix path relative to root (fast: os.walk on strings, no Path objects)."""
    top = os.path.join(str(root), base) if base else str(root)
    out = []
    cut = len(str(root)) + 1
    for dirpath, dirnames, filenames in os.walk(top):
        dirnames[:] = [d for d in dirnames if d != "__pycache__"]
        for name in filenames:
            if name not in SKIPPED_INPUT_NAMES:
                out.append(os.path.join(dirpath, name)[cut:].replace(os.sep, "/"))
    return out


def stage_input_files(root: Path, stage: str, listing: Optional[Dict[str, List[str]]] = None) -> List[str]:
    """Registered input files of `stage`. `listing` caches directory walks across calls of one command."""
    out, excluded = set(), rosloop.excluded_inputs(root)
    listing = {} if listing is None else listing
    for pattern in STAGE_INPUTS[stage]:
        literal = re.split(r"[*?\[]", pattern)[0]
        if literal == pattern:
            if (root / pattern).is_file():
                out.add(pattern)
            continue
        base = literal.rsplit("/", 1)[0] if "/" in literal else ""
        if base not in listing:
            listing[base] = _walk_files(root, base) if (root / base).is_dir() else []
        out.update(rel for rel in listing[base] if fnmatch.fnmatchcase(rel, pattern))
    return sorted(out - excluded)


def approval_window(stage: str) -> List[str]:
    """Stages an approval of `stage` newly judges: everything after the previous approval stage, up to `stage`."""
    idx = STAGES.index(stage)
    prev = max((i for i, s in enumerate(STAGES[:idx]) if s in APPROVAL_STAGES), default=-1)
    return STAGES[prev + 1: idx + 1]


COMPACT_DIR_THRESHOLD = 200
COMPACT_DIR_PREFIXES = ("results/",)
_MANIFEST_CACHE: Dict[str, Tuple[str, List[dict], List[str]]] = {}
_MANIFEST_CACHE_LOCK = threading.Lock()
_MANIFEST_CACHE_MAX = 32  # projects open in one Studio session; bounded so it never grows without limit


def _merkle_digest(items: List[Tuple[str, str]]) -> str:
    """Deterministic tamper-evident digest over sorted (relpath, sha256) pairs."""
    body = "\n".join(f"{k}:{v}" for k, v in sorted(items))
    return f"merkle:{len(items)}:{hashlib.sha256(body.encode('utf-8')).hexdigest()}"


def _compact_fingerprint(fp: Dict[str, str]) -> Dict[str, str]:
    """Roll up huge output subtrees (> COMPACT_DIR_THRESHOLD files under results/<g>/<d>/) into a single
    tamper-evident Merkle digest key `dir:results/<g>/<d>/` so state.json and STAGE_MANIFEST stay compact."""
    groups: Dict[str, List[Tuple[str, str]]] = {}
    out: Dict[str, str] = {}
    for rel, h in fp.items():
        if any(rel.startswith(pref) for pref in COMPACT_DIR_PREFIXES):
            parts = rel.split("/")
            if len(parts) >= 4:
                prefix = "/".join(parts[:3]) + "/"
                groups.setdefault(prefix, []).append((rel, h))
                continue
        out[rel] = h
    for prefix, items in groups.items():
        if len(items) > COMPACT_DIR_THRESHOLD:
            out[f"dir:{prefix}"] = _merkle_digest(items)
        else:
            for rel, h in items:
                out[rel] = h
    return out


def _align_fingerprints(old: Dict[str, str], new: Dict[str, str]) -> Tuple[Dict[str, str], Dict[str, str]]:
    """Align legacy flat-file fingerprints with Merkle-compacted `dir:<prefix>` entries so old manifests never
    produce false staleness while any 1-byte/add/delete tamper under <prefix> is still caught."""
    dir_prefixes = {k[4:] for k in set(old) | set(new) if k.startswith("dir:")}
    if not dir_prefixes:
        return old, new

    def rollup(d: Dict[str, str]) -> Dict[str, str]:
        buckets: Dict[str, List[Tuple[str, str]]] = {}
        res: Dict[str, str] = {}
        for k, v in d.items():
            if k.startswith("dir:"):
                res[k] = v
                continue
            matched = next((p for p in dir_prefixes if k.startswith(p)), None)
            if matched is not None:
                buckets.setdefault(matched, []).append((k, v))
            else:
                res[k] = v
        for p, items in buckets.items():
            res[f"dir:{p}"] = _merkle_digest(items)
        return res

    return rollup(old), rollup(new)


def fingerprint(root: Path, stages: List[str], cache: Optional[Dict[str, str]] = None) -> Dict[str, str]:
    """sha256 of every registered input file of `stages`; the protocol counts only its frozen part above '## Deviations'."""
    cache = {} if cache is None else cache
    listing = cache.setdefault("\0listing", {})  # type: ignore[arg-type]  directory walks shared by every stage
    if "\0stored" not in cache:
        cache["\0stored"] = load_hash_cache(root)  # type: ignore[assignment]  read once per command
    stored = cache["\0stored"]  # type: ignore[assignment]
    fp = {}
    for st in stages:
        for rel in stage_input_files(root, st, listing):
            if rel not in cache:
                cache[rel] = protocol_hash(root) if rel == "protocol/PROTOCOL.md" else cached_sha256(root, rel, stored)
                if rel == CLAIMS:
                    cache[rel] += "+" + claims_digest(root)
            fp[rel] = cache[rel]
    save_hash_cache(root, stored)
    return _compact_fingerprint(fp)


def hash_cache_file(root: Path) -> Path:
    """Outside the project, so git never sees it (an untracked file would mark every run '+dirty', friction #37)."""
    base = os.environ.get("XDG_CACHE_HOME") or (os.path.join(os.environ["LOCALAPPDATA"], "q1-research-os")
                                                 if os.name == "nt" and os.environ.get("LOCALAPPDATA") else
                                                 os.path.join(str(Path.home()), ".cache"))
    key = hashlib.sha256(str(root.resolve()).encode()).hexdigest()[:16]
    return Path(base) / "q1-research-os" / "hashes" / f"{key}.json"


def _stat_key(st: os.stat_result) -> str:
    # ctime changes on every write and on utime(), so restoring an old mtime does not reuse a stale hash
    return f"{st.st_size}:{st.st_mtime_ns}:{st.st_ctime_ns}:{st.st_ino}"


def hash_cache_usable() -> bool:
    """Windows st_ctime is the creation time, which a write does not change: always hash there."""
    return os.name != "nt"


def load_hash_cache(root: Path) -> Dict[str, object]:
    if not hash_cache_usable():
        return {"\0off": True}
    try:
        data = json.loads(hash_cache_file(root).read_text(encoding="utf-8"))
        return {"entries": data.get("entries", {}) if isinstance(data, dict) else {}, "dirty": False}
    except (OSError, ValueError):
        return {"entries": {}, "dirty": False}


def cached_sha256(root: Path, rel: str, stored: Dict[str, object]) -> str:
    path = root / rel
    if "\0off" in stored:
        return sha256_file(path)
    st = path.stat()
    key = _stat_key(st)
    entries = stored["entries"]  # type: ignore[index]
    hit = entries.get(rel)
    if isinstance(hit, list) and len(hit) == 2 and hit[0] == key:
        return hit[1]
    digest = sha256_file(path)
    entries[rel] = [key, digest]
    stored["dirty"] = True
    return digest


def save_hash_cache(root: Path, stored: Dict[str, object]) -> None:
    if "\0off" in stored or not stored.get("dirty") or not (root / ".ros").is_dir():
        return
    target = hash_cache_file(root)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_text(target, json.dumps({"schema": 1, "entries": stored["entries"]}))  # Studio may read meanwhile
        stored["dirty"] = False
    except OSError:
        pass  # a cache that cannot be written only costs time; the hashes above are still computed  # ros: allow-except cache write is optional by design


CLAIMS = "ledgers/CLAIM_SUPPORT.csv"


def claims_digest(root: Path) -> str:
    """What the claim rows say, without the line numbers: text added above a claim moves it and changes nothing judged."""
    rows = [{**r, "manuscript_location": re.sub(r":\d+$", "", r.get("manuscript_location") or "")} for r in read_csv(root / CLAIMS)]
    return "said:" + hashlib.sha256(json.dumps(rows, sort_keys=True).encode("utf-8")).hexdigest()


def changed_inputs(old: Dict[str, str], new: Dict[str, str]) -> List[str]:
    a, b = _align_fingerprints(old, new)
    # the claim ledger carries two digests, "file+said:..."; older records have the first alone
    return sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k) and not (
        k == CLAIMS and set(a.get(k, "-").split("+")) & set(b.get(k, "").split("+"))))


def pass_changes(old: Dict[str, str], new: Dict[str, str]) -> List[str]:
    """Files a pass rested on that were edited or removed; later stages add files (recompute, figure scripts) by design."""
    old, new = _align_fingerprints(old, new)
    return changed_inputs(old, {k: v for k, v in new.items() if k in old})


def manifest_entry_hash(entry: dict) -> str:
    body = {k: v for k, v in entry.items() if k not in ("hash", "sig")}  # the signature covers the hash
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


MANIFEST_HEAD = ".ros/manifest_head"  # how many entries, and the last hash: a chain alone cannot show a missing end


def read_manifest(root: Path) -> Tuple[List[dict], List[str]]:
    """Entries of the hash-chained STAGE_MANIFEST and every chain problem found (bad JSON, gap, edited entry)."""
    path = root / MANIFEST
    cache_key = str(path.resolve())
    stat_sig = ""
    count, _, head = read_text(root / MANIFEST_HEAD).strip().partition(" ")  # read first: another process may append now
    if hash_cache_usable() and path.is_file():
        try:
            stat_sig = f"{_stat_key(path.stat())} {count} {head}"
            with _MANIFEST_CACHE_LOCK:
                hit = _MANIFEST_CACHE.get(cache_key)
            if hit is not None and hit[0] == stat_sig:
                return copy.deepcopy(hit[1]), list(hit[2])  # callers may mutate nested "inputs" dicts
        except OSError:
            stat_sig = ""
    entries, problems, prev = [], [], ""
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines() if path.exists() else []
    for n, line in enumerate(lines, 1):
        try:
            entry = json.loads(line)
        except json.JSONDecodeError:
            problems.append(f"{MANIFEST} line {n} is not valid JSON")
            break
        if entry.get("seq") != n or entry.get("prev") != prev or entry.get("hash") != manifest_entry_hash(entry):
            problems.append(f"{MANIFEST} line {n} breaks the hash chain (entry edited, removed or reordered)")
            break
        entries.append(entry)
        prev = entry["hash"]
    if not problems and count.isdigit() and (len(entries) < int(count) or int(count) and entries[int(count) - 1]["hash"] != head):
        problems.append(f"{MANIFEST} has lost entries at its end: {count} were recorded, {len(entries)} are there; "
                        f"restore it together with ledgers/RUN_LOG.csv and {MANIFEST_HEAD} from the same git commit or backup")
    if stat_sig:
        with _MANIFEST_CACHE_LOCK:
            if cache_key not in _MANIFEST_CACHE and len(_MANIFEST_CACHE) >= _MANIFEST_CACHE_MAX:
                _MANIFEST_CACHE.pop(next(iter(_MANIFEST_CACHE)))  # oldest first
            _MANIFEST_CACHE[cache_key] = (stat_sig, copy.deepcopy(entries), list(problems))
    return entries, problems


def _playbook_hash(root: Path, stage: str) -> str:
    name = next(r["playbook"] for r in STAGE_ROWS if r["id"] == stage)
    for base in (root / ".claude/skills", FRAMEWORK_ROOT / "skills"):
        if (base / "q1-pipeline/stages" / name).is_file():
            return sha256_file(base / "q1-pipeline/stages" / name)
    return ""


def append_manifest(root: Path, event: str, stage: str, **fields) -> str:
    """Append one hash-chained entry (rules and playbook in force, run log, inputs) and return its hash. [C82]"""
    with file_lock(root / MANIFEST):  # read-last-entry + append is one step: no forked chain from two writers
        return _append_manifest_locked(root, event, stage, **fields)


def _append_manifest_locked(root: Path, event: str, stage: str, **fields) -> str:
    with _MANIFEST_CACHE_LOCK:  # re-read under the file lock, never a stale cached chain
        _MANIFEST_CACHE.pop(str((root / MANIFEST).resolve()), None)
    entries, problems = read_manifest(root)
    if problems:
        raise SystemExit(f"error: {problems[0]}. Nothing was recorded; restore the file from git before continuing.")
    entry = {"seq": len(entries) + 1, "at": now_utc(), "event": event, "stage": stage, "by": "rosctl",
             "commit": git_commit(root), "playbook": _playbook_hash(root, stage),
             "rules": {rel: sha256_file(root / rel) for rel in RULE_FILES if (root / rel).is_file()},
             "run_log": sha256_file(root / "ledgers/RUN_LOG.csv") if (root / "ledgers/RUN_LOG.csv").is_file() else "",
             **fields, "prev": entries[-1]["hash"] if entries else ""}
    human = rosowner.needs_signature(entry, entries)
    if human:  # never the login name: this ledger is shared with the project and may be read by a blind reviewer
        entry["by"] = "researcher"
        entry["signer"] = rosowner.public_key()
    entry["hash"] = manifest_entry_hash(entry)
    if human:
        entry["sig"] = rosowner.sign(entry["hash"])
    path = root / MANIFEST
    path.parent.mkdir(parents=True, exist_ok=True)
    rosio.append_text(path, json.dumps(entry, sort_keys=True) + "\n")
    if (root / ".ros").is_dir():
        rosio.atomic_write_text(root / MANIFEST_HEAD, f"{entry['seq']} {entry['hash']}\n")
    with _MANIFEST_CACHE_LOCK:
        _MANIFEST_CACHE.pop(str(path.resolve()), None)
    return entry["hash"]


def approval_entry(entries: List[dict], stage: str, approval: dict) -> Optional[dict]:
    return next((e for e in entries if e.get("event") == "approve" and e.get("stage") == stage
                 and e.get("hash") == approval.get("manifest")), None)


# Written only by rosctl, for every AI brain alike: after each write its SHA-256 goes into the manifest, so an edit by
# hand, by a script or by an agent without deny rules is caught at the next gate. [C54, C82]
SEALED_LEDGERS = ["ledgers/RUN_LOG.csv", OUTPUT_MANIFEST.as_posix(), rosrefs.LEDGER.as_posix(), rosrefs.DEP_LEDGER.as_posix()]
SEAL = "seal"
AI_USE = "ai-use"


def recorded_seals(entries: List[dict]) -> Dict[str, str]:
    seals: Dict[str, str] = {}
    for e in entries:
        if e.get("event") in {SEAL, rosowner.ADOPT}:
            seals.update(e.get("seals", {}))
    return seals


def stage_now(root: Path) -> str:
    """The stage a record belongs to; a finished project still gets records ('DONE' is not a stage)."""
    try:
        now = current_stage(load_state(root))
        return now if now in STAGES else STAGES[-1]
    except SystemExit:  # `rosctl migrate` works on a project whose state is still in the old format
        return STAGES[0]


def seal(root: Path, rels: List[str]) -> None:
    append_manifest(root, SEAL, stage_now(root), seals={r: sha256_file(root / r) for r in rels})


@contextlib.contextmanager
def sealed(root: Path, rel: str, rewrite: bool = False):
    """Hold the ledger's lock while the caller writes, then record what it holds now. A ledger somebody edited since the
    last record is still written (no run is lost) but not sealed again, so the gate keeps reporting it. `rewrite`: the
    caller replaces the whole file, so nothing of an edit survives."""
    path, mark = root / rel, root / WRITING / Path(rel).name
    with file_lock(path):
        known = recorded_seals(read_manifest(root)[0]).get(rel)
        cut = cut_off(root, rel, known)
        if cut:  # on record for good: a made-up row must not enter this way unseen
            append_manifest(root, INTERRUPTED, stage_now(root), file=rel, sha256=sha256_file(path), **({"rows": _rows_after_mark(root)} if rel == OUTPUT_MANIFEST.as_posix() else {}))
        edited = known is not None and not rewrite and not cut and known != (sha256_file(path) if path.is_file() else "")
        if not edited and not cut and (root / STATE_FILE).is_file():
            mark.parent.mkdir(parents=True, exist_ok=True)
            rosio.atomic_write_text(mark, str(path.stat().st_size if path.is_file() else 0))
        try:
            yield
        except BaseException:
            if read_text(mark).strip() == str(path.stat().st_size if path.is_file() else 0):  # refused before it wrote anything
                mark.unlink(missing_ok=True)
            raise
        if not edited and path.is_file() and (root / STATE_FILE).is_file():
            seal(root, [rel])
        if not edited:
            mark.unlink(missing_ok=True)


INTERRUPTED = "interrupted"
WRITING = ".ros/writing"  # one mark per ledger being written: its length before the new row


def _rows_after_mark(root: Path) -> List[str]:
    """Fingerprints of the output records that were added and never confirmed."""
    data = (root / OUTPUT_MANIFEST).read_bytes()[int(read_text(root / WRITING / OUTPUT_MANIFEST.name)):]
    return [hashlib.sha256(ln.encode("utf-8")).hexdigest() for ln in data.decode("utf-8", "replace").splitlines()]


def cut_off(root: Path, rel: str, known: Optional[str]) -> bool:
    """rosctl was stopped between adding a row and recording it: everything up to the mark is as recorded, and only whole
    lines follow (before the first record: the header at most). The row is real: it is kept, named in every check, and recorded with the next one."""
    before, path = read_text(root / WRITING / Path(rel).name).strip(), root / rel
    if not before.isdigit() or not path.is_file() or rel in {rosrefs.LEDGER.as_posix(), rosrefs.DEP_LEDGER.as_posix()}:
        return False  # those two are made anew by one command: nothing in them has to be taken on trust
    data = path.read_bytes()
    old, new = data[:int(before)], data[int(before):]
    return bool(new) and new.endswith(b"\n") and (hashlib.sha256(old).hexdigest() == known if known else old.count(b"\n") <= rel.endswith(".csv"))


def sealed_rows(root: Path, rel: str) -> List[Dict[str, str]]:
    """The rows of a ledger as rosctl last wrote it; none if somebody edited it since."""
    path = root / rel
    intact = path.is_file() and recorded_seals(read_manifest(root)[0]).get(rel) == sha256_file(path)
    return read_csv(path) if intact else []


def ai_row_digest(row: Dict[str, str]) -> str:
    return hashlib.sha256("\x1f".join(str(row.get(k) or "") for k in rosauto.AI_HEADER).encode("utf-8")).hexdigest()


def log_ai_use(root: Path, row: Dict[str, str]) -> None:
    """Add a row to AI_USAGE_LOG and remember it: rows may be added by hand, never taken out. [E75, E108]"""
    rosauto.append_row(root / "ledgers/AI_USAGE_LOG.csv", rosauto.AI_HEADER, row)
    append_manifest(root, AI_USE, stage_now(root), ai_row=ai_row_digest(row))


def check_seals(root: Path, entries: List[dict]) -> Report:
    """Files only rosctl may write still hold what rosctl wrote. [C54, C82]"""
    rep = Report("protected files")
    seals = recorded_seals(entries)
    if ".ros/core/CONTROLS.csv" not in seals:
        rep.block("the project's copy of the rules (.ros/core) has no seal from rosctl: run `rosctl migrate` once")
    stopped = {rel for rel in SEALED_LEDGERS if cut_off(root, rel, seals.get(rel))}
    for rel in sorted(stopped):
        rep.warn(f"rosctl was stopped while it wrote {rel}: the last row is kept and is recorded with the next one. Look at it, and "
                 f"run that command again if its result is missing")
    unsure = {row for e in entries if e.get("event") == INTERRUPTED for row in e.get("rows", [])}
    unsure |= set(_rows_after_mark(root)) if OUTPUT_MANIFEST.as_posix() in stopped else set()
    loose = sorted(p for p, r in output_manifest(root).items() if r["row"] in unsure and (root / p).is_file()) if unsure else []
    if loose:
        rep.block(f"{', '.join(loose[:4])}: recorded while rosctl was being stopped, so nothing proves which command made {len(loose)} file(s): "
                  f"run that command again [C54]")
    signed = max((i for i, e in enumerate(entries) if e.get("event") == "approve"), default=-1)
    for e in entries[signed + 1:]:
        if e.get("event") == INTERRUPTED:
            rep.warn(f"{e['file']}: a row was taken over on {e['at'][:16]} after rosctl had been stopped while writing. Before you approve, "
                     f"compare the rows of about that time with their output files")
    for rel in SEALED_LEDGERS:
        if rel not in seals and rel not in stopped and (read_csv(root / rel) if rel.endswith(".csv") else read_text(root / rel).strip()):
            how = {rosrefs.LEDGER.as_posix(): "run `rosctl verify-refs`", rosrefs.DEP_LEDGER.as_posix(): "run `rosctl verify-deps`"
                   }.get(rel, "only `rosctl run` writes it")
            rep.block(f"{rel} has rows that rosctl did not write: {how}. A project from before seals: "
                      f"`rosctl owner-key adopt`")
    for rel, sha in sorted(seals.items()):
        now = sha256_file(root / rel) if (root / rel).is_file() else ""
        if now != sha and rel not in stopped:
            how = {"ledgers/REFERENCE_VERIFICATION.csv": "run `rosctl verify-refs` again",
                   "ledgers/DEPENDENCY_VERIFICATION.csv": "run `rosctl verify-deps` again"}.get(
                       rel, "restore it from git")
            how = "run `rosctl migrate`" if rel.startswith(".ros/core/") else how
            rep.block(f"{rel} was {'edited' if now else 'deleted'} outside rosctl: {how}. If the researcher changed it on "
                      f"purpose: `rosctl owner-key adopt`")
    allow = root / rosscope.SCOPE_ALLOWLIST
    if allow.is_file() and not any(e.get("event") == rosowner.ADOPT and e.get("seals", {}).get(rosscope.SCOPE_ALLOWLIST)
                                   == sha256_file(allow) for e in entries):
        rep.block(f"{rosscope.SCOPE_ALLOWLIST} widens the agreed scope and the researcher has not signed it: "
                  f"`rosctl owner-key adopt`, or delete the file [C129]")
    have = {ai_row_digest(r) for r in read_csv(root / "ledgers/AI_USAGE_LOG.csv")}
    gone = [e for e in entries if e.get("event") == AI_USE and e.get("ai_row") not in have]
    if gone:
        rep.block(f"ledgers/AI_USAGE_LOG.csv lost or changed {len(gone)} recorded row(s) (first recorded {gone[0]['at']}): "
                  f"the log of AI use stays complete; restore it from git [E75, E108]")
    return rep


def tests_lock_digest(lock: Dict[str, str]) -> str:
    return hashlib.sha256(json.dumps(lock, sort_keys=True).encode("utf-8")).hexdigest()


def recorded_tests_lock(entries: List[dict]) -> str:
    """Digest of the test lock in force: set by the first analysis pass, changed only by a signed owner decision."""
    digest = ""
    for e in entries:
        if e.get("tests_lock") and (not digest or e.get("event") in {"relock-tests", rosowner.ADOPT}):
            digest = e["tests_lock"]
    return digest


def acknowledged_sources(entries: List[dict]) -> Dict[str, str]:
    """Flagged files the owner cleared, with the SHA-256 that was read."""
    acks: Dict[str, str] = {}
    for e in entries:
        if e.get("event") == "ack-injection":
            acks[e.get("file", "")] = e.get("sha256", "")
        elif e.get("event") == rosowner.ADOPT:
            acks.update(e.get("injection_acks", {}))
    return acks


def check_owner_decisions(root: Path, state: dict, entries: List[dict]) -> Report:
    """Every human-only decision carries the researcher's signature, and state.json claims none that is not in the
    signed manifest. A decision written by a program, by any route, has no signature. [C53, C82]"""
    rep = Report("owner signature")
    unsigned, trusted = rosowner.unsigned_decisions(entries)
    if unsigned:
        rep.block(f"{len(unsigned)} human decision(s) in {MANIFEST} are not signed by the researcher "
                  f"({rosowner.describe(unsigned)}). If the researcher took them (before signatures existed): "
                  f"`rosctl owner-key adopt` in a real terminal. If not, they are void: `rosctl change`, then decide again")
        others = {e.get("signer") for e in unsigned if e.get("sig")} - {trusted, "", None}
        if others:
            rep.block(f"{len(others)} other key(s) signed them ({', '.join(sorted(rosowner.fingerprint(k) for k in others))}); the key on this "
                      f"computer is {rosowner.fingerprint(trusted)}. If you did not change your key, somebody replaced "
                      f"{rosowner.key_path().with_suffix('.pub')}: restore it from your backup, and do not adopt")
    lock = state.get("tests_lock")
    digest = tests_lock_digest(lock) if lock else ""
    if digest != recorded_tests_lock(entries):
        rep.block(f"the test lock in {STATE_FILE.as_posix()} is not the one recorded in {MANIFEST}: the owner reviews the "
                  f"tests and runs `rosctl relock-tests` (a project from before signatures: `rosctl owner-key adopt`) [E99]")
    acks = acknowledged_sources(entries)
    loose = sorted(f for f, sha in state.get("injection_acks", {}).items() if acks.get(f) != sha)
    if loose:
        rep.block(f"{', '.join(loose[:3])}: marked as safe without a signed decision; the owner reads the file and runs "
                  f"`rosctl ack-injection <file>` [E107]")
    rep.extend(check_seals(root, entries))
    recorded = {e["hash"] for e in entries}
    logged = {r.get("manifest") for r in read_csv(root / CHANGE_LOG)}
    lost = [e for e in entries if e.get("event") == "change" and e["hash"] not in logged]
    if lost:
        rep.block(f"{CHANGE_LOG} has lost {len(lost)} row(s) (first: {lost[0].get('at', '')[:10]}, {lost[0].get('reason', '')[:60]}): restore the "
                  f"file from git, or run `rosctl change` once: it writes them back. Every change of the study stays on record")
    for st, done in state.get("passed", {}).items():
        if done.get("manifest") not in recorded:
            rep.block(f"{st} pass is not recorded in {MANIFEST}: re-run `rosctl gate {st}`")
    if trusted and not rosowner.public_key():
        rep.warn(f"no owner key on this computer: decisions were checked against the key named in the project "
                 f"({rosowner.fingerprint(trusted)}); compare it with the one the researcher gives you")
    return rep


def taken_back(entries: List[dict], stage: str, approval: dict) -> Optional[dict]:
    """The later entry that reset this approval: an old state.json, or a command that ran at the same time, may still hold it."""
    entry = approval_entry(entries, stage, approval)
    return entry and next((e for e in entries[entry["seq"]:] if stage in (e.get("approvals_reset") or e.get("reset") or [])), None)


def drop_taken_back(state: dict, entries: List[dict]) -> None:
    for st in [s for s, a in state.get("approvals", {}).items() if taken_back(entries, s, a)]:
        state["approvals"].pop(st)
        state.get("passed", {}).pop(st, None)
        if st == "human_review":
            state.pop("human_review_freeze", None)


def check_approval_integrity(root: Path, state: dict, upto: str, entries: List[dict],
                             cache: Dict[str, str]) -> Report:
    """Each approval up to `upto` must be in the manifest, and what it judged must be unchanged. [C82, C83]"""
    rep = Report("approval integrity")
    rep.extend(check_owner_decisions(root, state, entries))
    for st in STAGES[: STAGES.index(upto) + 1]:
        approval = state.get("approvals", {}).get(st)
        if approval is None:
            continue
        entry = approval_entry(entries, st, approval)
        if entry is None:
            rep.block(f"{st} approval is not recorded in {MANIFEST} (edited by hand, or recorded before v2.0): the owner "
                      f"re-runs `rosctl approve {st}`")
            continue
        undone = taken_back(entries, st, approval)
        if undone:
            rep.block(f"{st} approval was taken back on {undone['at'][:10]} ({undone['event']}: {str(undone.get('reason', ''))[:80]}) and is "
                      f"still in {STATE_FILE.as_posix()}: `rosctl gate {st}` clears it; then the owner approves again")
            continue
        changed = unowned_changes(root, state, st, changed_inputs(entry.get("inputs", {}),
                                                            fingerprint(root, approval_window(st), cache)))
        if changed:
            shown = ", ".join(changed[:5]) + (f" and {len(changed) - 5} more" if len(changed) > 5 else "")
            rep.block(f"{st} approval is stale: {len(changed)} input(s) changed since the owner approved ({shown}). Run "
                      f"`rosctl change --reason \"<why>\"`, redo the affected stages, then the owner re-approves")
    return rep


# Read-only checks that several stage gates call with the same arguments. Inside one cumulative gate run the
# project files do not change, so each runs once and every caller gets its own copy of the identical Report
# (callers extend the Report they receive). Messages, order and stage attribution stay exactly the same.
_MEMO_CHECKS = ["check_quick_leak", "check_output_hygiene", "check_figure_consistency", "check_ai_wording",
                "check_academic_language", "check_stats_rigor", "check_stats_math", "check_presentation",
                "check_numbers", "check_ledger_integrity", "check_human_review_lock", "check_claude_settings",
                "check_citations", "check_captions", "check_analysis_hygiene", "check_cleaning_truth", "check_screening",
                "check_eval_integrity", "check_blind_review", "check_ai_declaration", "check_attribution", "check_recompute", "check_reviewer_diversity"]
# Per thread / per context, never module-global: Studio serves requests from a ThreadingHTTPServer, and two
# concurrent gate runs (or two projects) must not see each other's cached Reports.
_MEMO: "contextvars.ContextVar[Optional[Dict[tuple, Report]]]" = contextvars.ContextVar("ros_gate_memo", default=None)


def _memoized(fn: Callable) -> Callable:
    def wrapper(*args, **kwargs):
        memo = _MEMO.get()
        if memo is None:
            return fn(*args, **kwargs)
        key = (fn.__name__,) + tuple(id(a) if isinstance(a, dict) else str(a) for a in args) + tuple(
            sorted((k, id(v) if isinstance(v, dict) else str(v)) for k, v in kwargs.items()))
        if key not in memo:
            memo[key] = fn(*args, **kwargs)
        return copy.deepcopy(memo[key])
    wrapper.__name__ = fn.__name__
    wrapper.__doc__ = fn.__doc__
    return wrapper


for _name in _MEMO_CHECKS:
    globals()[_name] = _memoized(globals()[_name])


@contextlib.contextmanager
def gate_memo():
    """One memo for a whole run: the gate, the final audit and the report then share every memoized check. A nested
    use joins the outer memo."""
    if _MEMO.get() is not None:
        yield
        return
    token = _MEMO.set({})
    try:
        yield
    finally:
        _MEMO.reset(token)


def run_stage_checks(root: Path, state: dict, upto: str) -> Report:
    """Cumulative: a stage's gate re-checks every earlier stage so later edits cannot break earlier guarantees."""
    with gate_memo():
        return _run_stage_checks(root, state, upto)


def _run_stage_checks(root: Path, state: dict, upto: str) -> Report:
    total = Report(f"gate {upto}")
    entries, problems = read_manifest(root)
    for p in problems:
        total.block(f"{p}; restore it from git (`rosctl verify` shows the details)")
    for st in STAGES[: STAGES.index(upto) + 1]:
        total.extend(STAGE_CHECKS[st](root, state))
        if st in APPROVAL_STAGES and st != upto and st not in state.get("approvals", {}):
            total.block(f"{st} needs owner approval: owner runs `rosctl approve {st}` in a real terminal")
        elif st in state.get("approvals", {}):
            signed = approval_entry(entries, st, state["approvals"][st]) or {}  # state.json alone proves nothing
            missing = [c for c in human_controls(root, st) if c not in signed.get("checklist", [])]
            if missing:
                total.block(f"{st} approval predates the current human checklist (missing {missing}); owner must re-run "
                            f"`rosctl approve {st}`")
    total.extend(check_approval_integrity(root, state, upto, entries, {}))
    total.extend(check_checklist_overrides(root))
    if state.get("proposal_approval"):  # from here on the profile is the owner's: the logged one counts
        total.extend(check_writing_profile(root, state))
    total.extend(check_context_summary(root, upto))
    # Several stages run the same check: name each problem once, under the latest stage that reports it.
    for name in ("blockers", "warnings"):
        once = {re.sub(r"^\[[^\]]*\] ", "", m): m for m in getattr(total, name)}
        setattr(total, name, list(once.values()))
    return total


def load_controls(root: Path) -> List[Dict[str, str]]:
    for base in (root / ".ros/core", FRAMEWORK_ROOT / "core"):
        rows = read_csv(base / "CONTROLS.csv")
        if rows:
            return rows
    return []


OVERRIDES = "ledgers/CHECKLIST_OVERRIDES.csv"
OVERRIDE_HEADER = ["timestamp_utc", "by", "action", "stage", "item_id", "text", "reason", "manifest"]
MIN_OVERRIDE_REASON_WORDS = 8
MIN_ITEM_WORDS = 6


def _override_logged(entries: List[dict], row: Dict[str, str]) -> bool:
    return any(e.get("event") == f"checklist-{row.get('action')}" and e.get("hash") == row.get("manifest")
               and all(e.get(k, "") == row.get(k, "") for k in ("stage", "item_id", "text", "reason")) for e in entries)


def checklist_overrides(root: Path) -> Tuple[List[Dict[str, str]], List[str]]:
    """Valid project checklist overrides in order, and why any row is invalid. A row typed into the CSV by hand has
    no matching STAGE_MANIFEST entry, so it changes nothing and blocks the gate. [C95]"""
    entries, _ = read_manifest(root)
    valid, problems = [], []
    for n, row in enumerate(read_csv(root / OVERRIDES), 2):
        where = f"{OVERRIDES} line {n} ({row.get('action')} {row.get('item_id')})"
        if not _override_logged(entries, row):  # also rejects any action other than add/remove
            problems.append(f"{where} has no matching {MANIFEST} entry: overrides go only through `rosctl checklist`")
        elif row["action"] == "remove" and words(row.get("reason", "")) < MIN_OVERRIDE_REASON_WORDS:
            problems.append(f"{where}: removing a checklist item needs a reason of >= {MIN_OVERRIDE_REASON_WORDS} words")
        else:
            valid.append(row)
    listed = {row.get("manifest") for row in read_csv(root / OVERRIDES)}
    problems += [f"{OVERRIDES} has lost its row for '{e['event']} {e.get('item_id')}' ({e.get('stage')}, {e.get('at', '')[:10]}): restore "
                 f"the file from git; an item leaves the checklist only through `rosctl checklist remove`"
                 for e in entries if e.get("event") in {"checklist-add", "checklist-remove"} and e.get("hash") not in listed]
    return valid, problems


def effective_checklist(root: Path, stage: str) -> List[Tuple[str, str]]:
    """(id, text) the owner confirms at `rosctl approve <stage>`: core human controls plus project additions, minus
    reasoned removals. Invalid override rows are ignored, so a hand edit can never drop an item. [C95]"""
    items = {r["control_id"]: r["description"] for r in load_controls(root)
             if r.get("kind") == "human" and r.get("stage") == stage}
    for row in checklist_overrides(root)[0]:
        if row["stage"] != stage:
            continue
        if row["action"] == "add":
            items[row["item_id"]] = row["text"]
        else:
            items.pop(row["item_id"], None)
    return list(items.items())


def human_controls(root: Path, stage: str) -> List[str]:
    return [cid for cid, _ in effective_checklist(root, stage)]


def check_checklist_overrides(root: Path) -> Report:
    rep = Report("checklist overrides")
    for p in checklist_overrides(root)[1]:
        rep.block(f"{p} [C95]")
    return rep


def spot_check_sample(root: Path, k: int = 3) -> List[str]:
    """Random sample of number and claim provenance rows the owner must check by hand. [E133]"""
    import random
    rng = random.SystemRandom()
    nums = read_csv(root / "ledgers/NUMBER_PROVENANCE.csv")
    claims = read_csv(root / "ledgers/CLAIM_SUPPORT.csv")
    picks = [f"number {r.get('value')} at {r.get('manuscript_location')} <- {r.get('results_file')} [{r.get('locator')}]"
             for r in rng.sample(nums, min(k, len(nums)))]
    picks += [f"claim '{r.get('claim_text', '')[:60]}' <- @{r.get('citekey')} {r.get('evidence_location')}: "
              f"\"{r.get('evidence_quote', '')[:80]}\"" for r in rng.sample(claims, min(k, len(claims)))]
    return picks


