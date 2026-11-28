"""Read pixel size and resolution from raster figure headers (stdlib only). [C79]

A figure's dpi is measured from the file, never taken from what a ledger says. Supported: PNG (IHDR, pHYs),
JPEG (SOF, JFIF APP0), TIFF (IFD tags 256/257/282/296). Returns None for what the file does not record.
"""

from __future__ import annotations

import struct
from pathlib import Path
from typing import Optional, Tuple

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
    while pos + 4 <= len(data) and data[pos] == 0xFF:
        marker = data[pos + 1]
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:  # markers without a length field
            pos += 2
            continue
        length = struct.unpack(">H", data[pos + 2:pos + 4])[0]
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
    end = "<" if data[:2] == b"II" else ">"
    (ifd,) = struct.unpack(end + "I", data[4:8])
    (count,) = struct.unpack(end + "H", data[ifd:ifd + 2])
    tags = {}
    for i in range(count):
        e = ifd + 2 + 12 * i
        tag, typ, _n, raw = struct.unpack(end + "HHI4s", data[e:e + 12])
        if typ == 3:
            tags[tag] = struct.unpack(end + "H", raw[:2])[0]
        elif typ == 4:
            tags[tag] = struct.unpack(end + "I", raw)[0]
        elif typ == 5:
            (off,) = struct.unpack(end + "I", raw)
            num, den = struct.unpack(end + "II", data[off:off + 8])
            tags[tag] = num / den if den else None
    xres, unit = tags.get(282), tags.get(296, 2)
    dpi = None if xres is None else xres if unit == 2 else xres * CM_PER_INCH if unit == 3 else None
    return tags.get(256), tags.get(257), dpi
