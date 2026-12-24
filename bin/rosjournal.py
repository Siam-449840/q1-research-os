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
    "highlights", "exemplar papers", "figure widths (mm)", "minimum font size (pt)",
]
LIMIT_KEYS = ["main text word limit", "abstract word limit", "max references", "max display items"]
LIMIT_WORDS = {"main text word limit": ["word"], "abstract word limit": ["word|character", "abstract|summary"],
               "max references": ["reference|citation"], "max display items": ["figure|table|display"]}  # near the number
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
CAPTIONED_IMAGE_RE = re.compile(r"!\[([^\]]*)\]\(([^)\s]+)")
TABLE_CAPTION_RE = re.compile(r"^\s*(?:Table)?:\s*(.+)$")
TABLE_RULE_RE = re.compile(r"^\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?\s*$")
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
MIN_FIGURE_CAPTION_WORDS = 8  # a figure legend must say what is shown, the unit and the error bars
MIN_TABLE_CAPTION_WORDS = 4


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


def parse_widths(value: str) -> Optional[List[float]]:
    """'90; 140; 190 mm' -> [90.0, 140.0, 190.0]; 'none stated' -> None; anything else raises ValueError."""
    if NONE_RE.match(value):
        return None
    nums = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", value)]
    if not nums or re.sub(r"[\d.;,\s]|mm\b|and\b", "", value, flags=re.I):
        raise ValueError(value)
    return nums


def parse_points(value: str) -> Optional[float]:
    if NONE_RE.match(value):
        return None
    m = re.match(r"^\s*(\d+(?:\.\d+)?)\s*(?:pt|points?)?\s*$", value, re.I)
    if not m:
        raise ValueError(value)
    return float(m.group(1))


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
    for key, parse in (("figure widths (mm)", parse_widths), ("minimum font size (pt)", parse_points)):
        try:
            parse(prof.get(key, "none"))
        except ValueError:
            blockers.append(f"{PROFILE}: '{key}' must be numbers like '90; 140; 190' (widths) or '7' (font), or "
                            f"'none stated', not {prof[key]!r} [C72]")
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
        near = LIMIT_WORDS[key]
        if not any(all(re.search(w, flat[max(0, m.start() - 300):m.end() + 300], re.I) for w in near)
                   for m in re.finditer(rf"(?<![\d,.]){pat}(?!\d|\s?(?:dpi|ppi|px|pixels?|mm|cm|kb|mb)\b)", flat, re.I)):
            missing.append(f"{PROFILE}: {key} {n} does not appear in the saved guide for authors next to the words it is about; copy limits from the "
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


ComplianceRow = Tuple[str, str, str, List[str]]  # requirement, journal says, manuscript has, problems


def compliance_rows(prof: Dict[str, str], text: str, highlights: str) -> List[ComplianceRow]:
    """One row per journal requirement in the profile, measured on the manuscript. [C73, C94]"""
    sections = level2_sections(text)
    rows: List[ComplianceRow] = []

    def limit_row(name: str, key: str, measured: int, fmt: str) -> None:
        limit = parse_limit(prof.get(key, "none"))
        bad = [f"{fmt.format(measured)}; the journal allows {limit} [C73]"] if limit is not None and measured > limit else []
        rows.append((name, prof.get(key, "none stated"), str(measured), bad))

    limit_row("Main text words", "main text word limit", main_text_words(sections), "main text has {} words")
    abstract = KEYWORDS_RE.sub("", next((b for h, b in sections if "abstract" in h.lower()), ""))
    rows.append(("Abstract (length, format)", f"{prof.get('abstract word limit', '')}; {prof.get('abstract format', '')}",
                 f"{words(abstract)} words", _check_abstract(prof, sections)))
    rows.append(("Section order", prof.get("section order", ""), "; ".join(h for h, _ in sections),
                 _check_sections(prof, [h for h, _ in sections])))
    rows.append(("Keywords and highlights", f"{prof.get('keywords', '')}; {prof.get('highlights', '')}", "see problems",
                 _check_lists(prof, text, highlights)))
    refs = len(set(CITE_RE.findall(text)))
    limit_row("References", "max references", refs, "{} cited references")
    items = len(set(FIG_RE.findall(text))) + len(set(TABLE_RE.findall(text)))
    limit_row("Display items", "max display items", items, "{} figures + tables")
    return rows


def check_conformance(profile_text: str, text: str, highlights: str) -> Findings:
    """Enforce the profile's formal limits on the manuscript (text: body without references, code stripped). [C73]"""
    prof = parse_profile(profile_text)
    try:
        rows = compliance_rows(prof, text, highlights)
        main_limit = parse_limit(prof.get("main text word limit", "none"))
    except ValueError as exc:
        return [f"{PROFILE} has an unreadable value {exc}; fix it (protocol gate) [C72]"], []
    warnings: List[str] = []
    main = main_text_words(level2_sections(text))
    if main_limit is not None and THIN_FRACTION * main_limit > main:
        warnings.append(f"main text has {main} words, under half of the journal's {main_limit}: check depth [C73]")
    return [p for row in rows for p in row[3]], warnings


def _table_blocks(lines: List[str]) -> List[Tuple[int, int]]:
    """(first, last) line index of each pipe table: header, a --- rule, then rows."""
    out, i = [], 0
    while i < len(lines) - 1:
        if lines[i].lstrip().startswith("|") and TABLE_RULE_RE.match(lines[i + 1]):
            j = i + 2
            while j < len(lines) and lines[j].lstrip().startswith("|"):
                j += 1
            out.append((i, j - 1))
            i = j
        else:
            i += 1
    return out


def _near_caption(lines: List[str], first: int, last: int) -> Optional[str]:
    """A pandoc table caption ('Table: ...' or ': ...') directly above or below the table, blank lines allowed."""
    for step, start in ((-1, first - 1), (1, last + 1)):
        k = start
        while 0 <= k < len(lines) and not lines[k].strip():
            k += step
        if 0 <= k < len(lines) and TABLE_CAPTION_RE.match(lines[k]) and not lines[k].lstrip().startswith("|"):
            return TABLE_CAPTION_RE.match(lines[k]).group(1)
    return None


def _equation_problems(text: str) -> List[str]:
    out: List[str] = []
    parts = text.split("$$")
    if len(parts) % 2 == 0:
        out.append("an unpaired '$$' leaves a display equation open; every equation needs opening and closing '$$' [C93]")
    for n, eq in enumerate(parts[1::2], 1):
        body = eq.replace("\\{", "").replace("\\}", "")
        if body.count("{") != body.count("}"):
            out.append(f"display equation {n} has unbalanced braces: {eq.strip()[:60]!r} [C93]")
        if len(re.findall(r"\\left\b", eq)) != len(re.findall(r"\\right\b", eq)):
            out.append(f"display equation {n} has unmatched \\left/\\right [C93]")
        if sorted(re.findall(r"\\begin\{(\w+\*?)\}", eq)) != sorted(re.findall(r"\\end\{(\w+\*?)\}", eq)):
            out.append(f"display equation {n} has unmatched \\begin/\\end [C93]")
    return out


_VECTOR_EXTS = {".svg", ".pdf", ".eps"}
_RASTER_EXTS = {".png", ".tif", ".tiff", ".jpg", ".jpeg"}


def _basename(path: str) -> str:
    return re.split(r"[/\\]", path)[-1]


def _ext(name: str) -> str:
    return ("." + name.rsplit(".", 1)[1].lower()) if "." in name else ""


def check_presentation(text: str, figure_files: Sequence[str]) -> Findings:
    """Every figure embedded with a real caption, every table captioned, every display equation well formed. [C93]"""
    blockers: List[str] = []
    captions = {_basename(path): cap for cap, path in CAPTIONED_IMAGE_RE.findall(text)}
    manifest_stems: Dict[str, set] = {}
    for f in figure_files:
        name = _basename(f)
        if "." in name:
            manifest_stems.setdefault(name.rsplit(".", 1)[0], set()).add(name)
    for f in figure_files:
        name = _basename(f)
        stem = name.rsplit(".", 1)[0] if "." in name else name
        ext = _ext(name)
        paired_embedded = any(
            sib != name and sib in captions
            and (({ext, _ext(sib)} & _VECTOR_EXTS) and ({ext, _ext(sib)} & _RASTER_EXTS))
            for sib in manifest_stems.get(stem, set())
        )
        if name not in captions and not paired_embedded:
            blockers.append(f"{f} is not embedded with ![caption](figures/{name}); a figure without a caption cannot be "
                            "submitted, and the Word export would drop it [C93]")
        elif name in captions and words(captions[name]) < MIN_FIGURE_CAPTION_WORDS:
            blockers.append(f"{f}: caption has {words(captions[name])} words (< {MIN_FIGURE_CAPTION_WORDS}); say what is "
                            "shown, the units and what the error bars are [C93]")
    lines = text.splitlines()
    for n, (first, last) in enumerate(_table_blocks(lines), 1):
        cap = _near_caption(lines, first, last)
        if cap is None or words(cap) < MIN_TABLE_CAPTION_WORDS:
            blockers.append(f"table {n} (line {first + 1}) needs a caption line 'Table: <caption>' of >= "
                            f"{MIN_TABLE_CAPTION_WORDS} words directly above or below it [C93]")
    return blockers + _equation_problems(text), []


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
    return "<style" in head and "http://purl.org/net/xbiblio/csl" in head  # the namespace every CSL style declares


def csl_parent(data: bytes) -> str:
    """The style a dependent one ('nature-climate-change') takes its rules from ('nature'), or ''."""
    m = re.search(rb"<link\b[^>]*rel=\"independent-parent\"[^>]*>", data)
    href = re.search(rb"styles/([a-z0-9-]+)\"", m.group(0)) if m else None
    return href.group(1).decode() if href else ""
