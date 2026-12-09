"""Pure-stdlib + Poppler PDF figure & page image extractor with SHA-256 provenance (`C139`, `E159`).

Extracts embedded figures (`pdfimages -png`) and/or rendered pages (`pdftoppm -png`) from
local legal reference PDFs in `literature/pdfs/<key>.pdf` into `literature/figures/<key>/`
with a tamper-checked `FIGURE_EXTRACT_MANIFEST.csv` (source PDF SHA-256 + every output PNG
SHA-256 and pixel dimensions parsed directly from the PNG IHDR header — zero Pillow, zero
AGPL PyMuPDF, zero multi-GB ML weights).

Stdlib only. Python >= 3.9.
"""
from __future__ import annotations

import csv
import hashlib
import re
import shutil
import struct
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import rosaccess
import rosbase

MANIFEST_NAME = "FIGURE_EXTRACT_MANIFEST.csv"
MANIFEST_HEADER = [
    "citekey", "source_pdf", "source_pdf_sha256", "kind", "page",
    "file", "width_px", "height_px", "sha256", "tool", "extracted_utc",
]
VALID_MODES = ("both", "embedded", "pages")
MIN_DPI = 72
MAX_DPI = 300
MAX_RENDER_PAGES = 20
_SAFE_KEY_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,80}$")
_PNG_SIG = b"\x89PNG\r\n\x1a\n"
_POPPLER_HINT = (
    "install poppler tools (`brew install poppler` on macOS, `sudo apt install poppler-utils` on Ubuntu/Debian, "
    "or `winget install oschwartz10612.Poppler` on Windows)"
)


def _now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_png_dimensions(path: Path) -> Tuple[int, int]:
    """Read (width, height) from a PNG IHDR chunk using pure stdlib (zero Pillow)."""
    head = path.read_bytes()[:24]
    if len(head) < 24 or head[:8] != _PNG_SIG or head[12:16] != b"IHDR":
        raise ValueError(f"{path.name} is not a valid PNG file")
    width, height = struct.unpack(">II", head[16:24])
    if width <= 0 or height <= 0:
        raise ValueError(f"{path.name} has invalid PNG dimensions ({width}x{height})")
    return width, height


def parse_page_spec(spec: str, max_pages: int = MAX_RENDER_PAGES) -> List[int]:
    """Parse a 1-based page specification like '1,3-5' into sorted unique page numbers."""
    spec = (spec or "").strip()
    if not spec:
        return []
    pages: set = set()
    for part in spec.split(","):
        tok = part.strip()
        if not tok:
            continue
        if "-" in tok:
            bits = tok.split("-")
            if len(bits) != 2 or not bits[0].strip().isdigit() or not bits[1].strip().isdigit():
                raise ValueError(f"invalid page range {tok!r} (expected e.g. '1,3-5')")
            start, end = int(bits[0].strip()), int(bits[1].strip())
            if start <= 0 or end < start:
                raise ValueError(f"invalid page range {tok!r} (must be >= 1 and start <= end)")
            if end - start + 1 > max_pages:
                raise ValueError(f"page range {tok!r} exceeds maximum of {max_pages} pages per run")
            pages.update(range(start, end + 1))
        else:
            if not tok.isdigit() or int(tok) <= 0:
                raise ValueError(f"invalid page number {tok!r} (expected positive integer)")
            pages.add(int(tok))
    if len(pages) > max_pages:
        raise ValueError(f"requested {len(pages)} pages exceeds maximum of {max_pages} pages per run")
    return sorted(pages)


def _page_from_filename(name: str, kind: str) -> str:
    m = re.search(r"(\d+)\.png$", name, re.I)
    if not m:
        return ""
    if kind == "page":
        return str(int(m.group(1)))
    return ""


def extract_pdf_figures(
    root: Path,
    key: str,
    *,
    mode: str = "both",
    pages: str = "",
    dpi: int = 150,
    which: Callable[[str], Optional[str]] = shutil.which,
    runner: Callable[..., subprocess.CompletedProcess] = subprocess.run,
) -> Dict[str, object]:
    """Extract embedded figures and/or page renders from literature/pdfs/<key>.pdf with provenance.

    Fail-closed on invalid citekey, missing/corrupt PDF, failed PDF preflight, invalid DPI/pages,
    or missing poppler binaries. Never fabricates images or manifests.
    """
    key = (key or "").strip().lstrip("@")
    if not _SAFE_KEY_RE.fullmatch(key) or ".." in key:
        raise ValueError(f"invalid citekey {key!r}")
    if mode not in VALID_MODES:
        raise ValueError(f"mode must be one of {VALID_MODES}")
    if not (MIN_DPI <= int(dpi) <= MAX_DPI):
        raise ValueError(f"dpi must be between {MIN_DPI} and {MAX_DPI} (got {dpi})")
    page_list = parse_page_spec(pages)

    pdf_dir = (root / "literature/pdfs").resolve()
    pdf_path = (pdf_dir / f"{key}.pdf").resolve()
    if pdf_path.parent != pdf_dir:
        raise ValueError(f"refused PDF path outside literature/pdfs: {pdf_path}")
    if not pdf_path.is_file() or pdf_path.is_symlink():
        raise ValueError(f"local legal PDF not found: literature/pdfs/{key}.pdf (run `rosctl fetch-text {key}` or `rosctl deposit`)")

    raw = pdf_path.read_bytes()
    if not raw.startswith(b"%PDF"):
        raise ValueError(f"literature/pdfs/{key}.pdf is not a valid PDF (missing %PDF magic header)")

    txt_path = root / "literature/text" / f"{key}.txt"
    extracted_text = txt_path.read_text(encoding="utf-8", errors="replace") if txt_path.is_file() else ""
    pf_status, pf_note = rosaccess.pdf_page_preflight(raw, extracted_text)
    if pf_status == "FAIL":
        raise ValueError(f"PDF preflight failed for literature/pdfs/{key}.pdf: {pf_note}")

    pdfimages_exe = which("pdfimages") if mode in {"both", "embedded"} else None
    pdftoppm_exe = which("pdftoppm") if mode in {"both", "pages"} else None
    if mode == "embedded" and not pdfimages_exe:
        raise RuntimeError(f"`pdfimages` is not installed; {_POPPLER_HINT}")
    if mode == "pages" and not pdftoppm_exe:
        raise RuntimeError(f"`pdftoppm` is not installed; {_POPPLER_HINT}")
    if mode == "both" and not pdfimages_exe and not pdftoppm_exe:
        raise RuntimeError(f"neither `pdfimages` nor `pdftoppm` is installed; {_POPPLER_HINT}")

    fig_root = (root / "literature/figures").resolve()
    out_dir = (fig_root / key).resolve()
    if out_dir.parent != fig_root:
        raise ValueError(f"refused output path outside literature/figures: {out_dir}")
    out_dir.mkdir(parents=True, exist_ok=True)

    # Clean previous extracted PNGs for the requested modes so manifest never mixes stale crops.
    for old in list(out_dir.glob("*.png")):
        if mode == "both":
            old.unlink()
        elif mode == "embedded" and old.name.startswith("emb-"):
            old.unlink()
        elif mode == "pages" and old.name.startswith("page-"):
            old.unlink()

    tools_used: List[str] = []
    if pdfimages_exe:
        cmd = [pdfimages_exe, "-png"]
        if page_list:
            cmd += ["-f", str(min(page_list)), "-l", str(max(page_list))]
        cmd += [str(pdf_path), str(out_dir / "emb")]
        proc = runner(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
        if proc.returncode != 0:
            raise RuntimeError(f"pdfimages failed (exit {proc.returncode}): {(proc.stderr or proc.stdout).strip()[:300]}")
        tools_used.append("pdfimages")

    if pdftoppm_exe:
        target_pages = page_list if page_list else [1]
        if len(target_pages) > MAX_RENDER_PAGES:
            raise ValueError(f"refused rendering >{MAX_RENDER_PAGES} pages")
        for pg in target_pages:
            cmd = [pdftoppm_exe, "-png", "-r", str(int(dpi)), "-f", str(pg), "-l", str(pg),
                   str(pdf_path), str(out_dir / f"page-{pg:03d}")]
            proc = runner(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
            if proc.returncode != 0:
                raise RuntimeError(f"pdftoppm failed on page {pg} (exit {proc.returncode}): {(proc.stderr or proc.stdout).strip()[:300]}")
        tools_used.append("pdftoppm")

    pdf_sha = _sha256_file(pdf_path)
    src_rel = pdf_path.relative_to(root.resolve()).as_posix()
    now = _now_utc()
    rows: List[Dict[str, str]] = []
    for png in sorted(out_dir.glob("*.png")):
        if png.is_symlink():
            continue
        w, h = parse_png_dimensions(png)
        kind = "embedded" if png.name.startswith("emb-") else ("page" if png.name.startswith("page-") else "image")
        tool = "pdfimages" if kind == "embedded" else "pdftoppm"
        rows.append({
            "citekey": key,
            "source_pdf": src_rel,
            "source_pdf_sha256": pdf_sha,
            "kind": kind,
            "page": _page_from_filename(png.name, kind),
            "file": png.relative_to(root.resolve()).as_posix(),
            "width_px": str(w),
            "height_px": str(h),
            "sha256": _sha256_file(png),
            "tool": tool,
            "extracted_utc": now,
        })

    manifest_path = out_dir / MANIFEST_NAME
    with manifest_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=MANIFEST_HEADER, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)

    return {
        "citekey": key,
        "source_pdf": src_rel,
        "source_pdf_sha256": pdf_sha,
        "out_dir": out_dir.relative_to(root.resolve()).as_posix(),
        "manifest": manifest_path.relative_to(root.resolve()).as_posix(),
        "count": len(rows),
        "tools": tools_used,
        "rows": rows,
    }


def check_extracted_figures(root: Path, rep: Optional[rosbase.Report] = None) -> rosbase.Report:
    """Verify every extracted reference PDF figure in literature/figures/ against its SHA-256 manifest [C139, E159]."""
    rep = rep or rosbase.Report("extracted-figures")
    fig_root = root / "literature/figures"
    if not fig_root.is_dir():
        return rep

    dirs = [d for d in sorted(fig_root.iterdir()) if d.is_dir()]
    if not dirs:
        return rep

    verified_imgs = 0
    resolved_root = root.resolve()
    for d in dirs:
        pngs = sorted(p for p in d.glob("*.png") if p.is_file() and not p.is_symlink())
        mpath = d / MANIFEST_NAME
        if pngs and not mpath.is_file():
            rep.block(
                f"[C139, E159] {d.relative_to(root).as_posix()} contains {len(pngs)} PNG(s) without {MANIFEST_NAME}; "
                f"regenerate via `rosctl extract-figures {d.name}`"
            )
            continue
        if not mpath.is_file():
            continue
        rows = rosbase.read_csv(mpath)
        listed_files: set = set()
        for idx, row in enumerate(rows, 2):
            frel = (row.get("file") or "").strip()
            srel = (row.get("source_pdf") or "").strip()
            exp_sha = (row.get("sha256") or "").strip().lower()
            exp_pdf_sha = (row.get("source_pdf_sha256") or "").strip().lower()
            if not frel or not srel or not exp_sha or not exp_pdf_sha:
                rep.block(f"[C139, E159] {mpath.relative_to(root).as_posix()}:{idx} missing required provenance field")
                continue
            fpath = (resolved_root / frel).resolve()
            spath = (resolved_root / srel).resolve()
            if d.resolve() not in fpath.parents:
                rep.block(f"[C139, E159] {mpath.relative_to(root).as_posix()}:{idx} file escapes folder: {frel}")
                continue
            if (resolved_root / "literature/pdfs").resolve() not in spath.parents:
                rep.block(f"[C139, E159] {mpath.relative_to(root).as_posix()}:{idx} source_pdf escapes literature/pdfs: {srel}")
                continue
            if not fpath.is_file():
                rep.block(f"[C139, E159] extracted figure listed in manifest is missing: {frel}")
                continue
            if not spath.is_file():
                rep.block(f"[C139, E159] source PDF missing for extracted figure {frel}: {srel}")
                continue
            actual_pdf_sha = _sha256_file(spath)
            if actual_pdf_sha != exp_pdf_sha:
                rep.block(
                    f"[C139, E159] source PDF {srel} changed since extraction of {frel}; "
                    f"re-run `rosctl extract-figures {d.name}`"
                )
                continue
            actual_sha = _sha256_file(fpath)
            if actual_sha != exp_sha:
                rep.block(f"[C139, E159] extracted figure {frel} SHA-256 mismatch (tampered or modified)")
                continue
            try:
                w, h = parse_png_dimensions(fpath)
            except ValueError as exc:
                rep.block(f"[C139, E159] {exc}")
                continue
            if str(w) != str(row.get("width_px", "")).strip() or str(h) != str(row.get("height_px", "")).strip():
                rep.block(f"[C139, E159] extracted figure {frel} dimensions {w}x{h} disagree with manifest")
                continue
            listed_files.add(fpath.resolve())
            verified_imgs += 1

        for png in pngs:
            if png.resolve() not in listed_files:
                rep.block(
                    f"[C139, E159] untraced PNG {png.relative_to(root).as_posix()} not recorded in {MANIFEST_NAME}"
                )

    return rep
