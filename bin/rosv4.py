"""Q1 Research OS v4.0 fail-closed integrity & presentation gates (stdlib only).

Implements C120–C124 from docs/v4/ERROR_ROOT_CAUSE_MAP.md:
- C120 check_captions: single source of truth for captions + standalone completeness rules + sync_captions helper.
- C121 check_figure_consistency: panel letter existence, axis/colourbar units, legend-series parity, SVG text
       overlap detection, caption number provenance, variable-name consistency.
- C122 check_stats_rigor: bootstrap (k+1)/(B+1) p-value formula, Holm bound vs hypothesis count m, vacuous CV
       control detection, extreme skewness/kurtosis outlier disclosure, effect sizes & CIs, temporal split coverage.
- C123 check_cleaning_truth: dict-key collision detection in cleaning scripts, raw-to-processed CSV row-count
       verification, sequential step chaining, silent-drop blocking.
- C124 check_ledger_integrity & check_reference_completeness: unique number_id/claim_id, exact CLAIM_SUPPORT
       file:line citation verification, uncited refs.bib blocking, rendered References check, no dangling [Source:].
"""

from __future__ import annotations

import ast
import csv
import hashlib
import json
import math
import os
import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import rosio
from rosbase import (
    SUPP_NAME_RE,
    CITE_RE,
    STATE_FILE,
    STATE_VERSION,
    Report,
    atomic_write_text,
    protocol_core,
    read_csv,
    read_text,
    strip_code,
    to_float,
    words,
)
from roschecks import body_without_references, manuscript_files, parse_bib
import rosjournal
import rosmanu

# ----------------------------------------------------------------------------- C120: Captions (SSOT + completeness)

PROSE_FIG_CAP_RE = re.compile(r"^\s*\*{0,2}(?:Fig(?:ure)?\.?\s*\d+[a-z]?)\*{0,2}\s*[.:—–-]\*{0,2}\s+(.+)$", re.I)
PANEL_SENT_RE = re.compile(r"\(([a-h])\)\s+([^();.\n]{25,}[.])")
PANEL_TOKEN_RE = re.compile(r"\(([a-h])\)")
PANEL_REF_RE = re.compile(r"\b(?:Fig(?:ure)?\.?\s*\d+)\s*\(?([a-h])\)?(?![A-Za-z])", re.I)
CAP_UNIT_RE = re.compile(
    r"\b(?:t/ha|kg/ha|Mg/ha|g/m2|mm|cm|m/s|km|ha|percent(?:age)?|°C|K|dS/m|pH|ms|s|Hz|MB|GB|USD|"
    r"RMSE|MAE|MSE|R2|R²|AUC|F1|precision|recall|NSE|ratio|index|score|proportion|count|counts|rates?|density|"
    r"probability|log-?odds|log\s+scale|relative\s+difference|unitless|dimensionless|years?|days?|months?|hours?|fold|pixels?)\b"
    r"|(?:\d\s*%|/d\b|\d\s*d\b|\(\s*%\s*\)|\bin\s+%|\$|\([^()\n]{1,20}(?:/|%|mm|ha|kg|°|ms|s|Hz|pt|t)\))",
    re.I,
)
CAP_COUNT_RE = re.compile(
    r"\b(?:n\s*=\s*\d+|\d[\d,]*\s+(?:countries|sites|plots|samples|observations|rows|folds|runs|seeds|"
    r"scenarios|models|studies|years|panels|regions|districts|trials|participants|patients|commits|repos|"
    r"benchmarks|datasets|projects|replicates|releases|pairs|dates|works|papers|applications|variables|environments)|"
    r"five|ten|three|four|two|six|seven|eight|nine|twenty|thirteen|"
    r"all\s+(?:\d+|compared|evaluable|campaign|sampled|published|evaluated|tested)|across\s+\d+|over\s+\d+|per\s+year|country-years?|site-years?)\b"
    r"|\([a-h]\).*\([a-h]\)",
    re.I,
)
CAP_VISUAL_RE = re.compile(
    r"\b(?:bars?|lines?|curves?|points?|markers?|dots?|squares?|circles?|triangles?|diamonds?|shaded|ribbons?|"
    r"bands?|whiskers?|error\s+bars?|colours?|colors?|blue|orange|green|purple|red|grey|gray|black|"
    r"dashed|solid|dotted|hatching|heatmap|heat\s*map|colour\s*bar|color\s*bar|scale|gradient|"
    r"box(?:plot)?|violin|arrows?|arrowheads?|lanes?|boxes?|CIs?|SD|SE|IQR|PI95|confidence\s+intervals?|"
    r"interquartile\s+range|range|bootstrap)\b",
    re.I,
)
CAP_WHAT_RE = re.compile(
    r"\b(?:shows?|displays?|compares?|plots?|illustrates?|depicts?|summarises?|summarizes?|"
    r"distribution|relationship|error|RMSE|MAE|yield|drift|performance|coverage|accuracy|change|"
    r"trend|difference|gap|flow(?:chart)?|overview|effect|response|residual|matrix|correlation|"
    r"sensitivity|ablation|comparison|profile|rate|score|status|share|odds\s+ratio|proportion|"
    r"audit|shift|biomass|sowing|installation|influence|spline|noise|thresholds?)\b",
    re.I,
)
_FIG_NUM_FILE_RE = re.compile(r"fig(?:ure)?[_-]?(S?\d+)\b", re.I)
_FIG_NUM_CAP_RE = re.compile(r"^\s*fig(?:ure)?\.?\s*(S?\d+)\b", re.I)
_SEMVER_RE = re.compile(r"\b\d+\.\d+\.\d+(?:[a-zA-Z0-9._-]*)?\b")
_FENCE_OR_COMMENT_RE = re.compile(r"```.*?```|<!--.*?-->", re.S)


def _strip_fences_only(text: str) -> str:
    """Strip fenced code blocks and HTML comments while preserving inline backticks inside captions."""
    return _FENCE_OR_COMMENT_RE.sub(lambda m: "\n" * m.group(0).count("\n"), text)


def _norm_space(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _norm_low(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def _manifest_has_caption_col(root: Path) -> bool:
    p = root / "ledgers/FIGURE_MANIFEST.csv"
    if not p.is_file():
        return False
    first = read_text(p).splitlines()[:1]
    if not first:
        return False
    cols = [c.strip() for c in next(csv.reader(first))]
    return "caption" in cols


def _safe_project_path(root: Path, rel: str) -> Optional[Path]:
    """Resolve `rel` strictly inside `root`; returns None on absolute or escaping paths."""
    if not rel or Path(rel).is_absolute():
        return None
    try:
        full = (root / rel).resolve()
        return full if full.is_relative_to(root.resolve()) else None
    except OSError:
        return None


def _figure_embedded_text(root: Path, rel: str) -> str:
    p = _safe_project_path(root, rel)
    if not p or not p.is_file():
        return ""
    if p.suffix.lower() == ".svg":
        return rosmanu.svg_text(p) or ""
    if p.suffix.lower() == ".pdf":
        import shutil, subprocess
        pdftotext = shutil.which("pdftotext")
        if pdftotext:
            try:
                r = subprocess.run([pdftotext, str(p), "-"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=15)
                if r.returncode == 0:
                    return r.stdout
            except (OSError, subprocess.TimeoutExpired):
                pass
    return ""


def _caption_completeness_issues(fig_rel: str, caption: str, error_bars: str, fig_text: str) -> List[str]:
    """Content-based standalone caption rules (not a word cap). [C120]"""
    issues: List[str] = []
    cap = _norm_space(caption)
    if not cap:
        return [f"{fig_rel}: missing caption in ledgers/FIGURE_MANIFEST.csv [C120]"]
    if not CAP_WHAT_RE.search(cap):
        issues.append(f"{fig_rel}: caption does not clearly state what metric, variable, or relationship is plotted [C120]")
    if not CAP_UNIT_RE.search(cap):
        issues.append(f"{fig_rel}: caption omits units or dimensionless scale (e.g. t/ha, %, mm, RMSE, count, unitless) [C120]")
    if not CAP_COUNT_RE.search(cap):
        issues.append(f"{fig_rel}: caption omits sample, scenario, fold, or panel count (e.g. n = ..., across N sites/years) [C120]")
    needs_visual = error_bars.strip().lower() not in {"", "none"} or bool(PANEL_TOKEN_RE.search(cap))
    if needs_visual and not CAP_VISUAL_RE.search(cap):
        issues.append(f"{fig_rel}: caption must explain what symbols, colours, lines, or error bars ({error_bars}) mean [C120]")
    # Multi-panel check: every panel letter drawn in SVG/PDF must be explained in caption
    svg_panels = set(re.findall(r"\(([a-h])\)", fig_text))
    if len(svg_panels) >= 2:
        cap_panels = set(PANEL_TOKEN_RE.findall(cap.lower()))
        missing = sorted(svg_panels - cap_panels)
        if missing:
            issues.append(
                f"{fig_rel}: multi-panel figure has panel(s) {', '.join(f'({m})' for m in missing)} "
                f"not described in the caption [C120]"
            )
    return issues


def sync_captions(root: Path) -> Tuple[int, List[str]]:
    """Render canonical captions from FIGURE_MANIFEST.csv into manuscript ![caption](figures/...) embeds. [C120]"""
    rows = read_csv(root / "ledgers/FIGURE_MANIFEST.csv")
    by_name = {Path(r.get("figure_file", "")).name: _norm_space(r.get("caption", ""))
               for r in rows if r.get("figure_file") and r.get("caption", "").strip()}
    if not by_name:
        return 0, []
    changed = 0
    touched: List[str] = []
    for mf in manuscript_files(root):
        orig = read_text(mf)
        def repl(m: re.Match) -> str:
            nonlocal changed
            path = m.group(2)
            name = Path(path).name
            if name in by_name and _norm_space(m.group(1)) != by_name[name]:
                changed += 1
                return f"![{by_name[name]}]({path}"  # the pattern stops before the closing bracket
            return m.group(0)
        new = rosjournal.CAPTIONED_IMAGE_RE.sub(repl, orig)
        # Q1 OS <= 4.1.5 added one ")" on every sync: take the extra ones out again
        new = re.sub(r"^(!\[[^\]]*\]\([^)\s]+\))\)+[ \t]*$", r"\1", new, flags=re.M)
        if new != orig:
            rosio.atomic_write_text(mf, new)
            touched.append(mf.relative_to(root).as_posix())
    return changed, touched


def check_captions(root: Path) -> Report:
    """Single source of truth for figure captions + standalone completeness rules. [C120]"""
    rep = Report("captions")
    manifest_rows = read_csv(root / "ledgers/FIGURE_MANIFEST.csv")
    has_cap_col = _manifest_has_caption_col(root)
    manifest_by_name = {Path(r.get("figure_file", "")).name: r for r in manifest_rows if r.get("figure_file")}

    all_embeds: Dict[str, Tuple[str, str]] = {}
    position, misnumbered = 0, False
    for mf in manuscript_files(root):
        rel = mf.relative_to(root).as_posix()
        lines = _strip_fences_only(body_without_references(read_text(mf))).splitlines()
        embed_lines: Dict[int, Tuple[str, str]] = {}
        for idx, line in enumerate(lines, 1):
            for cap, path in rosjournal.CAPTIONED_IMAGE_RE.findall(line):
                name = Path(path).name
                all_embeds[name] = (cap, f"{rel}:{idx}")
                embed_lines[idx] = (cap, name)
                position += not SUPP_NAME_RE.search(mf.stem)
                typed = _FIG_NUM_CAP_RE.match(cap)
                if typed and typed.group(1).isdigit() and int(typed.group(1)) != position and not misnumbered \
                        and not SUPP_NAME_RE.search(mf.stem):
                    misnumbered = True  # the later ones follow from the first
                    rep.block(
                        f"{rel}:{idx} is figure number {position} of the paper, but its caption says 'Figure {typed.group(1)}'. "
                        f"LaTeX and Word number figures in order (a flowchart counts), so '(Fig. {typed.group(1)})' in the text "
                        f"would point to another figure: renumber the captions in ledgers/FIGURE_MANIFEST.csv and the mentions "
                        f"in the text, then `rosctl sync-captions` [C120]"
                    )
        # 1) Block duplicate prose caption directly above or below an embedded figure (within 2 non-blank lines)
        for idx, (_cap, name) in embed_lines.items():
            for direction in (-1, 1):
                seen_nb = 0
                j = idx + direction
                while 1 <= j <= len(lines) and seen_nb < 2:
                    neighbor = lines[j - 1].strip()
                    if neighbor:
                        seen_nb += 1
                    if neighbor and not neighbor.startswith("![") and PROSE_FIG_CAP_RE.match(neighbor):
                        rep.block(
                            f"{rel}:{j} duplicates a figure caption in prose next to embedded {name}; "
                            f"keep the caption in one place (FIGURE_MANIFEST.csv -> ![caption](...)) [C120]"
                        )
                    j += direction
        # 2) Block panel caption clauses repeated verbatim in main prose outside the embed line
        prose_lines = [ln for idx, ln in enumerate(lines, 1) if idx not in embed_lines]
        prose_norm = _norm_low(" ".join(prose_lines))
        for _idx, (cap, name) in embed_lines.items():
            for _letter, clause in PANEL_SENT_RE.findall(cap):
                cn = _norm_low(clause)
                if len(cn.split()) >= 10 and cn in prose_norm:
                    rep.block(
                        f"{rel}: panel caption clause from {name} is repeated verbatim in main prose; "
                        f"keep panel descriptions in the caption only [C120]"
                    )

    # 3) Single source of truth: manifest caption vs markdown embed + duplicate caption inside SVG/PDF
    if manifest_rows and not has_cap_col:
        st_path = root / STATE_FILE
        try:
            st_ver = int(json.loads(st_path.read_text(encoding="utf-8")).get("version", 0)) if st_path.is_file() else 0
        except (OSError, ValueError, TypeError):
            st_ver = 0
        if st_ver >= STATE_VERSION:
            rep.block(
                "ledgers/FIGURE_MANIFEST.csv is missing the required 'caption' column on a v4 project; "
                "run `rosctl migrate` or add a 'caption' column [C120]"
            )
    for name, row in manifest_by_name.items():
        fig_rel = row.get("figure_file", "")
        man_cap = _norm_space(row.get("caption", ""))
        emb_cap, emb_loc = all_embeds.get(name, ("", ""))
        fig_txt = _figure_embedded_text(root, fig_rel)
        active_cap = man_cap or emb_cap
        # Duplicate caption baked inside the image itself (>= 8 consecutive words of the caption in SVG text)
        if active_cap and fig_txt:
            cap_words = _norm_low(active_cap).split()
            fig_norm = _norm_low(fig_txt)
            if len(cap_words) >= 8:
                probe = " ".join(cap_words[:8])
                if probe in fig_norm:
                    rep.block(
                        f"{fig_rel}: figure caption text is duplicated inside the image itself; "
                        f"remove embedded caption text from the graphic and keep it only in FIGURE_MANIFEST.csv [C120]"
                    )
        # Manifest vs embed single source of truth
        if has_cap_col:
            if man_cap and emb_cap and _norm_low(man_cap) != _norm_low(emb_cap):
                rep.block(
                    f"{emb_loc} ({fig_rel}): manuscript caption disagrees with FIGURE_MANIFEST.csv caption; "
                    f"run `rosctl sync-captions` so captions have one single source of truth [C120]"
                )
            elif not man_cap and not re.search(r"flowchart", fig_rel, re.I):
                rep.block(
                    f"{fig_rel}: FIGURE_MANIFEST.csv has a 'caption' column but this row is empty; "
                    f"fill the standalone caption there and run `rosctl sync-captions` [C120]"
                )
            if man_cap and not re.search(r"flowchart", fig_rel, re.I):
                for msg in _caption_completeness_issues(fig_rel, man_cap, row.get("error_bars", ""), fig_txt):
                    rep.block(msg)
        # 4) Block figure-number mismatch (e.g. reusing 'Fig. 1.' caption on Figure_2.pdf) [C120]
        if active_cap:
            fm_f = _FIG_NUM_FILE_RE.search(name)
            fm_c = _FIG_NUM_CAP_RE.search(active_cap)
            if fm_f and fm_c and fm_f.group(1).upper() != fm_c.group(1).upper():
                rep.block(
                    f"{fig_rel}: caption starts with 'Fig. {fm_c.group(1)}' but file is '{name}' "
                    f"(reused or misnumbered caption) [C120]"
                )
    # 5) Block duplicated / reused captions across two distinct figures [C120]
    seen_caps: List[Tuple[str, str, set]] = []
    for name, row in manifest_by_name.items():
        fig_rel = row.get("figure_file", "")
        cap_txt = _norm_space(row.get("caption", "")) or _norm_space(all_embeds.get(name, ("", ""))[0])
        if not cap_txt:
            continue
        cap_body = _FIG_NUM_CAP_RE.sub("", cap_txt).strip()
        norm_c = _norm_low(cap_body)
        wset = set(norm_c.split())
        if len(wset) < 5:
            continue
        for prev_rel, prev_norm, prev_wset in seen_caps:
            union_n = len(wset | prev_wset)
            jaccard = len(wset & prev_wset) / union_n if union_n else 0.0
            if norm_c == prev_norm or (len(wset) >= 12 and len(prev_wset) >= 12 and jaccard >= 0.85):
                rep.block(
                    f"{fig_rel}: duplicates/reuses caption from {prev_rel} (similarity {jaccard:.0%}); "
                    f"each figure must have its own distinct caption [C120]"
                )
                break
        seen_caps.append((fig_rel, norm_c, wset))
    return rep


# ----------------------------------------------------------------------------- C121: Figure-text & visual consistency

AXIS_CALL_RE = re.compile(r"\b(?:set_)?([xy]label|colorbar\s*\([^)]*label)\s*(?:\(|=)\s*['\"]([^'\"\n]+)['\"]")
PLOT_SERIES_RE = re.compile(r"\b(?:plot|bar|barh|scatter|errorbar|fill_between|hist)\s*\([^)\n]*\blabel\s*=")
LEGEND_LABELS_RE = re.compile(r"\blegend\s*\(\s*\[([^\]]+)\]")
AXIS_UNIT_HINT_RE = re.compile(
    r"\([^)]+\)|\[[^\]]+\]|%|t/ha|kg/ha|mm\b|cm\b|km\b|°C|year|date|time|count|number|fold|"
    r"index|score|ratio|proportion|probability|rate|RMSE|MAE|R2|R²|AUC|F1|p-?value|depth|day|month|hour|site|country|model|design|"
    r"residual|odds\s+ratio|\bOR\b|relative\s+difference|releases?|dfbeta|kappa|tau|dimensionless|unitless|log-?odds",
    re.I,
)


def _extract_axis_labels(src: str, is_python: bool) -> List[Tuple[str, str]]:
    """Extract axis/colourbar label strings, resolving multi-line concatenated Python literals via AST."""
    if is_python:
        try:
            tree = ast.parse(src)
            out: List[Tuple[str, str]] = []
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                fn = node.func
                name = fn.attr if isinstance(fn, ast.Attribute) else (fn.id if isinstance(fn, ast.Name) else "")
                if name in {"xlabel", "ylabel", "set_xlabel", "set_ylabel"} and node.args:
                    if isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
                        out.append((name, node.args[0].value))
                elif name == "colorbar":
                    for kw in node.keywords:
                        if kw.arg == "label" and isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str):
                            out.append(("colorbar", kw.value.value))
            return out
        except SyntaxError:
            pass
    return AXIS_CALL_RE.findall(src)
SVG_TEXT_BOX_RE = re.compile(
    r"<text\b([^>]*)>(.*?)</text>", re.I | re.S
)
SNAKE_VAR_RE = re.compile(r"\b[a-z]{2,}_[a-z0-9_]{2,}\b")


def _attr_float(attrs: str, name: str, default: Optional[float] = None) -> Optional[float]:
    m = re.search(rf'\b{name}\s*=\s*["\']([-+]?\d+(?:\.\d+)?)', attrs)
    return float(m.group(1)) if m else default


_TRANSLATE_RE = re.compile(r"translate\(\s*([-+]?\d+(?:\.\d+)?)(?:[\s,]+([-+]?\d+(?:\.\d+)?))?\s*\)")
_NUM_PREFIX_RE = re.compile(r"^\s*([-+]?\d+(?:\.\d+)?)")


def _parse_translate(transform: str) -> Tuple[float, float, bool]:
    if not transform:
        return 0.0, 0.0, False
    tx, ty, found = 0.0, 0.0, False
    for m in _TRANSLATE_RE.finditer(transform):
        tx += float(m.group(1))
        ty += float(m.group(2)) if m.group(2) is not None else 0.0
        found = True
    return tx, ty, found


def _num_prefix(val: Optional[str]) -> Optional[float]:
    if not val:
        return None
    m = _NUM_PREFIX_RE.match(val)
    return float(m.group(1)) if m else None


def _svg_text_overlaps(svg_text: str) -> List[str]:
    """Heuristic bounding-box collision check for SVG <text> labels (supports <g transform='translate(...)'>)."""
    boxes: List[Tuple[float, float, float, float, str]] = []
    parsed_xml = False
    try:
        root_el = ET.fromstring(svg_text)
        parsed_xml = True

        def _walk(el: ET.Element, tx: float, ty: float, has_tr: bool) -> None:
            dx, dy, tr = _parse_translate(el.attrib.get("transform", ""))
            nx, ny, ntr = tx + dx, ty + dy, has_tr or tr
            tag = el.tag.rsplit("}", 1)[-1].lower()
            if tag == "text":
                label = _norm_space("".join(el.itertext()))
                if label:
                    xv = _num_prefix(el.attrib.get("x"))
                    yv = _num_prefix(el.attrib.get("y"))
                    if xv is not None and yv is not None:
                        x, y = xv + nx, yv + ny
                    elif ntr:
                        x, y = (xv or 0.0) + nx, (yv or 0.0) + ny
                    else:
                        x, y = None, None
                    if x is not None and y is not None:
                        style = el.attrib.get("style", "")
                        fs = _num_prefix(el.attrib.get("font-size"))
                        if fs is None:
                            ms = re.search(r"font-size\s*:\s*([-+]?\d+(?:\.\d+)?)", style)
                            fs = float(ms.group(1)) if ms else 10.0
                        w = max(fs * 0.55 * len(label), fs)
                        h = fs * 0.9
                        anchor = el.attrib.get("text-anchor")
                        if not anchor:
                            ma = re.search(r"text-anchor\s*:\s*(\w+)", style)
                            anchor = ma.group(1) if ma else "start"
                        if anchor == "middle":
                            x0, x1 = x - w / 2, x + w / 2
                        elif anchor == "end":
                            x0, x1 = x - w, x
                        else:
                            x0, x1 = x, x + w
                        boxes.append((x0, y - h, x1, y, label))
            for child in el:
                _walk(child, nx, ny, ntr)

        _walk(root_el, 0.0, 0.0, False)
    except ET.ParseError:
        parsed_xml = False

    if not parsed_xml:
        for attrs, raw in SVG_TEXT_BOX_RE.findall(svg_text):
            label = _norm_space(re.sub(r"<[^>]+>", " ", raw))
            if not label:
                continue
            x = _attr_float(attrs, "x")
            y = _attr_float(attrs, "y")
            if x is None or y is None:
                continue
            fs = _attr_float(attrs, "font-size", 10.0) or 10.0
            w = max(fs * 0.55 * len(label), fs)
            h = fs * 0.9
            anchor = (re.search(r'text-anchor\s*=\s*["\'](\w+)', attrs) or [None, "start"])[1]
            if anchor == "middle":
                x0, x1 = x - w / 2, x + w / 2
            elif anchor == "end":
                x0, x1 = x - w, x
            else:
                x0, x1 = x, x + w
            boxes.append((x0, y - h, x1, y, label))
    overlaps: List[str] = []
    for i in range(len(boxes)):
        ax0, ay0, ax1, ay1, al = boxes[i]
        for j in range(i + 1, len(boxes)):
            bx0, by0, bx1, by1, bl = boxes[j]
            ox = min(ax1, bx1) - max(ax0, bx0)
            oy = min(ay1, by1) - max(ay0, by0)
            if ox > 2.0 and oy > 2.0:
                overlaps.append(f"'{al[:24]}' overlaps '{bl[:24]}'")
                if len(overlaps) >= 3:
                    return overlaps
    return overlaps


_N = r"\d+[a-h]?\b(?!\.\d)"
# "Table 5 of Smith", "their Table 5", "Smith et al. (Table 5) [@smith2020]" point into somebody else's paper
DISPLAY_MENTION_RE = re.compile(
    rf"(?<!their )(?<!['’]s )(?<!et al\. \()\b(?:(Fig|Tab)(?:ure|le|\.)?\s*({_N})|(Fig|Tab)(?:ures|les|s\.?)\s*({_N}(?:\s*(?:,|and|&|to|[–-])\s*{_N})*))"
    rf"(?!\s*(?:of|in|from)\s+(?:[A-Z@\[]|the (?:original|cited)))", re.I)


def ghost_display_items(ms_text: str, figure_captions: List[str]) -> List[str]:
    """Figures and tables the text points to that the paper does not hold. One without a number is counted in order."""
    images = [cap for cap, _ in rosjournal.CAPTIONED_IMAGE_RE.findall(ms_text)]
    n_tables = len(re.findall(r"^\|?[ :|-]*-{2,}[ :|-]*\|[ :|-]*$|\\begin\{(?:long)?table", ms_text, re.M))
    have = {"fig": {str(i + 1) for i in range(len(images))}, "tab": {str(i + 1) for i in range(n_tables)}}
    for cap in images + figure_captions:
        have["fig"].update(re.findall(r"^\W*Fig(?:ure)?\.?\s*(\d+)", cap, re.I))
    have["tab"].update(re.findall(r"^(?:Table:|:)?\W*Table\s*(\d+)\s*[.:|—–-]", ms_text, re.I | re.M))
    prose = re.sub(r"\[[^\]\n]*@[^\]\n]*\]", " [@] ", ms_text)  # "[@smith2020, Table 5]" is a place in that paper
    ghosts = []
    for one, n, many, ns in DISPLAY_MENTION_RE.findall(prose):
        kind = (one or many).lower()
        ghosts += [f"{'Figure' if kind == 'fig' else 'Table'} {i}" for i in re.findall(r"\d+", n or ns) if i not in have[kind]]
    return sorted(set(ghosts))


def check_figure_consistency(root: Path, keyed_codes: Optional[set] = None) -> Report:
    """Panel letters exist, axis labels have units, legend matches series, no SVG text overlap, clean var names. [C121]"""
    rep = Report("figure consistency")
    keyed = keyed_codes or set()
    manifest_rows = read_csv(root / "ledgers/FIGURE_MANIFEST.csv")
    ms_text = "\n".join(strip_code(body_without_references(read_text(p))) for p in manuscript_files(root))
    prov_vals = {(r.get("value") or "").strip() for r in read_csv(root / "ledgers/NUMBER_PROVENANCE.csv") if r.get("value")}

    # Map figure numbers -> known panels from caption + SVG text (with sequential index fallback when 'Fig. N' omitted)
    fig_panels: Dict[str, set] = {}
    seq_idx = 0
    for cap, path in rosjournal.CAPTIONED_IMAGE_RE.findall(ms_text):
        seq_idx += 1
        m = re.match(r"^\s*Fig(?:ure)?\.?\s*(\d+)", cap, re.I)
        fnum = m.group(1) if m else str(seq_idx)
        panels = set(PANEL_TOKEN_RE.findall(cap.lower()))
        svg_p = _safe_project_path(root, f"manuscript/{path}")
        if not (svg_p and svg_p.is_file()):
            svg_p = _safe_project_path(root, path)
        if svg_p and svg_p.is_file() and svg_p.suffix.lower() == ".svg":
            panels.update(re.findall(r"\(([a-h])\)", rosmanu.svg_text(svg_p) or ""))
        if m or panels:
            fig_panels.setdefault(fnum, set()).update(panels)
    for ghost in ghost_display_items(ms_text, [r.get("caption") or "" for r in manifest_rows]):
        rep.block(f"the manuscript points to {ghost}, but the paper holds no such {ghost.split()[0].lower()}: correct the number or "
                  f"add it [C121, E66]")
    # Verify every panel letter referenced in prose exists on that figure
    for m in re.finditer(r"\bFig(?:ure)?\.?\s*(\d+)\s*\(?([a-h])\)?(?![A-Za-z])", ms_text, re.I):
        fnum, letter = m.group(1), m.group(2).lower()
        if fnum in fig_panels and letter not in fig_panels[fnum]:
            rep.block(
                f"manuscript references Fig. {fnum}({letter}) but panel '({letter})' is not present in "
                f"Fig. {fnum}'s caption or SVG labels [C121]"
            )

    for row in manifest_rows:
        fig_rel = row.get("figure_file", "")
        script_rel = row.get("script", "")
        if not fig_rel:
            continue
        # 0) Numbers in manifest caption must appear in NUMBER_PROVENANCE.csv (decimals / percentages; ignore 3-part semver)
        cap_txt = (row.get("caption") or "").strip()
        if cap_txt:
            cap_no_ver = _SEMVER_RE.sub(" ", cap_txt)
            for num in re.findall(r"(?<![A-Za-z0-9_.])(?:-?\d+\.\d+%?)(?![A-Za-z0-9_])", cap_no_ver):
                if num not in prov_vals and num.rstrip("%") not in prov_vals:
                    rep.block(
                        f"{fig_rel}: manifest caption reports number '{num}' not found in ledgers/NUMBER_PROVENANCE.csv [C121]"
                    )
        fig_path = _safe_project_path(root, fig_rel)
        # 1) SVG text overlap + raw snake_case variable names inside drawn figure text
        if fig_path and fig_path.is_file() and fig_path.suffix.lower() == ".svg":
            svg_raw = read_text(fig_path)
            for ov in _svg_text_overlaps(svg_raw):
                rep.block(f"{fig_rel}: overlapping SVG text labels detected ({ov}) [C121]")
            drawn = rosmanu.svg_text(fig_path) or ""
            raw_vars = sorted({v for v in SNAKE_VAR_RE.findall(drawn) if not v.startswith("fig_") and v not in keyed})
            if raw_vars:
                rep.block(
                    f"{fig_rel}: raw snake_case variable name(s) {', '.join(raw_vars[:4])} drawn in figure; "
                    f"use plain human-readable labels matching the manuscript text [C121]"
                )
        # 2) Script axis units & legend-series parity (only for code scripts, not flowchart JSON)
        script_path = _safe_project_path(root, script_rel) if script_rel else None
        if script_path and script_path.is_file() and script_path.suffix.lower() in {".py", ".r"}:
            src = read_text(script_path)
            for _kind, lbl in _extract_axis_labels(src, script_path.suffix.lower() == ".py"):
                if not AXIS_UNIT_HINT_RE.search(lbl):
                    rep.block(
                        f"{fig_rel}: {script_rel} axis/colourbar label {lbl!r} has no unit or scale "
                        f"(add units in parentheses, e.g. '{lbl} (t/ha)' or '(%)') [C121]"
                    )
            leg_m = LEGEND_LABELS_RE.search(src)
            if leg_m:
                leg_items = [x.strip() for x in leg_m.group(1).split(",") if x.strip()]
                series_n = len(PLOT_SERIES_RE.findall(src))
                if series_n and len(leg_items) != series_n:
                    rep.block(
                        f"{fig_rel}: {script_rel} explicit legend has {len(leg_items)} entries for {series_n} "
                        f"labelled plot series [C121]"
                    )
    return rep


# ----------------------------------------------------------------------------- C122: Advanced statistics correctness

RESAMPLED_RE = re.compile(r"gap|boot|diff|perm|resampl|null", re.I)
MEAN_OF_COMPARISON_RE = re.compile(r"\bmean\s*\((?:[^()\n]|\([^()\n]*\))*?[<>]")
P_FROM_COMPARISON_RE = re.compile(
    r"^\s*p(?:_?val\w*|_(?:boot|perm|null|emp|one|two)\w*)?\s*=[^=\n]*[<>][^\n]*(?:\.mean\(|\)\s*/)", re.I)


def _naive_resampling_p(line: str, script: str) -> bool:
    """A resampling p-value taken as a plain share of the resamples, so that it can be 0."""
    if "+ 1" in line or "+1" in line:
        return False
    mean = MEAN_OF_COMPARISON_RE.search(line)
    return bool(mean and RESAMPLED_RE.search(mean.group(0))
                or P_FROM_COMPARISON_RE.search(line) and re.search(r"boot|perm|resampl|\bnull", script, re.I))


HOLM_P_CLAIM_RE = re.compile(
    r"holm[^\n]{0,80}(?:below|<|less than)\s*1\s*/\s*(\d[\d,]*)",
    re.I,
)
PVAL_TEXT_RE = re.compile(r"\bp\s*[=<>]\s*\.?\d", re.I)
CI_EFFECT_RE = re.compile(
    r"(?i:\b(?:CI|confidence\s+interval|credible\s+interval|95%|±|SD|SE|IQR|effect\s+size|Cohen|hedge|gap|RMSE|MAE|R2|R²)\b)|\b(?:OR|HR|RR)\b"
)
OUTLIER_WORD_RE = re.compile(r"\b(?:outlier|extreme|skew(?:ed|ness)?|kurtosis|heavy[- ]tail|influential|winsor|trim|robust)\b", re.I)


def _walk_numbers(obj, prefix: str = "") -> List[Tuple[str, float]]:
    out: List[Tuple[str, float]] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            out.extend(_walk_numbers(v, f"{prefix}.{k}" if prefix else str(k)))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            out.extend(_walk_numbers(v, f"{prefix}[{i}]"))
    elif isinstance(obj, (int, float)) and not isinstance(obj, bool) and math.isfinite(float(obj)):
        out.append((prefix, float(obj)))
    return out


def _stats_cache_path(root: Path) -> Optional[Path]:
    """External POSIX stat-keyed cache path for results/*.json scan (disabled on Windows)."""
    if os.name == "nt":
        return None
    xdg = os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
    h = hashlib.sha256(str(root.resolve()).encode("utf-8")).hexdigest()[:16]
    return Path(xdg) / "q1-research-os" / "stats_rigor" / f"{h}.json"


def _load_stats_cache(path: Optional[Path]) -> Dict[str, dict]:
    if path is None or not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict) and data.get("schema") == 2 and isinstance(data.get("entries"), dict):
            return data["entries"]
    except (OSError, ValueError):
        pass
    return {}


def _save_stats_cache(root: Path, path: Optional[Path], entries: Dict[str, dict]) -> None:
    if path is None or not (root / ".ros").is_dir():
        return
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_text(path, json.dumps({"schema": 2, "entries": entries}))
    except OSError:
        pass


def check_stats_rigor(root: Path, strict_ci: bool = False) -> Report:
    """Bootstrap (k+1)/(B+1), Holm bound vs m hypotheses, vacuous CV controls, outliers, temporal coverage. [C122]"""
    rep = Report("statistics rigor")
    # 1) Code-level checks in analysis/
    analysis_dir = root / "analysis"
    for f in sorted(analysis_dir.rglob("*.py")) if analysis_dir.is_dir() else []:
        if "tests" in f.relative_to(analysis_dir).parts or "__pycache__" in f.parts:
            continue
        rel = f.relative_to(root).as_posix()
        text = read_text(f)
        for ln, line in enumerate(text.splitlines(), 1):
            if _naive_resampling_p(line, text):
                rep.block(
                    f"{rel}:{ln} computes a bootstrap/permutation p-value without +1 smoothing; "
                    f"use (k + 1) / (B + 1) (Phipson & Smyth 2010) so p is never 0 [C122]"
                )
        # Detect vacuous size-matching cap: KFold(k) vs GroupKFold(k) with cap = mean(len(t) for t in group_kfold)
        m_kf = re.search(r"KFold\s*\(\s*(?:n_splits\s*=\s*)?(\d+)", text)
        m_gk = re.search(r"GroupKFold\s*\(\s*(?:n_splits\s*=\s*)?(\d+)", text)
        if m_kf and m_gk:
            kf, gk = m_kf.group(1), m_gk.group(1)
            if kf == gk and re.search(r"train_cap\s*=\s*int\s*\(\s*(?:np\.)?mean\s*\(\s*\[\s*len\(", text):
                rep.block(
                    f"{rel}: size-matching cap equals mean GroupKFold({gk}) training size which matches KFold({kf}) "
                    f"(vacuous control: verify subsampling actually reduces training size or use smaller cap) [C122]"
                )

    # 2) Results-level checks: vacuous equal CV metrics + extreme skewness/kurtosis outlier disclosure
    ms_text = "\n".join(strip_code(body_without_references(read_text(p))) for p in manuscript_files(root))
    results_dir = root / "results"
    has_ci_in_results = False
    cache_path = _stats_cache_path(root)
    cache = _load_stats_cache(cache_path)
    cache_dirty = False
    seen_rels = set()
    all_skew_hits: List[Tuple[str, str, float]] = []
    for jf in sorted(results_dir.rglob("*.json")) if results_dir.is_dir() else []:
        rel = jf.relative_to(root).as_posix()
        seen_rels.add(rel)
        try:
            st = jf.stat()
            sig = f"{st.st_size}:{st.st_mtime_ns}:{st.st_ctime_ns}:{st.st_ino}"
        except OSError:
            sig = None
        cached = cache.get(rel) if sig is not None else None
        if isinstance(cached, dict) and cached.get("sig") == sig:
            if cached.get("malformed"):
                rep.block(cached["malformed"])
                continue
            if cached.get("has_ci"):
                has_ci_in_results = True
            for msg in cached.get("vacuous", ()):
                rep.block(msg)
            for k, v in cached.get("skew_hits", ()):
                all_skew_hits.append((rel, k, v))
            continue
        try:
            data = json.loads(read_text(jf))
        except ValueError as exc:
            err_msg = f"{rel}: malformed JSON in results/ ({exc}) [C122]"
            rep.block(err_msg)
            if sig is not None:
                cache[rel] = {"sig": sig, "malformed": err_msg}
                cache_dirty = True
            continue
        flat = dict(_walk_numbers(data))
        file_ci = False
        vacuous_msgs: List[str] = []
        skew_hits: List[Tuple[str, float]] = []
        # Check vacuous identical random vs sizematched RMSE
        for k, v in flat.items():
            if "ci" in k.lower():
                has_ci_in_results = True
                file_ci = True
            if k.endswith("rmse_random.mean") or k.endswith("rmse_random"):
                alt = k.replace("rmse_random", "rmse_random_sizematched")
                if alt in flat and math.isclose(v, flat[alt], abs_tol=1e-12, rel_tol=1e-12):
                    msg = (
                        f"{rel}: {k} ({v}) equals {alt} ({flat[alt]}) identically; "
                        f"the size-matched CV control had no effect (vacuous control) [C122]"
                    )
                    rep.block(msg)
                    vacuous_msgs.append(msg)
            if ("skew" in k.lower() and abs(v) > 2.0) or ("kurt" in k.lower() and v > 7.0):
                skew_hits.append((k, v))
                all_skew_hits.append((rel, k, v))
        if sig is not None:
            cache[rel] = {"sig": sig, "has_ci": file_ci, "vacuous": vacuous_msgs, "skew_hits": skew_hits}
            cache_dirty = True
    for rel, k, v in all_skew_hits:
                if ms_text and not OUTLIER_WORD_RE.search(ms_text):
                    rep.block(
                        f"{rel}: {k} = {v:.2f} indicates severe non-normality/outliers, but the manuscript "
                        f"never reports outliers, skewness, or heavy-tailed residuals [C122]"
                    )
    stale_keys = [k for k in cache if k not in seen_rels]
    for k in stale_keys:
        cache.pop(k, None)
        cache_dirty = True
    if cache_dirty and cache_path is not None:
        _save_stats_cache(root, cache_path, cache)

    # 3) Holm multiplicity bound vs protocol hypothesis count m (or explicit m>=2 in manuscript)
    prot_hyps = sorted(set(re.findall(r"\bH\d+\b", read_text(root / "protocol/PROTOCOL.md"))))
    m_count = len(prot_hyps)
    if m_count < 2 and ms_text:
        mm = re.search(r"\bm\s*=\s*(\d+)\b", ms_text)
        if mm:
            m_count = int(mm.group(1))
    if m_count >= 2 and ms_text:
        for m in HOLM_P_CLAIM_RE.finditer(ms_text):
            b_val = int(m.group(1).replace(",", ""))
            if b_val >= 10:
                rep.block(
                    f"manuscript claims a Holm-adjusted bootstrap p-value below 1/{b_val} across {m_count} "
                    f"hypotheses; Holm multiplies the smallest p-value by m={m_count}, so the minimum "
                    f"possible bound is {m_count}/{b_val + 1} [C122]"
                )

    # 4) Effect sizes & CIs reported alongside p-values in Results
    if ms_text and (strict_ci or has_ci_in_results):
        res_sec = re.search(r"^##\s+\d*\.?\s*Results\b(.*?)(?=^##\s|\Z)", ms_text, re.M | re.S | re.I)
        if res_sec and PVAL_TEXT_RE.search(res_sec.group(1)) and not CI_EFFECT_RE.search(res_sec.group(1)):
            rep.block("Results reports p-values without effect sizes or uncertainty intervals (CI/SD/SE) [C122]")

    # 5) Temporal / forward split period coverage against data/processed/*.csv
    splits_dir = root / "results/splits"
    proc_dir = root / "data/processed"
    if splits_dir.is_dir() and proc_dir.is_dir():
        proc_years: set = set()
        for cf in sorted(proc_dir.glob("*.csv")):
            for r in read_csv(cf):
                yr = r.get("year") or r.get("Year")
                if yr and yr.isdigit():
                    proc_years.add(int(yr))
        if proc_years:
            max_yr = max(proc_years)
            full_proto = read_text(root / "protocol/PROTOCOL.md")
            dev_text = full_proto[len(protocol_core(root)):]
            for sf in sorted(splits_dir.glob("*.csv")):
                if not re.search(r"forward|temporal|time", sf.stem, re.I):
                    continue
                test_years = {int(r["group"]) for r in read_csv(sf)
                              if r.get("split") == "test" and (r.get("group") or "").isdigit()}
                if test_years and max(test_years) < max_yr - 1 and str(max_yr) not in dev_text:
                    rep.block(
                        f"{sf.relative_to(root).as_posix()}: temporal test folds stop at {max(test_years)} "
                        f"while processed data extend to {max_yr}; cover the full period or log the exclusion "
                        f"in protocol Deviations [C122]"
                    )
    return rep


# ----------------------------------------------------------------------------- C123: Data-cleaning truth

DICT_COMP_JOIN_RE = re.compile(r"\{\s*(\(?)\s*(\w+)\[[^\]]+\][^}]*:\s*[^}\n]+\bfor\s+\2\s+in\b")
KEY_GUARD_RE = re.compile(r"\b(?:duplicated|drop_duplicates|assert\b|if\s+.*\bin\s+|ValueError|KeyError|duplicate)\b")


def _csv_data_rows(path: Path) -> Optional[int]:
    if not path.is_file():
        return None
    try:
        with path.open(encoding="utf-8", errors="replace", newline="") as fh:
            reader = csv.reader(fh)
            next(reader, None)  # header
            return sum(1 for row in reader if any(c.strip() for c in row))
    except OSError:
        return None


def check_cleaning_truth(root: Path) -> Report:
    """Verify cleaning row counts against actual raw/processed CSVs and block unguarded dict-key collisions. [C123]"""
    rep = Report("cleaning truth")
    # 1) Dict-key collision scan on live analysis scripts reading CSVs (skip tests/ and archive/)
    analysis_dir = root / "analysis"
    for f in sorted(analysis_dir.rglob("*.py")) if analysis_dir.is_dir() else []:
        rel_parts = f.relative_to(analysis_dir).parts
        if "tests" in rel_parts or "archive" in rel_parts or "__pycache__" in f.parts:
            continue
        text = read_text(f)
        rel = f.relative_to(root).as_posix()
        # Inspect EVERY dict comprehension join in the file so a guarded first comprehension cannot mask a later one
        src_lines = text.splitlines()
        for m_dc in DICT_COMP_JOIN_RE.finditer(text):
            dc_ln = text[:m_dc.start()].count("\n")
            window = "\n".join(src_lines[max(0, dc_ln - 10):min(len(src_lines), dc_ln + 11)])
            if "ros: allow-lookup" in window:
                continue
            if not KEY_GUARD_RE.search(window):
                # a join on several columns is blocked; a lookup on one column is mostly an identifier, so it warns
                (rep.block if m_dc.group(1) else rep.warn)(
                    f"{rel}:{dc_ln + 1} builds a dict keyed by CSV columns without checking for duplicate or empty keys "
                    f"(silent key-collision risk; assert key uniqueness and reject blank keys before joining) [C123]"
                )

    # 2) Verify DATA_CLEANING_LOG.csv row counts against actual raw & processed files
    rows = read_csv(root / "ledgers/DATA_CLEANING_LOG.csv")
    if not rows:
        return rep
    prev_out: Optional[int] = None
    prev_target: str = ""
    for i, r in enumerate(rows, 2):
        inp = (r.get("input_file") or "").strip()
        outp = (r.get("output_file") or "").strip()
        rule = (r.get("rule") or "").strip()
        rin = to_float(r.get("rows_in", ""))
        rout = to_float(r.get("rows_out", ""))
        if rin is None or rout is None:
            continue
        rin_i, rout_i = int(rin), int(rout)
        if rout_i < rin_i and not rule:
            rep.block(f"ledgers/DATA_CLEANING_LOG.csv:{i} drops {rin_i - rout_i} rows with an empty rule (silent drop) [C123]")
        # If input_file is an actual CSV in data/raw/, enforce project containment and verify actual CSV row count
        if inp.startswith("data/raw/") and inp.lower().endswith(".csv"):
            p_in = _safe_project_path(root, inp)
            if p_in is None:
                rep.block(f"ledgers/DATA_CLEANING_LOG.csv:{i} input_file '{inp}' escapes the project root [C123]")
            else:
                actual_in = _csv_data_rows(p_in)
                if actual_in is None:
                    rep.block(f"ledgers/DATA_CLEANING_LOG.csv:{i} references missing raw CSV '{inp}' [C123]")
                elif actual_in != rin_i:
                    rep.block(
                        f"ledgers/DATA_CLEANING_LOG.csv:{i} claims rows_in={rin_i} for {inp}, "
                        f"but the raw file actually has {actual_in} data rows [C123]"
                    )
        # Sequential chaining on intermediate table steps ("joined" / same output_file)
        if prev_out is not None and inp.lower() in {"joined", "filtered", "panel", prev_target.lower()}:
            if rin_i != prev_out:
                rep.block(
                    f"ledgers/DATA_CLEANING_LOG.csv:{i} breaks row-count chain: previous step output {prev_out} rows "
                    f"but this step starts with rows_in={rin_i} [C123]"
                )
        prev_out, prev_target = rout_i, outp
    # Final rows_out must equal actual row count of final output_file if it is a CSV in data/processed/
    last = rows[-1]
    last_out = (last.get("output_file") or "").strip()
    last_n = to_float(last.get("rows_out", ""))
    if last_out.startswith("data/processed/") and last_out.lower().endswith(".csv") and last_n is not None:
        p_out = _safe_project_path(root, last_out)
        if p_out is None:
            rep.block(f"ledgers/DATA_CLEANING_LOG.csv: output_file '{last_out}' escapes the project root [C123]")
        else:
            actual_out = _csv_data_rows(p_out)
            # several raw files stacked into one table: its rows are the sum of what each file gave
            parts = [r for r in rows if (r.get("output_file") or "").strip() == last_out]
            sources = [(r.get("input_file") or "").strip() for r in parts]
            if len(parts) > 1 and len(set(sources)) == len(sources) and all(s.startswith("data/raw/") for s in sources):
                last_n = sum(to_float(r.get("rows_out", "")) or 0 for r in parts)
            if actual_out is None:
                rep.block(f"ledgers/DATA_CLEANING_LOG.csv: final output_file '{last_out}' does not exist [C123]")
            elif actual_out != int(last_n):
                rep.block(
                    f"ledgers/DATA_CLEANING_LOG.csv: final rows_out={int(last_n)} does not match "
                    f"{last_out} ({actual_out} actual data rows) [C123]"
                )
    return rep


# ----------------------------------------------------------------------------- C124: Ledger integrity & reference completeness

SOURCE_TAG_RE = re.compile(r"\[Source:\s*[^\]]+\]")
LOC_LINE_RE = re.compile(r"^(.+\.md):(\d+)$")


def check_ledger_integrity(root: Path) -> Report:
    """Unique number_id/claim_id + exact file:line binding in CLAIM_SUPPORT.csv. [C124]"""
    rep = Report("ledger integrity")
    # 1) Unique number_id in NUMBER_PROVENANCE.csv
    seen_num: Dict[str, int] = {}
    for ln, r in enumerate(read_csv(root / "ledgers/NUMBER_PROVENANCE.csv"), 2):
        nid = (r.get("number_id") or "").strip()
        if nid:
            if nid in seen_num:
                rep.block(
                    f"ledgers/NUMBER_PROVENANCE.csv:{ln} duplicates number_id '{nid}' "
                    f"(first seen on line {seen_num[nid]}) [C124]"
                )
            else:
                seen_num[nid] = ln

    # 2) Unique claim_id + exact file:line check in CLAIM_SUPPORT.csv
    seen_claim: Dict[str, int] = {}
    for ln, r in enumerate(read_csv(root / "ledgers/CLAIM_SUPPORT.csv"), 2):
        cid = (r.get("claim_id") or "").strip()
        if cid:
            if cid in seen_claim:
                rep.block(
                    f"ledgers/CLAIM_SUPPORT.csv:{ln} duplicates claim_id '{cid}' "
                    f"(first seen on line {seen_claim[cid]}) [C124]"
                )
            else:
                seen_claim[cid] = ln
        loc = (r.get("manuscript_location") or "").strip()
        key = (r.get("citekey") or "").strip()
        m = LOC_LINE_RE.match(loc)
        if m and key:
            rel_f, line_no = m.group(1), int(m.group(2))
            cand = _safe_project_path(root, rel_f)
            if not cand or not cand.is_file():
                cand = _safe_project_path(root, f"manuscript/{rel_f}")
            if not cand or not cand.is_file():
                rep.block(f"ledgers/CLAIM_SUPPORT.csv:{ln} points to missing manuscript file '{rel_f}' [C124]")
            else:
                mlines = read_text(cand).splitlines()
                exact_key = (
                    1 <= line_no <= len(mlines)
                    and bool(re.search(rf"@{re.escape(key)}(?![A-Za-z0-9_.:-])", mlines[line_no - 1]))
                )
                if line_no < 1 or line_no > len(mlines) or f"@{key}" not in mlines[line_no - 1]:
                    rep.block(
                        f"ledgers/CLAIM_SUPPORT.csv:{ln} points '{key}' at {loc}, "
                        f"but @{key} does not occur on line {line_no} (off-by-one or stale line) [C124]"
                    )
                elif not exact_key:
                    rep.block(
                        f"ledgers/CLAIM_SUPPORT.csv:{ln} points '{key}' at {loc}, "
                        f"but only a longer citekey prefix matches on line {line_no} [C124]"
                    )
    return rep


def _docx_text(path: Path) -> Optional[str]:
    try:
        with zipfile.ZipFile(path) as zf:
            xml = zf.read("word/document.xml").decode("utf-8", errors="ignore")
        return re.sub(r"<[^>]+>", " ", xml)
    except (OSError, zipfile.BadZipFile, KeyError):
        return None


def check_reference_completeness(root: Path, strict_unused_bib: bool = False) -> Report:
    """No dangling [Source:] in submission files, rendered References non-empty, all refs.bib entries cited. [C124]"""
    rep = Report("reference completeness")
    bib = parse_bib(root / "refs/refs.bib")
    ms_text = "\n".join(strip_code(body_without_references(read_text(p))) for p in manuscript_files(root))
    cited_ms = set(CITE_RE.findall(ms_text))

    # 1) Uncited refs.bib entries
    if bib:
        background = set(CITE_RE.findall(read_text(root / "understanding/UNDERSTANDING.md")))
        background |= {r.get("citekey", "") for r in read_csv(root / "literature/CLOSEST_WORK.csv")}
        # earlier gates need these entries, so asking to delete them would leave no way through
        for rel in ("PROPOSAL.md", "protocol/PROTOCOL.md", ".ros/domain", "literature", "review", "proposal"):
            for f in [root / rel] if rel.endswith(".md") else sorted((root / rel).glob("*.md")):
                background |= set(CITE_RE.findall(read_text(f)))
        for key in sorted(set(bib) - cited_ms):
            if strict_unused_bib or key not in background:
                rep.block(
                    f"refs/refs.bib entry '{key}' is never cited in manuscript/ "
                    f"(cite it or remove unused entries from the submission bibliography) [C124]"
                )

    # 2) No dangling [Source: ...] markers in final submission files (skip *_DRAFT* / INTERNAL_* / internal QA reports)
    _INTERNAL_SUB_REPORTS = {
        "PACKAGE_MANIFEST.md", "FINAL_REPORT.md", "RENDER_REPORT.md",
        "REWORK_LOG.md", "EDITORIAL_WORKBENCH.md", "HUMAN_SUBMISSION_PLAYBOOK.md",
        "ARCHIVE_MANIFEST.md",
    }
    sub_dir = root / "submission"
    if sub_dir.is_dir():
        for p in sorted(sub_dir.rglob("*")):
            if not p.is_file() or re.search(r"draft|internal", p.name, re.I) or p.name in _INTERNAL_SUB_REPORTS:
                continue
            if p.parent.name in {"guide", "exemplars", "discovery_raw", "pages"}:
                continue
            if p.suffix.lower() in {".md", ".tex", ".txt"}:
                txt = read_text(p)
                if SOURCE_TAG_RE.search(txt):
                    rep.block(
                        f"{p.relative_to(root).as_posix()}: dangling [Source: ...] tag in submission file; "
                        f"strip internal source bindings before submission [C124]"
                    )
            elif p.suffix.lower() == ".docx":
                txt = _docx_text(p)
                if txt is None:
                    rep.block(f"{p.relative_to(root).as_posix()}: unreadable or corrupt Word document [C124]")
                    continue
                if SOURCE_TAG_RE.search(txt):
                    rep.block(
                        f"{p.relative_to(root).as_posix()}: dangling [Source: ...] tag in exported Word document [C124]"
                    )
                if cited_ms and re.search(r"\bReferences\b\s*$", txt.strip(), re.I):
                    rep.block(
                        f"{p.relative_to(root).as_posix()}: References section is empty in exported Word document [C124]"
                    )
                elif cited_ms and re.search(r"\bReferences\b\s+(?:Appendix|Supplementary|Tables?)\b", txt, re.I):
                    rep.block(
                        f"{p.relative_to(root).as_posix()}: References section appears empty before Appendix/Supplementary [C124]"
                    )
        # Check LaTeX submission main file for rendered bibliography
        for tex in sorted((sub_dir / "out").glob("*.tex")) if (sub_dir / "out").is_dir() else []:
            if re.search(r"draft|internal", tex.name, re.I):
                continue
            ttxt = read_text(tex)
            if cited_ms and not re.search(r"\\(?:bibliography|printbibliography|begin\{thebibliography\})", ttxt):
                rep.block(
                    f"{tex.relative_to(root).as_posix()}: LaTeX manuscript has citations but no bibliography command [C124]"
                )
    return rep
