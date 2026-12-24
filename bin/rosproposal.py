"""PROPOSAL.md linter (intake stage). Split from rosctl.py in v2 P0 without behaviour change."""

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

from rosbase import *  # noqa: F401,F403  (layered: base <- proposal <- checks <- stages <- rosctl)
import roslang  # noqa: E402
# --------------------------------------------------------------------------- proposal lint

def lint_proposal(path: Path) -> Report:
    rep = Report("proposal")
    text = read_text(path)
    if not text:
        rep.block(f"{path} missing or empty")
        return rep
    sections = split_sections(text)
    for key, label, min_words in PROPOSAL_SECTIONS:
        body = find_section(sections, key)
        if body is None:
            rep.block(f"missing section '## ... {label}'")
        elif words(body) < min_words:
            rep.block(f"section '{label}' has {words(body)} words (< {min_words}); be specific")
    for ph in placeholders(text):
        rep.block(f"placeholder text left: {ph!r}")
    _lint_contribution(sections, rep, path=path)
    _lint_gap(sections, rep)
    # a proposal the owner locked before these rules existed is shown the finding, not reopened
    locked = (path.parent / STATE_FILE).is_file() and load_state(path.parent).get("proposal_approval")
    newer = rep.warn if locked else rep.block
    _lint_hypotheses(sections, rep, newer)
    _lint_equipment(sections, newer)
    _lint_paths(sections, rep)
    _lint_data(sections, rep)
    _lint_plan(sections, rep)
    _lint_methods(sections, rep)
    _lint_soft(sections, text, rep)
    return rep


def _lint_contribution(sections: Dict[str, str], rep: Report, path: Optional[Path] = None) -> None:
    body = find_section(sections, "contribution") or ""
    if words(body) > 80:
        rep.warn("contribution statement > 80 words; a Q1 editor must grasp it in one breath")
    meta = find_section(sections, "metadata") or ""
    if "target journal" not in meta.lower():
        rep.block("Metadata must list 'Target journals' (ranked, >= 2)")
    if not PRIMARY_JOURNAL_RE.search(meta):
        rep.block("Metadata must name the 'Primary target journal' with the URL of its guide for authors on the same line; "
                  "the manuscript is written for that journal [C67,C72]")
    if "domain pack" not in meta.lower():
        rep.block("Metadata must name the 'Domain pack' (e.g. agriculture)")
    if not re.search(r"proposal track:\**\s*[AB]\b", meta, re.I):
        rep.block("Metadata must say 'Proposal track: A' (no proposal yet: the agent drafts it from the literature) or "
                  "'Proposal track: B' (your own proposal: an independent review suggests changes) [C102]")
    wp = roslang.parse_writing_profile(meta)
    if path is not None and (path.parent / STATE_FILE).is_file():
        saved_wp = load_state(path.parent).get("writing_profile")
        if isinstance(saved_wp, dict) and saved_wp:
            wp = {**wp, **{k: v for k, v in saved_wp.items() if v != ""}}
    for err in roslang.validate_writing_profile(wp, require_guide_audit=False):
        rep.block(err)


PRIMARY_JOURNAL_RE = re.compile(r"primary target journal[^\n]*https?://\S+", re.I)
GAP_TYPES = ("evidence gap", "method gap", "data gap", "coverage gap", "contradiction", "transferability gap")
MIN_PROPOSAL_REFS = 5


def _lint_gap(sections: Dict[str, str], rep: Report) -> None:
    """A gap is a claim about the literature: it needs named, identifiable prior work and a type. [C67, E17, E19]"""
    body = find_section(sections, "gap") or ""
    refs = set(extract_dois(body)) | set(CITE_RE.findall(body))
    if len(refs) < MIN_PROPOSAL_REFS:
        rep.block(f"State of Knowledge and Gap cites {len(refs)} prior works by DOI or [@citekey] (need >= "
                  f"{MIN_PROPOSAL_REFS}): name the closest works so the literature stage can verify the gap [C67]")
    if not any(t in " ".join(body.lower().split()) for t in GAP_TYPES):  # a line break may fall inside "evidence gap"
        rep.block("classify the gap: evidence gap | method gap | data/coverage gap | contradiction | transferability gap [C67]")


DECIDES_RE = re.compile(r"[\d<>=≤≥]|\b(?:exceed|exclud|includ|contain|overlap|above|below|at least|at most|greater|less|smaller|"
                        r"larger|higher|lower|more than|differ|significant|positive|negative)", re.I)


def field_values(body: str, field: str) -> List[str]:
    """What stands after each '<field> ...:' label, on its line and the lines that continue it."""
    return [re.sub(r"[*_`]", "", v).strip() for v in re.findall(
        rf"{field}[^:\n|]{{0,40}}[:|]([^\n|]*(?:\n(?![ \t]*(?:[-*#|]|\d+[.)]|\n|$))[^\n]*)*)", body, re.I)]


def _lint_hypotheses(sections: Dict[str, str], rep: Report, newer: Callable[[str], None]) -> None:
    body = find_section(sections, "research questions") or ""
    rqs = set(re.findall(r"\bRQ\s?(\d+)\b", body))
    hyps = set(re.findall(r"\bH\s?(\d+)\b", body))
    if not 1 <= len(rqs) <= 4:
        rep.block(f"need 1-4 research questions labelled RQ1.., found {len(rqs)}")
    if not 1 <= len(hyps) <= 8:
        rep.block(f"need 1-8 hypotheses labelled H1.., found {len(hyps)}")
    for n in sorted(hyps, key=int):  # the label alone, or a mention of it, states nothing that could be tested
        said = re.findall(rf"^[\s>*#|\-]*(?:\d+[.)]\s*)?(?:\[[ xX]\]\s*)?[*_(]*(?:[Hh]ypothesis\s*\d*\s*)?[*_(]*H\s?{n}\b[^\w<\n]*(.*)$", body, re.M)
        if not any(len(re.findall(r"\w+", s)) >= 5 for s in said):
            rep.block(f"H{n} has no statement: write `**H{n}:** <what you expect, in at least five words>` on its own line")
    low = body.lower()
    for field in ("rival", "prediction", "decision rule"):
        n = low.count(field)
        if n < len(hyps):
            rep.block(f"each hypothesis needs a '{field}' line ({n} found for {len(hyps)} hypotheses)")
            continue
        full = [v for v in field_values(body, field) if len(re.findall(r"\w+", v)) >= 3]
        if len(full) < len(hyps):  # the word alone, also inside another line, is no answer
            newer(f"only {len(full)} of {len(hyps)} hypotheses say something after '{field} ...:'; a hypothesis that nothing "
                  f"could contradict is not testable [C21,E22]")
        elif field == "decision rule" and not all(DECIDES_RE.search(re.sub(r"\bH\d+\b", "", v)) for v in full):
            rep.warn("a decision rule names no threshold or comparison: say which value would reject the hypothesis [C21,E22]")
    if low.count("smallest effect") < len(hyps):
        rep.block("each hypothesis needs a 'Smallest effect size of interest' line with a justification [C67]")


METHOD_SOURCES = {"own": "you bring the method; the agent implements protocol/OWNER_METHOD.md as written",
                  "agent": "the agent designs the method with you from the literature"}
DATA_SOURCES = {"public": "published or downloadable datasets", "own": "data you collected or hold under restriction",
                "both": "your own data plus public datasets"}
OWNER_METHOD = "protocol/OWNER_METHOD.md"
MIN_OWNER_METHOD_WORDS = 150
MIN_MILESTONES = 3
MIN_RISKS = 3
MILESTONE_RE = re.compile(r"^\s*(?:[-*]|\d+\.|\|).*?(?:\bweeks?\s*\d|\bmonths?\s*\d|\b\d{4}-\d{2}\b)", re.I | re.M)


def proposal_paths(text: str) -> Tuple[str, str]:
    """(method source, data source) declared in the Metadata; '' when missing."""
    meta = find_section(split_sections(text), "metadata") or ""
    found = [re.search(rf"{label}:\**\s*([a-z]+)", meta, re.I) for label in ("method source", "data source")]
    return tuple(m.group(1).lower() if m else "" for m in found)  # type: ignore[return-value]


def _lint_paths(sections: Dict[str, str], rep: Report) -> None:
    """Four honest paths: own method and/or own data, declared up front so the gates can hold the agent to them. [C84]"""
    method, data = proposal_paths("## metadata\n" + (find_section(sections, "metadata") or ""))
    if method not in METHOD_SOURCES:
        rep.block(f"Metadata must say 'Method source: {' | '.join(METHOD_SOURCES)}' (own = you supply {OWNER_METHOD}) [C84]")
    if data not in DATA_SOURCES:
        rep.block(f"Metadata must say 'Data source: {' | '.join(DATA_SOURCES)}' [C84]")
    if method == "own" and OWNER_METHOD not in (find_section(sections, "methods") or ""):
        rep.block(f"Method source is own: the Methods section must point to {OWNER_METHOD}, which the agent may not change [C84]")


def _lint_plan(sections: Dict[str, str], rep: Report) -> None:
    """A Q1 proposal is also a feasible plan: dated milestones and a risk register. [C85]"""
    timeline = find_section(sections, "timeline") or ""
    if len(MILESTONE_RE.findall(timeline)) < MIN_MILESTONES:
        rep.block(f"Feasibility and Timeline needs >= {MIN_MILESTONES} milestones, each with a week, month or date [C85]")
    risks = find_section(sections, "risk register") or ""
    rows = [r for r in re.findall(r"^\|(.+)\|\s*$", risks, re.M) if not re.fullmatch(r"[\s|:-]+", r)]
    header = rows[0].lower() if rows else ""
    if not all(k in header for k in ("likelihood", "impact", "mitigation")):
        rep.block("Risk Register needs a table with likelihood, impact and mitigation columns [C85]")
    elif len(rows) - 1 < MIN_RISKS:
        rep.block(f"Risk Register lists {len(rows) - 1} risks (need >= {MIN_RISKS}) [C85]")


EQUIPMENT_RE = re.compile(r"\b(?:[KMGT]B|RAM|CPUs?|GPUs?|TPUs?|laptops?|MacBook|desktops?|workstations?|computers?|servers?|clusters?|"
                          r"supercomput\w*|HPC|Colab|cloud (?:comput\w+|servers?|instances?|platforms?)|Earth Engine|"
                          r"equipment|instruments?|apparatus|laborator(?:y|ies)|field (?:sites?|plots?|stations?))\b", re.I)


def _lint_equipment(sections: Dict[str, str], newer: Callable[[str], None]) -> None:
    """Feasible in equipment too: the machine or instruments the study runs on. [C85]"""
    said = " ".join(find_section(sections, key) or "" for key in ("methods", "constraints", "timeline"))
    if not EQUIPMENT_RE.search(said):
        newer("say what the study runs on and that it is enough: computer (e.g. laptop with 16 GB RAM), instruments or "
              "field sites, in Methods, Constraints or Feasibility [C85]")


def _lint_data(sections: Dict[str, str], rep: Report) -> None:
    body = find_section(sections, "data") or ""
    _, source = proposal_paths("## metadata\n" + (find_section(sections, "metadata") or ""))
    if source != "own" and not re.search(r"https?://", body):
        rep.block("Data section needs at least one dataset URL")
    if source in {"own", "both"} and not re.search(r"\bcollect(?:ed|ing|s)?\b|COLLECTION_PROTOCOL", body, re.I):
        rep.block("own data: say how and when it is (or was) collected; the data stage then needs "
                  "data/COLLECTION_PROTOCOL.md [C77,C84]")
    if not re.search(r"licen[cs]e|terms of use|ownership", body, re.I):
        rep.block("Data section must state each dataset's license (own data: ownership and terms of use)")
    if not re.search(r"access", body, re.I):
        rep.block("state access status for each dataset (downloaded / API / request needed) [C67]")


def _lint_methods(sections: Dict[str, str], rep: Report) -> None:
    low = " ".join((find_section(sections, "methods") or "").lower().split())
    if "baseline" not in low:
        rep.block("Methods must name baselines (strongest published + simple reference)")
    if not re.search(
        r"cross-validation|held-out|hold-out|leave-|out-of-sample|external validation|independent test|"
        r"rolling[- ](?:origin|window)|walk-forward|expanding[- ]window|temporal validation|backtest|"
        r"census|complete enumeration|full-population|deterministic audit|positive[- ]and[- ]negative control|"
        r"positive[- ]negative control|inter-rater|ground-truth validation|synthetic control|simulation validation",
        low,
    ):
        rep.block("Methods must define the validation strategy (e.g. leave-location-out, leave-year-out, rolling-origin for forecasts, or census/control validation)")
    if not re.search(r"robust|sensitivity|ablation", low):
        rep.block("Methods must plan robustness / sensitivity / ablation analyses")
    if not re.search(r"bootstrap|confidence interval|credible interval|posterior|standard error|prediction interval|"
                     r"conformal|ensemble spread", low):  # a bare "Uncertainty:" label is not a plan
        rep.block("plan uncertainty quantification (CIs, bootstrap, posterior intervals) [C67]")
    if not re.search(r"holm|bonferroni|false discovery|\bfdr\b|benjamini|hochberg|single confirmatory|"
                     r"one confirmatory|hierarchical testing|gate-?keeping|fixed[- ]sequence|closed test|intersection-union", low):
        rep.block("state how multiple comparisons are controlled (or that there is a single confirmatory test) [C67]")


def _lint_soft(sections: Dict[str, str], text: str, rep: Report) -> None:
    expected = find_section(sections, "expected results") or ""
    figs = len(re.findall(r"\bFig(?:ure)?\.?\s*\d", expected, re.I))
    if figs < 3:
        rep.block(f"plan >= 3 figures with their one-line message (found {figs}) [C67]")
    if not re.search(r"hypothes[ie]s fail|null result|negative result|not supported", expected, re.I):
        rep.block("say what result would falsify the hypotheses and what you would publish then [C67, E84]")
    threats = find_section(sections, "threats") or ""
    mitigated = [ln for ln in re.findall(r"^\s*[-*\d].*$", threats, re.M) if re.search(r"mitigat|:", ln)]
    if len(mitigated) < 3:
        rep.block("list >= 3 threats to validity, each with its mitigation ('<threat>: <mitigation>') [C67]")
    # "power" alone matched the dataset name NASA POWER: require statistical context
    if not re.search(r"statistical power|power analysis|power by simulation|power to detect|sample size|"
                     r"precision of|minimum detectable", text, re.I):
        rep.block("justify sample size: power, precision or minimum detectable effect (simulation is fine) [C67, E26]")
    low = text.lower()
    for w in HYPE_WORDS:
        if w in low:
            rep.warn(f"hype word '{w}' - Q1 reviewers distrust it; state the evidence instead")


def proposal_score(rep: Report) -> int:
    return max(0, 100 - 15 * len(rep.blockers) - 3 * len(rep.warnings))




# --------------------------------------------------------------------------- proposal import (v2 P2)

IMPORT_TOOLS = {".md": "", ".markdown": "", ".txt": "", ".docx": "pandoc", ".pdf": "pdftotext"}
INSTALL_HINT = {"pandoc": "brew install pandoc | sudo apt-get install pandoc",
                "pdftotext": "brew install poppler | sudo apt-get install poppler-utils"}
TOOL_TIMEOUT_S = 120


def convert_proposal(src: Path) -> Tuple[str, str]:
    """Markdown/plain text of a proposal file and the converter (with version) that produced it. Refuses, never guesses."""
    suffix = src.suffix.lower()
    if suffix not in IMPORT_TOOLS:
        raise SystemExit(f"error: cannot import {suffix or 'files without an extension'}; use one of "
                         f"{', '.join(sorted(IMPORT_TOOLS))} (save Google Docs or Pages files as .docx)")
    tool = IMPORT_TOOLS[suffix]
    if not tool:
        return src.read_text(encoding="utf-8"), "copied as text"
    if not shutil.which(tool):
        raise SystemExit(f"error: {tool} is needed to read {suffix} files and is not installed: {INSTALL_HINT[tool]}")
    cmd = [tool, "-t", "gfm", "--wrap=none", str(src)] if tool == "pandoc" else [tool, "-layout", "-enc", "UTF-8", str(src), "-"]
    run = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=TOOL_TIMEOUT_S)
    if run.returncode != 0 or not run.stdout.strip():
        raise SystemExit(f"error: {tool} could not read {src.name} (exit {run.returncode}): {run.stderr.strip()[:300] or 'no text'}"
                         + (". A scanned PDF has no text layer: export the original document instead." if tool == "pdftotext" else ""))
    ver = subprocess.run([tool, "-v" if tool == "pdftotext" else "--version"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
    first = ((ver.stdout or ver.stderr).strip().splitlines() or [tool])[0]
    return run.stdout, first


def import_report(src: Path, sha: str, tool: str, target: str, text: str, previous: str) -> List[str]:
    """Lines of proposal/IMPORT_REPORT.md: provenance, template coverage, lint result and the change against the old file."""
    import difflib
    sections = split_sections(text)
    found = [label for key, label, _ in PROPOSAL_SECTIONS if find_section(sections, key) is not None]
    missing = [label for key, label, _ in PROPOSAL_SECTIONS if find_section(sections, key) is None]
    lines = [f"# Proposal import report ({now_utc()})", "", f"- Source: `{src.name}` (sha256 `{sha}`)",
             f"- Converter: {tool}", f"- Written to: `{target}`", "",
             f"## Template coverage: {len(found)}/{len(PROPOSAL_SECTIONS)} sections", ""]
    lines += [f"- found: {label}" for label in found] + [f"- MISSING: {label}" for label in missing]
    if previous:
        diff = list(difflib.unified_diff(previous.splitlines(), text.splitlines(), lineterm="", n=0))
        added = sum(1 for d in diff if d.startswith("+") and not d.startswith("+++"))
        removed = sum(1 for d in diff if d.startswith("-") and not d.startswith("---"))
        lines += ["", f"## Against the existing PROPOSAL.md: +{added} / -{removed} lines", "",
                  "PROPOSAL.md was NOT changed. Merge what you want, then run `rosctl lint-proposal` "
                  "(and `rosctl change PROPOSAL.md --reason ...` if a stage had passed)."]
    return lines
