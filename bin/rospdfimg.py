"""Pure-stdlib + Poppler PDF figure & page image extractor with SHA-256 provenance (`C139`, `E159`).

Extracts embedded figures (`pdfimages -png`) and/or rendered pages (`pdftoppm -png`) from
local legal reference PDFs in `literature/pdfs/<key>.pdf` into `literature/figures/<key>/`
with a tamper-checked `FIGURE_EXTRACT_MANIFEST.csv` (source PDF SHA-256 + every output PNG
SHA-256 and pixel dimensions parsed from the 24-byte PNG IHDR header — zero Pillow, zero
AGPL PyMuPDF, zero multi-GB ML weights).

Extracts into an isolated temporary directory and swaps atomically on success so rogue or
stale PNGs can never be laundered into verified provenance.

Stdlib only. Python >= 3.9.
"""
from __future__ import annotations

import csv
import hashlib
import re
import shutil
import struct
import subprocess
import tempfile
import time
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
VALID_KINDS = ("embedded", "page")
MIN_DPI = 72
MAX_DPI = 300
MAX_RENDER_PAGES = 20
MAX_PAGE_NUM = 2000
MAX_EXTRACTED_IMAGES = 100
MAX_EXTRACTED_BYTES = 100_000_000
MAX_TOTAL_SECONDS = 300.0
_PNG_SIG = b"\x89PNG\r\n\x1a\n"
_UNEXPECTED_IMG_EXTS = {".png", ".jpg", ".jpeg", ".svg", ".webp", ".ppm", ".pbm", ".pgm", ".tif", ".tiff", ".gif", ".bmp"}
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
    """Read (width, height) from the first 24 bytes (PNG IHDR chunk) using pure stdlib."""
    with path.open("rb") as fh:
        head = fh.read(24)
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
            if start <= 0 or end < start or end > MAX_PAGE_NUM:
                raise ValueError(f"invalid page range {tok!r} (must be 1..{MAX_PAGE_NUM} with start <= end)")
            if end - start + 1 > max_pages:
                raise ValueError(f"page range {tok!r} exceeds maximum of {max_pages} pages per run")
            pages.update(range(start, end + 1))
        else:
            if not tok.isdigit() or int(tok) <= 0 or int(tok) > MAX_PAGE_NUM:
                raise ValueError(f"invalid page number {tok!r} (expected 1..{MAX_PAGE_NUM})")
            pages.add(int(tok))
    if len(pages) > max_pages:
        raise ValueError(f"requested {len(pages)} pages exceeds maximum of {max_pages} pages per run")
    return sorted(pages)


def _page_from_filename(name: str, kind: str) -> str:
    m = re.match(r"^(?:emb|page)-p(\d+)-", name, re.I) or re.match(r"^emb-(\d+)-\d+\.png$", name, re.I)
    if m:
        return str(int(m.group(1)))
    m2 = re.search(r"(\d+)\.png$", name, re.I)
    if m2 and kind == "page":
        return str(int(m2.group(1)))
    return ""


def _verified_existing_rows(root: Path, out_dir: Path, key: str, pdf_sha: str, keep_kind: str) -> List[Tuple[Path, Dict[str, str]]]:
    """Return ONLY previously manifest-verified PNGs of `keep_kind` matching `pdf_sha` (never rogue PNGs)."""
    mpath = out_dir / MANIFEST_NAME
    if not mpath.is_file() or mpath.is_symlink():
        return []
    resolved_root = root.resolve()
    resolved_out = out_dir.resolve()
    kept: List[Tuple[Path, Dict[str, str]]] = []
    for row in rosbase.read_csv(mpath):
        if (row.get("kind") or "").strip() != keep_kind:
            continue
        if (row.get("citekey") or "").strip() != key:
            continue
        if (row.get("source_pdf_sha256") or "").strip().lower() != pdf_sha:
            continue
        frel = (row.get("file") or "").strip()
        if not frel or Path(frel).is_absolute():
            continue
        raw_fp = resolved_root / frel
        if raw_fp.is_symlink() or not raw_fp.is_file():
            continue
        fp = raw_fp.resolve()
        if fp.parent != resolved_out:
            continue
        if _sha256_file(fp) != (row.get("sha256") or "").strip().lower():
            continue
        kept.append((fp, dict(row)))
    return kept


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

    Fail-closed on invalid/unsafe citekey, symlinks, oversized/corrupt PDF, failed preflight,
    invalid DPI/pages, or missing poppler binaries. Never launders pre-existing rogue PNGs.
    """
    key = rosaccess._validate_safe_citekey(key)
    if mode not in VALID_MODES:
        raise ValueError(f"mode must be one of {VALID_MODES}")
    if not (MIN_DPI <= int(dpi) <= MAX_DPI):
        raise ValueError(f"dpi must be between {MIN_DPI} and {MAX_DPI} (got {dpi})")
    page_list = parse_page_spec(pages)

    pdf_dir = (root / "literature/pdfs").resolve()
    raw_pdf = pdf_dir / f"{key}.pdf"
    if raw_pdf.is_symlink():
        raise ValueError(f"refused symlink PDF: literature/pdfs/{key}.pdf")
    pdf_path = raw_pdf.resolve()
    if pdf_path.parent != pdf_dir:
        raise ValueError(f"refused PDF path outside literature/pdfs: {pdf_path}")
    if not pdf_path.is_file():
        raise ValueError(f"local legal PDF not found: literature/pdfs/{key}.pdf (run `rosctl fetch-text {key}` or `rosctl deposit`)")
    if pdf_path.stat().st_size > rosaccess.MAX_PDF_BYTES:
        raise ValueError(f"PDF exceeds {rosaccess.MAX_PDF_BYTES} byte limit: literature/pdfs/{key}.pdf")

    raw = pdf_path.read_bytes()
    if not raw.startswith(b"%PDF"):
        raise ValueError(f"literature/pdfs/{key}.pdf is not a valid PDF (missing %PDF magic header)")

    txt_path = root / "literature/text" / f"{key}.txt"
    extracted_text = txt_path.read_text(encoding="utf-8", errors="replace") if (txt_path.is_file() and not txt_path.is_symlink()) else ""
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
    fig_root.mkdir(parents=True, exist_ok=True)
    raw_out = fig_root / key
    if raw_out.is_symlink():
        raise ValueError(f"refused symlink output directory: literature/figures/{key}")
    out_dir = raw_out.resolve()
    if out_dir.parent != fig_root:
        raise ValueError(f"refused output path outside literature/figures: {out_dir}")

    pdf_sha = _sha256_file(pdf_path)
    src_rel = pdf_path.relative_to(root.resolve()).as_posix()
    now = _now_utc()
    deadline = time.monotonic() + MAX_TOTAL_SECONDS
    tools_used: List[str] = []

    with tempfile.TemporaryDirectory(dir=str(fig_root), prefix=f".tmp-{key}-") as stage_s:
        stage_dir = Path(stage_s)
        if pdfimages_exe:
            target_emb_pages = page_list if page_list else list(range(1, MAX_RENDER_PAGES + 1))
            if not page_list:
                # Single bounded range 1..MAX_RENDER_PAGES
                rem = max(5, int(deadline - time.monotonic()))
                cmd = [pdfimages_exe, "-png", "-p", "-f", "1", "-l", str(MAX_RENDER_PAGES),  # -p: emb-<page>-<n>.png
                       str(pdf_path), str(stage_dir / "emb")]
                proc = runner(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=rem)
                if proc.returncode != 0:
                    raise RuntimeError(f"pdfimages failed (exit {proc.returncode}): {(proc.stderr or proc.stdout).strip()[:300]}")
            else:
                # Per-page execution prevents `--pages 1,1000` from scanning 1,000 pages
                for pg in target_emb_pages:
                    rem = int(deadline - time.monotonic())
                    if rem <= 1:
                        raise RuntimeError(f"pdfimages exceeded total {int(MAX_TOTAL_SECONDS)}s budget")
                    cmd = [pdfimages_exe, "-png", "-f", str(pg), "-l", str(pg),
                           str(pdf_path), str(stage_dir / f"emb-p{pg:03d}")]
                    proc = runner(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=rem)
                    if proc.returncode != 0:
                        raise RuntimeError(f"pdfimages failed on page {pg} (exit {proc.returncode}): {(proc.stderr or proc.stdout).strip()[:300]}")
            tools_used.append("pdfimages")

        if pdftoppm_exe:
            target_pages = page_list if page_list else [1]
            for pg in target_pages:
                rem = int(deadline - time.monotonic())
                if rem <= 1:
                    raise RuntimeError(f"pdftoppm exceeded total {int(MAX_TOTAL_SECONDS)}s budget")
                cmd = [pdftoppm_exe, "-png", "-r", str(int(dpi)), "-f", str(pg), "-l", str(pg),
                       str(pdf_path), str(stage_dir / f"page-p{pg:03d}")]
                proc = runner(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=rem)
                if proc.returncode != 0:
                    raise RuntimeError(f"pdftoppm failed on page {pg} (exit {proc.returncode}): {(proc.stderr or proc.stdout).strip()[:300]}")
            tools_used.append("pdftoppm")

        # Validate newly extracted PNGs only (strict count & byte caps, recognized prefixes only)
        new_pngs = sorted(p for p in stage_dir.glob("*.png") if p.is_file() and not p.is_symlink())
        if len(new_pngs) > MAX_EXTRACTED_IMAGES:
            raise RuntimeError(f"extracted {len(new_pngs)} PNGs, exceeding cap of {MAX_EXTRACTED_IMAGES}")
        total_bytes = sum(p.stat().st_size for p in new_pngs)
        if total_bytes > MAX_EXTRACTED_BYTES:
            raise RuntimeError(f"extracted PNGs total {total_bytes} bytes, exceeding cap of {MAX_EXTRACTED_BYTES}")

        # Preserve ONLY verified other-mode files from existing manifest (same PDF SHA-256!)
        preserved: List[Tuple[Path, Dict[str, str]]] = []
        if out_dir.is_dir():
            if mode == "embedded":
                preserved = _verified_existing_rows(root, out_dir, key, pdf_sha, "page")
            elif mode == "pages":
                preserved = _verified_existing_rows(root, out_dir, key, pdf_sha, "embedded")
        for src_p, _ in preserved:
            shutil.copy2(src_p, stage_dir / src_p.name)

        rows: List[Dict[str, str]] = []
        preserved_by_name = {p.name: r for p, r in preserved}
        out_dir.mkdir(parents=True, exist_ok=True)
        for png in sorted(p for p in stage_dir.glob("*.png") if p.is_file() and not p.is_symlink()):
            if png.name in preserved_by_name:
                rows.append(preserved_by_name[png.name])
                continue
            if png.name.startswith("emb"):
                kind, tool = "embedded", "pdfimages"
            elif png.name.startswith("page"):
                kind, tool = "page", "pdftoppm"
            else:
                raise RuntimeError(f"unexpected extracted image filename: {png.name}")
            w, h = parse_png_dimensions(png)
            rows.append({
                "citekey": key,
                "source_pdf": src_rel,
                "source_pdf_sha256": pdf_sha,
                "kind": kind,
                "page": _page_from_filename(png.name, kind),
                "file": (out_dir / png.name).relative_to(root.resolve()).as_posix(),
                "width_px": str(w),
                "height_px": str(h),
                "sha256": _sha256_file(png),
                "tool": tool,
                "extracted_utc": now,
            })

        # Clean out_dir and move verified staged files + manifest atomically into place
        for old in list(out_dir.iterdir()):
            if old.is_symlink() or old.is_file():
                old.unlink()
        for png in sorted(stage_dir.glob("*.png")):
            shutil.move(str(png), str(out_dir / png.name))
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
    if fig_root.is_symlink():
        rep.block("[C139, E159] literature/figures is a symlink (refused)")
        return rep
    if not fig_root.is_dir():
        return rep

    resolved_root = root.resolve()
    dirs: List[Path] = []
    for entry in sorted(fig_root.iterdir()):
        if entry.name in rosbase.OS_METADATA_FILES:
            continue
        if entry.is_symlink():
            rep.block(f"[C139, E159] symlink refused inside literature/figures/: {entry.name}")
            continue
        if entry.is_file():
            rep.block(f"[C139, E159] untraced top-level file in literature/figures/: {entry.name}")
            continue
        if entry.is_dir():
            dirs.append(entry)

    if not dirs:
        return rep

    for d in dirs:
        if d.name.startswith(".tmp-"):
            continue
        mpath = d / MANIFEST_NAME
        if mpath.is_symlink():
            rep.block(f"[C139, E159] symlink manifest refused: {mpath.relative_to(root).as_posix()}")
            continue

        pngs: List[Path] = []
        for item in sorted(d.rglob("*")):
            if item.name in rosbase.OS_METADATA_FILES or item == mpath:
                continue
            rel_item = item.relative_to(root).as_posix()
            if item.is_symlink():
                rep.block(f"[C139, E159] symlink refused inside extracted figures folder: {rel_item}")
                continue
            if item.is_dir():
                rep.block(f"[C139, E159] unexpected nested directory inside extracted figures folder: {rel_item}")
                continue
            if item.parent != d:
                rep.block(f"[C139, E159] unexpected nested file inside extracted figures folder: {rel_item}")
                continue
            if item.suffix.lower() == ".png":
                pngs.append(item)
            elif item.suffix.lower() in _UNEXPECTED_IMG_EXTS:
                rep.block(f"[C139, E159] untraced non-PNG image inside extracted figures folder: {rel_item}")

        if pngs and not mpath.is_file():
            rep.block(
                f"[C139, E159] {d.relative_to(root).as_posix()} contains {len(pngs)} PNG(s) without {MANIFEST_NAME}; "
                f"regenerate via `rosctl extract-figures {d.name}`"
            )
            continue
        if not mpath.is_file():
            continue

        rows = rosbase.read_csv(mpath)
        expected_pdf = (resolved_root / "literature/pdfs" / f"{d.name}.pdf").resolve()
        listed_files: set = set()
        for idx, row in enumerate(rows, 2):
            frel = (row.get("file") or "").strip()
            srel = (row.get("source_pdf") or "").strip()
            rkey = (row.get("citekey") or "").strip()
            rkind = (row.get("kind") or "").strip()
            exp_sha = (row.get("sha256") or "").strip().lower()
            exp_pdf_sha = (row.get("source_pdf_sha256") or "").strip().lower()
            if not frel or not srel or not exp_sha or not exp_pdf_sha:
                rep.block(f"[C139, E159] {mpath.relative_to(root).as_posix()}:{idx} missing required provenance field")
                continue
            if rkey != d.name:
                rep.block(f"[C139, E159] {mpath.relative_to(root).as_posix()}:{idx} citekey '{rkey}' != folder '{d.name}'")
                continue
            if rkind not in VALID_KINDS:
                rep.block(f"[C139, E159] {mpath.relative_to(root).as_posix()}:{idx} invalid kind '{rkind}' (must be embedded|page)")
                continue
            if Path(frel).is_absolute() or Path(srel).is_absolute():
                rep.block(f"[C139, E159] {mpath.relative_to(root).as_posix()}:{idx} absolute path refused in manifest")
                continue
            raw_fp = resolved_root / frel
            raw_sp = resolved_root / srel
            if raw_fp.is_symlink() or raw_sp.is_symlink():
                rep.block(f"[C139, E159] {mpath.relative_to(root).as_posix()}:{idx} symlink path refused")
                continue
            fpath = raw_fp.resolve()
            spath = raw_sp.resolve()
            if fpath.parent != d.resolve():
                rep.block(f"[C139, E159] {mpath.relative_to(root).as_posix()}:{idx} file escapes folder: {frel}")
                continue
            if spath != expected_pdf:
                rep.block(
                    f"[C139, E159] {mpath.relative_to(root).as_posix()}:{idx} source_pdf '{srel}' does not match "
                    f"literature/pdfs/{d.name}.pdf"
                )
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
            listed_files.add(fpath)

        for png in pngs:
            if png.resolve() not in listed_files:
                rep.block(
                    f"[C139, E159] untraced PNG {png.relative_to(root).as_posix()} not recorded in {MANIFEST_NAME}"
                )

    return rep
