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
    _lint_contribution(sections, rep)
    _lint_gap(sections, rep)
    _lint_hypotheses(sections, rep)
    _lint_data(sections, rep)
    _lint_methods(sections, rep)
    _lint_soft(sections, text, rep)
    return rep


def _lint_contribution(sections: Dict[str, str], rep: Report) -> None:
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


PRIMARY_JOURNAL_RE = re.compile(r"primary target journal[^\n]*https?://\S+", re.I)
GAP_TYPES = ("evidence gap", "method gap", "data gap", "coverage gap", "contradiction", "transferability gap")
MIN_PROPOSAL_REFS = 5


def _lint_gap(sections: Dict[str, str], rep: Report) -> None:
    """A gap is a claim about the literature: it needs named, identifiable prior work and a type. [C67, E17, E19]"""
    body = find_section(sections, "gap") or ""
    refs = set(re.findall(r"\b10\.\d{4,9}/[^\s,;)\]]+", body)) | set(CITE_RE.findall(body))
    if len(refs) < MIN_PROPOSAL_REFS:
        rep.block(f"State of Knowledge and Gap cites {len(refs)} prior works by DOI or [@citekey] (need >= "
                  f"{MIN_PROPOSAL_REFS}): name the closest works so the literature stage can verify the gap [C67]")
    if not any(t in body.lower() for t in GAP_TYPES):
        rep.block("classify the gap: evidence gap | method gap | data/coverage gap | contradiction | transferability gap [C67]")


def _lint_hypotheses(sections: Dict[str, str], rep: Report) -> None:
    body = find_section(sections, "research questions") or ""
    rqs = set(re.findall(r"\bRQ\s?(\d+)\b", body))
    hyps = set(re.findall(r"\bH\s?(\d+)\b", body))
    if not 1 <= len(rqs) <= 4:
        rep.block(f"need 1-4 research questions labelled RQ1.., found {len(rqs)}")
    if not 1 <= len(hyps) <= 8:
        rep.block(f"need 1-8 hypotheses labelled H1.., found {len(hyps)}")
    low = body.lower()
    for field in ("rival", "prediction", "decision rule"):
        n = low.count(field)
        if n < len(hyps):
            rep.block(f"each hypothesis needs a '{field}' line ({n} found for {len(hyps)} hypotheses)")
    if low.count("smallest effect") < len(hyps):
        rep.block("each hypothesis needs a 'Smallest effect size of interest' line with a justification [C67]")


def _lint_data(sections: Dict[str, str], rep: Report) -> None:
    body = find_section(sections, "data") or ""
    if not re.search(r"https?://", body):
        rep.block("Data section needs at least one dataset URL")
    if not re.search(r"licen[cs]e", body, re.I):
        rep.block("Data section must state each dataset's license")
    if not re.search(r"access", body, re.I):
        rep.block("state access status for each dataset (downloaded / API / request needed) [C67]")


def _lint_methods(sections: Dict[str, str], rep: Report) -> None:
    low = (find_section(sections, "methods") or "").lower()
    if "baseline" not in low:
        rep.block("Methods must name baselines (strongest published + simple reference)")
    if not re.search(r"cross-validation|held-out|hold-out|leave-|out-of-sample|external validation|independent test", low):
        rep.block("Methods must define the validation strategy (e.g. leave-location-out, leave-year-out)")
    if not re.search(r"robust|sensitivity|ablation", low):
        rep.block("Methods must plan robustness / sensitivity / ablation analyses")
    if not re.search(r"bootstrap|confidence interval|credible interval|posterior|standard error|prediction interval|"
                     r"conformal|ensemble spread", low):  # a bare "Uncertainty:" label is not a plan
        rep.block("plan uncertainty quantification (CIs, bootstrap, posterior intervals) [C67]")
    if not re.search(r"holm|bonferroni|false discovery|\bfdr\b|benjamini|hochberg|single confirmatory|"
                     r"one confirmatory|hierarchical testing|gatekeeping", low):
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


