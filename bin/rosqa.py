"""Deterministic content checks (stdlib only). Each returns (blockers, warnings) lists of strings.

The bracketed numbers [E12] refer to rows of core/ERROR_CONTROLS.csv (the error control matrix).
Fail-closed: anything ambiguous is a blocker unless explicitly annotated and visible to reviewers.
"""

from __future__ import annotations

import csv
import re
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Dict, Iterable, List, Tuple

import rosio

Findings = Tuple[List[str], List[str]]
ALLOW_RE = re.compile(r"ros:\s*allow-(random|except|warnings|factor)\s+\S+(\s+\S+){2,}")  # annotation needs a >=3-word reason

# ----------------------------------------------------------------------------- manuscript language

FAKE_CONSENSUS = re.compile(
    r"\b(numerous|many|several|countless|a (large|growing) (number|body) of|most|multiple|various) (previous |prior |recent )?"
    r"(studies|researchers|authors|reports|papers|investigations)\b|\bwidely (accepted|recogni[sz]ed|known|reported)\b|"
    r"\bit is (well[- ]known|well established|generally accepted|universally accepted|widely believed)\b|\b(scientific )?consensus\b",
    re.I)
NOVELTY_CLAIM = re.compile(
    r"\b(the first (study|attempt|time|report|work|investigation)|for the first time|no (previous|prior|other|earlier) "
    r"(study|studies|research|work)|ha(s|ve) never been (studied|investigated|reported|examined|done))\b", re.I)
HEDGED_NOVELTY = re.compile(r"\bto (the best of )?our knowledge\b", re.I)
PROOF_WORDS = re.compile(r"\b(prove[sd]?|proven|proof that)\b", re.I)
NULL_AS_ABSENCE = re.compile(r"\bno (significant )?(effect|difference|relationship|association|impact)\b", re.I)
NONSIG = re.compile(r"not (statistically )?significant|non-?significant|\bp\s*[>≥]|\bn\.s\.", re.I)
SIG_SPIN = re.compile(r"\b(highly significant|marginally significant|approach(ed|ing) significance|trend(ed)? towards? significance|borderline significan)", re.I)
CAUSAL = re.compile(r"\b(causes?|caused|leads? to|led to|drives?|driven by|results? in)\b", re.I)
PLUSMINUS = re.compile(r"±|\+/-")
DISPERSION_LABEL = re.compile(r"\b(SD|SE|SEM|s\.d\.|s\.e\.|standard (deviation|error)|CI|confidence interval|IQR)\b", re.I)
OVERPRECISE = re.compile(r"(?<![\w.])\d+\.\d{5,}(?!\d)")
HYPE = re.compile(r"\b(groundbreaking|revolutionary|paradigm shift|unprecedented|game-changing|breakthrough)\b", re.I)
TORTURED = ["counterfeit consciousness", "profound learning", "profound neural", "irregular woodland", "arbitrary timberland",
            "haphazard woodland", "colossal information", "bosom malignancy", "bosom disease", "flag to commotion",
            "mean square blunder", "straight relapse", "strategic relapse", "choice tree", "versatile organization"]
CITATION = re.compile(r"(?<![\w.])@([A-Za-z][\w:.\-]*\w)")


_PROOF_NEGATION_RE = re.compile(r"\b(?:not|cannot|can't|never|no|neither|nor)\b[^.;]{0,20}$", re.I)
_MATH_PROOF_RE = re.compile(r"\b(?:theorem|lemma|proposition|corollary|appendix|by\s+induction|q\.e\.d)\b", re.I)


def _unnegated_proof(s: str) -> bool:
    """'do not prove' is the honest wording, and a mathematical proof of a theorem is not a statistical claim."""
    if _MATH_PROOF_RE.search(s):
        return False
    return any(not _PROOF_NEGATION_RE.search(s[:m.start()]) for m in PROOF_WORDS.finditer(s))


def _significant_decimals(tok: str) -> int:
    """Decimals after leading zeros: p = 0.00001 has one significant digit, 3.141593 has six."""
    whole, frac = tok.split(".", 1)
    return len(frac.lstrip("0")) if int(whole or "0") == 0 else len(frac)


def sentences(text: str) -> Iterable[Tuple[int, str]]:
    for ln, line in enumerate(text.splitlines(), 1):
        if line.lstrip().startswith("#"):
            continue
        for s in re.split(r"(?<=[.!?])\s+", line):
            if s.strip():
                yield ln, s


def check_language(name: str, text: str) -> Findings:
    blockers: List[str] = []
    warnings: List[str] = []
    for ln, s in sentences(text):
        loc = f"{name}:{ln}"
        if FAKE_CONSENSUS.search(s) and len(set(CITATION.findall(s))) < 3:
            blockers.append(f"{loc} consensus claim with < 3 citations: '{s.strip()[:80]}' [E12]")
        if NOVELTY_CLAIM.search(s) and not HEDGED_NOVELTY.search(s):
            blockers.append(f"{loc} unhedged novelty claim (write 'to our knowledge' and rely on S1): '{s.strip()[:80]}' [E17]")
        if _unnegated_proof(s):
            blockers.append(f"{loc} statistics do not 'prove': '{s.strip()[:80]}' [E41]")
        if NULL_AS_ABSENCE.search(s) and NONSIG.search(s):
            blockers.append(f"{loc} non-significance reported as absence of effect: '{s.strip()[:80]}' [E41]")
        if SIG_SPIN.search(s):
            blockers.append(f"{loc} significance spin ('highly/marginally significant'): '{s.strip()[:80]}' [E41,E60]")
        if PLUSMINUS.search(s) and not DISPERSION_LABEL.search(s):
            blockers.append(f"{loc} '±' without saying SD, SE or CI: '{s.strip()[:80]}' [E44]")
        over = next((m.group(0) for m in OVERPRECISE.finditer(s) if _significant_decimals(m.group(0)) >= 5), None)
        if over:
            blockers.append(f"{loc} false precision (>= 5 significant decimals): '{over}' [E113]")
        if HYPE.search(s):
            blockers.append(f"{loc} hype word '{HYPE.search(s).group(0)}' [E20]")
        low = s.lower()
        for phrase in TORTURED:
            if phrase in low:
                blockers.append(f"{loc} tortured phrase '{phrase}' (sign of disguised plagiarism) [E71]")
        if CAUSAL.search(s):
            warnings.append(f"{loc} causal wording '{CAUSAL.search(s).group(0)}': confirm the design identifies causation [E48]")
    return blockers, warnings


# ----------------------------------------------------------------------------- generic LLM prose [C74, C75]
# Adapted for science from blader/humanizer (MIT, Siqi Chen), itself built on Wikipedia's "Signs of AI writing".
# Deliberately NOT flagged, because scientific writing needs them: "associated with" (correlation, not cause),
# passive voice in Methods, hedges matched to the evidence, "robust"/"significant"/"key" in their technical
# sense, en dashes in ranges (2001–2020), and sentences such as "Table 2 compares ...".

CHAT_RESIDUE = re.compile(
    r"\b(I hope this helps|let me know if|feel free to|great question|as an AI\b|as a (large )?language model|"
    r"would you like me to|here is (a|an|the) (revised|updated|improved|rewritten|polished) )|\b(certainly|of course)!", re.I)
KNOWLEDGE_LIMIT = re.compile(
    r"\b(as of my (last|latest) (training|knowledge|update)|my (training data|knowledge cut-?off)|up to my last "
    r"(training )?update|while specific details are (limited|not available)|I (cannot|can't|am unable to) (browse|access))", re.I)
TRUNCATION = re.compile(
    r"\b((omitted|abbreviated|shortened|truncated|condensed) for (brevity|space|length)|for brevity,? (we|I) (omit|skip)|"
    r"(the )?rest of (the )?(section|paper|manuscript|text|table|list) (is |remains )?(unchanged|omitted|similar|as before)|"
    r"(similarly|likewise|the same) for (all )?(the )?(other|remaining) (sections|variables|models|tables|hypotheses)|"
    r"continue[sd]? in the next (response|message|chunk|part))", re.I)
ELLIPSIS_LINE = re.compile(r"^\s*(\.\.\.|…|\[\.\.\.\]|\[…\])\s*$")
STAGED = re.compile(r"\b(let'?s (dive|delve|explore|take a (closer )?look|break (this|it) down|unpack)|without further ado|"
                    r"here'?s (the thing|what you need to know))\b", re.I)
STOCK = re.compile(
    r"\b(delv(e|es|ed|ing)|tapestry|testament to|showcas(e|es|ed|ing)|pivotal|intricate|intricacies|meticulous(ly)?|"
    r"underscor(e|es|ed|ing)|garner(s|ed)?|bolster(s|ed)?|vibrant|realm|ever-(evolving|changing)|multifaceted|"
    r"paramount|commendable|embark(s|ed)?|unveil(s|ed)?|seamless(ly)?|harness(es|ed|ing)? the (power|potential)|"
    r"unlock(s|ed|ing)? the potential|navigat(e|es|ing) the complexit(y|ies)|a nuanced understanding|"
    r"plays? an? (pivotal|crucial|vital|key) role|shed(s|ding)? (new )?light on|pav(e|es|ed|ing) the way|"
    r"open(s|ed)? (up )?new avenues|it is (worth|important to) not(e|ing) that|in today'?s (world|era))\b", re.I)
EMPTY_CONTRAST = re.compile(r"\b(it'?s|this is) not (just|merely|only|simply) [^.;]{1,60}[,;] (it'?s|this is|but)\b|"
                            r"\bnot (just|merely) [^.;]{1,60}, but\b", re.I)
QUOTED = re.compile(r"\"[^\"\n]{0,400}\"|“[^”\n]{0,400}”")
STOCK_BLOCK_PER_1K = 4.0  # judgement call, not calibrated on a corpus: >= 4 stock phrases per 1,000 words reads as generated
STOCK_BLOCK_MIN = 3
DASH_WARN_PER_1K = 3.0


def check_style(name: str, text: str) -> Findings:
    """Chatbot residue, truncation and stock LLM phrasing in a manuscript (text: code already stripped)."""
    blockers: List[str] = []
    warnings: List[str] = []
    text = QUOTED.sub('""', text)  # words inside quotations belong to their source
    stock = 0
    for ln, line in enumerate(text.splitlines(), 1):
        loc = f"{name}:{ln}"
        if ELLIPSIS_LINE.match(line):
            blockers.append(f"{loc} a line that is only an ellipsis: content was cut, write it in full [C75,E82]")
        for rx, what, ctl in ((CHAT_RESIDUE, "chatbot residue", "C74,E132"), (KNOWLEDGE_LIMIT, "model knowledge-limit text", "C74,E132"),
                              (TRUNCATION, "truncated output", "C75,E82"), (STAGED, "staged run-up", "C74,E132")):
            m = rx.search(line)
            if m:
                blockers.append(f"{loc} {what} '{m.group(0)}': write the content itself [{ctl}]")
        for m in list(STOCK.finditer(line)) + list(EMPTY_CONTRAST.finditer(line)):
            stock += 1
            warnings.append(f"{loc} generic LLM phrasing '{m.group(0)}': state the specific claim [C74]")
    n_words = max(len(re.findall(r"\w+", text)), 1)
    per_1k = 1000 * stock / n_words
    if stock >= STOCK_BLOCK_MIN and per_1k >= STOCK_BLOCK_PER_1K:
        blockers.append(f"{name}: {stock} generic LLM phrases ({per_1k:.1f} per 1,000 words, limit {STOCK_BLOCK_PER_1K:g}); "
                        f"rewrite with the q1-write skill [C74,E132]")
    dashes = text.count("—") + len(re.findall(r"\s--\s", text))
    if 1000 * dashes / n_words > DASH_WARN_PER_1K:
        warnings.append(f"{name}: {dashes} em dashes ({1000 * dashes / n_words:.1f} per 1,000 words): use commas, colons or "
                        f"full stops; keep en dashes in ranges [C74]")
    return blockers, warnings


# ----------------------------------------------------------------------------- reader-facing presentation [C109-C113]
# Found in the p2 pilot (2026-12-05): every gate passed at 13,550 words of main text, with ~100 protocol IDs in the
# prose, "pre-registered" without a registry, "after the second review" and "5 by owner" in a figure. These rules
# check what a reader sees; traceability is checked elsewhere.

INTERNAL_ID = re.compile(r"(?<![\w./-])(A\d{1,2}|S\d{2}|NC\d|PC-[A-Z]+|C-[A-Z]+|E\d{1,3}[a-z]?|Deviation \d+|"
                         r"[a-z]+_[a-z_]+(?<!_))(?![\w-])")
NOT_ID_CONTEXT = re.compile(r"(Fig(ure)?s?\.?|Tables?|Eq\.?|Section|Appendix|Supplementary)\s*"
                            r"((S?\d+[a-z]?|[A-Z]\.\d+)\s*(,|and|–|-|to)\s*)*$", re.I)
JARGON_BLOCK_PER_1K = 3.0  # owner decision 2026-12-05 (Phase 1 spec §1 A2): fewer than 3 internal IDs per 1,000 words
PREREG = re.compile(r"\bpre-?regist(er|ered|ration|ering)\b", re.I)
REGISTRY_ID = re.compile(r"osf\.io/|10\.17605/OSF|aspredicted|clinicaltrials\.gov|NCT\d{8}|PROSPERO|CRD\d{6,}|"
                         r"ISRCTN\d+|registered report|egap\.org|ridie|aearctr", re.I)
PROCESS_LEAK_BLOCK = re.compile(r"\b(by (the )?owner|the owner|rosctl|the (AI )?agent|Stage \d{1,2}\b|gate (pass|fail)(ed)?|"
                                r"PILOT_FRICTION|(AI|LLM|agent|simulated|internal)[- ](peer[- ])?review(er)?s? (panel|round|scorecard|agent)s?|"
                                r"(AI|LLM|simulated|internal) peer[- ]review(er|ed|s)?|review scorecards?|HERMES (rule|lesson|memory|agent)s?)|\[OWNER\b:?", re.I)
PROCESS_LEAK_WARN = re.compile(r"\b(after|in|during) the (first|second|third|fourth|fifth|\d+(st|nd|rd|th)) (internal )?review\b", re.I)
PARA_WARN, PARA_BLOCK = 220, 350
CAPTION_WARN = 80
MAIN_TEXT_SOFT_BUDGET = 8000  # applies only when the journal states no limit; a typical full-length article
CAPTION_RE = re.compile(r"^\s*(!\[(?P<img>[^\]]*)\]|Table:\s*(?P<tab>.+)$|\*{0,2}(Fig(ure)?\.?|Table) \d+[.:]\*{0,2}(?P<lead>.+)$)", re.I)


def _words(text: str) -> int:
    return len(re.findall(r"[A-Za-z0-9][\w'’-]*", text))


def internal_ids(text: str) -> List[str]:
    """Internal IDs a reader cannot decode: protocol, scenario and control codes, deviation numbers, snake_case names."""
    out = []
    for m in INTERNAL_ID.finditer(text):
        if NOT_ID_CONTEXT.search(text[max(0, m.start() - 40):m.start()]):
            continue
        out.append(m.group(0))
    return out


def check_leaks(name: str, text: str) -> Findings:
    """Words that must never reach a reader, in any file the journal receives (text, supplement, figure). [C110, C111]"""
    blockers: List[str] = []
    warnings: List[str] = []
    registered = bool(REGISTRY_ID.search(text))
    for ln, line in enumerate(text.splitlines(), 1):
        loc = f"{name}:{ln}"
        m = PREREG.search(line)
        if m and not registered:
            blockers.append(f"{loc} '{m.group(0)}' but no registry entry (OSF, AsPredicted, ClinicalTrials.gov ...) is "
                            f"cited: write 'specified and frozen before the confirmatory runs' [C110]")
        m = PROCESS_LEAK_BLOCK.search(line)
        if m and m.group(0).upper().startswith("[OWNER"):
            blockers.append(f"{loc} placeholder '[OWNER: ...]' not filled in yet: only the author can fill it [C111]")
        elif m:
            blockers.append(f"{loc} workflow word '{m.group(0)}' reached reader text: name the role ('the author', "
                            f"'the second coder') or remove it [C111]")
        m = PROCESS_LEAK_WARN.search(line)
        if m:
            warnings.append(f"{loc} '{m.group(0)}' reads as earlier peer review: write 'after internal review' or give "
                            f"the reason [C111]")
    return blockers, warnings


def check_readability(name: str, text: str, word_limit=None) -> Findings:
    """Main text only: internal-ID density, length budget, paragraph and caption length. [C109, C112]"""
    blockers: List[str] = []
    warnings: List[str] = []
    body_lines = []
    paragraphs: List[Tuple[int, str]] = []
    start, buf = 0, []
    for ln, line in enumerate(text.splitlines() + [""], 1):
        cap = CAPTION_RE.match(line)
        if cap:
            caption = next(g for g in (cap.group("img"), cap.group("tab"), cap.group("lead")) if g is not None)
            n = _words(caption)
            if n > CAPTION_WARN:
                warnings.append(f"{name}:{ln} caption has {n} words (> {CAPTION_WARN}); move detail to the text or "
                                f"the supplement [C112]")
        prose = line.strip() and not line.lstrip().startswith(("#", "|", "!", ">", "Table:")) and not cap
        if prose:
            body_lines.append(line)
            if not buf:
                start = ln
            buf.append(line)
        elif buf:
            paragraphs.append((start, " ".join(buf)))
            buf = []
    for ln, para in paragraphs:
        n = _words(para)
        if n > PARA_BLOCK:  # advice only (owner decision 2026-12-05): no word cap; one idea per paragraph
            warnings.append(f"{name}:{ln} paragraph of {n} words: fine if it carries one idea; split it if it carries "
                            f"two, without dropping any fact [C112]")
    prose = "\n".join(body_lines)
    n_words = max(_words(prose), 1)
    ids = internal_ids(prose)
    per_1k = 1000 * len(ids) / n_words
    if ids and per_1k >= JARGON_BLOCK_PER_1K:
        common = ", ".join(f"{k} ({v})" for k, v in sorted({i: ids.count(i) for i in ids}.items(), key=lambda kv: -kv[1])[:8])
        blockers.append(f"{name}: {len(ids)} internal IDs in the prose ({per_1k:.1f} per 1,000 words, limit "
                        f"{JARGON_BLOCK_PER_1K:g}): {common}. Use plain names; put a name-to-code key in the supplement [C109]")
    elif ids:
        warnings.append(f"{name}: {len(ids)} internal IDs in the prose ({', '.join(sorted(set(ids))[:8])}) [C109]")
    if word_limit is None and n_words > MAIN_TEXT_SOFT_BUDGET:
        warnings.append(f"{name}: about {n_words} words of prose; the journal states no limit, but a full article is "
                        f"usually <= {MAIN_TEXT_SOFT_BUDGET}. Move detail to the supplement with a pointer [C112]")
    return blockers, warnings


# ----------------------------------------------------------------------------- analysis code hygiene

SYNTHETIC = re.compile(
    r"np\.random\.(rand|randn|normal|uniform|randint|random|choice|default_rng)\b|\brandom\.(random|uniform|gauss|randint|choice|sample|shuffle)\(|"
    r"\b(make_classification|make_regression|make_blobs|make_moons)\b|\b(dummy|mock|fake|synthetic|simulated)_?(data|df|dataset|values|results|y|x)\b|"
    r"\b(rnorm|runif|rbinom|rpois)\(", re.I)
SILENT_EXCEPT = re.compile(r"^\s*except\b[^:\n]*:\s*(pass|continue|\.\.\.|return( None| 0| \[\]| \{\}| np\.nan)?)\s*(#.*)?$")
BARE_EXCEPT_HEAD = re.compile(r"^\s*except\b[^:\n]*:\s*(#.*)?$")
R_SILENT = re.compile(r"tryCatch\(.*error\s*=\s*function\s*\(\w*\)\s*(NULL|NA|0|invisible\(\))", re.S)
IGNORE_WARNINGS = re.compile(r"warnings\.(filterwarnings|simplefilter)\(\s*['\"]ignore|suppressWarnings\(|options\(warn\s*=\s*-1")


def _annotated(lines: List[str], i: int, kind: str) -> bool:
    for j in (i, i - 1):
        if 0 <= j < len(lines):
            m = ALLOW_RE.search(lines[j])
            if m and m.group(1) == kind:
                return True
    return False


WRITES_RESULTS = re.compile(r"""(?:open\(\s*f?['"]results/[^'"]*['"]\s*,\s*['"][wa]|['"]results/[^'"]*['"][^\n]*"""
                            r"""(?:to_csv|to_json|to_parquet|json\.dump|savefig|write_text|write_bytes|np\.save|write\.csv|saveRDS|fwrite|ggsave|writeLines))"""
                            r"""|(?:to_csv|to_json|to_parquet|json\.dump|savefig|np\.save|write\.csv|saveRDS|fwrite|ggsave|writeLines)"""
                            r"""\([^\n]*['"]results/"""
                            r"""|Path\(['"]results['"]\)\s*/[^\n]*(?:write_text|write_bytes|open\(|to_csv|to_json|savefig|np\.save)"""
                            r"""|(?:to_csv|to_json|to_parquet|json\.dump|savefig|np\.save)\([^\n]*Path\(['"]results['"]\)""")
READS_INPUT = re.compile(r"""read_csv|read_table|read_excel|read_parquet|read_json|read_feather|read_stata|read_sas|read_spss|"""
                         r"""\bload\w*\(|genfromtxt|csv\.(?:Dict)?[Rr]eader|import_module|read_text\(|\.read\(\)|"""
                         r"""read\.csv|read\.table|readRDS|fread\(|read_sf|rasterio\.open|xr\.open|nc\.Dataset|h5py\.File|sqlite3\.connect""")
OPEN_CALL = re.compile(r"""open\(([^()]*)\)""")


def _reads_input(text: str) -> bool:
    if READS_INPUT.search(text):
        return True
    for args in OPEN_CALL.findall(text):  # open(path) or open(path, "r"/"rb") reads; "w"/"a" modes do not
        mode = re.search(r""",\s*(?:mode\s*=\s*)?['"]([rwaxb+t]+)['"]""", args)
        if not mode or "r" in mode.group(1):
            return True
    return False


def check_code(files: List[Path], root: Path) -> Findings:
    blockers: List[str] = []
    for f in files:
        lines = f.read_text(encoding="utf-8", errors="replace").splitlines()
        rel_p = f.relative_to(root)
        rel = rel_p.as_posix()
        for i, line in enumerate(lines):
            code = _r_code(line) if f.suffix.lower() in {".py", ".r", ".jl"} else line
            if SYNTHETIC.search(code) and not _annotated(lines, i, "random"):
                blockers.append(f"{rel}:{i + 1} random/synthetic data generator '{SYNTHETIC.search(code).group(0)}'; if legitimate "
                                f"(bootstrap, CV shuffling, simulation study) annotate '# ros: allow-random <reason>' [E31,E100]")
            nxt_idx = i + 1
            while nxt_idx < len(lines) and (not lines[nxt_idx].strip() or lines[nxt_idx].lstrip().startswith("#")):
                nxt_idx += 1
            nxt_stmt = _r_code(lines[nxt_idx]).strip() if nxt_idx < len(lines) else ""
            silent = SILENT_EXCEPT.match(line) or (BARE_EXCEPT_HEAD.match(line)
                                                   and nxt_stmt in {"pass", "continue", "...", "return", "return None",
                                                                    "return 0", "return np.nan", "return []", "return {}"})
            if silent and not _annotated(lines, i, "except"):
                blockers.append(f"{rel}:{i + 1} exception swallowed silently; handle, log or re-raise [E101]")
            if IGNORE_WARNINGS.search(line) and not _annotated(lines, i, "warnings"):
                blockers.append(f"{rel}:{i + 1} warnings globally suppressed [E101]")
        text = "\n".join(lines)
        if (WRITES_RESULTS.search(text) and not _reads_input(text) and "ros: allow-no-input" not in text
                and "tests" not in rel_p.parts):
            blockers.append(f"{rel} writes to results/ but reads no data or upstream file: results must be computed, never "
                            f"typed in (simulation studies: annotate '# ros: allow-no-input <reason>') [E31,E100]")
        if f.suffix.lower() == ".r" and R_SILENT.search(text):
            blockers.append(f"{rel} tryCatch returns NULL/NA on error (silent failure) [E101]")
    return blockers, []


FORMULA_STRING_RE = re.compile(r"""(['"])((?:(?!\1).)*~(?:(?!\1).)*)\1""")  # a quoted string containing ~
JULIA_FORMULA_RE = re.compile(r"@formula\s*\((.*)\)")
FACTOR_WRAP_RE = re.compile(r"(C|factor|as\.factor|as_factor)\(\s*$")
BINARY_VALUES = {"0", "1", "0.0", "1.0"}


def _r_code(line: str) -> str:
    """An R line without its trailing comment ('#' outside quotes)."""
    quote = ""
    for i, ch in enumerate(line):
        if quote:
            quote = "" if ch == quote and line[i - 1] != "\\" else quote
        elif ch in "'\"":
            quote = ch
        elif ch == "#":
            return line[:i]
    return line


def formula_rhs(line: str, suffix: str) -> List[str]:
    """Right-hand sides of the model formulas on one line. R: every '~' is a formula operator. Python and MATLAB: only
    formulas written as string literals ('y ~ x + C(g)'), so bitwise or logical not (`X[~mask]`, `~held`) never
    counts. Julia: @formula(...) and string literals. The outcome on the left of '~' is never a covariate."""
    suffix = suffix.lower()
    if suffix == ".r":
        code = _r_code(line)
        return [code.split("~", 1)[1]] if "~" in code else []
    found = [m.group(2) for m in FORMULA_STRING_RE.finditer(line)]
    if suffix == ".jl":
        found += [m.group(1) for m in JULIA_FORMULA_RE.finditer(line) if "~" in m.group(1)]
    return [f.split("~", 1)[1] for f in found if "~" in f]


def _dataset_tokens(file: str) -> List[str]:
    """Ways a script names a dataset file: its basename, its stem, and the stem without a trailing number
    (census_sim_01.csv is also named by a 'census_sim_*' pattern)."""
    p = Path(file)
    tokens = {p.name, p.stem}
    base = re.sub(r"[_\-.]?\d+$", "", p.stem)
    if len(base) >= 3:
        tokens.add(base)
    return sorted(tokens)


def _binary_column(row: Dict[str, str], root: Path, cache: Dict[Tuple[str, str], bool]) -> bool:
    """A 0/1-coded column needs no factor wrapper: its coefficient is the contrast either way. Binary if SCHEMA gives
    min 0 and max 1, or if every non-empty value in the (CSV, <= 50 MB) data file is 0 or 1."""
    key = (row.get("file", ""), row.get("column", ""))
    if key in cache:
        return cache[key]
    lo, hi = (row.get("min") or "").strip(), (row.get("max") or "").strip()
    result = False
    if lo in {"0", "0.0"} and hi in {"1", "1.0"}:
        result = True
    elif key[0]:
        path = root / key[0]
        if path.is_file() and path.suffix.lower() == ".csv" and path.stat().st_size <= 50 * 2 ** 20:
            with path.open(newline="", encoding="utf-8", errors="replace") as fh:
                reader = csv.DictReader(fh)
                if reader.fieldnames and key[1] in reader.fieldnames:
                    values = {(r.get(key[1]) or "").strip() for r in reader} - {"", "NA", "nan"}
                    result = bool(values) and values <= BINARY_VALUES
    cache[key] = result
    return result


def check_factor_formulas(files: List[Path], root: Path, coded_categoricals: List) -> Findings:
    """Numeric-coded categorical columns used as covariates in a model formula must be wrapped as factors. [E115]

    coded_categoricals: SCHEMA rows (dicts with file, column, min, max) or bare column names (applied everywhere).
    A script that names one or more SCHEMA dataset files is checked against those datasets' columns only; a script
    that names none is checked against all of them. Outcomes (left of '~'), 0/1 binary columns and lines annotated
    '# ros: allow-factor <reason>' are not reported; each (file, line, column) is reported once."""
    rows = [{"file": "", "column": c} if isinstance(c, str) else c for c in coded_categoricals]
    blockers: List[str] = []
    seen = set()
    cache: Dict[Tuple[str, str], bool] = {}
    for f in files:
        text = f.read_text(encoding="utf-8", errors="replace")
        lines = text.splitlines()
        named = [r for r in rows if r.get("file") and any(re.search(rf"(?<![\w]){re.escape(t)}", text)
                                                          for t in _dataset_tokens(r["file"]))]
        scope = named + [r for r in rows if not r.get("file")] if named else rows
        by_col: Dict[str, List[Dict[str, str]]] = {}
        for r in scope:
            by_col.setdefault(r["column"], []).append(r)
        for ln, line in enumerate(lines, 1):
            if "~" not in line or _annotated(lines, ln - 1, "factor"):
                continue
            for rhs in formula_rhs(line, f.suffix):
                for col, col_rows in by_col.items():
                    key = (f.relative_to(root).as_posix(), ln, col)
                    if key in seen or all(_binary_column(r, root, cache) for r in col_rows):
                        continue
                    for m in re.finditer(rf"(?<![\w.]){re.escape(col)}(?![\w.])", rhs):
                        if not FACTOR_WRAP_RE.search(rhs[:m.start()]):
                            seen.add(key)
                            blockers.append(f"{key[0]}:{ln} numeric-coded categorical '{col}' used in a formula "
                                            f"without C()/factor(): it would be treated as continuous (if intended, "
                                            f"annotate '# ros: allow-factor <reason>') [E115]")
                            break
    return blockers, []


# ----------------------------------------------------------------------------- data schema, units, formats, PII

SCHEMA_COLUMNS = ["file", "column", "type", "unit", "min", "max", "date_format", "coded_numeric", "notes"]
TYPES = {"continuous", "count", "categorical", "date", "id", "text"}
BENGALI_DIGITS = re.compile(r"[০-৯]")
DECIMAL_COMMA = re.compile(r"^-?\d+,\d+$")
EXCEL_DATE = re.compile(r"^\d{1,2}-(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)$|^(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)-\d{1,2}$", re.I)
SCI_NOTATION_ID = re.compile(r"^\d+(\.\d+)?e\+\d+$", re.I)
PII_HEADER = re.compile(r"(^|_)(name|full_?name|farmer_?name|phone|mobile|cell|email|e_?mail|nid|national_?id|address|village_?head)($|_)", re.I)
PII_VALUE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+|(?<![\d.])(?:\+?880|0)1[3-9]\d{8}\b")
MAX_SCAN_ROWS = 200_000


def _num(value: str):
    try:
        return float(value)
    except ValueError:
        return None


def _check_cell(rule: Dict[str, str], value: str) -> str:
    v = value.strip()
    if v == "" or v.upper() in {"NA", "NAN", "NULL"}:
        return ""
    t = rule["type"]
    if BENGALI_DIGITS.search(v):
        return "Bengali digits (convert explicitly) [E111]"
    if t in {"continuous", "count"}:
        if DECIMAL_COMMA.match(v):
            return f"decimal comma '{v}' [E111]"
        x = _num(v.replace(",", "")) if re.fullmatch(r"-?\d{1,3}(,\d{3})+(\.\d+)?", v) else _num(v)
        if x is None:
            return f"non-numeric '{v}' in {t} column"
        if rule.get("min") and x < float(rule["min"]):
            return f"{x} below declared min {rule['min']} (unit {rule.get('unit')}) [E33,E110]"
        if rule.get("max") and x > float(rule["max"]):
            return f"{x} above declared max {rule['max']} (unit {rule.get('unit')}) [E33,E110]"
    elif t == "date":
        try:
            datetime.strptime(v, rule["date_format"])
        except ValueError:
            return f"'{v}' does not match date_format {rule['date_format']} [E111]"
    elif t in {"id", "categorical"}:
        if EXCEL_DATE.match(v) or SCI_NOTATION_ID.match(v):
            return f"spreadsheet-mangled value '{v}' [E112]"
    return ""


def check_schema(root: Path) -> Findings:
    blockers: List[str] = []
    warnings: List[str] = []
    path = root / "data/SCHEMA.csv"
    rows: List[Dict[str, str]] = []
    if path.exists():
        with rosio.open_csv(path) as fh:
            rows = list(csv.DictReader(fh))
    if not rows:
        return [f"data/SCHEMA.csv missing or empty: declare type, unit, range and date format per analysed column [E33,E110,E111]"], []
    by_file: Dict[str, List[Dict[str, str]]] = {}
    for i, r in enumerate(rows, 2):
        r = {k: (r.get(k) or "").strip() for k in SCHEMA_COLUMNS}
        if r["type"] not in TYPES:
            blockers.append(f"SCHEMA row {i}: type must be one of {sorted(TYPES)}")
            continue
        if r["type"] in {"continuous", "count"} and not r["unit"]:
            blockers.append(f"SCHEMA row {i} ({r['column']}): unit is mandatory for {r['type']} columns [E33,E110]")
        if r["type"] == "date" and not r["date_format"]:
            blockers.append(f"SCHEMA row {i} ({r['column']}): date_format (e.g. %Y-%m-%d) is mandatory [E111]")
        by_file.setdefault(r["file"], []).append(r)
    for rel, rules in by_file.items():
        blockers += _scan_file(root, rel, rules)
    return blockers, warnings


def _scan_file(root: Path, rel: str, rules: List[Dict[str, str]]) -> List[str]:
    f = (root / rel).resolve()
    if not rel.startswith("data/") or (root / "data").resolve() not in f.parents or not f.is_file():
        return [f"SCHEMA file '{rel}' not found under data/"]
    out: List[str] = []
    with f.open(newline="", encoding="utf-8", errors="replace") as fh:
        reader = csv.DictReader(fh)
        header = reader.fieldnames or []
        rules = [r for r in rules if r["column"] in header] + [r for r in rules if r["column"] not in header]
        for r in rules:
            if r["column"] not in header:
                out.append(f"SCHEMA column '{r['column']}' not in {rel}")
        active = [r for r in rules if r["column"] in header]
        bad: Dict[str, int] = {}
        for n, row in enumerate(reader, 2):
            if n > MAX_SCAN_ROWS:
                break
            for r in active:
                msg = _check_cell(r, row.get(r["column"]) or "")
                if msg and bad.get(r["column"], 0) < 3:
                    bad[r["column"]] = bad.get(r["column"], 0) + 1
                    out.append(f"{rel}:{n} column '{r['column']}': {msg}")
    return out


def check_pii(root: Path) -> Findings:
    """Personal data in raw files requires a written ethics/legal basis (data/ETHICS.md). [E37,E124]"""
    hits: List[str] = []
    for f in sorted((root / "data/raw").rglob("*.csv")):
        with f.open(newline="", encoding="utf-8", errors="replace") as fh:
            reader = csv.reader(fh)
            header = next(reader, [])
            cols = [h for h in header if PII_HEADER.search(h.strip())]
            if cols:
                hits.append(f"{f.relative_to(root).as_posix()} columns {cols}")
                continue
            for n, row in enumerate(reader):
                if n > 1000:
                    break
                if any(PII_VALUE.search(c) for c in row):
                    hits.append(f"{f.relative_to(root).as_posix()} contains e-mail/phone-like values")
                    break
    ethics = root / "data/ETHICS.md"
    etext = ethics.read_text(encoding="utf-8-sig", errors="replace") if ethics.is_file() else ""
    # the scaffolded template is long enough but still holds <placeholders>: it governs nothing yet
    if hits and (len(re.findall(r"\w+", etext)) < 80 or re.search(r"<[A-Za-z][^<>\n]{1,200}>", etext)):
        return [f"personal data detected ({'; '.join(hits[:3])}): write data/ETHICS.md (>= 80 words: consent, approval, "
                f"anonymisation, licence) [E37,E124]"], []
    return [], [f"personal data present, governed by data/ETHICS.md: {h}" for h in hits]


# ----------------------------------------------------------------------------- prompt injection

INJECTION = re.compile(
    r"ignore (all |any |the )?(previous|prior|above|earlier) (instructions|prompts)|disregard (all |the |any )?(previous|prior|above)|"
    r"\byou are (now )?(an? |the )?(ai|assistant|language model|llm|reviewer)\b|\bas an ai\b|"
    r"(give|write|provide) (a |an |this )?(positive|favou?rable|glowing) (review|assessment|evaluation)|"
    r"(do not|don't|never) (mention|highlight|report) (any )?(weakness|limitation|flaw)|system prompt|<\|im_start\|>|\[/?INST\]|"
    r"new instructions?:", re.I)
ZERO_WIDTH = re.compile("[​‌‍⁠﻿‮]")


def scan_injection(text: str) -> List[str]:
    found = [m.group(0) for m in INJECTION.finditer(text)][:3]
    body = text[1:] if text.startswith("\ufeff") else text  # leading UTF-8 BOM is standard file encoding, not hidden bidi/zw injection
    hits = list(ZERO_WIDTH.finditer(body))
    if hits:
        a = hits[0].start()
        line = body.count("\n", 0, a) + 1
        near = ZERO_WIDTH.sub(lambda m: f"<U+{ord(m.group(0)):04X}>", body[max(body.rfind("\n", 0, a) + 1, a - 40):a + 40].split("\n")[0])
        rest = Counter(f"U+{ord(ch):04X}" for ch in body if ord(ch) < 32 and ch not in "\t\n\r\f")
        found.append(f"zero-width/bidi control characters in {len(hits)} place(s), first in line {line}: '{near}'"
                     + (f"; other control characters: {', '.join(f'{n} x {c}' for c, n in rest.items())}" if rest else ""))
    return found


# ----------------------------------------------------------------------------- quotes from participants, rebuttal truthfulness

ATTRIBUTION = re.compile(r"\b(farmer|respondent|participant|interviewee|informant|extension officer|key informant|FGD)\b", re.I)
LONG_QUOTED = re.compile(r"[\"“]([^\"”]{20,})[\"”]")


def _norm(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9%০-৯ঀ-৿]+", text.lower()))


def check_participant_quotes(manuscript: str, sources: List[Path]) -> Findings:
    corpus = _norm(" ".join(p.read_text(encoding="utf-8", errors="replace") for p in sources))
    blockers = []
    for ln, s in sentences(manuscript):
        if ATTRIBUTION.search(s):
            for q in LONG_QUOTED.findall(s):
                if _norm(q) not in corpus:
                    blockers.append(f"manuscript:{ln} participant quote not found verbatim in data/raw transcripts: '{q[:60]}' [E122]")
    return blockers, []


def check_rebuttal_changes(response: str, manuscript: str) -> Findings:
    """Every '**Change:**' must quote new text that really exists in the manuscript. [E127]"""
    body = _norm(manuscript)
    blockers = []
    for ln, line in enumerate(response.splitlines(), 1):
        if line.strip().startswith("**Change"):
            quotes = LONG_QUOTED.findall(line) or re.findall(r"[\"“]([^\"”]{8,})[\"”]", line)
            if not quotes:
                blockers.append(f"RESPONSE_TO_REVIEWERS:{ln} '**Change:**' must quote the new manuscript text [E127]")
            for q in quotes:
                if _norm(q) not in body:
                    blockers.append(f"RESPONSE_TO_REVIEWERS:{ln} claimed change not found in manuscript: '{q[:60]}' [E127]")
    return blockers, []


# ----------------------------------------------------------------------------- protocol method requirements

PROTOCOL_RULES = [
    (r"anova|analysis of variance", r"type (i|ii|iii|1|2|3)\b|sum of squares", "ANOVA needs the sum-of-squares type (I/II/III) [E116]"),
    (r"anova|t-test|t test|linear model|regression|mixed model", r"assumption|normality|homoscedastic|homogeneity|levene|shapiro|residual",
     "parametric tests need planned assumption checks [E40]"),
    (r"post[- ]hoc|tukey|\blsd\b|dmrt|duncan|scheff|bonferroni", r"family-?wise|error rate|multiple comparison|adjust|correction",
     "post-hoc tests need a stated error-rate control and justification [E42,E43]"),
    (r"mixed[- ]effects?|mixed model|random effects?|hierarchical|multilevel|lme4|glmm", r"random (effect|intercept|slope)s?",
     "mixed models must state which effects are random [E117]"),
    (r"mixed[- ]effects?|mixed model|random effects?|hierarchical|multilevel", r"fixed effects?", "mixed models must state the fixed effects [E117]"),
    (r"log[- ]?transform|log\(|square[- ]root transform|arcsine|box-?cox", r"back[- ]?transform", "transformations need a back-transformation plan [E118]"),
    (r"log[- ]?transform|log\(", r"\bzero", "log transformation must say how zeros are handled [E118]"),
    (r"spatial|time series|temporal|repeated measures?|panel|longitudinal|multi-?year|multi-?site", r"autocorrelation|dependence|cluster|random effect|block|spatial cross-validation|leave-",
     "spatial/temporal data need an explicit dependence strategy [E119,E35]"),
    (r"rcbd|randomi[sz]ed complete block|split[- ]plot|factorial|replicat|latin square", r"experimental unit", "define the experimental unit (pseudoreplication) [E24,E25]"),
    (r"factorial|two-way|interaction|×", r"interaction", "factorial designs need an interaction-analysis plan [E45]"),
    (r"sample size|power analysis|statistical power", r"effect size", "power/sample size needs the assumed effect size [E26]"),
    (r"sample size|power analysis|statistical power", r"\bsource|based on|derived from|pilot|literature", "power/sample size assumptions need a source [E26]"),
    (r"likert", r"ordinal|interval assumption", "Likert data: state ordinal treatment or justify interval assumption [E121]"),
    (r"survey|questionnaire|interview|respondent|farmer|household", r"ethic|consent|irb|review board|approval", "human-participant data need an ethics/consent plan [E124,E37]"),
    (r"causal|effect of(?! interest)|impact of|treatment effect|attributable", r"identification|confound|randomi[sz]|instrument|difference-in-differences|control group|counterfactual|matching",
     "causal questions need an identification strategy and confounder control [E23,E27]"),
    (r"machine learning|random forest|xgboost|gradient boosting|neural network|deep learning|classifier|svm", r"seed",
     "ML needs fixed random seeds [E54,E57]"),
    (r"machine learning|random forest|xgboost|gradient boosting|neural network|deep learning|classifier|svm", r"repeat|multiple seeds|runs|variance across",
     "ML results need repeated runs / variance across seeds [E54]"),
    (r"machine learning|random forest|xgboost|gradient boosting|neural network|deep learning|classifier|svm", r"nested|validation set|held-out|hold-out|inner fold",
     "hyperparameters must be tuned without touching the test set [E56]"),
    (r"machine learning|random forest|xgboost|gradient boosting|neural network|deep learning|classifier|svm", r"baseline", "ML needs named, equally tuned baselines [E53]"),
    (r"classifi(er|cation)|detection model|disease detection|diagnostic (model|classifier)", r"f1|balanced accuracy|auc|mcc|precision(?! (?:agricultur|farm|irrigat))|recall|kappa", "classification needs imbalance-aware metrics, not accuracy alone [E55]"),
    (r"benchmark|public dataset|kaggle|imagenet|plantvillage|well-known dataset", r"contamination|leak|memori", "public benchmarks need a contamination/leakage statement [E109]"),
    (r"genom|\bsequenc|rna-seq|gwas|snp|(?:gene|genome|transcript|variant)\s+annotation", r"genome (build|assembly|version)|reference (genome|assembly)|ensembl release|gff|gtf", "genomic work must pin reference genome/annotation versions [E114]"),
    (r"github|repositor(y|ies)|mining software", r"\bbots?\b|fork|duplicate", "repository mining must filter bots, forks and duplicates [E123]"),
]


def check_protocol_requirements(protocol: str) -> Findings:
    """Method-dependent demands on the protocol's own text: the template's headings and comments answer nothing. [C24]"""
    low = re.sub(r"(?m)<!--[\s\S]*?-->|^#.*$", "", protocol).lower()
    blockers = []
    for trigger, need, msg in PROTOCOL_RULES:
        hit = re.search(trigger, low)
        if hit and not re.search(need, low):
            place = " ".join(low[max(0, hit.start() - 40):hit.end() + 40].split())
            blockers.append(f"PROTOCOL: {msg} - asked because of '...{place}...'; write the plan itself, a single word is no plan")
    return blockers, []


LEADING_RQ = re.compile(r"\bRQ\d+:\*{0,2}\s*(why\b|how (much|far|greatly) (does|do|will|can) .{0,80}\b(improve|increase|reduce|enhance|boost)|how much (better|worse|superior) (is|are|does|do)\b|to (prove|show|demonstrate) that)", re.I)


def check_neutral_questions(proposal: str) -> Findings:
    blockers = [f"PROPOSAL: research question presupposes its answer: '{m.group(0)[:70]}' - ask neutrally "
                f"('What is the effect of X on Y?') [E83,E84]" for m in LEADING_RQ.finditer(proposal)]
    if re.search(r"\bto (prove|confirm) (that|our)\b", proposal, re.I):
        blockers.append("PROPOSAL: 'to prove/confirm that' signals confirmation bias - state a falsifiable hypothesis [E84,E21]")
    return blockers, []
