"""Paint the paper the 2027 talisman is printed on.

The talisman itself is drawn in the browser (`static/talisman.js`): the letters,
the Day Master's character and the seals are made on the buyer's own device from
their chart. What is painted here, once, is only the paper and its frame — the
hanji fibre, the mottling, the foil rule and the four corner meanders — so that
the texture can be as fine as a printed charm instead of a handful of canvas
loops. It carries nothing personal, so it is safe to ship as a static asset.

    python tools/make_talisman_base.py     # writes static/talisman-base.png

The output is 1080×1920 (9:16), the shape of a phone screen, so the charm can be
kept as a lock screen or a wallpaper without cropping.
"""

from __future__ import annotations

import math
import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1920

PAPER = (228, 189, 106)
PAPER_LIGHT = (240, 206, 132)
PAPER_EDGE = (196, 152, 74)
PAPER_WARM = (214, 170, 78)
RED = (172, 36, 25)
GOLD = (186, 132, 30)
GOLD_LIGHT = (232, 190, 96)
GOLD_DEEP = (108, 70, 18)
INK_BROWN = (120, 92, 52)

FONT_HANJA = "/usr/share/fonts/pickle-hwp/NotoSerifCJKkr-Regular.otf"

RNG = np.random.default_rng(20270315)


def _radial(center, radius, power=1.0):
    """A soft light from a point: 0 at the edge of its reach, 1 at the centre."""
    yy, xx = np.mgrid[0:H, 0:W]
    dist = np.sqrt(((xx - center[0]) / radius) ** 2 + ((yy - center[1]) / radius) ** 2)
    return np.clip(1.0 - dist, 0.0, 1.0) ** power


def _soft_noise(cells, blur):
    """Smooth 2D noise in [-1, 1]: the paper's own unevenness, at a chosen scale."""
    coarse = RNG.normal(0.0, 1.0, (max(2, H // cells), max(2, W // cells)))
    coarse = np.clip(128 + coarse * 36, 0, 255).astype(np.uint8)
    field = np.array(Image.fromarray(coarse, "L").resize((W, H), Image.BICUBIC)
                     .filter(ImageFilter.GaussianBlur(blur)), dtype=np.float32) - 128.0
    return field / (np.abs(field).max() or 1.0)


def _paper() -> np.ndarray:
    """Hanji: warm pulp, a lighter middle, mottled like a sheet dried by hand."""
    light = (0.52 + 0.48 * _radial((W * 0.5, H * 0.38), W * 1.0, 1.5))[:, :, None]
    base = np.array(PAPER, dtype=np.float32)
    pale = np.array(PAPER_LIGHT, dtype=np.float32)
    edge = np.array(PAPER_EDGE, dtype=np.float32)
    warm = np.array(PAPER_WARM, dtype=np.float32)

    rgb = pale * light + base * (1 - light)

    # Warmth low on the sheet, where a charm is held in the hand.
    low = _radial((W * 0.5, H * 1.04), H * 0.72, 1.3)[:, :, None]
    rgb = rgb * (1 - 0.34 * low) + warm * (0.34 * low)

    # Two scales of mottling: the pulp, and the pulp inside the pulp.
    rgb = rgb + _soft_noise(16, 26)[:, :, None] * 6.0
    rgb = rgb + _soft_noise(4, 3)[:, :, None] * 3.0

    # A sheet sits darker at its edge under a frame, and older at the very edge.
    vignette = 1.0 - 0.14 * (1.0 - _radial((W / 2, H / 2), math.hypot(W, H) * 0.60, 1.7))
    rgb = rgb * vignette[:, :, None]
    rim = np.clip((_radial((W / 2, H / 2), math.hypot(W, H) * 0.60, 1.7) - 0.72) / 0.28, 0, 1)
    rgb = rgb * (1 - 0.10 * rim[:, :, None]) + np.array((196, 158, 100), dtype=np.float32) * (0.10 * rim[:, :, None])

    # A final grade: hanji is yellower than it is grey, and dyer than it is pale.
    rgb = rgb * np.array([1.004, 0.995, 0.948], dtype=np.float32)
    lum = (rgb * np.array([0.299, 0.587, 0.114], dtype=np.float32)).sum(axis=2)[:, :, None]
    rgb = lum + (rgb - lum) * 1.30 + 6.0

    # Age: a handful of soft blooms where the sheet has browned.
    stains = random.Random(4242)
    for _ in range(9):
        cx, cy = stains.uniform(0, W), stains.uniform(0, H)
        rx = stains.uniform(70, 190)
        ry = rx * stains.uniform(0.55, 1.15)
        yy, xx = np.mgrid[0:H, 0:W]
        d = ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2
        blob = np.clip(1.0 - d, 0, 1) ** 2 * stains.uniform(0.035, 0.075)
        rgb = rgb * (1 - blob[:, :, None]) + np.array((168, 120, 52), dtype=np.float32) * blob[:, :, None]

    # Fine grain: tooth you can see when the image is opened full size.
    rgb = rgb + RNG.normal(0.0, 1.7, (H, W, 1)).astype(np.float32)
    return np.clip(rgb, 0, 255)


def _to_image(rgb: np.ndarray) -> Image.Image:
    return Image.fromarray(rgb.astype(np.uint8), "RGB").convert("RGBA")


def _fibre(canvas: Image.Image) -> Image.Image:
    """The long fibres of dak paper, laid mostly across the sheet."""
    rng = random.Random(7717)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    for _ in range(2600):
        x, y = rng.uniform(0, W), rng.uniform(0, H)
        length = rng.uniform(5, 42)
        angle = rng.choice((0.0, 0.0, 0.0, rng.uniform(-0.42, 0.42)))
        dx, dy = math.cos(angle) * length, math.sin(angle) * length
        alpha = rng.randint(4, 14)
        shade = rng.choice(((126, 94, 50), (158, 126, 74), (106, 78, 40)))
        draw.line([(x, y), (x + dx, y + dy)], fill=shade + (alpha,),
                  width=1 if length < 20 else 2)
    return Image.alpha_composite(canvas, layer.filter(ImageFilter.GaussianBlur(0.4)))


def _foil_rules(canvas: Image.Image) -> Image.Image:
    """The gold rule: a band of foil, lit unevenly, with a shadow and a highlight.

    Gold leaf is never one flat colour, so the band is shaded along its length and
    blurred by the half pixel it would be by, then given a dark inner edge to sit
    on the paper.
    """
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).rectangle([66, 66, W - 66, H - 66], outline=255, width=7)
    band = np.array(mask, dtype=np.float32) / 255.0
    band = np.array(Image.fromarray((band * 255).astype(np.uint8), "L")
                    .filter(ImageFilter.GaussianBlur(0.6)), dtype=np.float32) / 255.0

    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    sheen = (0.86
             + 0.13 * np.sin((xx + yy * 0.55) / 128.0)
             + 0.07 * _soft_noise(2, 2)
             + 0.05 * np.sin(xx / 21.0) * np.sin(yy / 33.0))
    gold = np.array(GOLD, dtype=np.float32)
    rgb = np.stack([gold[0] * sheen, gold[1] * sheen, gold[2] * sheen], axis=-1)

    arr = np.array(canvas, dtype=np.float32)
    arr[:, :, :3] = arr[:, :, :3] * (1 - band[:, :, None]) + rgb * band[:, :, None]
    arr[:, :, 3] = 255
    canvas = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")

    draw = ImageDraw.Draw(canvas)
    # The shadow the foil casts, and the light catching its outer edge.
    draw.rectangle([71, 71, W - 71, H - 71], outline=GOLD_DEEP + (70,), width=1)
    draw.rectangle([59, 59, W - 59, H - 59], outline=(255, 248, 226, 60), width=1)
    return canvas


def _spiral(draw: ImageDraw.ImageDraw, cx: float, cy: float, radius: float,
            turns: float = 2.4, width: int = 2) -> None:
    """A hand-drawn scroll: the cloud curl a Korean frame turns on."""
    steps = 120
    points = []
    for i in range(steps + 1):
        t = i / steps
        angle = t * turns * 2 * math.pi
        r = radius * (1.0 - 0.82 * t)
        points.append((cx + math.cos(angle) * r, cy + math.sin(angle) * r))
    draw.line(points, fill=GOLD + (235,), width=width, joint="curve")
    draw.line(points, fill=GOLD_LIGHT + (110,), width=1, joint="curve")


def _corner_key(draw: ImageDraw.ImageDraw, cx: float, cy: float,
                sx: int, sy: int) -> None:
    """The charm's corner: a red stud, a double sweep of foil, and a cloud curl.

    The sweep keeps the corner of the frame company without closing it; the curl
    is the one place the ornament stops being a straight line.
    """
    quadrants = {(1, 1): (0, 90), (-1, 1): (90, 180),
                 (-1, -1): (180, 270), (1, -1): (270, 360)}
    start, end = quadrants[(sx, sy)]
    for radius, width, colour in ((58, 2, GOLD + (235,)),
                                  (66, 1, GOLD_DEEP + (150,))):
        draw.arc([cx - radius, cy - radius, cx + radius, cy + radius],
                 start=start, end=end, fill=colour, width=width)
    mid = math.radians((start + end) / 2.0)
    mx, my = cx + math.cos(mid) * 62, cy + math.sin(mid) * 62
    _spiral(draw, mx, my, 11)


def _frame(canvas: Image.Image) -> Image.Image:
    """The charm's frame: the foil rule, a red rule inside it, four corner keys."""
    canvas = _foil_rules(canvas)
    draw = ImageDraw.Draw(canvas)

    # The red rule: the charm's own border, a hair inside the foil.
    draw.rectangle([96, 96, W - 96, H - 96], outline=RED + (232,), width=4)
    draw.rectangle([106, 106, W - 106, H - 106], outline=RED + (110,), width=1)

    for cx, cy, sx, sy in ((98, 98, 1, 1), (W - 98, 98, -1, 1),
                           (98, H - 98, 1, -1), (W - 98, H - 98, -1, -1)):
        _corner_key(draw, cx, cy, sx, sy)
        d = 8
        draw.polygon([(cx, cy - d), (cx + d, cy), (cx, cy + d), (cx - d, cy)],
                     fill=RED + (210,))

    # Mid-edge foil diamonds.
    for mx, my in ((W // 2, 66), (W // 2, H - 66)):
        d = 9
        draw.polygon([(mx, my - d), (mx + d, my), (mx, my + d), (mx - d, my)],
                     fill=GOLD + (245,))
        draw.polygon([(mx, my - d + 3), (mx + d - 3, my), (mx, my + d - 3),
                      (mx - d + 3, my)], fill=GOLD_LIGHT + (150,))
    return canvas


def _watermark(canvas: Image.Image) -> Image.Image:
    """A pressed-in 福, high on the sheet where a lock-screen clock sits.

    Only a few shades off the paper: at arm's length it is the shadow of a stamp,
    and if the clock covers it, nothing is lost.
    """
    try:
        font = ImageFont.truetype(FONT_HANJA, 248)
    except OSError:
        return canvas
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(layer).text((W / 2, 238), "福", font=font,
                               fill=INK_BROWN + (9,), anchor="mm")
    layer = layer.rotate(-7, resample=Image.BICUBIC, center=(W / 2, 238))
    return Image.alpha_composite(canvas, layer)


def main() -> None:
    canvas = _to_image(_paper())
    canvas = _fibre(canvas)
    canvas = _frame(canvas)
    canvas = _watermark(canvas)
    out = Path(__file__).resolve().parent.parent / "static" / "talisman-base.png"
    canvas.convert("RGB").save(out, "PNG", optimize=True)
    print(out, out.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
