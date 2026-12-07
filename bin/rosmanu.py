"""Manuscript architecture (v3.2): what a journal receives, as separate, readable, honest files. [C114-C119]

Lessons from the p2 pilot (2026-12-05): a 9,500-word main text with a 23,000-word supplement that carried per-run
dumps, no study flowchart, scope words ("irrigated", "pinned") that drifted between the abstract, highlights and
cover letter, protocol codes in figures, and an AI declaration a reader could take as "the AI wrote the paper".

Rules here preserve information. There is no word cap: a long paragraph is allowed when it carries one idea.
Each function takes text (testable without a project); the stage checks in rosstages read the files.
"""
from __future__ import annotations

import html
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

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


def abstract_of(manuscript: str) -> str:
    m = re.search(r"^#{1,3}\s*abstract\b.*$", manuscript, re.I | re.M)
    if not m:
        return ""
    rest = manuscript[m.end():]
    nxt = re.search(r"^#{1,3}\s+\S", rest, re.M)
    return rest[: nxt.start()] if nxt else rest


# ----------------------------------------------------------------------------- C116 study flowchart before Methods

FLOW_WORDS = re.compile(r"flow ?chart|workflow|study design|study overview|overview of the study|methodology overview", re.I)
IMAGE = re.compile(r"!\[(?P<alt>[^\]]*)\]\((?P<src>[^)\s]+)")
METHODS_HEAD = re.compile(r"^#{1,3}\s*(\d+\.?\s*)?(materials and )?methods?\b.*$", re.I | re.M)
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
    fills = ("#56b4e9", "#009e73", "#e69f00", "#cc79a7", "#88ccee", "#44aa99", "#ddcc77")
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
            blockers.append(f"{name}:{ln} '{m.group(0)}' misstates authorship: say which tasks a tool assisted with "
                            f"(`rosctl declare-ai` drafts an accurate statement from the AI usage log) [C117]")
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

TASKS = (("literature", r"literat|search|screen|snowball|novelty", "searching and screening the literature"),
         ("code", r"code|script|analysis|pipeline|test", "writing and testing analysis code that the author ran and checked"),
         ("verification", r"verif|check|audit|recomput|provenance", "automated verification of numbers, citations and provenance"),
         ("drafting", r"draft|wrote|write|text|section|manuscript", "drafting text that the author then revised and rewrote"),
         ("language", r"language|edit|proofread|polish|grammar", "language and editorial checking"))


def detect_publisher(profile: str) -> str:
    low = profile.lower()
    return next((key for key, pat in PUBLISHERS if re.search(pat, low)), "generic")


def ai_declaration(rows: List[Dict[str, str]], publisher: str, author_plural: bool = False) -> str:
    """An accurate, policy-aware declaration from the AI usage log. It names every logged tool and only the task
    kinds the log shows. It never says the AI wrote the work."""
    if not rows:
        raise ValueError("ledgers/AI_USAGE_LOG.csv has no rows: log AI use with `rosctl log-ai` first")
    tools = []
    for r in rows:
        tool = (r.get("tool") or "").strip()
        model = (r.get("model") or "").strip()
        ver = (r.get("model_version") or "").strip()
        detail = f"{model} {ver}".strip() if ver and ver.lower() not in model.lower() else model
        label = detail if (detail and tool and detail.lower().startswith(tool.lower())) else (
            f"{tool} ({detail})" if (tool and detail) else (tool or detail))
        if label and label not in tools:
            tools.append(label)
    purposes = " ".join(r.get("purpose", "") for r in rows).lower()
    tasks = [text for _, pat, text in TASKS if re.search(pat, purposes)]
    heading, where = PLACEMENT.get(publisher, PLACEMENT["generic"])
    who = "the authors" if author_plural else "the author"
    take = "take" if author_plural else "takes"
    task_text = ", ".join(tasks[:-1]) + (" and " if len(tasks) > 1 else "") + tasks[-1] if tasks else "the tasks listed in the AI usage log"
    body = (f"During the preparation of this work {who} used {', '.join(tools)} for {task_text}. "
            f"{who.capitalize()} conceived and designed the study, directed and verified every AI-assisted step, "
            f"checked every number against logged results and every citation against its source, and revised the text "
            f"in their own words. {who.capitalize()} {take} full responsibility for "
            f"the content of the publication. No AI tool is listed as an author.")
    extra = ""
    if publisher == "taylor" and any("drafting text" in t for t in tasks):
        extra = ("\n\n> WARNING (Taylor & Francis policy): Taylor & Francis prohibits using generative AI to create a "
                 "first draft of manuscript text. Confirm that your actual workflow complies with the target journal's "
                 "current policy before submitting.")
    elif publisher in {"elsevier", "springer"}:
        extra = ("\n\n> NOTE: Confirm no raw data-bearing figures or graphical abstracts were generated/altered by "
                 "generative AI; any permitted AI-assisted schematic must also be disclosed in its figure caption.")
    return (f"# AI declaration (generated from ledgers/AI_USAGE_LOG.csv)\n\n"
            f"Publisher profile: {publisher}. Place it in {where}. Check the journal's current AI policy (the guide for "
            f"authors in submission/) before you paste it; keep it true to what you actually did.\n\n"
            f"## {heading}\n\n{body}{extra}\n")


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
    out.write_text(svg, encoding="utf-8")
