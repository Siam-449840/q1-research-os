"""Manuscript architecture (v3.2): what a journal receives, as separate, readable, honest files. [C114-C119]

Lessons from the p2 pilot (2026-12-05): a 9,500-word main text with a 23,000-word supplement that carried per-run
dumps, no study flowchart, scope words ("irrigated", "pinned") that drifted between the abstract, highlights and
cover letter, protocol codes in figures, and an AI declaration a reader could take as "the AI wrote the paper".

Rules here preserve information. There is no word cap: a long paragraph is allowed when it carries one idea.
Each function takes text (testable without a project); the stage checks in rosstages read the files.
"""
from __future__ import annotations

import hashlib
import html
import itertools
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

import rosio

Findings = Tuple[List[str], List[str]]

# ----------------------------------------------------------------------------- C114 repetition

SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z(])")
MIN_REPEAT_WORDS = 12


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9 ]+", "", re.sub(r"\s+", " ", s.lower())).strip()


def check_repetition(name: str, prose: str) -> Findings:
    """The same sentence twice in the main text adds length, not information. [C114]"""
    seen: Dict[str, int] = {}
    warnings: List[str] = []
    for para_no, para in enumerate(re.split(r"\n\s*\n", prose), 1):
        for sent in SENTENCE_SPLIT.split(para.replace("\n", " ")):
            key = _norm(sent)
            if len(key.split()) < MIN_REPEAT_WORDS:
                continue
            if key in seen:
                warnings.append(f"{name}: paragraph {para_no} repeats a sentence of paragraph {seen[key]} "
                                f"('{sent.strip()[:70]}...'): keep it once and point to it [C114]")
            else:
                seen[key] = para_no
    return [], warnings


# ----------------------------------------------------------------------------- C119 internal-ID key

CODE_ID = re.compile(r"(?<![\w./-])(A\d{1,2}|S\d{2}|NC\d|NC-[A-Z]+|PC-[A-Z]+|Deviation \d+)(?![\w-])")
REFERENCE_CONTEXT = re.compile(r"(Fig(ure)?s?\.?|Tables?|Eq\.?|Section|Appendix|Supplementary|Movies?|Data)\s*"
                               r"((S?\d+[a-z]?)\s*(,|and|–|-|to)\s*)*$", re.I)


def codes_in(prose: str) -> List[str]:
    """Codes a reader cannot decode, skipping references such as 'Table S10' or 'Figs. S3 and S14'."""
    return [m.group(0) for m in CODE_ID.finditer(prose)
            if not REFERENCE_CONTEXT.search(prose[max(0, m.start() - 40):m.start()])]


TABLE_FIRST_CELL = re.compile(r"^\s*\|\s*`?([^|`]+?)`?\s*\|", re.M)


def id_key(supplement_texts: Iterable[str]) -> set:
    """IDs that a supplement table explains: the first cell of any table row."""
    key = set()
    for text in supplement_texts:
        for m in TABLE_FIRST_CELL.finditer(text):
            key.update(CODE_ID.findall(m.group(1)))
    return key


def defined_at_first_use(prose: str, code: str) -> bool:
    """'the pinned-input scenario (S01)' or 'S01 (pinned inputs)' at the first occurrence."""
    m = re.search(rf"(?<![\w./-]){re.escape(code)}(?![\w-])", prose)
    if not m:
        return True
    before, after = prose[max(0, m.start() - 60):m.start()], prose[m.end():m.end() + 40]
    named_before = re.search(r"[A-Za-z]{3,}[^()]*\(\s*$", before) and after.lstrip().startswith(")")
    named_after = re.match(r"\s*\(\s*[A-Za-z][a-z]{2,}", after)
    return bool(named_before or named_after)


def check_id_key(name: str, prose: str, key: set) -> Findings:
    """A code left in the main text is defined where it first appears or listed in the supplement's key. [C119]"""
    undefined = sorted({c for c in codes_in(prose) if c not in key and not defined_at_first_use(prose, c)})
    if not undefined:
        return [], []
    return [f"{name}: code(s) {', '.join(undefined[:10])} are neither defined at first use ('plain name (S01)') nor "
            f"listed in a name-to-code table in the supplement: replace them with plain words or add the key [C119]"], []


# ----------------------------------------------------------------------------- figure words (SVG)

def svg_text(path: Path) -> Optional[str]:
    """Words drawn in an SVG figure (stdlib XML); None when it cannot be parsed."""
    try:
        tree = ET.parse(str(path))
    except (ET.ParseError, OSError):
        return None
    parts = [t.strip() for el in tree.iter() if el.tag.split("}")[-1] in {"text", "tspan", "title"}
             for t in [el.text or ""] if t.strip()]
    return "\n".join(parts)


# ----------------------------------------------------------------------------- C115 scope consistency

SCOPE_GROUPS: Sequence[Tuple[str, ...]] = (
    ("irrigated", "rainfed"),
    ("pinned input", "default input", "pinned version", "default setting"),
    ("in-sample", "out-of-sample"),
    ("simulated", "observed"),
)


def scope_groups(custom: str = "") -> List[Tuple[str, ...]]:
    """Default qualifier groups plus project lines 'term | term' from submission/SCOPE_TERMS.txt."""
    out = [tuple(g) for g in SCOPE_GROUPS]
    for line in custom.splitlines():
        terms = tuple(t.strip().lower() for t in line.split("|") if t.strip() and not line.lstrip().startswith("#"))
        if terms:
            out.append(terms)
    return out


def _has(term: str, text: str) -> bool:
    return bool(re.search(rf"\b{re.escape(term)}s?\b", text, re.I))


def check_scope(abstract: str, others: Dict[str, str], groups: List[Tuple[str, ...]]) -> Findings:
    """Scope words agree across Abstract, Highlights, graphical abstract and cover letter. A qualifier the abstract
    never uses must not appear in the other files (scope drift); one the abstract uses should reach them. [C115]"""
    blockers: List[str] = []
    warnings: List[str] = []
    if not abstract.strip():
        return blockers, warnings
    for group in groups:
        for term in group:
            in_abs = _has(term, abstract)
            for name, text in others.items():
                if not text.strip():
                    continue
                if _has(term, text) and not in_abs:
                    blockers.append(f"{name} says '{term}' but the Abstract never does: the claim's scope differs "
                                    f"between files. Make them say the same thing [C115]")
            if in_abs:
                missing = [n for n, t in others.items() if t.strip() and not _has(term, t)
                           and any(_has(x, t) for x in group if x != term)]
                for n in missing:
                    blockers.append(f"{n} names another qualifier of '{term}' but not '{term}' itself, which the "
                                    f"Abstract uses: the scope reads differently there [C115]")
    return blockers, warnings


def split_abstract(manuscript: str) -> Tuple[str, str]:
    """(abstract, everything after it). A structured abstract keeps its sub-headings."""
    m = re.search(r"^(#{1,3})\s*abstract\b.*$", manuscript, re.I | re.M)
    if not m:
        return "", manuscript
    rest = manuscript[m.end():]
    nxt = re.search(rf"^#{{1,{len(m.group(1))}}}\s+\S", rest, re.M)
    return (rest[: nxt.start()], rest[nxt.start():]) if nxt else (rest, "")


def abstract_of(manuscript: str) -> str:
    return split_abstract(manuscript)[0]


def sections_about(text: str, pattern: str) -> List[Tuple[str, str]]:
    """(heading, body with its subsections) of every section whose heading matches; a matching subsection counts once."""
    heads = list(re.finditer(r"^(#{1,6})\s+(.+?)\s*$", text, re.M))
    out, end = [], 0
    for i, m in enumerate(heads):
        if m.start() < end or not re.search(pattern, m.group(2), re.I):
            continue
        end = next((h.start() for h in heads[i + 1:] if len(h.group(1)) <= len(m.group(1))), len(text))
        out.append((m.group(2), text[m.end():end]))
    return out


# ----------------------------------------------------------------------------- C116 study flowchart before Methods

FLOW_WORDS = re.compile(r"flow ?chart|workflow|study design|study overview|overview of the study|methodology overview", re.I)
IMAGE = re.compile(r"!\[(?P<alt>[^\]]*)\]\((?P<src>[^)\s]+)")
# "Methods", "2. Materials and Methods", "Data and methods", "Methodology", "Methods and data"
METHODS_HEAD = re.compile(r"^#{1,3}\s*(\d+\.?\s*)?([\w ,]{1,40}(?:and|&)\s+)?(?:methods?|methodology)\b.*$", re.I | re.M)
MAX_FLOW_WORDS = 90


def check_flowchart(name: str, manuscript: str, figure_words: Optional[str] = None) -> Findings:
    """A low-text study flowchart (inputs, design and controls, analysis, verification, outputs) sits right
    before Methods or opens it, so a reviewer sees the whole study in 30 seconds. [C116]"""
    blockers: List[str] = []
    warnings: List[str] = []
    methods = METHODS_HEAD.search(manuscript)
    flows = [m for m in IMAGE.finditer(manuscript) if FLOW_WORDS.search(m.group("alt")) or re.search(r"flow", m.group("src"), re.I)]
    hint = "generate one with `rosctl flowchart` (edit manuscript/flowchart.json first) and place it there"
    if not methods:
        blockers.append(f"{name}: no Methods heading found, so the study flowchart cannot be placed [C116]")
        return blockers, warnings
    if not flows:
        blockers.append(f"{name}: no study flowchart figure before or at the start of Methods: {hint} [C116]")
        return blockers, warnings
    first = flows[0]
    after_methods = manuscript[methods.end():]
    next_head = re.search(r"^#{1,3}\s+\S", after_methods, re.M)
    methods_intro_end = methods.end() + (next_head.start() if next_head else len(after_methods))
    other_figs_before = [m for m in IMAGE.finditer(manuscript[methods.end():first.start()])] if first.start() > methods.end() else []
    if first.start() > methods_intro_end or other_figs_before:
        blockers.append(f"{name}: the study flowchart appears late; put it immediately before Methods or as the "
                        f"first figure of Methods [C116]")
    if not re.search(r"\.(svg|pdf)$", first.group("src"), re.I):
        warnings.append(f"{name}: the flowchart is {first.group('src')}; give the journal a vector file (SVG or PDF) [C116]")
    if figure_words is not None:
        n = len(re.findall(r"[A-Za-z0-9][\w'-]*", figure_words))
        if n > MAX_FLOW_WORDS:
            warnings.append(f"{name}: the flowchart carries {n} words (> {MAX_FLOW_WORDS}); use short labels, "
                            f"keep detail in Methods [C116]")
    return blockers, warnings


FLOW_STAGES = ("Inputs", "Design and controls", "Analysis", "Verification", "Outputs")


def flowchart_svg(spec: dict) -> str:
    """A clean left-to-right study flowchart from {"title": str, "lanes": [{"label": str, "items": [str]}]}."""
    lanes = spec.get("lanes") or []
    if not 2 <= len(lanes) <= 7:
        raise ValueError("the flowchart needs 2 to 7 lanes")
    w, gap, pad, line_h = 190, 46, 24, 18
    rows = max(len(l.get("items", [])) for l in lanes)
    box_h = 56 + max(rows, 1) * line_h + 16
    width = pad * 2 + len(lanes) * w + (len(lanes) - 1) * gap
    title = str(spec.get("title", "")).strip()
    top = pad + (34 if title else 0)
    height = top + box_h + pad
    width_mm = float(spec.get("width_mm") or 190)
    height_mm = round(width_mm * height / width, 2)
    esc = lambda s: html.escape(str(s), quote=True)  # noqa: E731
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width_mm:g}mm" height="{height_mm:g}mm" '
           f'font-family="Helvetica, Arial, sans-serif">',
           '<defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto">'
           '<path d="M0,0 L10,5 L0,10 z" fill="#444444"/></marker></defs>',
           f'<rect width="{width}" height="{height}" fill="#ffffff"/>']
    if title:
        out.append(f'<text x="{width / 2}" y="{pad + 18}" text-anchor="middle" font-size="17" font-weight="700" '
                   f'fill="#111111">{esc(title)}</text>')
    # Okabe-Ito & Tol colour-blind-safe hues rendered as light tints via fill-opacity so rosfig C92 passes
    fills = FLOW_FILLS
    for i, lane in enumerate(lanes):
        x = pad + i * (w + gap)
        out.append(f'<rect x="{x}" y="{top}" width="{w}" height="{box_h}" rx="12" fill="{fills[i % len(fills)]}" '
                   f'fill-opacity="0.18" stroke="#888888" stroke-width="1.2"/>')
        out.append(f'<text x="{x + w / 2}" y="{top + 30}" text-anchor="middle" font-size="14" font-weight="700" '
                   f'fill="#222222">{esc(lane.get("label", ""))}</text>')
        for j, item in enumerate(lane.get("items", [])):
            out.append(f'<text x="{x + 14}" y="{top + 58 + j * line_h}" font-size="12" fill="#333333">'
                       f'• {esc(str(item)[:30])}</text>')
        if i < len(lanes) - 1:
            y = top + box_h / 2
            out.append(f'<line x1="{x + w + 4}" y1="{y}" x2="{x + w + gap - 4}" y2="{y}" stroke="#444444" '
                       f'stroke-width="2" marker-end="url(#arr)"/>')
    out.append("</svg>")
    return "\n".join(out) + "\n"


def default_flow_spec() -> dict:
    return {"title": "Study overview",
            "lanes": [{"label": s, "items": ["<short label>"]} for s in FLOW_STAGES]}


FLOW_FILLS = ("#56b4e9", "#009e73", "#e69f00", "#cc79a7", "#88ccee", "#44aa99", "#ddcc77")


def load_flow_spec(path: Path) -> dict:
    spec = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(spec, dict):
        raise ValueError(f"{path.name}: flowchart spec must be a JSON object")
    lanes = spec.get("lanes")
    if not isinstance(lanes, list) or not 2 <= len(lanes) <= 7:
        raise ValueError(f"{path.name}: the flowchart needs 2 to 7 lanes")
    for lane in lanes:
        if not isinstance(lane, dict) or not isinstance(lane.get("items", []), list):
            raise ValueError(f"{path.name}: each lane must be an object with an 'items' list")
        if any("<" in str(x) for x in [lane.get("label", ""), *lane.get("items", [])]):
            raise ValueError(f"{path.name}: replace the <placeholders> with your study's own short labels first")
    if "width_mm" in spec and spec["width_mm"] is not None:
        try:
            wmm = float(spec["width_mm"])
        except (TypeError, ValueError) as exc:
            raise ValueError(f"{path.name}: width_mm must be a positive number") from exc
        if not (wmm > 0 and wmm < 1000):
            raise ValueError(f"{path.name}: width_mm must be between 0 and 1000")
    return spec


# ----------------------------------------------------------------------------- C117 AI declaration

SELF_SABOTAGE = re.compile(
    r"\b(written|authored|generated|produced|drafted|created|conducted|completed)\s+(entirely|wholly|fully|completely|solely|exclusively|mostly|largely|autonomously|end-to-end)"
    r"\s+(by|with|using)\s+(an?\s+)?(AI|artificial intelligence|LLMs?|large language models?|ChatGPT|Claude|Gemini|Codex|"
    r"GPT-?\d*|the (AI )?(model|assistant|agent))\b"
    r"|\b(AI|ChatGPT|Claude|Gemini|Codex|the (AI )?(model|assistant|agent))\s+(wrote|drafted|authored|generated|conducted)\s+"
    r"(the |this )?(entire |whole |full )?(manuscript|paper|article|script|study|text|research)\b"
    r"|\bdrafted the (entire|whole|full) (manuscript|paper|article)\b"
    r"|\b(the |this )?(entire|whole|full) (manuscript|paper|article|text) was (written|drafted|generated|produced) by\b"
    r"|\b(?:autonomous\s+AI\s+(?:paper|manuscript|study)|without\s+human\s+(?:involvement|oversight|review|revision)|"
    r"the\s+(?:researcher|author)s?\s+did\s+nothing|co-?authored\s+by\s+(?:an?\s+)?(?:AI|ChatGPT|Claude|Gemini|Codex|LLM))\b",
    re.I)


def check_declaration_wording(name: str, text: str) -> Findings:
    """An AI declaration states what tools helped with, never that the AI wrote the work: the author conceived,
    directed, verified and revised it (H28). [C117]"""
    blockers = []
    for ln, line in enumerate(text.splitlines(), 1):
        m = SELF_SABOTAGE.search(line)
        if m:
            blockers.append(f"{name}:{ln} '{m.group(0)}' misstates authorship: the researcher says which tasks a tool "
                            f"assisted with [C117]")
    return blockers, []


PUBLISHERS = (("elsevier", r"elsevier|cell press|the lancet"), ("springer", r"springer|nature portfolio|\bnature\b|bmc\b"),
              ("ieee", r"\bieee\b"), ("plos", r"\bplos\b"), ("wiley", r"\bwiley\b"), ("taylor", r"taylor\s*&?\s*(and )?francis"),
              ("mdpi", r"\bmdpi\b"), ("frontiers", r"\bfrontiers\b"))

PLACEMENT = {
    "elsevier": ("Declaration of generative AI and AI-assisted technologies in the manuscript preparation process",
                 "a separate section before the references"),
    "springer": ("Use of large language models", "the Methods section (or a suitable alternative part of the manuscript)"),
    "ieee": ("Acknowledgment", "the acknowledgments section, naming the AI system and the sections it assisted with"),
    "plos": ("Use of AI tools", "the Methods section and/or the acknowledgments"),
    "wiley": ("Use of AI tools", "the Methods or acknowledgments section"),
    "taylor": ("Use of generative AI", "the Methods or acknowledgments section (note: Taylor & Francis prohibits AI-generated first drafts)"),
    "mdpi": ("Use of generative AI", "both the Acknowledgments section (tool names/versions) and Materials and Methods (how tools were used)"),
    "frontiers": ("Generative AI statement", "the Generative AI statement section"),
    "generic": ("Declaration of generative AI use", "the section the journal's guide for authors names"),
}

def detect_publisher(profile: str) -> str:
    low = profile.lower()
    return next((key for key, pat in PUBLISHERS if re.search(pat, low)), "generic")


# ----------------------------------------------------------------------------- C118 separated submission files

PACK = ("submission/TITLE_PAGE.md", "submission/HIGHLIGHTS.md", "submission/COVER_LETTER.md",
        "submission/REPORTING_CHECKLIST.md", "submission/HUMAN_SUBMISSION_PLAYBOOK.md")
MAX_SUPPLEMENT_TABLE_ROWS = 60
MAX_MAIN_APPENDIX_WORDS = 1500
INTERNAL_PREVIEW = re.compile(r"combined|merged|all[_-]?in[_-]?one|full[_-]?build|preview", re.I)


def table_blocks(text: str) -> List[Tuple[int, int]]:
    """(first line, data rows) of each markdown table."""
    out, start, rows = [], 0, 0
    for ln, line in enumerate(text.splitlines() + [""], 1):
        if line.lstrip().startswith("|"):
            if not rows:
                start = ln
            rows += 1
        elif rows:
            out.append((start, max(rows - 2, 0)))
            rows = 0
    return out


def check_separation(root: Path, main_rel: Optional[str], supplements: List[str]) -> Findings:
    """The journal receives separate parts: main manuscript, compact supplement, figure files (vector + PNG), the
    submission pack and the replication archive. Bulk per-run tables go to the archive, not the supplement. [C118]"""
    blockers: List[str] = []
    warnings: List[str] = []
    if not main_rel:
        blockers.append("manuscript/manuscript.md (the main manuscript) is missing [C118]")
    else:
        text = (root / main_rel).read_text(encoding="utf-8", errors="replace")
        m = re.search(r"^#{1,3}\s*(appendix|supplementary (material|information))\b.*$", text, re.I | re.M)
        if m:
            tail = re.split(r"^#{1,3}\s*references\b", text[m.end():], flags=re.I | re.M)[0]
            if len(tail.split()) > MAX_MAIN_APPENDIX_WORDS:
                blockers.append(f"{main_rel}: an appendix of about {len(tail.split())} words is inside the main "
                                f"manuscript: move it to manuscript/supplementary_material.md [C118]")
    for rel in PACK:
        if not (root / rel).is_file():
            blockers.append(f"{rel} is missing: the submission pack has separate files [C118]")
    for rel in supplements:
        text = (root / rel).read_text(encoding="utf-8", errors="replace")
        for ln, rows in table_blocks(text):
            if rows > MAX_SUPPLEMENT_TABLE_ROWS:
                blockers.append(f"{rel}:{ln} table of {rows} rows: per-run or raw tables belong in the replication "
                                f"archive (Zenodo); keep a summary table and a pointer here [C118]")
    figs = root / "manuscript/figures"
    stems: Dict[str, set] = {}
    for p in figs.glob("Figure_*.*") if figs.is_dir() else []:
        stems.setdefault(p.stem, set()).add(p.suffix.lower())
    for stem, suffixes in sorted(stems.items()):
        if not suffixes & {".pdf", ".svg", ".eps"}:
            warnings.append(f"manuscript/figures/{stem}: no vector file (PDF/SVG) for upload [C118]")
        if not suffixes & {".png", ".tif", ".tiff", ".jpg"}:
            warnings.append(f"manuscript/figures/{stem}: no high-resolution PNG/TIFF for upload [C118]")
    out = root / "submission/out"
    for p in out.rglob("*") if out.is_dir() else []:
        if p.is_file() and INTERNAL_PREVIEW.search(p.stem) and "internal" not in p.stem.lower():
            warnings.append(f"submission/out/{p.relative_to(out).as_posix()}: a combined build must be named INTERNAL_... so it "
                            f"is never uploaded as the manuscript [C118]")
    return blockers, warnings


# ----------------------------------------------------------------------------- C144 argument map

MAP_STEPS = ("Gap", "Question", "Method", "Result", "Meaning", "Limit")
MAP_ID = re.compile(r"\b(?:RQ|H)\d+\b")
MAP_ITEM = re.compile(r"(?m)^\s*[-*]\s+")
MAP_STEP = re.compile(rf"({'|'.join(MAP_STEPS)})s?\s*:\s*(.*)$", re.I | re.S)
MIN_CLAIM_WORDS = 4
MAX_CONTRIBUTIONS = 5


def map_ids(protocol: str) -> List[str]:
    """RQ1, RQ2 ..., H1, H2 ... as the frozen protocol names them."""
    return sorted(set(MAP_ID.findall(protocol)), key=lambda i: (i[0] != "R", int(re.sub(r"\D", "", i))))


def read_map(text: str) -> Tuple[List[dict], List[Tuple[str, str]]]:
    """(chains, contributions): a chain is {"title", "ids", "steps": [(step, claim, [evidence])], "loose": [item]}; a
    contribution is (what the paper adds, the Results part that shows it)."""
    text = re.sub(r"<!--.*?-->|^#\s[^\n]*", "", text, flags=re.S | re.M)
    chains, gives = [], []
    for title, body in sections_about(text, r"\b(?:RQ|H)\d+\b|contribution"):
        items = [" ".join(i.replace("**", "").split()) for i in MAP_ITEM.split(body)[1:]]
        if not MAP_ID.search(title):
            for item in items:
                claim, _, part = item.partition("Results part:")
                gives.append((claim.strip(" |.;"), part.strip(" .`")))
            continue
        chain = {"title": title, "ids": MAP_ID.findall(title), "steps": [], "loose": []}
        for item in items:
            m = MAP_STEP.match(item)
            if not m:
                chain["loose"].append(item)
                continue
            claim, _, proof = m.group(2).partition("Evidence:")
            chain["steps"].append((m.group(1).capitalize(), claim.strip(" |"),
                                   [t.strip(" `").rstrip(".` ") for t in re.split(r"[;,]\s", proof + " ") if t.strip(" `.")]))
        chains.append(chain)
    return chains, gives


def map_form(protocol: str) -> str:
    """The empty form, one chain per hypothesis of the protocol (its research question in the same heading)."""
    ids = map_ids(protocol)
    rqs, hyps = [i for i in ids if i[0] == "R"], [i for i in ids if i[0] == "H"]
    pairs = [", ".join(filter(None, p)) for p in itertools.zip_longest(rqs, hyps)] or ["H1"]
    out = ["# Argument map", "",
           "<!-- Fill this in BEFORE writing the paper. It is a working file: it is never part of the paper or the package.",
           "One claim per line. Every line ends with `Evidence:` and one or more pointers, separated by `;`:",
           "  @citekey (in refs/refs.bib) | a number_id of ledgers/NUMBER_PROVENANCE.csv | a project file, e.g. results/x.json",
           "Gap needs a @citekey. Result needs a number_id or a results/ file. The manuscript is never its own evidence.",
           "Add lines with the same label when a step has two claims. Move an RQ to the heading where it belongs.",
           "Check it with `rosctl check argument-map`. -->", ""]
    hints = {"Gap": "<what earlier work leaves open> Evidence: <@citekey>",
             "Question": "<what this study asks> Evidence: protocol/PROTOCOL.md",
             "Method": "<how the question is tested> Evidence: protocol/PROTOCOL.md",
             "Result": "<what was found, with its uncertainty> Evidence: <number_id or results file>",
             "Meaning": "<what a reader may conclude, and no more> Evidence: <number_id, file or @citekey>",
             "Limit": "<what this result cannot show, and why> Evidence: <file or @citekey>"}
    for title in pairs:
        out += [f"## {title}", "", *(f"- {step}: {hints[step]}" for step in MAP_STEPS), ""]
    return "\n".join(out + ["## Contributions", "", "<!-- One to five, as the last paragraph of the Introduction states "
                            "them; each names the heading under Results that shows it. -->",
                            "- <what this paper adds> Results part: <heading under Results>", ""])


def heading_names(heading: str) -> set:
    """Ways to point to '3.1 Transfer error': the whole heading, its words, its number."""
    m = re.match(r"\s*((?:\d+\.?)*)\s*(.*)$", heading)
    return {_norm(x) for x in (heading, m.group(2), m.group(1).rstrip("."))} - {""}


# ----------------------------------------------------------------------------- C145 abstract and last paragraph

SAYS_QUESTION = re.compile(r"\?|\b(?:whether|aims?|aimed|objectives?|questions?|hypothes\w+|how (?:much|far|well|many|often)|"
                           r"to (?:test|determine|assess|quantify|evaluate|compare|estimate|examine|measure|identify)|"
                           r"(?:tests?|tested|asks?|asked|examines?|examined|investigates?|investigated|compares?|compared))\b", re.I)
SAYS_UNCERTAINTY = re.compile(r"±|\b(?:CI|CrI|SE|SD|SEM|IQR|intervals?|standard (?:errors?|deviations?)|uncertain\w*|range[ds]?)\b|"
                              r"\bp\s*[<>=≤≥]", re.I)
SAYS_LIMIT = re.compile(r"\b(?:limit\w*|caveats?|cannot|could not|only|restricted|confined|not (?:show|establish|test|prove|"
                        r"generali[sz]\w*|extend|mean|imply)|no (?:claim|evidence)|(?:un|not )(?:tested|known|clear))\b", re.I)
ROADMAP = re.compile(r"\b(?:rest|remainder|structure) of (?:this|the) (?:paper|article|study|work)\b|"
                     r"\b(?:paper|article|study) is (?:organi[sz]ed|structured)\b", re.I)
MIN_LAST_PARAGRAPH_WORDS = 30


def last_intro_paragraph(manuscript: str) -> str:
    """The Introduction's closing paragraph, with the list of contributions that belongs to it. Figures, tables and an
    outline of the sections are not that paragraph."""
    found = sections_about(split_abstract(manuscript)[1], r"\bintroduction\b")
    blocks = [b.strip() for b in re.split(r"\n\s*\n", found[0][1] if found else "")]
    blocks = [b for b in blocks if b and not re.match(r"[#|!>]", b) and not ROADMAP.search(b)]
    out: List[str] = []
    while blocks:
        out.insert(0, blocks.pop())
        if not re.match(r"(?:[-*]|\d+[.)])\s", out[0]):
            break
    return "\n\n".join(out)


def check_abstract_content(name: str, abstract: str, paragraph: str) -> Findings:
    """What only a reader can judge is a warning: does the abstract ask, give uncertainty and admit a limit? [C145]"""
    warnings = []
    if re.search(r"[\u0980-\u09ff]", abstract):  # these words are English; the cold reader judges a Bangla abstract
        return [], []
    if not SAYS_QUESTION.search(abstract):
        warnings.append(f"{name}: the abstract does not seem to say what the study asks [C145]")
    if re.search(r"\d\.\d|\d\s?%", abstract) and not SAYS_UNCERTAINTY.search(abstract):
        warnings.append(f"{name}: the abstract gives a result without its uncertainty (interval, error or p-value) [C145]")
    if not SAYS_LIMIT.search(abstract):
        warnings.append(f"{name}: the abstract names no main limitation [C145]")
    n = len(re.findall(r"\w+", paragraph))
    if n < MIN_LAST_PARAGRAPH_WORDS:
        warnings.append(f"{name}: the last paragraph of the Introduction has {n} words: it should give the gap, the question, "
                        f"what this study did and its few contributions [C145]")
    return [], warnings


# ----------------------------------------------------------------------------- C119 abbreviations

ABBREVIATION = re.compile(r"(?<![\w./-])[A-Z]{2,6}s?(?![\w-])")
KNOWN_SHORT = {"DNA", "RNA", "USA", "US", "UK", "EU", "UN", "CPU", "GPU", "RAM", "API", "URL", "PDF", "CSV", "JSON", "SQL", "GPS",
               "CI", "SD", "SE", "SEM", "AM", "PM", "UTC", "DOI", "ID", "OK", "NOT", "AND", "OR"}


def check_abbreviations(name: str, prose: str) -> Findings:
    """An abbreviation used more than once is written out where it first appears; a reader's judgement, so a warning. [C119]"""
    text = "\n".join(ln for ln in split_abstract(prose)[1].splitlines() if not ln.lstrip().startswith(("#", "|", "!")))
    text = re.sub(r"\[[^\]\n]*@[^\]\n]*\]", " ", text)
    first: Dict[str, List[str]] = {}
    for m in ABBREVIATION.finditer(text):
        first.setdefault(m.group(0).rstrip("s"), []).append(m.group(0))
    loose = [short for short, uses in first.items() if len(uses) > 1 and short not in KNOWN_SHORT
             and not re.fullmatch(r"[IVXLC]+", short) and not defined_at_first_use(text, uses[0])]
    return [], ([f"{name}: {', '.join(loose[:8])}: write the words out where the abbreviation first appears after the "
                 f"abstract, 'root mean square error (RMSE)' [C119]"] if loose else [])


# ----------------------------------------------------------------------------- C146 cold reader

COLD_QUESTIONS = ("Problem", "Why it matters", "What was done", "What was found, with which numbers", "What is not claimed")
NOT_STATED = "NOT STATED"
COLD_PROMPT = f"""You are a reader who has never seen this study. Below are its title, its abstract and the last paragraph of
its Introduction. Use nothing else: open no file, search nothing, and do not guess from what you know of the field.

Answer in this exact form, each answer one to four full sentences in your own words:

""" + "\n".join(f"## {i}. {q}\n<answer>\n" for i, q in enumerate(COLD_QUESTIONS, 1)) + f"""
Rules:
- Under 4, give the main numbers exactly as the text gives them, with what they measure and their uncertainty if it is there.
- Under 5, give the limit the text itself sets: what it says it does not show, or where its result does not apply.
- When the text does not let you answer a question at all, begin that answer with {NOT_STATED}: and say what is missing. That \
is useful; a guess is not. When it does answer, give the answer only and add no list of further questions.
- Your final answer is only these five parts.

---

"""


def cold_text(manuscript: str) -> Tuple[str, List[str]]:
    """(what the cold reader sees, parts that are missing)."""
    clean = re.sub(r"<!--.*?-->|\[Source:[^\]]*\]", "", manuscript, flags=re.S)
    title = re.search(r"^#\s+(.+)$", clean, re.M)
    abstract = "\n".join(ln for ln in abstract_of(clean).splitlines() if not re.match(r"\W*keywords?\b", ln, re.I)).strip()
    parts = {"title": title.group(1).strip() if title else "", "abstract": abstract,
             "last paragraph of the Introduction": last_intro_paragraph(clean)}
    return (f"Title: {parts['title']}\n\nAbstract:\n\n{abstract}\n\nLast paragraph of the Introduction:\n\n"
            f"{parts['last paragraph of the Introduction']}\n"), [k for k, v in parts.items() if not v]


def cold_digest(text: str) -> str:
    """Line breaks do not change what a reader reads."""
    return hashlib.sha256(" ".join(text.split()).encode("utf-8")).hexdigest()


def cold_answers(report: str) -> Dict[int, str]:
    """{question number: answer} from '## 1. Problem' or '**1. Problem:** ...'."""
    heads = list(re.finditer(r"^\s*(?:#{1,6}\s*([1-5])[.):]?[^\n]*|\*\*\s*([1-5])[.)][^*\n]*\*\*:?)", report, re.M))
    return {int(m.group(1) or m.group(2)): report[m.end(): n.start() if n else len(report)].strip()
            for m, n in itertools.zip_longest(heads, heads[1:])}


if __name__ == "__main__":  # `rosctl flowchart` runs this through `rosctl run`, so the figure is a logged output
    import sys
    if len(sys.argv) not in (4, 5) or sys.argv[1] != "draw":
        sys.exit("usage: rosmanu.py draw SPEC.json OUT.svg [WIDTH_MM]")
    try:
        spec = load_flow_spec(Path(sys.argv[2]))
        if len(sys.argv) == 5 and "width_mm" not in spec:
            spec["width_mm"] = float(sys.argv[4])
        svg = flowchart_svg(spec)
    except (ValueError, KeyError, TypeError, OSError) as exc:
        sys.exit(f"BLOCKED: {exc}")
    out = Path(sys.argv[3])
    out.parent.mkdir(parents=True, exist_ok=True)
    rosio.atomic_write_text(out, svg)
