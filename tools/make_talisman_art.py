"""Mount the painted charm on the paper the 2027 talisman is printed on.

The charm itself is a real painting — cinnabar (朱砂) brushed on golden paper
(괴황지), generated once from the studio's own art direction and kept as
`assets/bujeok-source.png`. What this script does is mount it: a fresh sheet of
the same paper, the painting laid into it stroke by stroke with its brush
texture intact, a foil rule and a cinnabar keyline around the sheet, and the top
fifth left quiet for a lock-screen clock. The Day Master's seal and the English
small print are added in the browser (`static/talisman.js`), because they come
from the buyer's chart.

    python tools/make_talisman_art.py     # writes assets/mounted/metal.webp

The painted sheet is a build step, not a served asset: since the four wishes
became four charms, the sheet the browser loads is the paper alone
(the wish paintings in `tools/make_talisman_wishes.py` replaced this sheet).

The output is 1080×1920 (9:16), the shape of a phone screen.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H = 1080, 1920
ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "assets" / "bujeok-source.png"
MOUNTED = ROOT / "assets" / "mounted"
OUT_WEBP = MOUNTED / "metal.webp"
OUT_PNG = MOUNTED / "metal.png"

# The painting, cropped to its strokes with a breath of paper around them.
ART_BOX = (51, 249, 866, 1317)      # left, top, right, bottom in the source
ART_WIDTH = 970                     # on the 1080 sheet, almost to the frame
ART_HEIGHT = 1305                   # a breath taller than the painting's own 3:4
ART_TOP = 175                       # the clock keeps just its own room above

# The paper of the finished sheet: the source's own, measured off its clean bands.
PAPER_MEAN = np.array([240.0, 183.0, 14.0], dtype=np.float32)

RED = (150, 32, 18)
GOLD = (150, 104, 26)
GOLD_LIGHT = (208, 158, 58)


def _octave(rng, cells: int, sigma: float) -> np.ndarray:
    """Smooth noise at one scale, in [-1, 1]."""
    small = rng.normal(0.0, 1.0, (max(2, H // cells), max(2, W // cells))).astype(np.float32)
    small = np.clip(small * 46 + 128, 0, 255).astype(np.uint8)
    field = Image.fromarray(small, "L").resize((W, H), Image.BICUBIC)
    if sigma:
        field = field.filter(ImageFilter.GaussianBlur(sigma))
    arr = np.array(field, dtype=np.float32) - 128.0
    peak = np.abs(arr).max() or 1.0
    return arr / peak


def paper_field() -> np.ndarray:
    """A whole sheet of the source paper, no painting on it.

    The source paper measures almost flat — mean (240, 183, 14), a low-frequency
    drift of under two levels and a fine grain of four to six — so the sheet is
    built to the same measurements: the same colour, a slow unevenness, and the
    grain of pulp dried by hand.
    """
    rng = np.random.default_rng(20270315)
    sheet = np.repeat(np.repeat(PAPER_MEAN[None, None, :], H, axis=0), W, axis=1)

    # The slow unevenness of a hand-dried sheet: under two levels either way.
    diffuse = (0.55 * _octave(rng, 120, 22) + 0.45 * _octave(rng, 40, 10))[:, :, None]
    sheet = sheet + diffuse * np.array([1.4, 1.9, 1.8], dtype=np.float32)

    # The grain: the same paper fibre under every ink, so one field drives it.
    grain = rng.normal(0.0, 1.0, (H, W)).astype(np.float32)
    smooth = np.array(Image.fromarray(((grain * 20) + 128).clip(0, 255).astype(np.uint8))
                      .filter(ImageFilter.GaussianBlur(0.7)), dtype=np.float32)
    grain = grain - (smooth - 128.0) / 20.0
    sheet = sheet + grain[:, :, None] * np.array([4.0, 6.2, 5.0], dtype=np.float32)

    # A breath of light from the upper middle and a shade at the very edge: the
    # sheet a lamp falls on, not a flat fill. Well under one level.
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    glow = np.exp(-(((xx - W * 0.5) / (W * 0.8)) ** 2 + ((yy - H * 0.36) / (H * 0.7)) ** 2))
    sheet = sheet + glow[:, :, None] * np.array([1.6, 1.2, 0.0], dtype=np.float32)
    edge = np.minimum(np.minimum(xx, W - 1 - xx), np.minimum(yy, H - 1 - yy)) / 110.0
    sheet = sheet - (1.0 - np.clip(edge, 0, 1))[:, :, None] * np.array([4.0, 3.0, 1.0],
                                                                       dtype=np.float32)
    return np.clip(sheet, 0, 255)


def _grid_fill(values: np.ndarray, known: np.ndarray) -> np.ndarray:
    """A smooth surface through the known cells: the paper's own tint, extended."""
    field = np.where(known, values, np.nan)
    # The mean of what is known, as the starting guess for the empty cells.
    guess = float(np.nanmean(field)) if np.isfinite(field).any() else 0.0
    filled = np.where(known, values, guess)
    for _ in range(60):
        blurred = np.array(Image.fromarray(((filled - filled.min()) * 255 /
                                            max(1e-6, filled.max() - filled.min()))
                                           .astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.6)),
                           dtype=np.float32) / 255.0
        blurred = blurred * (filled.max() - filled.min()) + filled.min()
        filled = np.where(known, values, blurred)
    return filled


def _wash_field(alpha: np.ndarray, cell: int = 24) -> np.ndarray:
    """The painting's own tint on the paper, as a field to subtract.

    A real brush leaves a broad wash of cinnabar around the strokes, which is
    part of the painting's look but cannot simply be squared off at the edge of
    an image. Reading it off the paper pixels between the strokes and extending
    it smoothly means the strokes can be lifted out and laid on a fresh sheet
    without a rectangle showing where the source ended.
    """
    h, w = alpha.shape
    gh, gw = h // cell + 1, w // cell + 1
    values = np.zeros((gh, gw), dtype=np.float32)
    known = np.zeros((gh, gw), dtype=bool)
    for gy in range(gh):
        for gx in range(gw):
            block = alpha[gy * cell:(gy + 1) * cell, gx * cell:(gx + 1) * cell]
            if block.size == 0:
                continue
            paper = block[block < 0.28]
            if paper.size >= block.size * 0.25:
                values[gy, gx] = float(np.percentile(paper, 35))
                known[gy, gx] = True
    filled = _grid_fill(values, known)
    img = Image.fromarray(np.clip(filled * 255 * 4, 0, 255).astype(np.uint8))
    img = img.resize((w, h), Image.BICUBIC).filter(ImageFilter.GaussianBlur(6))
    return np.array(img, dtype=np.float32) / (255.0 * 4)


def _art_layers() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The painting as ink colour, ink density and the paper it was laid on."""
    src = Image.open(SOURCE).convert("RGB")
    art = src.crop(ART_BOX)
    width = ART_WIDTH
    height = ART_HEIGHT
    art = art.resize((width, height), Image.LANCZOS)
    pix = np.array(art, dtype=np.float32)

    # The paper under the brush: the brightest tone in a wide window, smoothed.
    small = art.resize((max(2, width // 4), max(2, height // 4)), Image.LANCZOS)
    small = small.filter(ImageFilter.MaxFilter(15)).filter(ImageFilter.GaussianBlur(2.4))
    paper_local = np.array(small.resize((width, height), Image.BICUBIC), dtype=np.float32)
    paper_local[:, :, 1] = np.clip(paper_local[:, :, 1], 150.0, 255.0)

    density = np.clip(1.0 - pix[:, :, 1] / paper_local[:, :, 1], 0.0, 1.0)
    wash = _wash_field(density)
    # A floor: the paper's own tint and the least of the wash are paper, not
    # ink. Without it the source's texture would arrive as a faint rectangle.
    floor = 0.06
    ink = np.clip((density - wash - floor) / np.maximum(1e-3, 1.0 - wash - floor), 0.0, 1.0)
    ink = ink ** 0.92

    # The colour of the brush at each pixel, taken apart from the paper it lies on.
    safe = np.maximum(density, 0.10)[:, :, None]
    colour = (pix - (1.0 - density[:, :, None]) * paper_local) / safe
    colour = np.clip(colour, 0.0, 255.0)
    return colour, ink, paper_local


def painting_layer(sheet: np.ndarray) -> np.ndarray:
    """Lay the strokes on the fresh sheet, then a soft warmth behind them."""
    colour, ink, _ = _art_layers()
    width = colour.shape[1]
    height = colour.shape[0]
    left = (W - width) // 2

    # The warmth of the painting, as a glow rather than a rectangle: a wide,
    # soft light of the same cinnabar the brush carries.
    yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)
    reach = np.sqrt(((xx - width / 2) / (width * 0.62)) ** 2 +
                    ((yy - height / 2) / (height * 0.62)) ** 2)
    aura = np.clip(1.0 - reach, 0.0, 1.0) ** 1.6 * 0.10
    aura = np.array(Image.fromarray((aura * 255).astype(np.uint8))
                    .filter(ImageFilter.GaussianBlur(26)), dtype=np.float32) / 255.0

    patch = sheet[ART_TOP:ART_TOP + height, left:left + width]
    warm = patch * (1.0 - aura[:, :, None]) + \
        np.array([228.0, 142.0, 34.0], dtype=np.float32) * aura[:, :, None]
    mixed = warm * (1.0 - ink[:, :, None]) + colour * ink[:, :, None]

    # The last few pixels at the edge of the source are paper, not brush: fade
    # the whole transfer back into the sheet there, so no seam can be found.
    yy = np.arange(height, dtype=np.float32)[:, None]
    xx = np.arange(width, dtype=np.float32)[None, :]
    feather = np.minimum(np.minimum(yy, height - 1 - yy), np.minimum(xx, width - 1 - xx))
    fade = np.clip(feather / 12.0, 0.0, 1.0)[:, :, None]
    mixed = patch * (1.0 - fade) + mixed * fade

    out = sheet.copy()
    out[ART_TOP:ART_TOP + height, left:left + width] = np.clip(mixed, 0, 255)
    return out


def frame(img: Image.Image) -> None:
    """The printed frame: a foil hairline, a cinnabar rule, four corner keys."""
    draw = ImageDraw.Draw(img)
    draw.rectangle([33, 33, W - 34, H - 34], outline=tuple(int(c * 0.9) for c in GOLD), width=1)
    draw.rectangle([47, 47, W - 48, H - 48], outline=RED, width=3)
    draw.rectangle([53, 53, W - 54, H - 54], outline=RED, width=1)
    # The keys: a short cross at each corner, the way a printed charm is registered.
    for cx, cy in ((47, 47), (W - 48, 47), (47, H - 48), (W - 48, H - 48)):
        sx = 1 if cx < W / 2 else -1
        sy = 1 if cy < H / 2 else -1
        draw.line([(cx + sx * 26, cy), (cx + sx * 96, cy)], fill=GOLD_LIGHT, width=1)
        draw.line([(cx, cy + sy * 26), (cx, cy + sy * 96)], fill=GOLD_LIGHT, width=1)


def mounted() -> Image.Image:
    """The clean gold sheet with the painting laid on it, 1080×1920."""
    sheet = paper_field()
    sheet = painting_layer(sheet)
    img = Image.fromarray(np.clip(sheet, 0, 255).astype(np.uint8))
    frame(img)
    # A last, very light film so the printed rules sit in the paper, not on it.
    return img.filter(ImageFilter.GaussianBlur(0.2))


def main() -> None:
    MOUNTED.mkdir(parents=True, exist_ok=True)
    img = mounted()
    img.save(OUT_PNG)
    img.save(OUT_WEBP, quality=90, method=6)
    print(f"wrote {OUT_PNG.relative_to(ROOT)} and {OUT_WEBP.relative_to(ROOT)} "
          f"({OUT_WEBP.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
