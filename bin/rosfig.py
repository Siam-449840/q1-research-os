"""Read pixel size and resolution from raster figure headers (stdlib only). [C79]

A figure's dpi is measured from the file, never taken from what a ledger says. Supported: PNG (IHDR, pHYs),
JPEG (SOF, JFIF APP0), TIFF (IFD tags 256/257/282/296). Returns None for what the file does not record.
"""

from __future__ import annotations

import re
import struct
from pathlib import Path
from typing import List, Optional, Tuple

ImageInfo = Tuple[Optional[int], Optional[int], Optional[float]]  # width px, height px, dpi
INCH_PER_METRE = 0.0254
CM_PER_INCH = 2.54


def image_info(path: Path) -> ImageInfo:
    data = path.read_bytes()
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return _png(data)
    if data[:2] == b"\xff\xd8":
        return _jpeg(data)
    if data[:4] in (b"II*\x00", b"MM\x00*"):
        return _tiff(data)
    return None, None, None


def _png(data: bytes) -> ImageInfo:
    width = height = None
    dpi = None
    pos = 8
    while pos + 8 <= len(data):
        length, kind = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + length]
        if kind == b"IHDR" and len(body) >= 8:
            width, height = struct.unpack(">II", body[:8])
        elif kind == b"pHYs" and len(body) >= 9:
            ppx, _ppy, unit = struct.unpack(">IIB", body[:9])
            dpi = ppx * INCH_PER_METRE if unit == 1 else None  # unit 0 = aspect ratio only, no physical size
        elif kind in (b"IDAT", b"IEND"):
            break
        pos += 12 + length
    return width, height, dpi


def _jpeg(data: bytes) -> ImageInfo:
    width = height = None
    dpi = None
    pos = 2
    while pos + 2 <= len(data) and data[pos] == 0xFF:
        while pos + 1 < len(data) and data[pos + 1] == 0xFF:  # JPEG fill bytes
            pos += 1
        if pos + 2 > len(data):
            break
        marker = data[pos + 1]
        if marker in (0xD8, 0xD9, 0x01) or 0xD0 <= marker <= 0xD7:  # markers without a length field
            pos += 2
            continue
        if pos + 4 > len(data):
            break
        length = struct.unpack(">H", data[pos + 2:pos + 4])[0]
        if length < 2:
            break
        seg = data[pos + 4:pos + 2 + length]
        if marker == 0xE0 and seg[:5] == b"JFIF\x00" and len(seg) >= 12:
            units, xd = seg[7], struct.unpack(">H", seg[8:10])[0]
            dpi = float(xd) if units == 1 else xd * CM_PER_INCH if units == 2 else None
        elif marker in (0xC0, 0xC1, 0xC2) and len(seg) >= 5:
            height, width = struct.unpack(">HH", seg[1:5])
        elif marker == 0xDA:  # start of scan: headers are over
            break
        pos += 2 + length
    return width, height, dpi


def _tiff(data: bytes) -> ImageInfo:
    if len(data) < 8:
        return None, None, None
    end = "<" if data[:2] == b"II" else ">"
    try:
        (ifd,) = struct.unpack(end + "I", data[4:8])
        if ifd + 2 > len(data):
            return None, None, None
        (count,) = struct.unpack(end + "H", data[ifd:ifd + 2])
        tags = {}
        for i in range(count):
            e = ifd + 2 + 12 * i
            if e + 12 > len(data):
                break
            tag, typ, _n, raw = struct.unpack(end + "HHI4s", data[e:e + 12])
            if typ == 3:
                tags[tag] = struct.unpack(end + "H", raw[:2])[0]
            elif typ == 4:
                tags[tag] = struct.unpack(end + "I", raw)[0]
            elif typ == 5:
                (off,) = struct.unpack(end + "I", raw)
                if off + 8 <= len(data):
                    num, den = struct.unpack(end + "II", data[off:off + 8])
                    tags[tag] = num / den if den else None
    except struct.error:
        return None, None, None
    xres, unit = tags.get(282), tags.get(296, 2)
    dpi = None if xres is None else xres if unit == 2 else xres * CM_PER_INCH if unit == 3 else None
    return tags.get(256), tags.get(257), dpi


# ---------------------------------------------------------------- P5: physical size, palette and fonts [C92]
MM_PER_INCH = 25.4
SVG_UNIT_MM = {"mm": 1.0, "cm": 10.0, "in": MM_PER_INCH, "pt": MM_PER_INCH / 72, "pc": MM_PER_INCH / 6,
               "px": MM_PER_INCH / 96, "": MM_PER_INCH / 96}  # CSS: a unitless SVG length is px at 96 per inch
SVG_WIDTH_RE = re.compile(rb"<svg\b[^>]*?\swidth\s*=\s*[\"']\s*([\d.]+)\s*([a-z%]*)\s*[\"']", re.I | re.S)
PDF_BOX_RE = re.compile(rb"/MediaBox\s*\[\s*(-?[\d.]+)\s+(-?[\d.]+)\s+(-?[\d.]+)\s+(-?[\d.]+)\s*\]")
EPS_BOX_RE = re.compile(rb"^%%BoundingBox:\s*(-?\d+)\s+(-?\d+)\s+(-?\d+)\s+(-?\d+)", re.M)
RASTER = {".png", ".tif", ".tiff", ".jpg", ".jpeg"}


def width_mm(path: Path) -> Optional[float]:
    """Printed width measured from the file itself; None when the file does not record a physical size."""
    suffix = path.suffix.lower()
    if suffix in RASTER:
        width, _h, dpi = image_info(path)
        return width / dpi * MM_PER_INCH if width and dpi else None
    data = path.read_bytes()
    if suffix == ".svg":
        m = SVG_WIDTH_RE.search(data)
        unit = m.group(2).decode().lower() if m else "%"
        return float(m.group(1)) * SVG_UNIT_MM[unit] if m and unit in SVG_UNIT_MM else None
    m = (PDF_BOX_RE if suffix == ".pdf" else EPS_BOX_RE).search(data)
    return abs(float(m.group(3)) - float(m.group(1))) * MM_PER_INCH / 72 if m else None


# Okabe & Ito (2008) and Paul Tol's bright, muted and high-contrast sets: hues that stay apart under common colour-vision
# deficiencies. Greys (r = g = b) are always allowed.
SAFE_HEX = {"#000000", "#ffffff", "#e69f00", "#56b4e9", "#009e73", "#f0e442", "#0072b2", "#d55e00", "#cc79a7",
            "#4477aa", "#ee6677", "#228833", "#ccbb44", "#66ccee", "#aa3377", "#332288", "#88ccee", "#44aa99",
            "#117733", "#999933", "#ddcc77", "#cc6677", "#882255", "#004488", "#ddaa33", "#bb5566"}
SAFE_PALETTE_RE = re.compile(r"viridis|cividis|magma|inferno|plasma|okabe|colorblind|colourblind|\btol\b|tol_colors|"
                             r"batlow|cmcrameri|scico", re.I)
UNSAFE_MAP_RE = re.compile(r"[\"'](jet|rainbow|hsv|gist_rainbow|nipy_spectral|gist_ncar|prism|RdYlGn|RdGn)(?:_r)?[\"']"
                           r"|\b(rainbow)\(", re.I)
HEX_RE = re.compile(r"[\"'](#[0-9a-fA-F]{6})[\"']")
FONT_RE = re.compile(r"\b(?:fontsize|labelsize|titlesize|base_size)\s*=\s*(\d+(?:\.\d+)?)|"
                     r"[\"'](?:font\.size|axes\.labelsize|axes\.titlesize|xtick\.labelsize|ytick\.labelsize|"
                     r"legend\.fontsize)[\"']\]?\s*[:,=]\s*(\d+(?:\.\d+)?)|element_text\([^)]*?\bsize\s*=\s*(\d+(?:\.\d+)?)")


def palette_problems(script: str) -> List[str]:
    """The figure script itself must use a colour-blind-safe palette; a ledger 'yes' is not evidence."""
    out = []
    bad_maps = sorted({m.group(1) or m.group(2) for m in UNSAFE_MAP_RE.finditer(script)})
    if bad_maps:
        out.append(f"uses colour map(s) {', '.join(bad_maps)}, which are not colour-blind safe; use viridis/cividis or "
                   "Okabe-Ito colours")
    colours = {c.lower() for c in HEX_RE.findall(script)}
    unsafe = sorted(c for c in colours - SAFE_HEX if not c[1:3] == c[3:5] == c[5:7])
    if unsafe:
        out.append(f"colour(s) {', '.join(unsafe)} are not in the Okabe-Ito or Tol colour-blind-safe sets")
    if not colours and not SAFE_PALETTE_RE.search(script):
        out.append("names no colour-blind-safe palette (viridis, cividis, Okabe-Ito or Tol colours)")
    return out


def font_sizes(script: str) -> List[float]:
    """Explicit font sizes (pt) set in a matplotlib or ggplot2 script."""
    return [float(next(g for g in m.groups() if g)) for m in FONT_RE.finditer(script)]
