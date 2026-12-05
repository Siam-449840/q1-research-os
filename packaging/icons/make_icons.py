#!/usr/bin/env python3
"""Draw the "ROS" app logo and write every icon format the three systems need (needs Pillow).

    python3 packaging/icons/make_icons.py

The letters are plain geometry (lines and arcs, no font), so the logo has no font licence attached. The same
geometry is written as ros.svg (README, Studio) and rasterised for:
  ros.icns (macOS app), ros.ico (Windows exe + installer), ros-256.png / ros-512.png (Linux), apps/studio/icon.svg.
"""
from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
SIZE = 1024
STROKE = 60
TOP, BOTTOM = "#4338CA", "#0F9D8E"  # indigo -> teal

# Letter strokes on a 1024 canvas: ("line", x0, y0, x1, y1) or ("arc", cx, cy, r, start_deg, end_deg, clockwise)
# (angles on screen: 0 = right, 90 = down).
STROKES = [
    ("line", 222, 422, 222, 602),            # R stem
    ("line", 222, 422, 272, 422),            # R bowl top
    ("arc", 272, 482, 60, -90, 90, True),    # R bowl
    ("line", 272, 542, 222, 542),            # R bowl bottom
    ("line", 262, 542, 332, 602),            # R leg
    ("arc", 522, 512, 90, 0, 360, True),     # O
    ("arc", 757, 467, 45, -30, -270, False),  # S upper (anticlockwise over the top)
    ("arc", 757, 557, 45, -90, 150, True),   # S lower (clockwise round the right)
]
SVG_PATHS = [
    "M222 422V602", "M222 422H272A60 60 0 0 1 272 542H222", "M262 542L332 602",
    "M757 512A45 45 0 1 1 796 444.5", "M757 512A45 45 0 1 1 718 579.5",
]


def points(stroke, step=1.0):
    if stroke[0] == "line":
        _, x0, y0, x1, y1 = stroke
        n = max(1, int(math.hypot(x1 - x0, y1 - y0) / step))
        return [(x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n) for i in range(n + 1)]
    _, cx, cy, r, a0, a1, cw = stroke
    span = (a1 - a0) if cw else (a0 - a1)
    span = span % 360 or 360
    n = max(2, int(math.radians(span) * r / step))
    sign = 1 if cw else -1
    return [(cx + r * math.cos(math.radians(a0 + sign * span * i / n)),
             cy + r * math.sin(math.radians(a0 + sign * span * i / n))) for i in range(n + 1)]


def render(size: int = SIZE) -> Image.Image:
    k = 4 * size / SIZE  # draw 4x larger, then downsample (smooth edges)
    big = int(SIZE * k)
    grad = Image.new("RGB", (1, 256))
    t, b = Image.new("RGB", (1, 1), TOP).getpixel((0, 0)), Image.new("RGB", (1, 1), BOTTOM).getpixel((0, 0))
    for y in range(256):
        grad.putpixel((0, y), tuple(int(t[i] + (b[i] - t[i]) * y / 255) for i in range(3)))
    bg = grad.resize((big, big), Image.BICUBIC)
    mask = Image.new("L", (big, big), 0)
    m = 80 * k  # margin, as in macOS app icons
    ImageDraw.Draw(mask).rounded_rectangle((m, m, big - m, big - m), radius=200 * k, fill=255)
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    img.paste(bg, (0, 0), mask)
    d = ImageDraw.Draw(img)
    rad = STROKE / 2 * k
    for s in STROKES:
        for x, y in points(s, step=2 / k):
            d.ellipse((x * k - rad, y * k - rad, x * k + rad, y * k + rad), fill="white")
    return img.resize((size, size), Image.LANCZOS)


def svg() -> str:
    paths = "".join(f'<path d="{p}"/>' for p in SVG_PATHS)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {SIZE} {SIZE}" role="img" aria-label="ROS">'
            f'<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{TOP}"/>'
            f'<stop offset="1" stop-color="{BOTTOM}"/></linearGradient></defs>'
            f'<rect x="80" y="80" width="864" height="864" rx="200" fill="url(#g)"/>'
            f'<g fill="none" stroke="#fff" stroke-width="{STROKE}" stroke-linecap="round" stroke-linejoin="round">'
            f'{paths}<circle cx="522" cy="512" r="90"/></g></svg>\n')


def main() -> None:
    master = render(1024)
    master.save(HERE / "ros-1024.png")
    for s in (256, 512):
        master.resize((s, s), Image.LANCZOS).save(HERE / f"ros-{s}.png")
    master.save(HERE / "ros.icns", sizes=[(16, 16), (32, 32), (64, 64), (128, 128), (256, 256), (512, 512),
                                          (1024, 1024)])
    master.save(HERE / "ros.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    (HERE / "ros.svg").write_text(svg(), encoding="utf-8")
    (ROOT / "apps" / "studio" / "icon.svg").write_text(svg(), encoding="utf-8")  # Studio favicon and sidebar logo
    print("wrote", ", ".join(p.name for p in sorted(HERE.glob("ros*"))), "and apps/studio/icon.svg")


if __name__ == "__main__":
    main()
