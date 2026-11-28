"""Journal profile, journal conformance and Word export helpers (stdlib only). [C72, C73, C76]

A manuscript is written for one journal. The journal's requirements are read once, from the official guide
for authors, into submission/JOURNAL_PROFILE.md at the protocol stage (before writing) and enforced on the manuscript
at the manuscript stage. Each check returns (blockers, warnings).
"""

from __future__ import annotations

import re
from typing import Dict, List, Optional, Sequence, Tuple

Findings = Tuple[List[str], List[str]]
PROFILE = "submission/JOURNAL_PROFILE.md"
HIGHLIGHTS = "submission/HIGHLIGHTS.md"
REQUIRED_KEYS = [
    "journal", "guide url", "guide retrieved", "article type", "main text word limit", "abstract word limit",
    "abstract format", "section order", "reference style", "max references", "max display items", "keywords",
    "highlights", "exemplar papers",
]
LIMIT_KEYS = ["main text word limit", "abstract word limit", "max references", "max display items"]
KEY_RE = re.compile(r"^\s*[-*]?\s*\**\s*([A-Za-z][A-Za-z ()+/-]{2,40}?)\s*\**\s*:\s*\**\s*(.*?)\s*$")
NONE_RE = re.compile(r"^(none( stated)?|not (stated|required|applicable)|no (limit|requirement)|n/?a)\b", re.I)
RANGE_RE = re.compile(r"(\d+)\s*(?:-|–|to)\s*(\d+)")
CHARS_RE = re.compile(r"(\d+)\s*char", re.I)
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
DOI_RE = re.compile(r"\b10\.\d{4,9}/[^\s;,]+")
CITE_RE = re.compile(r"(?<![\w.])@([A-Za-z][\w:.\-]*\w)")
FIG_RE = re.compile(r"\bFig(?:ure)?s?\.?\s*(\d+)", re.I)
TABLE_RE = re.compile(r"\bTables?\s*(\d+)", re.I)
IMAGE_RE = re.compile(r"!\[[^\]]*\]\(([^)\s]+)")
KEYWORDS_RE = re.compile(r"^\s*\*{0,2}key ?words\*{0,2}\s*:\s*\*{0,2}\s*(.+)$", re.I | re.M)
SOURCE_TAG_RE = re.compile(r"\s*\[Source:[^\]]*\]")
COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
CSL_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,80}$")
CSL_URL = "https://raw.githubusercontent.com/citation-style-language/styles/master/{}.csl"
NON_MAIN_HEADS = ("abstract", "keyword", "highlight", "graphical abstract", "data availability", "code availability",
                  "generative ai", "declaration", "author contribution", "credit", "competing", "conflict", "funding",
                  "acknowledg", "references", "supplementary", "ethics", "appendix")
MIN_EXEMPLARS = 2
MIN_SECTION_ORDER = 3
MIN_STYLE_NOTE_WORDS = 60
THIN_FRACTION = 0.5  # a main text under half the journal's limit usually lacks depth (warning only)


def words(text: str) -> int:
    return len(re.findall(r"\w+", text))


def parse_profile(text: str) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for line in COMMENT_RE.sub("", text).splitlines():
        m = KEY_RE.match(line)
        if m and m.group(1).strip().lower() not in out:
            out[m.group(1).strip().lower()] = m.group(2).strip()
    return out


def parse_limit(value: str) -> Optional[int]:
    """'8000', '8,000 words' -> 8000; 'none stated' -> None; anything else raises ValueError."""
    if NONE_RE.match(value):
        return None
    m = re.match(r"^\s*(\d[\d,]*)\b", value)
    if not m:
        raise ValueError(value)
    return int(m.group(1).replace(",", ""))


def parse_range(value: str) -> Optional[Tuple[int, int]]:
    if NONE_RE.match(value):
        return None
    m = RANGE_RE.search(value)
    if m:
        return int(m.group(1)), int(m.group(2))
    m = re.match(r"^\s*(?:up to|max(?:imum)?|<=|≤)?\s*(\d+)\b", value, re.I)
    if not m:
        raise ValueError(value)
    return 1, int(m.group(1))


def abstract_labels(value: str) -> List[str]:
    """'structured: Background; Methods; Results' -> labels; 'unstructured' -> []."""
    m = re.match(r"^\s*structured\s*[:(]\s*(.+?)\)?\s*$", value, re.I)
    return [x.strip() for x in re.split(r"[;,]", m.group(1)) if x.strip()] if m else []


def section_order(profile: Dict[str, str]) -> List[str]:
    return [x.strip() for x in profile.get("section order", "").split(";") if x.strip()]


def _norm(heading: str) -> str:
    """'2. Materials and Methods' -> 'material and method' (numbering, punctuation and plurals ignored)."""
    h = re.sub(r"^\s*(?:\d+(?:\.\d+)*\.?|[IVX]+\.)\s*", "", heading.lower())
    return " ".join(re.sub(r"s\b", "", re.sub(r"[^a-z ]+", " ", h)).split())


def check_profile(text: str, proposal: str, guide_present: bool) -> Findings:
    """The journal's rules come from its downloaded guide, before writing starts. [C72, E72]"""
    blockers: List[str] = []
    prof = parse_profile(text)
    for key in REQUIRED_KEYS:
        if not prof.get(key):
            blockers.append(f"{PROFILE}: '{key.capitalize()}:' is missing or empty [C72]")
    if not guide_present:
        blockers.append("download the journal's current guide for authors to submission/GUIDE_FOR_AUTHORS.(pdf|html|txt) "
                        "and build the profile from it; never from memory [C72,E72]")
    if prof.get("guide url") and not prof["guide url"].startswith(("http://", "https://")):
        blockers.append(f"{PROFILE}: 'Guide URL' must be the official http(s) address of the guide for authors [C72]")
    if prof.get("guide retrieved") and not DATE_RE.match(prof["guide retrieved"]):
        blockers.append(f"{PROFILE}: 'Guide retrieved' must be a YYYY-MM-DD date [C72]")
    for key in LIMIT_KEYS:
        try:
            parse_limit(prof.get(key, "none"))
        except ValueError:
            blockers.append(f"{PROFILE}: '{key}' must be a number or 'none stated', not {prof[key]!r} [C72]")
    for key in ("keywords", "highlights"):
        try:
            parse_range(prof.get(key, "none"))
        except ValueError:
            blockers.append(f"{PROFILE}: '{key}' must be a range like '3-5' or 'not required', not {prof[key]!r} [C72]")
    fmt = prof.get("abstract format", "")
    if fmt and not (re.match(r"^\s*unstructured\b", fmt, re.I) or abstract_labels(fmt)):
        blockers.append(f"{PROFILE}: 'Abstract format' must be 'unstructured' or 'structured: Label; Label; ...' [C72]")
    if prof.get("section order") and len(section_order(prof)) < MIN_SECTION_ORDER:
        blockers.append(f"{PROFILE}: 'Section order' lists the journal's required main headings separated by ';' "
                        f"(>= {MIN_SECTION_ORDER}) [C72]")
    ref = prof.get("reference style", "")
    if ref and not re.search(r"author[- ]year|harvard|apa|numbered|numeric|vancouver", ref, re.I):
        blockers.append(f"{PROFILE}: 'Reference style' must say author-year or numbered (and the CSL style name) [C72]")
    if prof.get("exemplar papers") and len(set(DOI_RE.findall(prof["exemplar papers"]))) < MIN_EXEMPLARS:
        blockers.append(f"{PROFILE}: 'Exemplar papers' needs >= {MIN_EXEMPLARS} DOIs of recent articles in this journal "
                        "to model structure and tone on [C72]")
    notes = re.split(r"^##\s+house style.*$", text, flags=re.I | re.M)
    if len(notes) < 2 or words(re.split(r"^##\s", notes[1], flags=re.M)[0]) < MIN_STYLE_NOTE_WORDS:
        blockers.append(f"{PROFILE}: '## House style' needs >= {MIN_STYLE_NOTE_WORDS} words taken from the guide "
                        "(spelling, tense, units, figure and table rules, statements required) [C72]")
    name = prof.get("journal", "")
    if name and re.sub(r"\s+", " ", name.lower()) not in re.sub(r"\s+", " ", proposal.lower()):
        blockers.append(f"target journal '{name}' is not in PROPOSAL.md; choosing the journal is the owner's decision: "
                        "add it to the proposal metadata first [C72]")
    return blockers, []


def limits_missing_from_guide(profile_text: str, guide_text: str) -> List[str]:
    """Numeric limits in the profile that the guide text never states: typed from memory, not read. [C72, E72]"""
    prof = parse_profile(profile_text)
    flat = re.sub(r"\s+", " ", guide_text)
    missing = []
    for key in LIMIT_KEYS:
        try:
            n = parse_limit(prof.get(key, "none"))
        except ValueError:
            continue
        if n is None:
            continue
        digits = str(n)
        pat = digits[:-3] + "[,.   ]?" + digits[-3:] if n >= 1000 else digits  # 8000 = 8,000 = 8 000
        if not re.search(rf"(?<![\d,.]){pat}(?!\d)", flat):
            missing.append(f"{PROFILE}: {key} {n} does not appear in the saved guide for authors; copy limits from the "
                           "guide, never from memory [C72,E72]")
    return missing


def level2_sections(text: str) -> List[Tuple[str, str]]:
    hits = list(re.finditer(r"^##(?!#)\s*(.+?)\s*$", text, re.M))
    return [(m.group(1), text[m.end():(hits[i + 1].start() if i + 1 < len(hits) else len(text))])
            for i, m in enumerate(hits)]


def main_text_words(sections: Sequence[Tuple[str, str]]) -> int:
    return sum(words(body) for head, body in sections if not any(k in head.lower() for k in NON_MAIN_HEADS))


def _check_sections(prof: Dict[str, str], heads: List[str]) -> List[str]:
    out: List[str] = []
    normed = [_norm(h) for h in heads]
    last = -1
    for req in section_order(prof):
        idx = next((i for i, h in enumerate(normed) if _norm(req) and _norm(req) in h), None)
        if idx is None:
            out.append(f"the journal requires a '## {req}' section (Section order in {PROFILE}) [C73]")
        elif idx < last:
            out.append(f"'## {req}' is out of the journal's order: {'; '.join(section_order(prof))} [C73]")
        else:
            last = idx
    return out


def _check_abstract(prof: Dict[str, str], sections: Sequence[Tuple[str, str]]) -> List[str]:
    out: List[str] = []
    abstract = next((b for h, b in sections if "abstract" in h.lower()), "")
    abstract = KEYWORDS_RE.sub("", abstract)
    limit = parse_limit(prof.get("abstract word limit", "none"))
    if limit is not None and words(abstract) > limit:
        out.append(f"abstract has {words(abstract)} words; the journal allows {limit} [C73]")
    for label in abstract_labels(prof.get("abstract format", "")):
        if not re.search(rf"\b{re.escape(label)}\b", abstract, re.I):
            out.append(f"the journal wants a structured abstract: label '{label}' is missing [C73]")
    return out


def _check_lists(prof: Dict[str, str], text: str, highlights: str) -> List[str]:
    out: List[str] = []
    kw_range = parse_range(prof.get("keywords", "none"))
    m = KEYWORDS_RE.search(text)
    if kw_range:
        n = len([k for k in re.split(r"[;,]", m.group(1)) if k.strip()]) if m else 0
        if not kw_range[0] <= n <= kw_range[1]:
            out.append(f"{n} keywords; the journal asks for {kw_range[0]}-{kw_range[1]} on a 'Keywords:' line [C73]")
    hl_range = parse_range(prof.get("highlights", "none"))
    if hl_range:
        bullets = [ln.strip()[1:].strip() for ln in highlights.splitlines() if ln.strip()[:1] in "-*" and ln.strip()[1:].strip()]
        if not hl_range[0] <= len(bullets) <= hl_range[1]:
            out.append(f"{HIGHLIGHTS} has {len(bullets)} bullets; the journal asks for {hl_range[0]}-{hl_range[1]} [C73]")
        m = CHARS_RE.search(prof["highlights"])
        for b in bullets:
            if re.search(r"<[^<>]+>", b):
                out.append(f"{HIGHLIGHTS}: placeholder bullet '{b[:50]}' [C73]")
            elif m and len(b) > int(m.group(1)):
                out.append(f"highlight '{b[:50]}' has {len(b)} characters (max {m.group(1)}) [C73]")
    return out


def check_conformance(profile_text: str, text: str, highlights: str, figure_files: Sequence[str]) -> Findings:
    """Enforce the profile's formal limits on the manuscript (text: body without references, code stripped). [C73]"""
    blockers: List[str] = []
    warnings: List[str] = []
    prof = parse_profile(profile_text)
    try:
        sections = level2_sections(text)
        blockers += _check_sections(prof, [h for h, _ in sections])
        blockers += _check_abstract(prof, sections)
        blockers += _check_lists(prof, text, highlights)
        main_limit = parse_limit(prof.get("main text word limit", "none"))
        ref_limit = parse_limit(prof.get("max references", "none"))
        item_limit = parse_limit(prof.get("max display items", "none"))
    except ValueError as exc:
        return [f"{PROFILE} has an unreadable value {exc}; fix it (protocol gate) [C72]"], []
    main = main_text_words(sections)
    if main_limit is not None and main > main_limit:
        blockers.append(f"main text has {main} words; the journal allows {main_limit} [C73]")
    elif main_limit is not None and main < THIN_FRACTION * main_limit:
        warnings.append(f"main text has {main} words, under half of the journal's {main_limit}: check depth [C73]")
    refs = len(set(CITE_RE.findall(text)))
    if ref_limit is not None and refs > ref_limit:
        blockers.append(f"{refs} cited references; the journal allows {ref_limit} [C73]")
    items = len(set(FIG_RE.findall(text))) + len(set(TABLE_RE.findall(text)))
    if item_limit is not None and items > item_limit:
        blockers.append(f"{items} figures + tables; the journal allows {item_limit} [C73]")
    embedded = {p.rsplit("/", 1)[-1] for p in IMAGE_RE.findall(text)}
    for f in figure_files:
        if f.rsplit("/", 1)[-1] not in embedded:
            warnings.append(f"{f} is not embedded with ![caption](figures/...); the Word export will not show it [C76]")
    return blockers, warnings


def export_markdown(text: str, keep_sources: bool, banner: str = "") -> str:
    """Manuscript text for the reader: no HTML comments; internal [Source: ...] bindings removed unless kept."""
    text = COMMENT_RE.sub("", text)
    if not keep_sources:
        text = SOURCE_TAG_RE.sub("", text)
    if banner:
        lines = text.split("\n", 1)
        head = lines[0] if lines[0].startswith("# ") else ""
        rest = lines[1] if head and len(lines) > 1 else text
        text = (head + "\n\n" if head else "") + f"**{banner}**\n\n" + rest
    return text


def pandoc_command(pandoc: str, src: str, out: str, bib: Optional[str], csl: Optional[str], reference_doc: Optional[str],
                   resource_path: str) -> List[str]:
    cmd = [pandoc, src, "--from", "markdown", "--to", "docx", "--shift-heading-level-by=-1",
           f"--resource-path={resource_path}", "-o", out]
    if bib:
        cmd += ["--citeproc", f"--bibliography={bib}"]
        if csl:
            cmd.append(f"--csl={csl}")
    if reference_doc:
        cmd.append(f"--reference-doc={reference_doc}")
    return cmd


def csl_name(profile_text: str) -> str:
    """CSL style name from 'Reference style: author-year (CSL: elsevier-harvard)', or ''."""
    m = re.search(r"\bcsl\s*[:=]\s*([a-z0-9-]+)", parse_profile(profile_text).get("reference style", ""), re.I)
    return m.group(1).lower() if m and CSL_NAME_RE.match(m.group(1).lower()) else ""


def valid_csl(data: bytes) -> bool:
    head = data[:4000].decode("utf-8", "replace")
    return "<style" in head and "citationstyles.org" in head
