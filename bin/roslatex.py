"""Q1 Research OS v4.0 — LaTeX-first submission, official templates, Aries EM 2025 compliance & pack builder.

Implements C127 (stdlib only):
- Format detection from `submission/REQUIREMENTS.csv` & `submission/JOURNAL_PROFILE.md` (scoped to manuscript/file-format
  rows so cover-letter/supplement rows never disable LaTeX-first enforcement).
- Official publisher template registry (`elsarticle`, `sn-jnl`, `IEEEtran`, `mdpi`, `frontiers`, `plos`, `wiley`,
  `tandf`) with `submission/TEMPLATE_SOURCE.csv` provenance (URL, version, SHA-256), symlink/zip-bomb guards, and
  hard refusal of invented look-alike `.cls`/`.bst` files.
- Faithful Markdown -> LaTeX converter (excludes supplements, enforces project-root path containment + image allowlist,
  escapes `{`/`}`, avoids table-caption double-escaping, filters `references.bib` to cited entries only, flat figures).
- Aries Editorial Manager (March 2025 LaTeX Guide) compliance validator: flat folder (exempts `pages/` preview folder
  in `submission/out/` while keeping `submission/out/pack/` strictly flat), blocks `.latexmkrc`/`latexmkrc`, reserved
  filenames, multi-dot/unsafe names, duplicate basenames, `.tif`, shell-escape/IO primitives, XeLaTeX/Biber directives.
- Hardened compiler wrapper (`-norc -no-shell-escape`, rejects leading-dash filenames, catches timeout/OSError, never
  fakes missing TeX) + strict `.log` verifier.
- Namespace-preserving DOCX XML polish + flat submission pack builder (`submission/out/pack/`, NEVER submits).
"""

from __future__ import annotations

import csv
import functools
import io
import os
import re
import secrets
import shutil
import subprocess
import tarfile
import tempfile
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

import rosio
from rosbase import (
    CITE_RE,
    Report,
    now_utc,
    placeholders,
    read_csv,
    read_text,
    sha256_file,
    strip_code,
)
from roschecks import body_without_references, manuscript_files, parse_bib
import rosjournal
import rosmanu
import rosreq
import rossetup

# --------------------------------------------------------------------------- Official publisher template catalog

TEMPLATE_CATALOG: Dict[str, Dict[str, object]] = {
    "elsarticle": {
        "publisher": "Elsevier",
        "source_url": "https://ctan.org/pkg/elsarticle",
        "doc_class": "elsarticle",
        "class_options": "preprint,12pt",
        "bib_style": "elsarticle-num",
        "required_files": ["elsarticle.cls"],
        "frontmatter": True,
    },
    "sn-jnl": {
        "publisher": "Springer Nature",
        "source_url": "https://www.springernature.com/gp/authors/campaigns/latex-author-support",
        "doc_class": "sn-jnl",
        "class_options": "pdflatex,sn-mathphys-num",
        "bib_style": "sn-mathphys-num",
        "required_files": ["sn-jnl.cls"],
        "frontmatter": False,
    },
    "IEEEtran": {
        "publisher": "IEEE",
        "source_url": "https://ctan.org/pkg/ieeetran",
        "doc_class": "IEEEtran",
        "class_options": "journal",
        "bib_style": "IEEEtran",
        "required_files": ["IEEEtran.cls"],
        "frontmatter": False,
    },
    "mdpi": {
        "publisher": "MDPI",
        "source_url": "https://www.mdpi.com/authors/latex",
        "doc_class": "mdpi",
        "class_options": "article,submit,pdftex",
        "bib_style": "mdpi",
        "required_files": ["mdpi.cls"],
        "frontmatter": False,
    },
    "frontiers": {
        "publisher": "Frontiers",
        "source_url": "https://www.frontiersin.org/guidelines/author-guidelines",
        "doc_class": "frontiersSCNS",
        "class_options": "utf8",
        "bib_style": "Frontiers-Harvard",
        "required_files": ["frontiersSCNS.cls"],
        "frontmatter": False,
    },
    "plos": {
        "publisher": "PLOS",
        "source_url": "https://journals.plos.org/plosone/s/latex",
        "doc_class": "article",
        "class_options": "10pt,letterpaper",
        "bib_style": "plos2025",
        "required_files": ["plos2025.bst"],
        "frontmatter": False,
    },
    "wiley": {
        "publisher": "Wiley",
        "source_url": "https://authorservices.wiley.com/author-resources/Journal-Authors/Prepare/new-journal-design.html",
        "doc_class": "wileyNJDv5",
        "class_options": "AMA,STIX1COL",
        "bib_style": "wileyNJD-AMA",
        "required_files": ["wileyNJDv5.cls"],
        "frontmatter": False,
    },
    "tandf": {
        "publisher": "Taylor & Francis",
        "source_url": "https://authorservices.taylorandfrancis.com/publishing-your-research/writing-your-paper/using-latex/",
        "doc_class": "interact",
        "class_options": "",
        "bib_style": "tfnlm",
        "required_files": ["interact.cls"],
        "frontmatter": False,
    },
}

# A publisher without an entry above: plain LaTeX, which looks like no publisher, never another publisher's class
PLAIN_ARTICLE: Dict[str, object] = {"publisher": "none (plain LaTeX)", "source_url": "https://ctan.org/pkg/latex-base",
                                    "doc_class": "article", "class_options": "12pt", "bib_style": "unsrtnat",
                                    "required_files": [], "frontmatter": False}

STANDARD_TEX_CLASSES = {"article", "report", "book", "letter", "memoir", "scrartcl", "revtex4-2", "revtex4-1"}
TEMPLATE_SOURCE_REL = "submission/TEMPLATE_SOURCE.csv"
TEMPLATE_SOURCE_HEADER = ["publisher", "template_id", "source_url", "version", "file", "sha256", "retrieved_utc"]
TEX_ASSET_EXTS = {".cls", ".bst", ".sty", ".clo"}
ALLOWED_FIG_EXTS = {".pdf", ".eps", ".png", ".jpg", ".jpeg", ".svg"}
MAX_EXTRACT_FILES = 200
MAX_PACKAGE_BYTES = 200 * 1024 * 1024  # a submission zip with its figures
MAX_EXTRACT_BYTES = 20 * 1024 * 1024  # 20 MB total cap against zip/tar bombs

# --------------------------------------------------------------------------- Format detection

WORD_ONLY_RE = re.compile(
    r"\b(?:word\s+only|docx\s+only|microsoft\s+word\s+only|do\s+not\s+submit\s+latex|latex\s+(?:is\s+)?not\s+accepted)\b",
    re.I,
)
LATEX_OK_RE = re.compile(
    r"\b(?:latex|\.tex|elsarticle|sn-jnl|ieeetran|overleaf|tex\s+files?)\b",
    re.I,
)
NON_MANUSCRIPT_EL_RE = re.compile(r"\b(?:cover|supplement|appendix|graphical|highlight|title\s*page|checklist)\b", re.I)


def detect_submission_format(root: Path) -> Tuple[str, str]:
    """Detect required submission format from REQUIREMENTS.csv and JOURNAL_PROFILE.md.

    Scopes format checks to manuscript/file-format rows so 'Word only' on a cover-letter or supplement row
    never disables LaTeX-first enforcement for the main manuscript.
    """
    rows = read_csv(root / "submission/REQUIREMENTS.csv")
    fmt_blobs: List[str] = []
    for r in rows:
        el = (r.get("element") or "").lower()
        if NON_MANUSCRIPT_EL_RE.search(el):
            continue
        req = r.get("requirement") or ""
        quote = r.get("quote") or ""
        if any(k in el for k in ("format", "file", "latex", "manuscript", "template")) or LATEX_OK_RE.search(f"{req} {quote}"):
            fmt_blobs.append(f"{el}: {req} {quote}")
    profile = read_text(root / "submission/JOURNAL_PROFILE.md")
    m = re.search(r"^\s*-\s*(?:Accepted\s+formats?|File\s+format|Template)\s*:\s*(.+)$", profile, re.I | re.M)
    if m and "<" not in m.group(1):  # the template's unfilled <placeholder> says nothing about the journal
        fmt_blobs.append(m.group(1).strip())
    blob = "\n".join(fmt_blobs)
    if not blob.strip():
        return "unspecified", "no file-format row in submission/REQUIREMENTS.csv"
    if WORD_ONLY_RE.search(blob):
        return "docx", "journal requires Word-only submission (LaTeX not accepted)"
    if LATEX_OK_RE.search(blob):
        return "latex", "journal accepts LaTeX -> LaTeX-first submission mandatory [C127]"
    if re.search(r"\b(?:docx?|word)\b", blob, re.I):
        return "docx", "journal specifies Word format without LaTeX"
    return "unspecified", "accepted format ambiguous in REQUIREMENTS.csv"


def _guess_template_id(root: Path) -> str:
    prof = rosjournal.parse_profile(read_text(root / "submission/JOURNAL_PROFILE.md"))
    pub = (prof.get("publisher") or "").lower()
    raw = (read_text(root / "submission/JOURNAL_PROFILE.md") + " " + read_text(root / "submission/REQUIREMENTS.csv")).lower()
    for tid, meta in TEMPLATE_CATALOG.items():
        if tid.lower() in raw or str(meta["publisher"]).lower() in pub:
            return tid
    # a class the researcher installed with `rosctl template fetch <id> --url ... --from ...`
    own = next((r["template_id"] for r in read_csv(root / TEMPLATE_SOURCE_REL)
                if (r.get("file") or "").endswith(".cls") and r.get("template_id")), "")
    return own or "article"


def _template_meta(root: Path, tid: str) -> Dict[str, object]:
    if tid in TEMPLATE_CATALOG:
        return TEMPLATE_CATALOG[tid]
    files = [Path(r["file"]) for r in read_csv(root / TEMPLATE_SOURCE_REL) if r.get("template_id") == tid and r.get("file")]
    cls, bst = ([f.stem for f in files if f.suffix == ext] for ext in (".cls", ".bst"))
    if tid != "article" and not cls:
        raise ValueError(f"template {tid!r} is not installed: run `rosctl template fetch {tid} --url <publisher page> "
                         "--from <archive>`, or leave --template out")
    return {**PLAIN_ARTICLE, **({"doc_class": cls[0], "class_options": ""} if cls else {}), **({"bib_style": bst[0]} if bst else {})}


# --------------------------------------------------------------------------- Official template installation & provenance

def _write_asset_checked(dst_dir: Path, name: str, data: bytes, seen: set, total_bytes: List[int]) -> Path:
    if name in seen:
        raise ValueError(f"duplicate template asset filename '{name}' inside archive")
    if len(seen) >= MAX_EXTRACT_FILES:
        raise ValueError(f"template archive exceeds {MAX_EXTRACT_FILES} asset files")
    if total_bytes[0] + len(data) > MAX_EXTRACT_BYTES:
        raise ValueError(f"template archive exceeds {MAX_EXTRACT_BYTES // (1024 * 1024)} MB limit")
    out = dst_dir / name
    if out.is_symlink():
        raise ValueError(f"refusing to write through symlink: {out}")
    rosio.atomic_write_bytes(out, data)
    seen.add(name)
    total_bytes[0] += len(data)
    return out


def _safe_extract_assets(src: Path, dst_dir: Path) -> List[Path]:
    """Extract official `.cls`/`.bst`/`.sty`/`.clo` files flat into `dst_dir` (blocks ZipSlip, TarSlip, symlinks, bombs)."""
    dst_dir.mkdir(parents=True, exist_ok=True)
    installed: List[Path] = []
    seen: set = set()
    total_bytes = [0]
    if src.is_dir():
        for p in sorted(src.rglob("*")):
            if p.is_symlink() or not p.is_file() or p.suffix.lower() not in TEX_ASSET_EXTS:
                continue
            installed.append(_write_asset_checked(dst_dir, p.name, p.read_bytes(), seen, total_bytes))
        return installed
    if zipfile.is_zipfile(src):
        with zipfile.ZipFile(src) as zf:
            for info in zf.infolist():
                if info.is_dir():
                    continue
                # Reject symlinks inside zip (Unix mode 0o120000)
                if (info.external_attr >> 16) & 0o170000 == 0o120000:
                    continue
                name = Path(info.filename).name
                if ".." in Path(info.filename).parts or not name or Path(name).suffix.lower() not in TEX_ASSET_EXTS:
                    continue
                if info.file_size > MAX_EXTRACT_BYTES:
                    raise ValueError(f"zip entry '{name}' exceeds size cap")
                with zf.open(info) as fh:
                    data = fh.read(MAX_EXTRACT_BYTES + 1)
                installed.append(_write_asset_checked(dst_dir, name, data, seen, total_bytes))
        return installed
    if tarfile.is_tarfile(src):
        with tarfile.open(src) as tf:
            for m in tf.getmembers():
                if not m.isfile() or m.issym() or m.islnk():
                    continue
                name = Path(m.name).name
                if ".." in Path(m.name).parts or not name or Path(name).suffix.lower() not in TEX_ASSET_EXTS:
                    continue
                if m.size > MAX_EXTRACT_BYTES:
                    raise ValueError(f"tar entry '{name}' exceeds size cap")
                fh = tf.extractfile(m)
                if fh is not None:
                    installed.append(_write_asset_checked(dst_dir, name, fh.read(MAX_EXTRACT_BYTES + 1), seen, total_bytes))
        return installed
    if src.is_file() and not src.is_symlink() and src.suffix.lower() in TEX_ASSET_EXTS:
        installed.append(_write_asset_checked(dst_dir, src.name, src.read_bytes(), seen, total_bytes))
        return installed
    raise ValueError(f"unsupported template source: {src} (provide an official .zip, .tar.gz, folder, or .cls/.bst)")


def install_template(
    root: Path,
    template_id: str,
    from_path: Optional[Path] = None,
    source_url: str = "",
    version: str = "",
) -> List[Dict[str, str]]:
    """Install official template assets into `submission/template/` and log SHA-256 in `TEMPLATE_SOURCE.csv`."""
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", template_id or ""):
        raise ValueError(f"invalid template_id {template_id!r}: use letters, digits, _ or - only")
    meta = TEMPLATE_CATALOG.get(template_id)
    if not meta and not source_url:
        raise ValueError(f"unknown template '{template_id}'; choose one of {sorted(TEMPLATE_CATALOG)} or pass --url")
    publisher = str(meta["publisher"]) if meta else template_id
    url = source_url or (str(meta["source_url"]) if meta else "")
    if not re.match(r"^https://", url, re.I):
        raise ValueError("official template requires a verifiable https:// source_url")

    chosen = from_path
    if chosen is None:
        for cand in (
            Path(os.environ.get("Q1_TEMPLATE_CACHE", "")) / template_id if os.environ.get("Q1_TEMPLATE_CACHE") else None,
            rossetup.data_dir() / "templates" / template_id,
        ):
            if cand and cand.exists():
                chosen = cand
                break
    if chosen is None or not chosen.exists():
        raise FileNotFoundError(
            f"no local official archive found for '{template_id}'. Download the official template from {url} "
            f"and run `rosctl template fetch {template_id} --from <archive.zip|dir>`"
        )

    tpl_dir = root / "submission/template"
    installed = _safe_extract_assets(chosen, tpl_dir)
    if not installed:
        raise ValueError(f"no .cls/.bst/.sty/.clo files found inside {chosen}")

    stamp = now_utc()
    existing = {r["file"]: r for r in read_csv(root / TEMPLATE_SOURCE_REL) if r.get("file")}
    for p in installed:
        rel = p.relative_to(root).as_posix()
        existing[rel] = {
            "publisher": publisher,
            "template_id": template_id,
            "source_url": url,
            "version": version or "official",
            "file": rel,
            "sha256": sha256_file(p),
            "retrieved_utc": stamp,
        }
    target = root / TEMPLATE_SOURCE_REL
    target.parent.mkdir(parents=True, exist_ok=True)
    with rosio.atomic_open(target) as fh:
        w = csv.DictWriter(fh, fieldnames=TEMPLATE_SOURCE_HEADER, lineterminator="\n")
        w.writeheader()
        w.writerows(sorted(existing.values(), key=lambda r: r["file"]))
    return list(existing.values())


def verify_template_source(root: Path) -> Report:
    """Verify every local `.cls`/`.bst`/`.sty`/`.clo` file matches official `TEMPLATE_SOURCE.csv` SHA-256. [C127]"""
    rep = Report("official template provenance")
    tpl_dir = root / "submission/template"
    out_dir = root / "submission/out"
    found_assets: List[Path] = []
    for base in (tpl_dir, out_dir):
        if base.is_dir():
            for p in sorted(base.rglob("*")):
                if p.is_file() and p.suffix.lower() in TEX_ASSET_EXTS:
                    found_assets.append(p)
    rows = read_csv(root / TEMPLATE_SOURCE_REL)
    by_rel = {r.get("file", ""): r for r in rows if r.get("file")}
    by_name = {Path(r.get("file", "")).name: r for r in rows if r.get("file")}

    # Always validate \documentclass in submission/out/manuscript.tex even when other template assets are present
    tex = out_dir / "manuscript.tex"
    if tex.is_file():
        dm = re.search(r"\\documentclass(?:\[[^\]]*\])?\{([^}]+)\}", read_text(tex))
        if dm:
            cls_name = dm.group(1).strip()
            known_cls = STANDARD_TEX_CLASSES | {str(m["doc_class"]) for m in TEMPLATE_CATALOG.values()}
            if cls_name not in known_cls and f"{cls_name}.cls" not in by_name:
                rep.block(
                    f"submission/out/manuscript.tex uses unregistered class '{cls_name}'; "
                    f"install an official publisher template via `rosctl template fetch` [C127]"
                )

    if not found_assets:
        return rep
    if not rows:
        rep.block(
            f"found custom LaTeX template asset(s) ({', '.join(p.name for p in found_assets[:5])}) without "
            f"{TEMPLATE_SOURCE_REL}; install an official publisher template via `rosctl template fetch` — "
            f"never invent look-alike classes [C127]"
        )
        return rep

    for p in found_assets:
        rel = p.relative_to(root).as_posix()
        rec = by_rel.get(rel) or by_name.get(p.name)
        if not rec:
            rep.block(
                f"{rel}: unregistered LaTeX template file not in {TEMPLATE_SOURCE_REL}; "
                f"invented/unverified template classes are refused [C127]"
            )
            continue
        url = (rec.get("source_url") or "").strip()
        if not re.match(r"^https?://", url, re.I) or "example." in url.lower():
            rep.block(f"{rel}: {TEMPLATE_SOURCE_REL} source_url '{url}' is not a valid official publisher URL [C127]")
        expected_sha = (rec.get("sha256") or "").strip().lower()
        actual_sha = sha256_file(p).lower()
        if expected_sha != actual_sha:
            rep.block(
                f"{rel}: SHA-256 mismatch vs {TEMPLATE_SOURCE_REL} "
                f"(expected {expected_sha[:12]}, got {actual_sha[:12]}) — template file was modified [C127]"
            )
    return rep


# --------------------------------------------------------------------------- Aries Editorial Manager (March 2025) validator

EM_RESERVED_STEMS = {
    "con", "prn", "aux", "nul",
    *(f"com{i}" for i in range(1, 10)),
    *(f"lpt{i}" for i in range(1, 10)),
}
EM_SAFE_NAME_RE = re.compile(r"^[A-Za-z0-9_-]+(?:\.[A-Za-z0-9]+)?$")
INCLUDEGRAPHICS_RE = re.compile(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}")
FORBIDDEN_TEX_PKGS: List[Tuple[str, re.Pattern]] = [
    ("minted (requires -shell-escape)", re.compile(r"\\usepackage(?:\[[^\]]*\])?\{[^}]*\bminted\b[^}]*\}")),
    ("\\tikzexternalize (requires -shell-escape)", re.compile(r"\\tikzexternalize\b")),
    ("\\write18 (shell execution)", re.compile(r"\\write18\b")),
    ("\\ShellEscape (shell execution)", re.compile(r"\\ShellEscape\b")),
    ("\\input| piped shell command", re.compile(r"\\input\s*[\"']?\|")),
    ("\\openin/\\openout host file I/O", re.compile(r"\\(?:immediate\s*)?(?:openin|openout)\b")),
]
EM_SKIP_NAMES = {"UPLOAD_ORDER.txt", "HUMAN_SUBMISSION_PLAYBOOK.md", "_export.md"}
LATEXMKRC_NAMES = {".latexmkrc", "latexmkrc"}


def check_em_compliance(folder: Path, strict_no_pdf_dup: bool = False, allow_render_pages: bool = True) -> Report:
    """Validate Aries Editorial Manager (March 2025 LaTeX Guide) compliance for a LaTeX submission directory. [C127]"""
    rep = Report("Aries Editorial Manager LaTeX compliance")
    if not folder.is_dir():
        rep.block(f"{folder} does not exist [C127]")
        return rep

    # 0) Block .latexmkrc / latexmkrc Perl execution configs in submission directory
    for rc in LATEXMKRC_NAMES:
        if (folder / rc).exists():
            rep.block(f"'{rc}' found in LaTeX directory: arbitrary Perl execution via latexmkrc is forbidden [C127]")

    # 1) Flat directory: no subfolders with submission assets (allow `pages/` render previews in submission/out/, never in pack/)
    exempt_dirs = {"pack", "__pycache__"} | ({"pages"} if allow_render_pages else set())
    for sub in sorted(folder.iterdir()):
        if sub.is_dir() and sub.name not in exempt_dirs:
            assets = [p for p in sub.rglob("*") if p.is_file()]
            if assets:
                rep.block(
                    f"subfolder '{sub.name}/' inside LaTeX submission directory violates Aries EM March 2025 "
                    f"flat-folder rule (put all .tex, .bib, .cls, .bst, and figure files in one flat folder) [C127]"
                )

    # what TeX itself writes beside the .tex is never uploaded (build_submission_pack leaves it out)
    files = [p for p in sorted(folder.iterdir()) if p.is_file() and p.name not in EM_SKIP_NAMES and not p.name.startswith(".")
             and p.suffix.lower() not in PACK_SKIP_EXTS
             and not (allow_render_pages and p.suffix.lower() == ".docx")]  # the supervisor's Word copy is never packed
    stems: Dict[str, List[str]] = {}
    for p in files:
        name = p.name
        stem = p.stem.lower()
        if stem in EM_RESERVED_STEMS:
            rep.block(f"'{name}': reserved filename rejected by Aries Editorial Manager [C127]")
        if name.count(".") > 1 or not EM_SAFE_NAME_RE.match(name):
            rep.block(
                f"'{name}': violates Aries EM filename rule (use letters/digits/_/- and at most one dot; "
                f"no spaces or multiple dots like fig.1.eps) [C127]"
            )
        if p.suffix.lower() != ".bbl":
            if not strict_no_pdf_dup and p.suffix.lower() == ".pdf" and (folder / f"{p.stem}.tex").is_file():
                continue
            stems.setdefault(stem, []).append(name)

    for stem, names in sorted(stems.items()):
        if len(names) > 1:
            rep.block(
                f"duplicate basename '{stem}' across files ({', '.join(names)}): Aries EM rejects files sharing "
                f"a basename with differing extensions [C127]"
            )

    # Scan .tex, .cls, .sty for dangerous shell-escape/IO primitives and EM graphic/directive rules
    for tex in [p for p in files if p.suffix.lower() in {".tex", ".cls", ".sty"}]:
        txt = read_text(tex)
        for label, rx in FORBIDDEN_TEX_PKGS:
            if rx.search(txt):
                rep.block(f"{tex.name}: uses {label}, which is blocked on Aries Editorial Manager [C127]")
        if tex.suffix.lower() != ".tex":
            continue
        first_lines = "\n".join(txt.splitlines()[:3])
        for m in INCLUDEGRAPHICS_RE.finditer(txt):
            gpath = m.group(1).strip()
            if "/" in gpath or "\\" in gpath or ".." in gpath:
                rep.block(
                    f"{tex.name}: \\includegraphics{{{gpath}}} uses a subfolder path; Aries EM requires flat filenames [C127]"
                )
            if re.search(r"\.tiff?$", gpath, re.I):
                rep.block(
                    f"{tex.name}: \\includegraphics{{{gpath}}} references a .tif/.tiff file; Aries EM cannot include "
                    f".tif in \\includegraphics (convert to PDF/EPS/PNG) [C127]"
                )
        if re.search(r"\\usepackage(?:\[[^\]]*\])?\{[^}]*\b(?:fontspec|xeCJK)\b", txt):
            if not re.search(r"^\s*%\s*!TEX\s+TS-program\s*=\s*xelatex\b", first_lines, re.I | re.M):
                rep.block(
                    f"{tex.name}: uses fontspec/xeCJK without line-1 '%!TEX TS-program = xelatex' required by Aries EM [C127]"
                )
        if re.search(r"\\usepackage\[[^\]]*backend\s*=\s*biber[^\]]*\]\{biblatex\}", txt, re.I):
            if not re.search(r"^\s*%\s*!BIB\s+TS-program\s*=\s*biber\b", first_lines, re.I | re.M):
                rep.block(
                    f"{tex.name}: uses biblatex+biber without '% !BIB TS-program = biber' required by Aries EM [C127]"
                )
    return rep


def write_em_upload_order(folder: Path) -> Path:
    """Write `UPLOAD_ORDER.txt` matching Aries EM March 2025 exact upload order."""
    files = [p.name for p in sorted(folder.iterdir()) if p.is_file() and p.name not in EM_SKIP_NAMES]
    buckets: List[Tuple[str, List[str]]] = [
        ("1. Response to Reviewers (if revision)", [f for f in files if "response" in f.lower()]),
        ("2. Cover Letter / Submission Agreement", [f for f in files if "cover" in f.lower() or "agreement" in f.lower()]),
        ("3. Main LaTeX Manuscript (.tex)", [f for f in files if f.endswith(".tex")]),
        ("4. Bibliography (.bib / .bbl)", [f for f in files if Path(f).suffix.lower() in {".bib", ".bbl"}]),
        ("5. Official Style / Class Files (.cls / .bst / .sty / .clo)", [f for f in files if Path(f).suffix.lower() in TEX_ASSET_EXTS]),
        ("6. Nomenclature Files (.ilg / .nls / .nlo)", [f for f in files if Path(f).suffix.lower() in {".ilg", ".nls", ".nlo"}]),
        ("7. Figures (flat filenames, PDF/EPS/PNG)", [f for f in files if Path(f).suffix.lower() in ALLOWED_FIG_EXTS and not f.startswith("manuscript")]),
    ]
    lines = [
        "Aries Editorial Manager / Production Manager Upload Order (March 2025 Guide)",
        "==========================================================================",
        "Keep ALL files in one flat folder (no subfolders). Upload in the exact order below:",
        "",
    ]
    for title, items in buckets:
        lines.append(title)
        lines.extend(f"  - {item}" for item in (items or ["(none in this submission)"]))
        lines.append("")
    out = folder / "UPLOAD_ORDER.txt"
    rosio.atomic_write_text(out, "\n".join(lines))
    return out


# --------------------------------------------------------------------------- Markdown -> LaTeX converter

_TEX_ESC_MAP = {
    "\\": r"\textbackslash{}",
    "{": r"\{",
    "}": r"\}",
    "&": r"\&",
    "%": r"\%",
    "#": r"\#",
    "_": r"\_",
    "^": r"\^{}",
    "~": r"\textasciitilde{}",
    "$": r"\$",  # a $ outside math is a literal dollar (currency)
}
_TEX_ESC_RE = re.compile(r"([\\{}&%#_^~$])")


# pdflatex's utf8 inputenc has no glyph for these: "Unicode character not set up for use with LaTeX"
_TEX_UNICODE = {"≤": r"$\leq$", "≥": r"$\geq$", "−": r"$-$", "±": r"$\pm$", "×": r"$\times$", "α": r"$\alpha$",
                "β": r"$\beta$", "μ": r"$\mu$", "°": r"\textdegree{}", "–": "--", "—": "---"}
_TEX_UNICODE.update({"γ": r"$\gamma$", "δ": r"$\delta$", "ε": r"$\varepsilon$", "θ": r"$\theta$", "λ": r"$\lambda$",
                     "π": r"$\pi$", "ρ": r"$\rho$", "σ": r"$\sigma$", "τ": r"$\tau$", "φ": r"$\varphi$",
                     "χ": r"$\chi$", "ω": r"$\omega$", "η": r"$\eta$", "κ": r"$\kappa$", "ν": r"$\nu$", "ψ": r"$\psi$",
                     "Δ": r"$\Delta$", "Σ": r"$\Sigma$", "Ω": r"$\Omega$", "→": r"$\rightarrow$", "←": r"$\leftarrow$",
                     "↔": r"$\leftrightarrow$", "≈": r"$\approx$", "≠": r"$\neq$", "∞": r"$\infty$", "√": r"$\surd$",
                     "∼": r"$\sim$", "·": r"$\cdot$", "µ": r"$\mu$", "†": r"\dag{}", "‡": r"\ddag{}", "…": r"\ldots{}",
                     "\u2003": r"\quad{}", "\u2009": r"\,", "\u202f": r"\,", "\u2011": "-"})
_SUP = "⁻⁺⁰¹²³⁴⁵⁶⁷⁸⁹"
_SUB = "₀₁₂₃₄₅₆₇₈₉"
_TEX_SCRIPT_RE = re.compile(f"[{_SUP}]+|[{_SUB}]+")  # a whole run, so 10⁻¹⁵ is one superscript


def _tex_script(m: re.Match) -> str:
    run = m.group(0)
    if run[0] in _SUB:
        return r"\textsubscript{" + run.translate(str.maketrans(_SUB, "0123456789")) + "}"
    return r"\textsuperscript{" + run.translate(str.maketrans(_SUP, "-+0123456789")).replace("-", r"\textminus{}") + "}"


_TEX_UNICODE_RE = re.compile("[" + "".join(_TEX_UNICODE) + "]")
# pandoc's rule: an opening $ has a non-space after it, a closing $ a non-space before it and no digit after it,
# so "costs $50 and $100" stays text
_TEX_MATH_RE = re.compile(r"(\$(?=\S)[^$\n]*?\S\$(?!\d)|\$(?=\S)[^$\s]\$(?!\d))")


def _tex_symbols(text: str) -> str:
    return _TEX_UNICODE_RE.sub(lambda m: _TEX_UNICODE[m.group(0)], _TEX_SCRIPT_RE.sub(_tex_script, text))


def _tex_escape(text: str) -> str:
    """Escape LaTeX special chars (including braces `{`/`}` and `$`) outside inline math `$...$`, and map scientific
    Unicode symbols to LaTeX commands."""
    parts = _TEX_MATH_RE.split(text)
    out: List[str] = []
    for idx, part in enumerate(parts):
        if idx % 2 == 1:
            out.append(part)
            continue
        esc = _TEX_ESC_RE.sub(lambda m: _TEX_ESC_MAP[m.group(1)], part)
        out.append(_tex_symbols(esc))
    return "".join(out)


def _tex_code(text: str) -> str:
    """Code may break after / _ - (never inside a version number): a long path in \\texttt otherwise runs off the page."""
    return re.sub(r"(\\_|[/\-])(?=\w)", r"\1\\allowbreak{}", _tex_escape(text))


def _convert_inline(text: str, cite_cmd: str = "cite") -> str:
    def repl_bracket(m: re.Match) -> str:
        keys = CITE_RE.findall(m.group(1))
        return f"\\{cite_cmd}{{{','.join(keys)}}}" if keys else m.group(0)

    s = re.sub(r"\[([^\]]*@[A-Za-z][^\]]*)\]", repl_bracket, text)
    narrative = "citet" if cite_cmd == "citep" else cite_cmd  # "@doe2024 showed" reads "Doe (2024) showed"
    s = re.sub(r"(?<![\w.])@([A-Za-z][\w:.\-]*\w)", rf"\\{narrative}{{\1}}", s)
    tokens: List[str] = []

    def stash(cmd: str) -> str:
        tokens.append(cmd)
        return f"@@TEX{len(tokens) - 1}@@"

    s = re.sub(r"\\(?:cite|citep|citet)\{[^}]+\}", lambda m: stash(m.group(0)), s)
    s = re.sub(r"<?(https?://[^\s<>{}\\`*\]]+[^\s<>{}\\`*\].,;:)])>?", lambda m: stash(r"\url{" + m.group(1) + "}"), s)
    s = re.sub(r"\*\*([^*\n]+)\*\*", lambda m: stash(r"\textbf{" + _tex_escape(m.group(1)) + "}"), s)
    s = re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)", lambda m: stash(r"\textit{" + _tex_escape(m.group(1)) + "}"), s)
    s = re.sub(r"`([^`\n]+)`", lambda m: stash(r"\texttt{" + _tex_code(m.group(1)) + "}"), s)
    s = _tex_escape(s)
    for i, val in reversed(list(enumerate(tokens))):  # later tokens may contain earlier ones: **bold [@key]**
        s = s.replace(f"@@TEX{i}@@", val)
    return s


def _safe_flat_fig_name(src: Path, used: set) -> str:
    ext = src.suffix.lower()
    stem = re.sub(r"[^A-Za-z0-9_-]+", "_", src.stem).strip("_") or "figure"
    cand = stem
    n = 2
    while cand.lower() in used or cand.lower() in EM_RESERVED_STEMS:
        cand = f"{stem}_{n}"
        n += 1
    used.add(cand.lower())
    return f"{cand}{ext}"


def _resolve_project_figure(root: Path, raw_target: str) -> Path:
    """Resolve a markdown figure path strictly inside `root` with an image extension allowlist."""
    root_res = root.resolve()
    raw_clean = raw_target.strip()
    cand_rel = Path(raw_clean)
    if cand_rel.is_absolute() or bool(cand_rel.drive) or raw_clean.startswith(("/", "\\")):
        raise ValueError(f"refusing absolute figure path '{raw_target}' in manuscript (must be inside project)")
    src = (root / cand_rel).resolve() if (root / cand_rel).is_file() else (root / "manuscript" / cand_rel).resolve()
    if not src.is_relative_to(root_res):
        raise ValueError(f"refusing figure path outside project root: '{raw_target}'")
    if src.suffix.lower() in {".tif", ".tiff"}:
        raise ValueError(
            f"figure '{raw_target}' is .tif/.tiff; Aries Editorial Manager forbids .tif in \\includegraphics "
            "(convert to PDF, EPS, or PNG first)"
        )
    if src.suffix.lower() not in ALLOWED_FIG_EXTS:
        raise ValueError(f"unsupported figure file type '{src.suffix}' for '{raw_target}' (allowed: {sorted(ALLOWED_FIG_EXTS)})")
    return src


_BIB_ACCENTS = {"\u0300": "`", "\u0301": "'", "\u0302": "^", "\u0303": "~", "\u0304": "=", "\u0306": "u", "\u0307": ".",
                "\u0308": '"', "\u030a": "r", "\u030b": "H", "\u030c": "v", "\u0327": "c", "\u0328": "k"}
_BIB_LETTERS = {"ß": r"{\ss}", "ø": r"{\o}", "Ø": r"{\O}", "ł": r"{\l}", "Ł": r"{\L}", "æ": r"{\ae}", "Æ": r"{\AE}",
                "œ": r"{\oe}", "Œ": r"{\OE}", "ı": r"{\i}", "‘": "`", "’": "'", "“": "``", "”": "\'\'", "‐": "-"}
_BIB_MONTH_RE = re.compile(r"(\bmonth\s*=\s*)[{\"]?(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?[}\"]?(?=\s*[,}\n])", re.I)


def _bib_ascii(text: str) -> str:
    """BibTeX counts bytes: it cuts the initial of 'Šimon' in half and the .bbl no longer compiles. Accented letters
    become LaTeX commands, and a Crossref month ('june', 'sept') becomes the three-letter macro BibTeX knows."""
    out = []
    for ch in text:
        base, mark = (unicodedata.normalize("NFD", ch) + " ")[:2]
        if mark in _BIB_ACCENTS:
            out.append("{\\" + _BIB_ACCENTS[mark] + "{" + ({"i": "\\i", "j": "\\j"}.get(base, base)) + "}}")
        else:
            out.append(_BIB_LETTERS.get(ch) or _tex_symbols(ch))
    return _BIB_MONTH_RE.sub(lambda m: m.group(1) + m.group(2).lower(), "".join(out))


_TITLE_CASE_SMALL = {"between", "through", "without", "against", "during", "within", "across", "versus", "toward", "towards"}


def _keep_capitals(title: str) -> str:
    """Most styles print titles in lower case ('mauna loa', 'co2'): brace names and acronyms so that they keep theirs."""
    words = title.split(" ")
    # Title Case Leaves No Long Word In Lower Case; there a capital says nothing about a name
    title_case = not any(len(w) > 5 and w.isalpha() and w.islower() and w not in _TITLE_CASE_SMALL for w in words[1:])
    out = []
    for i, w in enumerate(words):
        acronym = sum(c.isupper() for c in w) > 1 or re.match(r"[A-Z]\d", w)
        name = not title_case and i and w[:1].isupper() and not words[i - 1].endswith((".", ":", "?"))
        out.append(f"{{{w}}}" if acronym or name else w)
    return " ".join(out)


_BIB_TITLE_RE = re.compile(r"(\btitle\s*=\s*\{)([^{}\\$]*)(\})", re.I)
_BIB_DOI_URL_RE = re.compile(r"\burl\s*=\s*[{\"]https?://(?:dx\.)?doi\.org/[^}\"]*[}\"]\s*,?\s*", re.I)


def _filter_cited_bib(root: Path, cited_keys: set, dst: Path) -> int:
    bib_path = root / "refs/refs.bib"
    raw = read_text(bib_path)
    entries = parse_bib(bib_path)
    kept: List[str] = []
    for m in re.finditer(r"(@\w+\s*\{\s*([^,\s]+)\s*,.*?(?=\n@\w+\s*\{|\Z))", raw, re.S):
        block, key = m.group(1).strip(), m.group(2).strip()
        if key in cited_keys and key in entries:
            block = _BIB_TITLE_RE.sub(lambda t: t.group(1) + _keep_capitals(t.group(2)) + t.group(3), block, count=1)
            if re.search(r"\bdoi\s*=", block, re.I):  # the same address would be printed twice
                block = _BIB_DOI_URL_RE.sub("", block)
            kept.append(block)
    rosio.atomic_write_text(dst, _bib_ascii("\n\n".join(kept)) + ("\n" if kept else ""))
    return len(kept)


TABLE_LINE_CHARS = 80  # characters of a 12pt single-column line
TABLE_SMALL_CHARS = 84  # the same line in \footnotesize
TABLE_WRAP_CHARS = 10  # columns with a longer cell may wrap in a wide table
# the journal class numbers tables, figures and sections itself: a number typed in the Markdown would print twice
TABLE_NUMBER_RE = re.compile(r"^\s*(?:Table\s*:\s*)?\*{0,2}(?:Table(?:\s+S?\d+[a-z]?)?\s*[.:—–-]\s*)?\*{0,2}\s*", re.I)
FIGURE_NUMBER_RE = re.compile(r"^\s*\*{0,2}Fig(?:ure)?\.?\s+\d+[a-z]?\s*[.:—–-]\s*\*{0,2}\s*", re.I)
HEADING_NUMBER_RE = re.compile(r"^\d+(?:\.\d+)*\.?\s+")


def _render_md_table(block: List[str], raw_caption: str, cite_cmd: str) -> List[str]:
    rows = [[c.strip() for c in ln.strip().strip("|").split("|")] for ln in block if ln.strip().startswith("|")]
    data_rows = [r for r in rows if not all(re.fullmatch(r"[:\- ]+", c or "-") for c in r)]
    if not data_rows:
        return []
    ncols = max(len(r) for r in data_rows)
    # the longest cell of each column: a table wider than the line wraps its text columns instead of running off the page
    widths = [max(len(r[c]) if c < len(r) else 0 for r in data_rows) for c in range(ncols)]
    wide = sum(widths) + 2 * ncols > TABLE_LINE_CHARS
    if wide:
        wrap = [c for c, w in enumerate(widths) if w > TABLE_WRAP_CHARS]
        # every wrapping column fits its longest word, then the rest of the line is shared by how much text each holds
        need = {c: 3 + max(len(word) for r in data_rows if c < len(r) for word in r[c].split() or [""]) for c in wrap}
        spare = max(0, TABLE_SMALL_CHARS - 2 * ncols - sum(widths) + sum(widths[c] - need[c] for c in wrap))
        want = {c: need[c] + spare * widths[c] / (sum(widths[k] for k in wrap) or 1) for c in wrap}
        size = r"\footnotesize" if spare else r"\scriptsize"  # no room left for the longest words: one size smaller
        scale = len(wrap) / (sum(want.values()) or 1)
        col_spec = "".join(rf">{{\hsize={want[c] * scale:.3f}\hsize\raggedright\arraybackslash}}X" if c in want else "l"
                           for c in range(ncols))
    else:
        col_spec = "l" + "r" * (ncols - 1) if ncols > 1 else "l"
    wide = wide and "X" in col_spec  # tabularx needs at least one X column
    out = [r"\begin{table}[htbp]", r"\centering"]
    if raw_caption:
        cleaned_cap = TABLE_NUMBER_RE.sub("", raw_caption)
        out.append(r"\caption{" + _convert_inline(cleaned_cap or raw_caption, cite_cmd) + "}")
    if wide:
        out += [size, r"\setlength{\tabcolsep}{4pt}"]
    out.append(rf"\begin{{tabularx}}{{\linewidth}}{{{col_spec}}}" if wide else rf"\begin{{tabular}}{{{col_spec}}}")
    out.append(r"\toprule")
    hdr = data_rows[0] + [""] * (ncols - len(data_rows[0]))
    out.append(" & ".join(_convert_inline(c, cite_cmd) for c in hdr) + r" \\")
    out.append(r"\midrule")
    for r in data_rows[1:]:
        padded = r + [""] * (ncols - len(r))
        out.append(" & ".join(_convert_inline(c, cite_cmd) for c in padded) + r" \\")
    out += [r"\bottomrule", r"\end{tabularx}" if wide else r"\end{tabular}", r"\end{table}", ""]
    return out


# LaTeX 2026-06-01 (latex3/latex2e issue 2199, the kernel Overleaf used in 12/2026) loses the font size after every
# \textsuperscript and warns "size <> not available"; a group of its own avoids it and changes nothing on other versions
SUPERSCRIPT_FIX = [
    r"\makeatletter",
    r"\let\rosSup\@textsuperscript\protected\def\@textsuperscript#1{\leavevmode\begingroup\rosSup{#1}\endgroup}",
    r"\let\rosSub\@textsubscript\protected\def\@textsubscript#1{\leavevmode\begingroup\rosSub{#1}\endgroup}",
    r"\makeatother",
]

TABLE_CAP_RAW_RE = re.compile(r"^\s*(?:\*{0,2})(?:Table\s+\d+[a-z]?|Table)(?:\*{0,2})\s*[.:—–-]", re.I)


MARKED_AUTHOR_RE = re.compile(r"\*{0,2}([^*^,;]+?)\*{0,2}\s*\^([^^]+)\^")


def _marked_authors(lines: Sequence[str]) -> Tuple[List[Tuple[str, str, bool]], List[Tuple[str, str]]]:
    """TITLE_PAGE.md authors in pandoc superscript style: '**A. One**^a,\\*^, B. Two^b^' then one '^a^ Department' line
    each. Returns ([(name, marks, corresponding)], [(mark, affiliation)]); empty when no line is written that way."""
    authors = []
    for m in MARKED_AUTHOR_RE.finditer(lines[0] if lines else ""):
        marks = [k.strip(" \\") for k in m.group(2).split(",")]
        name = re.sub(r"^\s*(?:and|&)\s+", "", m.group(1)).strip()
        authors.append((name, ",".join(k for k in marks if k != "*"), "*" in marks))
    affils = [(m.group(1), m.group(2).strip()) for ln in lines[1:] for m in [re.match(r"^\^(\w+)\^\s*(.+)$", ln)] if m]
    return authors, affils


def _flowchart_tex(spec: dict) -> List[str]:
    """The study flowchart set by LaTeX itself: pdfLaTeX cannot place the .svg, and this way its fonts are embedded."""
    boxes = []
    for i, lane in enumerate(spec["lanes"]):
        rgb = [int(rosmanu.FLOW_FILLS[i % len(rosmanu.FLOW_FILLS)][k:k + 2], 16) for k in (1, 3, 5)]
        tint = ",".join(str(round(255 - 0.18 * (255 - c))) for c in rgb)  # the same tint as in the .svg
        items = r"\\".join(r"\textbullet\ " + _tex_escape(str(it)) for it in lane.get("items", []))
        boxes.append(rf"\fcolorbox[RGB]{{136,136,136}}{{{tint}}}{{\begin{{minipage}}[c][8.5\baselineskip][c]{{9em}}\raggedright"
                     rf"\centerline{{\textbf{{{_tex_escape(str(lane.get('label', '')))}}}}}\smallskip {items}\end{{minipage}}}}")
    return [r"\resizebox{\linewidth}{!}{%", "%\n\\ $\\rightarrow$\\ %\n".join(boxes) + "%", "}"]


def export_latex(
    root: Path,
    template_id: str = "",
    out_dir: Optional[Path] = None,
    exclude_files: Optional[Iterable[Path]] = None,
    draft: bool = False,
) -> Dict[str, object]:
    """Faithfully convert checked main Markdown manuscript + ledgers into Aries-EM-compliant official-template LaTeX."""
    tid = template_id or _guess_template_id(root)
    meta = _template_meta(root, tid)
    out = out_dir or (root / "submission/out")
    out.mkdir(parents=True, exist_ok=True)

    tpl_dir = root / "submission/template"
    copied_tpl: List[str] = []
    if tpl_dir.is_dir():
        for p in sorted(tpl_dir.iterdir()):
            if p.is_file() and not p.is_symlink() and p.suffix.lower() in TEX_ASSET_EXTS:
                shutil.copy2(p, out / p.name)
                copied_tpl.append(p.name)

    excl = {p.resolve() for p in (exclude_files or ())}
    files = [p for p in manuscript_files(root) if p.resolve() not in excl] or manuscript_files(root)
    if not files:
        raise ValueError("no manuscript/*.md files found to export")
    raw_md = "\n\n".join(read_text(p) for p in files)
    clean_md = rosjournal.export_markdown(raw_md, keep_sources=False)
    cited_keys = set(CITE_RE.findall(strip_code(body_without_references(clean_md))))

    bib_count = _filter_cited_bib(root, cited_keys, out / "references.bib")

    manifest_caps = {
        Path(r.get("figure_file", "")).name: (r.get("caption") or "").strip()
        for r in read_csv(root / "ledgers/FIGURE_MANIFEST.csv") if r.get("figure_file")
    }

    flow_specs = {Path(r["figure_file"]).name: rosmanu.load_flow_spec(root / r["script"])
                  for r in read_csv(root / "ledgers/FIGURE_MANIFEST.csv")
                  if (r.get("script") or "").endswith(".json") and r.get("figure_file") and (root / r["script"]).is_file()}

    title_page = read_text(root / "submission/TITLE_PAGE.md")
    tm = re.search(r"^#\s+(.+)$", title_page or clean_md, re.M)
    title = tm.group(1).strip() if tm else "Untitled Manuscript"
    author_lines = [ln.strip() for ln in _HTML_COMMENT_RE.sub("", title_page).splitlines()
                    if ln.strip() and not ln.startswith("#")]
    author_str = author_lines[0] if author_lines else "Author"
    affil_str = author_lines[1] if len(author_lines) > 1 else ""
    blind = is_double_blind(root)
    authors, affils = ([], []) if blind else _marked_authors(author_lines)
    if blind:  # names and affiliations stay in submission/TITLE_PAGE.md, uploaded separately [C137]
        author_str, affil_str = "Anonymous (double-blind review)", ""
    highlights = [ln.lstrip("-* ").strip() for ln in read_text(root / "submission/HIGHLIGHTS.md").splitlines()
                  if ln.strip().startswith(("-", "*"))]

    doc_class = str(meta["doc_class"])
    class_opts = str(meta["class_options"])
    bib_style = str(meta["bib_style"])
    author_year = re.search(r"author[\s-]*(?:year|date)|harvard", rosjournal.parse_profile(
            read_text(root / "submission/JOURNAL_PROFILE.md")).get("reference style", ""), re.I)
    if tid == "elsarticle" and author_year:
        bib_style, class_opts = "elsarticle-harv", class_opts + ",authoryear"  # the profile's style, not the numbered default
    if tid == "article" and author_year:
        bib_style = "plainnat"
    cite_cmd = "citep" if bib_style in {"elsarticle-harv", "plainnat"} else "cite"
    use_frontmatter = bool(meta.get("frontmatter"))

    opts_str = f"[{class_opts}]" if class_opts else ""
    lines: List[str] = [
        f"\\documentclass{opts_str}{{{doc_class}}}",
        r"\usepackage[utf8]{inputenc}",
        r"\usepackage[T1]{fontenc}",
        *([r"\renewcommand{\rmdefault}{ptm}"] if tid in {"elsarticle", "article"} else []),  # Times; other classes set their own font
        *([r"\usepackage[%s]{natbib}" % ("authoryear,round" if author_year else "numbers,sort&compress")] if tid == "article" else []),
        r"\usepackage{textcomp}",
        r"\usepackage{amsmath,amssymb}",
        r"\usepackage{graphicx}",
        *([r"\usepackage{xcolor}"] if flow_specs else []),
        r"\usepackage{booktabs,array,tabularx}",
        *SUPERSCRIPT_FIX,
        r"\usepackage[hidelinks]{hyperref}",
        r"\setlength{\emergencystretch}{3em}",  # a line with long words stretches instead of running into the margin
        "",
        r"\begin{document}",
    ]
    if draft:
        lines.append(r"% DRAFT EXPORT - NOT FOR JOURNAL SUBMISSION")
    if use_frontmatter:
        lines += [
            r"\begin{frontmatter}",
            rf"\title{{{_tex_escape(title)}}}",
        ]
        for name, marks, corr in authors:
            lines.append(rf"\author[{marks}]{{{_tex_escape(name)}" + (r"\corref{cor1}" if corr else "") + "}")
        lines += [rf"\affiliation[{mark}]{{organization={{{_tex_escape(text)}}}}}" for mark, text in affils]
        if any(corr for _, _, corr in authors):
            mail = next((m.group(0) for ln in author_lines if ln.startswith((r"\*", "*")) and not ln.startswith("**")
                         for m in [EMAIL_LEAK_RE.search(ln)] if m), "")
            lines.append(r"\cortext[cor1]{Corresponding author." + (f" E-mail: {_tex_escape(mail)}" if mail else "") + "}")
        if not authors:
            lines.append(rf"\author[1]{{{_tex_escape(author_str)}}}")
        if affil_str and not authors:
            lines.append(rf"\affiliation[1]{{organization={{{_tex_escape(affil_str)}}}}}")
    else:
        if authors:
            author_str = ", ".join(f"{name} ({marks})" for name, marks, _ in authors)
            affil_str = "; ".join(f"({mark}) {text}" for mark, text in affils)
        lines += [
            rf"\title{{{_tex_escape(title)}}}",
            rf"\author{{{_tex_escape(author_str)}" + (rf" \\ {_tex_escape(affil_str)}" if affil_str else "") + "}",
            *([r"\date{}"] if tid == "article" else []),
            r"\maketitle",
        ]

    md_lines = clean_md.splitlines()
    numbered = any(re.match(r"^##\s+\d+\.?\s", ln) for ln in md_lines)
    used_stems = {"manuscript", "manuscript_draft", "references"}
    copied_figs: List[str] = []
    in_abstract = False
    abstract_buf: List[str] = []
    keywords: List[str] = []
    body_lines: List[str] = []
    pending_tbl_cap: Optional[str] = None
    in_math = False
    in_list = False
    i = 0
    while i < len(md_lines):
        ln = md_lines[i]
        stripped = ln.strip()
        if i == 0 and stripped.startswith("# "):
            i += 1
            continue
        if stripped == "$$":
            body_lines.append(r"\]" if in_math else r"\[")
            in_math = not in_math
            i += 1
            continue
        if in_math:
            body_lines.append(ln)
            i += 1
            continue

        # Flush pending raw table caption if next non-blank line is not a markdown table
        if pending_tbl_cap is not None and stripped and not stripped.startswith("|"):
            body_lines.append(_convert_inline(pending_tbl_cap, cite_cmd))
            pending_tbl_cap = None

        hm = re.match(r"^(#{2,4})\s+(.+)$", stripped)
        if hm:
            if in_list:
                body_lines.append(r"\end{itemize}")
                in_list = False
            lvl, heading = len(hm.group(1)), hm.group(2).strip()
            if re.match(r"^(?:\d+\.?\s*)?references?\b", heading, re.I):
                break
            if lvl == 2 and re.match(r"^abstract\b", heading, re.I):
                in_abstract = True
                i += 1
                continue
            in_abstract = False
            cmd = {2: "section", 3: "subsection", 4: "subsubsection"}[lvl]
            # numbered headings lose the typed number; a heading left unnumbered among them (Funding) stays unnumbered
            star = "*" if numbered and not HEADING_NUMBER_RE.match(heading) else ""
            body_lines.append(rf"\{cmd}{star}{{{_convert_inline(HEADING_NUMBER_RE.sub('', heading), cite_cmd)}}}")
            i += 1
            continue

        km = rosjournal.KEYWORDS_RE.match(stripped) if use_frontmatter and not keywords else None
        if km:
            keywords = [k.strip(" .*") for k in re.split(r"[;,]", km.group(1)) if k.strip(" .*")]
            i += 1
            continue

        if in_abstract:
            if stripped:
                abstract_buf.append(stripped)
            i += 1
            continue

        fm = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)\s*$", stripped)
        if fm:
            if in_list:
                body_lines.append(r"\end{itemize}")
                in_list = False
            alt_cap, raw_target = fm.group(1).strip(), fm.group(2).strip()
            src = _resolve_project_figure(root, raw_target)
            flow = flow_specs.get(Path(raw_target).name) if src.suffix.lower() == ".svg" else None
            if src.suffix.lower() in {".png", ".svg"}:
                for pref in (".pdf", ".eps"):
                    cand = src.with_suffix(pref)
                    if cand.is_file() and cand.resolve().is_relative_to(root.resolve()):
                        src = cand
                        break
            flat_name = _safe_flat_fig_name(src, used_stems)
            if src.suffix.lower() == ".svg" and not flow:
                raise ValueError(f"LaTeX cannot place {raw_target}: let its script save the same figure as .pdf beside the "
                                 ".svg (matplotlib: savefig('name.pdf')), run it with `rosctl run`, then export again")
            if src.is_file() and not flow:
                shutil.copy2(src, out / flat_name)
                copied_figs.append(flat_name)
            cap = manifest_caps.get(Path(raw_target).name) or manifest_caps.get(src.name) or alt_cap
            label = re.sub(r"[^a-z0-9_]+", "_", Path(flat_name).stem.lower())
            body_lines += [
                r"\begin{figure}[htbp]",
                r"\centering",
                *(_flowchart_tex(flow) if flow else [rf"\includegraphics[width=\linewidth]{{{flat_name}}}"]),
                rf"\caption{{{_convert_inline(FIGURE_NUMBER_RE.sub('', cap), cite_cmd)}}}",
                rf"\label{{fig:{label}}}",
                r"\end{figure}",
                "",
            ]
            i += 1
            continue

        # Capture raw table caption (before optional blank line + markdown table) without double-escaping
        if TABLE_CAP_RAW_RE.match(stripped):
            pending_tbl_cap = stripped
            i += 1
            continue

        if stripped.startswith("|") and i + 1 < len(md_lines) and re.match(r"^\s*\|[\s:|-]+\|\s*$", md_lines[i + 1]):
            if in_list:
                body_lines.append(r"\end{itemize}")
                in_list = False
            tbl_block: List[str] = []
            while i < len(md_lines) and md_lines[i].strip().startswith("|"):
                tbl_block.append(md_lines[i])
                i += 1
            if pending_tbl_cap is None:  # the OS's own convention (C93) puts "Table: ..." after the table
                j = next((k for k in range(i, len(md_lines)) if md_lines[k].strip()), len(md_lines))
                if j < len(md_lines) and rosjournal.TABLE_CAPTION_RE.match(md_lines[j]):
                    pending_tbl_cap, i = rosjournal.TABLE_CAPTION_RE.match(md_lines[j]).group(1), j + 1
            body_lines.extend(_render_md_table(tbl_block, pending_tbl_cap or "", cite_cmd))
            pending_tbl_cap = None
            continue

        bm = re.match(r"^[-*]\s+(.+)$", stripped)
        if bm:
            if not in_list:
                body_lines.append(r"\begin{itemize}")
                in_list = True
            body_lines.append(r"\item " + _convert_inline(bm.group(1), cite_cmd))
            i += 1
            continue
        if in_list and not stripped:
            body_lines.append(r"\end{itemize}")
            in_list = False

        body_lines.append(_convert_inline(ln, cite_cmd) if stripped else "")
        i += 1

    if pending_tbl_cap is not None:
        body_lines.append(_convert_inline(pending_tbl_cap, cite_cmd))
    if in_list:
        body_lines.append(r"\end{itemize}")

    if abstract_buf:
        lines += [r"\begin{abstract}", _convert_inline(" ".join(abstract_buf), cite_cmd), r"\end{abstract}"]
    if use_frontmatter and highlights:
        lines += [r"\begin{highlights}", *(rf"\item {_tex_escape(h)}" for h in highlights), r"\end{highlights}"]
    if keywords:
        lines += [r"\begin{keyword}", r" \sep ".join(_tex_escape(k) for k in keywords), r"\end{keyword}"]
    if use_frontmatter:
        lines.append(r"\end{frontmatter}")

    lines += ["", *body_lines, ""]
    if bib_count > 0:
        lines += [rf"\bibliographystyle{{{bib_style}}}", r"\bibliography{references}", ""]
    lines.append(r"\end{document}")

    tex_name = "manuscript_DRAFT.tex" if draft else "manuscript.tex"
    tex_path = out / tex_name
    rosio.atomic_write_text(tex_path, "\n".join(lines) + "\n")
    order_path = write_em_upload_order(out)
    return {
        "tex": tex_path.relative_to(root).as_posix(),
        "template_id": tid,
        "bib_entries": bib_count,
        "figures": copied_figs,
        "template_files": copied_tpl,
        "upload_order": order_path.relative_to(root).as_posix(),
    }


# --------------------------------------------------------------------------- Compiler wrapper & strict log verifier

OVERFULL_RE = re.compile(r"Overfull \\([hv]box) \((\d+(?:\.\d+)?)pt too (?:wide|high)\)")
MISSING_CHAR_RE = re.compile(r"^Missing character: .+$", re.M)  # TeX drops the character and still exits 0
FLOAT_TOO_LARGE_RE = re.compile(r"Float too large for page by (\d+(?:\.\d+)?)pt")
FONT_WARNING_RE = re.compile(r"^LaTeX Font Warning: (.+)$", re.M)
UNDEFINED_RE = re.compile(
    r"(?:LaTeX Warning: (?:Reference|Citation) `[^']+' on page .* undefined|There were undefined references|There were undefined citations)",
    re.I,
)
TEX_ERR_RE = re.compile(r"^!\s+(.+)$", re.M)


def parse_latex_log(log_text: str, overfull_tol_pt: float = 10.0) -> Report:
    """Strict TeX log audit: 0 errors, 0 undefined references/citations, overfull \\hbox <= tolerance. [C127]"""
    rep = Report("LaTeX compilation log")
    for m in TEX_ERR_RE.finditer(log_text):
        rep.block(f"LaTeX error: {m.group(1).strip()[:160]} [C127]")
    for m in UNDEFINED_RE.finditer(log_text):
        rep.block(f"LaTeX unresolved reference/citation: {m.group(0).strip()[:160]} [C127]")
    for m in OVERFULL_RE.finditer(log_text):
        box, pts = m.group(1), float(m.group(2))
        if pts > overfull_tol_pt:
            rep.block(f"Overfull \\{box} ({pts:.2f}pt > {overfull_tol_pt:.1f}pt tolerance) — fix line/table size [C127]")
        elif pts > 1.0:
            rep.warn(f"Minor overfull \\{box} ({pts:.2f}pt)")
    for txt in dict.fromkeys(m.group(0)[:160] for m in MISSING_CHAR_RE.finditer(log_text)):
        rep.block(f"a character is missing from the PDF: {txt} [C127]")
    for m in FLOAT_TOO_LARGE_RE.finditer(log_text):
        rep.block(f"a table or figure is {m.group(1)}pt taller than the page: split or shrink it [C127]")
    for txt in dict.fromkeys(m.group(1)[:160] for m in FONT_WARNING_RE.finditer(log_text)):
        rep.warn(f"LaTeX font warning (the PDF uses a substitute font or size): {txt}")
    if "Fatal error occurred" in log_text or "no output PDF file produced" in log_text:
        rep.block("LaTeX fatal compilation error: no output PDF produced [C127]")
    return rep


def compile_latex(tex_path: Path, overfull_tol_pt: float = 10.0) -> Tuple[int, Report, str]:
    """Compile `manuscript.tex` safely (`-norc -no-shell-escape`, never fakes missing TeX)."""
    if not tex_path.is_file() or tex_path.name.startswith("-"):
        rep = Report("LaTeX compile")
        rep.block(f"invalid or missing TeX file: {tex_path} [C127]")
        return 1, rep, "invalid tex file"
    for rc in LATEXMKRC_NAMES:
        if (tex_path.parent / rc).exists():
            rep = Report("LaTeX compile")
            rep.block(f"refusing to compile: '{rc}' present in {tex_path.parent} [C127]")
            return 1, rep, "latexmkrc refused"
    first = "\n".join(read_text(tex_path).splitlines()[:2])
    want_xe = bool(re.search(r"TS-program\s*=\s*xelatex", first, re.I))
    latexmk = shutil.which("latexmk")
    engine = shutil.which("xelatex" if want_xe else "pdflatex")
    if not latexmk and not engine:
        rep = Report("LaTeX compile")
        rep.block(
            "LaTeX is not installed on this computer: run `rosctl setup --install` (Studio: Settings > Installed tools), "
            "then compile again. Nothing was compiled [C127]"
        )
        return 2, rep, "TeX toolchain not installed"

    def run(cmd: List[str]) -> "subprocess.CompletedProcess[str]":
        return subprocess.run(cmd, cwd=tex_path.parent, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)

    try:
        proc = run([latexmk, "-norc", "-no-shell-escape", "-xelatex" if want_xe else "-pdf",
                    "-interaction=nonstopmode", "-halt-on-error", tex_path.name]) if latexmk else None
        if engine and (proc is None or (proc.returncode and re.search(r"\bperl\b", proc.stdout + proc.stderr, re.I))):
            once = [engine, "-no-shell-escape", "-interaction=nonstopmode", "-halt-on-error", tex_path.name]
            proc = run(once)  # latexmk is missing, or MiKTeX has it without Perl: the same passes by hand
            if proc.returncode == 0 and shutil.which("bibtex") and "\\bibliography{" in read_text(tex_path):
                run([str(shutil.which("bibtex")), tex_path.stem])
            for _ in range(2 if proc.returncode == 0 else 0):
                proc = run(once)
    except (OSError, subprocess.TimeoutExpired) as exc:
        rep = Report("LaTeX compile")
        rep.block(f"LaTeX compiler failed or timed out: {exc} [C127]")
        return 1, rep, str(exc)

    log_path = tex_path.with_suffix(".log")
    log_text = read_text(log_path) if log_path.is_file() else (proc.stdout + "\n" + proc.stderr)
    rep = parse_latex_log(log_text, overfull_tol_pt=overfull_tol_pt)
    for w in dict.fromkeys(re.findall(r"^Warning--(.+)$", read_text(tex_path.with_suffix(".blg")), re.M)):
        rep.warn(f"BibTeX: {w[:160]}")
    if proc.returncode != 0 and rep.ok:
        rep.block(f"LaTeX compiler exited with code {proc.returncode} [C127]")
    return (0 if proc.returncode == 0 and rep.ok else 1), rep, (proc.stdout + "\n" + proc.stderr)[-2000:]


# --------------------------------------------------------------------------- Upgraded Word (DOCX) XML polish

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def _register_xml_namespaces(xml_bytes: bytes) -> None:
    """Register every xmlns:* prefix declared in the XML so ET.tostring preserves Pandoc/Word namespaces."""
    ET.register_namespace("w", W_NS)
    try:
        for _ev, (prefix, uri) in ET.iterparse(io.BytesIO(xml_bytes), events=("start-ns",)):
            if prefix:
                ET.register_namespace(prefix, uri)
    except ET.ParseError:
        pass


_CORE_IDENTITY_RE = re.compile(r"(<(?:dc:creator|cp:lastModifiedBy)\b[^>]*>)[^<]*(</(?:dc:creator|cp:lastModifiedBy)>)")


def polish_docx(docx_path: Path, line_numbers: bool = False, blind: bool = False, times: bool = False) -> bool:
    """Apply namespace-preserving publication polish to Pandoc DOCX (justified body, centred title/figures, line numbers).
    `blind` (double-blind journal): docProps/core.xml creator and last-modified-by become 'Anonymous' [C137].
    `times`: the theme's heading and text fonts become Times New Roman, as in the LaTeX export.
    Returns False, leaving the file unchanged, when document.xml cannot be parsed (never a silent half-polish)."""
    if not docx_path.is_file() or not zipfile.is_zipfile(docx_path):
        return False
    w = f"{{{W_NS}}}"
    tmp = docx_path.with_name(f".{docx_path.stem}.{secrets.token_hex(4)}.tmp")
    try:
        with zipfile.ZipFile(docx_path, "r") as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
            for item in zin.infolist():
                data = zin.read(item.filename)
                if blind and item.filename == "docProps/core.xml":
                    data = _CORE_IDENTITY_RE.sub(r"\1Anonymous\2", data.decode("utf-8", "replace")).encode("utf-8")
                if times and item.filename.startswith("word/theme/"):
                    data = re.sub(rb'<a:latin typeface="[^"]*"[^>]*/>', b'<a:latin typeface="Times New Roman"/>', data)
                if item.filename == "word/document.xml":
                    _register_xml_namespaces(data)
                    try:
                        root_xml = ET.fromstring(data)
                        body = root_xml.find(f"{w}body")
                        if body is not None:
                            for p in body.findall(f"{w}p"):
                                ppr = p.find(f"{w}pPr")
                                if ppr is None:
                                    ppr = ET.Element(f"{w}pPr")
                                    p.insert(0, ppr)
                                style_el = ppr.find(f"{w}pStyle")
                                style_val = (style_el.get(f"{w}val") or "") if style_el is not None else ""
                                has_drawing = p.find(f".//{w}drawing") is not None
                                jc = ppr.find(f"{w}jc")
                                if jc is None:
                                    jc = ET.SubElement(ppr, f"{w}jc")
                                if has_drawing or style_val.lower() in {"title", "subtitle"}:
                                    jc.set(f"{w}val", "center")
                                elif not style_val.lower().startswith("heading"):
                                    jc.set(f"{w}val", "both")
                            if line_numbers:
                                sect = body.find(f"{w}sectPr")
                                if sect is None:
                                    sect = ET.SubElement(body, f"{w}sectPr")
                                if sect.find(f"{w}lnNumType") is None:
                                    ln_el = ET.SubElement(sect, f"{w}lnNumType")
                                    ln_el.set(f"{w}countBy", "1")
                                    ln_el.set(f"{w}restart", "continuous")
                        data = ET.tostring(root_xml, encoding="utf-8", xml_declaration=True)
                    except ET.ParseError:
                        return False  # corrupt OOXML: keep the original file; the caller reports it
                zout.writestr(item, data)
        os.replace(tmp, docx_path)
    finally:
        tmp.unlink(missing_ok=True)
    return True


def journal_wants_line_numbers(root: Path) -> bool:
    blob = read_text(root / "submission/REQUIREMENTS.csv") + "\n" + read_text(root / "submission/JOURNAL_PROFILE.md")
    return bool(re.search(r"\bline\s+numbers?\b", blob, re.I))


# --------------------------------------------------------------------------- Full submission pack & gate C127

PACK_SKIP_EXTS = {".aux", ".log", ".fls", ".fdb_latexmk", ".out", ".blg", ".toc", ".synctex", ".gz", ".tmp",
                  ".spl"}  # .spl: elsarticle writes one at every compile


def build_submission_pack(root: Path) -> Dict[str, object]:
    """Assemble strictly flat submission pack under `submission/out/pack/` (NEVER submits)."""
    fmt, note = detect_submission_format(root)
    out = root / "submission/out"
    pack = out / "pack"
    if pack.exists():
        shutil.rmtree(pack)
    pack.mkdir(parents=True, exist_ok=True)

    included: List[str] = []
    if fmt == "latex" and (out / "manuscript.tex").is_file():
        for p in sorted(out.iterdir()):
            if (p.is_file() and not p.name.startswith(".") and p.name not in EM_SKIP_NAMES
                    and p.suffix.lower() not in PACK_SKIP_EXTS and "_DRAFT" not in p.name
                    and p.suffix.lower() != ".docx" and p.name != "manuscript_from_word.pdf"):  # LaTeX pack: no Word files
                shutil.copy2(p, pack / p.name)
                included.append(p.name)
    elif (out / "manuscript.docx").is_file():
        shutil.copy2(out / "manuscript.docx", pack / "manuscript.docx")
        included.append("manuscript.docx")
        if (out / "manuscript.pdf").is_file():
            shutil.copy2(out / "manuscript.pdf", pack / "manuscript.pdf")
            included.append("manuscript.pdf")

    for rel in (
        "submission/COVER_LETTER.md",
        "submission/HIGHLIGHTS.md",
        "submission/TITLE_PAGE.md",
        "submission/REPORTING_CHECKLIST.md",
    ):
        src = root / rel
        if src.is_file() and not placeholders(read_text(src)):  # an unfilled template is not something to upload
            shutil.copy2(src, pack / src.name)
            included.append(src.name)

    write_em_upload_order(pack)
    playbook = out / "HUMAN_SUBMISSION_PLAYBOOK.md"  # beside the pack: only files for the journal go into it
    rosio.atomic_write_text(playbook,
        "# Human Submission Playbook\n\n"
        f"- Detected format: **{fmt}** ({note})\n"
        f"- Built: {now_utc()}\n\n"
        "1. Review every file in `submission/out/pack/` and verify `UPLOAD_ORDER.txt`.\n"
        "2. Confirm `rosctl gate submission` passed and you ran `rosctl approve submission`.\n"
        "3. If you submit LaTeX, upload the files to Overleaf (or the portal's own build) and read its log: your computer's "
        "LaTeX version differs from the journal's, so a clean build here does not prove a clean build there.\n"
        "4. Upload the files yourself in the journal portal (Aries Editorial Manager / ScholarOne / etc.).\n"
        "5. **Q1 Research OS NEVER submits on your behalf.**\n")
    included += ["UPLOAD_ORDER.txt"]
    return {"format": fmt, "note": note, "pack_dir": pack.relative_to(root).as_posix(), "files": included}


@functools.lru_cache(maxsize=8)
def _test_package(path: Path, sha: str) -> Tuple[Tuple[str, ...], Tuple[str, ...]]:
    """(blockers, warnings) of one LaTeX .zip, unpacked and compiled in an empty folder as the journal's server does.
    `sha` keys the cache: one process never compiles the same bytes twice."""
    rep = Report(path.name)
    with zipfile.ZipFile(path) as zf, tempfile.TemporaryDirectory() as td:
        infos = [i for i in zf.infolist() if not i.is_dir()]
        if len(infos) > MAX_EXTRACT_FILES or sum(i.file_size for i in infos) > MAX_PACKAGE_BYTES:
            rep.block(f"more than {MAX_EXTRACT_FILES} files or {MAX_PACKAGE_BYTES // 2**20} MB unpacked [C127]")
            return tuple(rep.blockers), tuple(rep.warnings)
        nested = sorted(i.filename for i in infos if re.search(r"[/\\:]", i.filename))
        if nested:
            rep.block(f"has subfolders ({', '.join(nested[:3])}): Editorial Manager cannot build it; put every file at the "
                      "top level of the zip [C127]")
            return tuple(rep.blockers), tuple(rep.warnings)
        for i in infos:
            (Path(td) / i.filename).write_bytes(zf.read(i))
        rep.extend(check_em_compliance(Path(td), allow_render_pages=False))
        mains = [t for t in sorted(Path(td).glob("*.tex")) if re.search(r"^\s*\\documentclass", read_text(t), re.M)]
        if not mains:
            rep.block("no .tex file with \\documentclass [C127]")
        if not rep.ok:
            return tuple(rep.blockers), tuple(rep.warnings)
        for main in mains:
            code, log_rep, _ = compile_latex(main)
            if code == 2:
                rep.warn("not compiled: no TeX on this machine")
            else:
                rep.extend(log_rep)
    return tuple(rep.blockers), tuple(rep.warnings)


def check_latex_packages(root: Path) -> Tuple[Report, int]:
    """Every .zip under submission/out that holds .tex files, however it was built. [C127]"""
    rep, found = Report("LaTeX packages"), 0
    for path in sorted((root / "submission/out").rglob("*.zip")):
        rel = path.relative_to(root).as_posix()
        try:
            with zipfile.ZipFile(path) as zf:
                has_tex = any(n.lower().endswith(".tex") for n in zf.namelist())
            if not has_tex:
                continue
            found += 1
            blockers, warnings = _test_package(path, sha256_file(path))
        except (OSError, RuntimeError, zipfile.BadZipFile) as exc:
            rep.block(f"{rel}: unreadable zip ({exc}) [C127]")
            continue
        for b in blockers:
            rep.block(f"{rel}: {b}")
        for w in warnings:
            rep.warn(f"{rel}: {w}")
    return rep, found


def check_latex_submission(root: Path) -> Report:
    """Enforce LaTeX-first submission, official template provenance, EM compliance & clean compile logs. [C127]"""
    rep = Report("LaTeX submission compliance")
    rep.extend(verify_template_source(root))
    fmt, note = detect_submission_format(root)
    packages, n_packages = check_latex_packages(root)
    rep.extend(packages)
    if fmt == "unspecified":  # passing here would report "PASS" for a check that looked at nothing
        rep.block(f"accepted manuscript format unknown ({note}): copy it from the guide for authors into "
                  "submission/JOURNAL_PROFILE.md, e.g. '- Accepted formats: LaTeX or Word' or '- Accepted formats: Word only' [C127]")
    if fmt != "latex":
        return rep

    out = root / "submission/out"
    tex = out / "manuscript.tex"
    if not tex.is_file() and n_packages:
        return rep  # a hand-built package: its own compile above is the evidence
    if not tex.is_file():
        rep.block(
            "journal accepts LaTeX (see submission/REQUIREMENTS.csv) so LaTeX is mandatory, but "
            "submission/out/manuscript.tex is missing: run `rosctl export-latex` [C127]"
        )
        return rep

    rep.extend(check_em_compliance(out, allow_render_pages=True))
    log = out / "manuscript.log"
    if log.is_file():
        if log.stat().st_mtime < tex.stat().st_mtime:
            rep.block("submission/out/manuscript.log is older than manuscript.tex: re-run `rosctl export-latex --compile` [C127]")
        rep.extend(parse_latex_log(read_text(log)))
    elif (out / "manuscript.pdf").is_file():
        rep.block(
            "submission/out/manuscript.pdf exists without submission/out/manuscript.log: "
            "recompile via `rosctl export-latex --compile` so build logs are verified [C127]"
        )
    elif shutil.which("latexmk") or shutil.which("pdflatex"):
        rep.block(
            "submission/out/manuscript.log not found (TeX compiler is installed on this host): "
            "run `rosctl export-latex --compile` before submitting [C127]"
        )
    else:
        rep.warn(
            "submission/out/manuscript.log not found (no local TeX compiler installed on this host): "
            "compile with `rosctl export-latex --compile` on a TeX-equipped machine before submitting"
        )
    return rep


# --------------------------------------------------------------------------- Double-blind residue verifier [C137, E155]

DOUBLE_BLIND_RE = re.compile(r"\bdouble[- ]?(?:blind|anonymi[sz]ed)\b|(?<!single\s)(?<!single-)\banonymi[sz]ed\s+(?:peer\s+)?review\b", re.I)
SINGLE_OR_OPEN_RE = re.compile(r"\b(?:single[- ]?(?:blind|anonymi[sz]ed)|open\s+peer\s+review|not\s+blinded)\b", re.I)
BLIND_SECTION_RE = re.compile(
    r"^#{1,3}\s*(?:acknowledgements?|author\s+contributions?|funding|conflicts?\s+of\s+interest|competing\s+interests?)\b",
    re.I | re.M,
)
TEX_BLIND_SECTION_RE = re.compile(
    r"\\(?:sub)*section\*?\{\s*(?:acknowledg(?:e)?ments?|author\s+contributions?|funding|conflicts?\s+of\s+interest|"
    r"competing\s+interests?)\b[^}]*\}", re.I)
TEX_NEXT_SECTION_RE = re.compile(r"\\(?:(?:sub)*section\*?\{|end\{document\}|bibliography\{)")
EMAIL_LEAK_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PDF_AUTHOR_RE = re.compile(rb"/Author\s*\(([^)]{2,200})\)")
PDF_AUTHOR_HEX_RE = re.compile(rb"/Author\s*<([0-9A-Fa-f\s]{4,800})>")
XMP_CREATOR_RE = re.compile(rb"<dc:creator>.*?</dc:creator>", re.S)
XMP_LI_RE = re.compile(rb"<rdf:li[^>]*>([^<]{2,200})</rdf:li>")
ANON_NAMES = {"anonymous", "author", "unknown", "anonymous (double-blind review)"}


def pdf_author_values(raw: bytes, pdf: Optional[Path] = None) -> List[str]:
    """Author names in a PDF: Info /Author as literal or UTF-16BE hex string, XMP dc:creator, and `pdfinfo` (which
    also reads compressed object streams) when Poppler is installed."""
    vals = [m.group(1).decode("latin-1", "replace") for m in PDF_AUTHOR_RE.finditer(raw)]
    for m in PDF_AUTHOR_HEX_RE.finditer(raw):
        hx = re.sub(rb"\s", b"", m.group(1))
        try:
            b = bytes.fromhex(hx.decode("ascii"))
        except ValueError:
            continue
        vals.append(b[2:].decode("utf-16-be", "replace") if b[:2] == b"\xfe\xff" else b.decode("latin-1", "replace"))
    for blk in XMP_CREATOR_RE.findall(raw):
        vals += [m.decode("utf-8", "replace") for m in XMP_LI_RE.findall(blk)]
    if pdf is not None and shutil.which("pdfinfo"):
        try:
            out = subprocess.run(["pdfinfo", "-enc", "UTF-8", str(pdf)], capture_output=True, text=True,
                                 encoding="utf-8", errors="replace", timeout=30, stdin=subprocess.DEVNULL).stdout
            vals += [ln.split(":", 1)[1] for ln in out.splitlines() if ln.startswith("Author:")]
        except (OSError, subprocess.TimeoutExpired):
            pass  # the byte scan above still ran  # ros: allow-except pdfinfo is optional
    return [v.strip() for v in vals if v.strip() and v.strip().lower() not in ANON_NAMES]
MAX_DOCX_ENTRIES = 5000
MAX_DOCX_XML_BYTES = 5_000_000


_HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)  # template guidance in TITLE_PAGE.md is not an author line


def is_double_blind(root: Path) -> bool:
    """True when submission/JOURNAL_PROFILE.md or submission/REQUIREMENTS.csv declares double-blind review."""
    blob = read_text(root / "submission/JOURNAL_PROFILE.md") + "\n" + read_text(root / "submission/REQUIREMENTS.csv")
    if not blob.strip():
        return False
    return _affirmed(DOUBLE_BLIND_RE, blob) and not _affirmed(SINGLE_OR_OPEN_RE, blob)


_NEG_BEFORE_RE = re.compile(r"\b(?:not|no|never|neither|nor|rather\s+than|instead\s+of|unlike)\b[^.;\n]{0,25}$", re.I)


def _affirmed(rx: "re.Pattern[str]", blob: str) -> bool:
    """A match that is not negated: "double-blind, not single-blind" must not count as single-blind (fail-open)."""
    return any(not _NEG_BEFORE_RE.search(blob[max(0, m.start() - 40):m.start()]) for m in rx.finditer(blob))


def _title_page_authors(root: Path) -> List[str]:
    tp = _HTML_COMMENT_RE.sub("", read_text(root / "submission/TITLE_PAGE.md"))
    if not tp.strip():
        return []
    names: List[str] = []
    for raw in tp.splitlines():
        line = re.sub(r"^\**\s*authors?\s*\**\s*:\s*\**", "", raw.strip(), flags=re.I)  # 'Authors: A. Smith, B. Jones'
        if not line or line.startswith("#") or ":" in line[:28]:
            continue
        for part in re.split(r"[,;&(]|\band\b", line):
            if re.search(r"@|https?://|university|department|institut|college|laborator", part, re.I):
                break  # the affiliation starts here: what follows on this line is an address, not a person
            cand = re.sub(r"[*†‡\d\[\]()]", "", part).strip()
            words = [w for w in cand.split() if len(w) >= 2 and w[0].isupper()]
            if len(words) >= 2:
                names.append(" ".join(words))
        if names:
            break  # author line sits immediately after the title heading
    return names


def _read_zip_xml_bounded(zf: zipfile.ZipFile, info: zipfile.ZipInfo, rel: str, rep: Report) -> Optional[str]:
    """Stream-read a DOCX XML member up to MAX_DOCX_XML_BYTES + 1; fail closed if oversized (zip-bomb guard)."""
    with zf.open(info) as fh:
        raw = fh.read(MAX_DOCX_XML_BYTES + 1)
    if len(raw) > MAX_DOCX_XML_BYTES:
        rep.block(f"{rel}: DOCX member '{info.filename}' exceeds {MAX_DOCX_XML_BYTES} bytes (zip-bomb guard) [C137, E155]")
        return None
    return raw.decode("utf-8", "replace")


def _check_docx_blind_residue(docx_path: Path, rel: str, rep: Report) -> None:
    """Inspect .docx XML metadata, comments, and tracked changes with fail-closed zip-bomb caps. [C137, E155]"""
    try:
        with zipfile.ZipFile(docx_path, "r") as zf:
            infos = zf.infolist()
            if len(infos) > MAX_DOCX_ENTRIES:
                rep.block(f"{rel}: archive exceeds {MAX_DOCX_ENTRIES} entries (zip-bomb guard) [C137, E155]")
                return
            names = {i.filename: i for i in infos}
            if "docProps/core.xml" in names:
                xml_txt = _read_zip_xml_bounded(zf, names["docProps/core.xml"], rel, rep)
                if xml_txt is not None:
                    for tag in ("creator", "lastModifiedBy"):
                        m = re.search(rf"<[^:>]*:?{tag}[^>]*>([^<]+)</", xml_txt)
                        if m and m.group(1).strip() and m.group(1).strip().lower() not in {"anonymous", "author", "unknown"}:
                            rep.block(
                                f"{rel}: DOCX metadata <{tag}> exposes '{m.group(1).strip()}' in double-blind submission "
                                "(strip document properties before upload) [C137, E155]"
                            )
            if "word/comments.xml" in names:
                cxml = _read_zip_xml_bounded(zf, names["word/comments.xml"], rel, rep)
                if cxml is not None and ("<w:comment " in cxml or "<w:comment>" in cxml):
                    rep.block(f"{rel}: DOCX contains residual review comments (word/comments.xml) [C137, E155]")
            if "word/document.xml" in names:
                dxml = _read_zip_xml_bounded(zf, names["word/document.xml"], rel, rep)
                if dxml is not None:
                    if "<w:ins " in dxml or "<w:del " in dxml:
                        rep.block(f"{rel}: DOCX contains unaccepted tracked changes (w:ins/w:del) [C137, E155]")
    except (OSError, zipfile.BadZipFile) as exc:
        rep.block(f"{rel}: unreadable DOCX archive during blind-review check ({exc}) [C137, E155]")


def check_blind_review(root: Path, force: bool = False) -> Report:
    """Detect identity/metadata/tracked-change residue when double-blind review is declared. [C137, E155]"""
    rep = Report("blind-review residue")
    if not force and not is_double_blind(root):
        return rep
    authors = _title_page_authors(root)
    if not authors:
        rep.block("submission/TITLE_PAGE.md: no author name could be read, so the manuscript cannot be checked for names; "
                  "write a line 'Authors: First Last, First Last' under the title [C137, E155]")
    text_targets = [*manuscript_files(root)]
    out_dir = root / "submission/out"
    if out_dir.is_dir():
        text_targets.extend(sorted(out_dir.glob("*.tex")))

    for path in text_targets:
        rel = path.relative_to(root).as_posix()
        txt = read_text(path)
        for name in authors:
            if re.search(rf"\b{re.escape(name)}\b", txt, re.I):
                rep.block(f"{rel}: exposes author name '{name}' in a double-blind submission [C137, E155]")
        is_tex = path.suffix.lower() == ".tex"
        for m_sec in (TEX_BLIND_SECTION_RE if is_tex else BLIND_SECTION_RE).finditer(txt):
            next_hdr = (TEX_NEXT_SECTION_RE.search(txt, m_sec.end()) if is_tex
                        else re.search(r"^#{1,3}\s+", txt[m_sec.end():], re.M))
            end_pos = (next_hdr.start() if is_tex else m_sec.end() + next_hdr.start()) if next_hdr else len(txt)
            tail = txt[m_sec.end():min(end_pos, m_sec.end() + 600)]
            if not rosreq.is_redacted(tail):
                rep.block(
                    f"{rel}: unblinded '{m_sec.group(0).strip()}' section in double-blind manuscript "
                    "(move to Title Page or mark '[Redacted for peer review]') [C137, E155]"
                )
        for em in EMAIL_LEAK_RE.findall(txt):
            if not em.lower().endswith(("example.com", "example.org")):
                rep.block(f"{rel}: contains email address '{em}' in a double-blind submission [C137, E155]")
                break

    if out_dir.is_dir():
        for docx in sorted(out_dir.glob("*.docx")):
            _check_docx_blind_residue(docx, docx.relative_to(root).as_posix(), rep)
        for pdf in sorted(out_dir.glob("*.pdf")):
            rel_pdf = pdf.relative_to(root).as_posix()
            try:
                raw = pdf.read_bytes()
            except OSError as exc:  # fail closed: an unreadable upload cannot be shown to be anonymous
                rep.block(f"{rel_pdf}: cannot be read for the blind-review check ({exc}) [C137, E155]")
                continue
            for author_val in dict.fromkeys(pdf_author_values(raw, pdf)):
                rep.block(f"{rel_pdf}: PDF author metadata exposes '{author_val}' in double-blind submission [C137, E155]")
    return rep
