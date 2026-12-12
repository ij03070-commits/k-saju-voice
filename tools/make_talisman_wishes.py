"""The four wish charms, as paintings.

A 부적 in this service is not a page of packed glyphs. It is one great sigil
laid on with a wide loaded brush — a few heavy cinnabar strokes on a warm
golden hanji sheet, with the silence of the paper left around them — the way the
family charm this project started from was painted (assets/bujeok-source.png).
Each wish is its own painting of that same sheet, so the four read as one
artisan's series.

The four are deliberately different silhouettes, told apart at a glance on a
phone:

    love        緣  a heart-shaped love-knot: two thick ribbons embracing, one
                  cinnabar, one antique gold, with two side strokes closing in
    wealth      財  a wide coin-ring with one huge bold money sigil inside it —
                  the horizontal, centered one of the four
    success     成  three great loaded strokes leaping up the diagonal under the
                  seven stars of the Big Dipper
    protection  安  an eight-sided fence of gate posts around one tall guardian
                  sigil: a shield and nothing else

Each source is a 9:16 painting: warm aged golden hanji, cinnabar (朱砂) and sepia
ink, blunt loaded brush ends (nothing sharp or whippy), very few elements,
generous empty paper, and the bottom third left bare for the English small print
this service adds.

How they were made: the original charm (assets/bujeok-source.png) was used as
the reference image for the `images` CLI's edit mode, one call per wish, with
the instruction to keep the paper, the border and the brush hand, remove every
small glyph and seal, and paint only the one bold sigil of that wish — which is
what keeps the four looking like one hand rather than four illustrators.

The tool fits each painting to the 1080×1920 sheet the browser draws (the 9:16
lock-screen size), padding the sides with the painting's own edge so the
brushwork is never stretched, and writes a WebP small enough to ship.

    python tools/make_talisman_wishes.py            # assets -> static
    python tools/make_talisman_wishes.py --check    # report only
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PIL import Image, ImageFilter

REPO = Path(__file__).resolve().parent.parent
SRC = REPO / "assets" / "talisman-wish-src"
OUT = REPO / "static"

W, H = 1080, 1920
WISHES = ("love", "wealth", "success", "protection")


def fit(image: Image.Image) -> Image.Image:
    """The painting at 1080×1920: height first, sides grown with its own edge.

    A 9:16 phone sheet is narrower than most of the paintings, so the sheet is
    filled by growing the sides with a blurred copy of the painting's own
    border — the paper continues, the brushwork keeps its proportion.
    """
    image = image.convert("RGB")
    scale = H / image.height
    width = max(1, round(image.width * scale))
    image = image.resize((width, H), Image.LANCZOS)
    if width >= W:
        left = (width - W) // 2
        return image.crop((left, 0, left + W, H))

    side = (W - width) // 2
    canvas = Image.new("RGB", (W, H))
    # The paper's own edge, blurred: no seam, no mirrored brushwork.
    edge = image.crop((0, 0, max(2, width // 12), H)).resize((side + 8, H), Image.LANCZOS)
    edge = edge.filter(ImageFilter.GaussianBlur(18))
    canvas.paste(edge, (0, 0))
    canvas.paste(edge.transpose(Image.FLIP_LEFT_RIGHT), (W - side - 8, 0))
    canvas.paste(image, (side, 0))
    return canvas


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="report, write nothing")
    args = parser.parse_args()

    missing = []
    for wish in WISHES:
        source = next((p for p in (SRC / f"{wish}.png", SRC / f"{wish}.jpg") if p.exists()), None)
        if not source:
            missing.append(wish)
            continue
        sheet = fit(Image.open(source))
        target = OUT / f"talisman-wish-{wish}.webp"
        if not args.check:
            sheet.save(target, "WEBP", quality=84, method=6)
        size = target.stat().st_size if target.exists() else 0
        print(f"{wish:11s} {source.name:12s} {sheet.width}x{sheet.height} "
              f"{size // 1024:4d} KB -> {target.relative_to(REPO)}")
    if missing:
        print(f"missing sources for: {', '.join(missing)}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
