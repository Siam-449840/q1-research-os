"""Render the submission PDF page by page and check every page (poppler; stdlib otherwise). [C94]

DOCX -> PDF uses LibreOffice when it is installed. Without it the owner saves the DOCX as PDF from Word and passes
the file with --pdf. Each page is rasterised (pdftoppm, greyscale PGM) and its text extracted (pdftotext); a page is
flagged when it is blank, when ink reaches the page edge (overflow or a cropped figure), or when its text shows an
unresolved reference, a raw citation key, a source tag, a draft banner or a placeholder.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Dict, List, Optional, Tuple

POPPLER = ("pdfinfo", "pdftoppm", "pdftotext")
SOFFICE_PATHS = ("soffice", "libreoffice", "/Applications/LibreOffice.app/Contents/MacOS/soffice",
                 r"C:\Program Files\LibreOffice\program\soffice.exe",
                 r"C:\Program Files (x86)\LibreOffice\program\soffice.exe")
INSTALL_HINT = ("no LibreOffice to turn the DOCX into a PDF. Either install it (brew install --cask libreoffice, about "
                "700 MB; ask the owner first) or open submission/out/manuscript.docx in Word, save it as PDF, and run "
                "`rosctl render --pdf <file.pdf>`")
ANALYSIS_DPI = 36  # enough to see ink and margins; one A4 page is 298 x 421 pixels
PREVIEW_DPI = 72
DARK = 192  # grey level below which a pixel counts as ink (text is anti-aliased grey at this resolution)
BLANK_PIXELS = 10  # fewer ink pixels than this is a blank page; one short word already gives about 50
EDGE_FRACTION = 0.02  # outer band (about 4 mm on A4) where no ink belongs: Word margins are 20-25 mm
TIMEOUT_S = 300
TEXT_PROBLEMS = [
    (re.compile(r"\?\?"), "unresolved cross-reference '??'"),
    (re.compile(r"Error! (?:Reference source not found|Bookmark not defined)"), "broken Word cross-reference"),
    (re.compile(r"\[@|(?<![\w.])@[A-Za-z][\w:-]*\d{2,4}\b"), "raw citation key (the citation was not resolved)"),
    (re.compile(r"\[Source:"), "[Source: ...] tags: this is a review copy; export without --with-sources"),
    (re.compile(r"\bDRAFT:\s*(?:the manuscript gate|the final audit|exported with --draft)|\bDRAFT:.*not for submission"),
     "DRAFT banner: not a final submission copy"),
    (re.compile(r"\b(?:TODO|TBD|XXX)\b|<(?:insert|add|todo|tbd)[^<>]{0,40}>", re.I), "placeholder text"),
]


def missing_tools() -> List[str]:
    return [t for t in POPPLER if not shutil.which(t)]


def soffice() -> Optional[str]:
    return next((shutil.which(p) for p in SOFFICE_PATHS if shutil.which(p)), None)


def docx_to_pdf(office: str, docx: Path, out_dir: Path) -> Path:
    # a private profile: with the desktop LibreOffice open, a headless run on the shared profile exits 0 and writes nothing
    with tempfile.TemporaryDirectory(prefix="ros-lo-") as profile:
        proc = subprocess.run([office, f"-env:UserInstallation={Path(profile).as_uri()}", "--headless", "--convert-to",
                               "pdf", "--outdir", str(out_dir), str(docx)],
                              capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=TIMEOUT_S)
    pdf = out_dir / (docx.stem + ".pdf")
    if proc.returncode != 0 or not pdf.is_file():
        raise RuntimeError(f"LibreOffice failed ({proc.returncode}): {proc.stderr.strip()[:300]}")
    return pdf


def _run(cmd: List[str]) -> str:
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=TIMEOUT_S)
    if proc.returncode != 0:
        raise RuntimeError(f"{cmd[0]} failed ({proc.returncode}): {proc.stderr.strip()[:300]}")
    return proc.stdout


def page_count(pdf: Path) -> int:
    m = re.search(r"^Pages:\s+(\d+)", _run(["pdfinfo", str(pdf)]), re.M)
    if not m:
        raise RuntimeError(f"pdfinfo reports no page count for {pdf.name}: the file is not a readable PDF")
    return int(m.group(1))


def read_pgm(path: Path) -> Tuple[int, int, bytes]:
    """Binary greyscale PGM (P5, 8-bit) as written by `pdftoppm -gray`."""
    data = path.read_bytes()
    tokens: List[bytes] = []
    pos, n = 0, len(data)
    while len(tokens) < 4:
        while pos < n and data[pos:pos + 1].isspace():
            pos += 1
        if pos >= n:
            raise ValueError(f"{path.name}: truncated PGM header")
        if data[pos:pos + 1] == b"#":
            nl = data.find(b"\n", pos)
            if nl < 0:
                raise ValueError(f"{path.name}: truncated PGM comment")
            pos = nl + 1
            continue
        end = pos
        while end < n and not data[end:end + 1].isspace():
            end += 1
        tokens.append(data[pos:end])
        pos = end
    if tokens[0] != b"P5" or not (1 <= int(tokens[3]) <= 255):
        raise ValueError(f"{path.name}: expected an 8-bit binary PGM")
    width, height = int(tokens[1]), int(tokens[2])
    if width <= 0 or height <= 0:
        raise ValueError(f"{path.name}: invalid PGM dimensions")
    pixels = data[pos + 1:pos + 1 + width * height]
    if len(pixels) < width * height:
        raise ValueError(f"{path.name}: truncated PGM pixel data")
    return width, height, pixels


def image_problems(width: int, height: int, pixels: bytes) -> Tuple[float, List[str]]:
    dark = sum(1 for v in pixels if v < DARK)
    ink = dark / max(1, len(pixels))
    if dark < BLANK_PIXELS:
        return ink, ["blank page"]
    bx, by = max(1, int(width * EDGE_FRACTION)), max(1, int(height * EDGE_FRACTION))
    rows = [pixels[r * width:(r + 1) * width] for r in range(height)]
    edge = any(min(row) < DARK for row in rows[:by] + rows[-by:]) or \
        any(min(row[:bx]) < DARK or min(row[-bx:]) < DARK for row in rows)
    return ink, ["ink reaches the page edge (text or figure overflows the margin)"] if edge else []


def text_problems(text: str) -> List[str]:
    return [msg for rx, msg in TEXT_PROBLEMS if rx.search(text)]


def analyse(pdf: Path, preview_dir: Path) -> Tuple[List[Dict[str, object]], str]:
    """Check every page; returns one record per page and the whole text. Previews go to preview_dir/page-N.png."""
    n = page_count(pdf)
    preview_dir.mkdir(parents=True, exist_ok=True)
    for old in preview_dir.glob("page-*.png"):
        old.unlink()
    _run(["pdftoppm", "-png", "-r", str(PREVIEW_DPI), str(pdf), str(preview_dir / "page")])
    pages: List[Dict[str, object]] = []
    texts: List[str] = []
    with tempfile.TemporaryDirectory() as tmp:
        _run(["pdftoppm", "-gray", "-r", str(ANALYSIS_DPI), str(pdf), str(Path(tmp) / "p")])
        images = {int(re.search(r"-(\d+)\.pgm$", p.name).group(1)): p for p in Path(tmp).glob("p-*.pgm")}
        # one pdftotext call for all pages (pages are separated by form feeds) instead of one process per page
        page_texts = _run(["pdftotext", "-layout", str(pdf), "-"]).split("\x0c")
        for i in range(1, n + 1):
            text = page_texts[i - 1] if i - 1 < len(page_texts) else ""
            texts.append(text)
            if i not in images:
                pages.append({"page": i, "ink": 0.0, "issues": ["page could not be rasterised"]})
                continue
            ink, issues = image_problems(*read_pgm(images[i]))
            pages.append({"page": i, "ink": ink, "issues": issues + text_problems(text)})
    return pages, "\n".join(texts)
