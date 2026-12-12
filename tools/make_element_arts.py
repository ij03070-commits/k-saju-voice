"""Mount the four element paintings on the sheets the 2027 talisman prints on.

The charm itself is one painting per element — cinnabar (朱砂) brushed on
golden paper (괴황지) — kept as `assets/talisman-element-{wood,fire,earth,water}.webp`.
Metal needs no painting of its own: it is the sheet the service was born with
(`assets/mounted/metal.webp`, made by `tools/make_talisman_art.py`), the plain
clean gold the other four are read against.

This script does the mounting only: the generated painting is brought to
1080×1920 (9:16, the phone's shape), and the foot of the sheet — the band the
English small print and the lock sit on — is brought toward the pale gold the
print is set on, so a line reads the same on all five. Each painting came out a
different weight, so the wash is solved per sheet rather than guessed; it runs as
a slow ramp and is feathered away from the outer border, so the frame still
closes at the bottom edge instead of ending in a seam. The Day Master's seal and
the small print are drawn in the browser (`static/talisman.js`).

    python tools/make_element_arts.py     # writes assets/mounted/{wood,fire,earth,water}.webp
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image

W, H = 1080, 1920
ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
MOUNTED = ASSETS / "mounted"

ELEMENTS = ("wood", "fire", "earth", "water")

# The pale gold the small print is set on: the metal sheet's own paper, so the
# brand line, the address line and the legal line read the same on every sheet.
PRINT_TONE = np.array([246.0, 196.0, 26.0], dtype=np.float32)
LUMA = np.array([0.299, 0.587, 0.114], dtype=np.float32)
PRINT_LIGHTNESS = float(PRINT_TONE @ LUMA)
# What the band under the small print should end up at: the print tone, a shade
# under it so the paper keeps a little of its own grain.
TARGET_LIGHTNESS = PRINT_LIGHTNESS - 11.0

# The band being brought toward it. The brushwork ends around y≈1330 and the
# whole lower margin is empty paper, so the wash starts there, is at full strength
# by y≈1560, and holds to the foot — the lower quarter of the sheet becomes the
# plain printed margin every one of the five is signed in, as on the metal sheet.
FOOT_TOP = 1330
FOOT_FULL = 1560
FOOT_MAX = 1.0
PALE_SHEETS_MAX = 0.45          # how far a paler sheet is brought down to the tone

# The outer border is left as the painting made it, feathered over this many
# pixels, so the frame closes at the bottom edge on every sheet.
BORDER = 66
BORDER_FEATHER = 96

# Where the small print actually sits, for solving the wash.
BAND = (slice(int(H * 0.78), int(H * 0.98)), slice(BORDER + BORDER_FEATHER, W - BORDER - BORDER_FEATHER))


def source(element: str) -> Image.Image:
    for suffix in (".webp", ".png"):
        path = ASSETS / f"talisman-element-{element}{suffix}"
        if path.exists():
            return Image.open(path).convert("RGB")
    raise SystemExit(f"missing painting for {element}: assets/talisman-element-{element}.webp")


def foot_mask() -> np.ndarray:
    """How much of the print tone each pixel of the foot may take: ramp × border."""
    ramp = np.clip((np.arange(H, dtype=np.float32) - FOOT_TOP) / (FOOT_FULL - FOOT_TOP), 0.0, 1.0)
    ramp = ramp * ramp * (3.0 - 2.0 * ramp)          # smoothstep into the margin
    xs = np.arange(W, dtype=np.float32)
    inner = np.clip((xs - BORDER) / BORDER_FEATHER, 0.0, 1.0)
    inner = np.minimum(inner, np.clip((W - BORDER - xs) / BORDER_FEATHER, 0.0, 1.0))
    inner = inner * inner * (3.0 - 2.0 * inner)      # smoothstep: no hard edge
    return ramp[:, None] * inner[None, :]


def wash_strength(pixels: np.ndarray, mask: np.ndarray) -> float:
    """The strength that lands the print band on the print tone, for this sheet.

    Two-sided: a sheet whose margin came out heavier than the print tone is
    lifted, and a sheet that came out paler (Wood) is brought down to it just as
    gently, so the five are signed on the same paper. Wood is allowed to stay a
    little lighter than the rest, because that is what its sheet is.
    """
    light = pixels @ LUMA
    band = float(light[BAND].mean())
    per_unit = float((mask[BAND] * (light[BAND] - PRINT_LIGHTNESS)).mean())
    if abs(per_unit) < 1e-6:
        return 0.0
    strength = (band - TARGET_LIGHTNESS) / per_unit
    ceiling = PALE_SHEETS_MAX if band > TARGET_LIGHTNESS else FOOT_MAX
    return float(np.clip(strength, 0.0, ceiling))


def sheet_for(element: str) -> Image.Image:
    """The element's painting on its 1080×1920 sheet, its foot brought to the print tone."""
    sheet = source(element).resize((W, H), Image.LANCZOS)
    pixels = np.asarray(sheet, dtype=np.float32)
    mask = foot_mask()

    strength = wash_strength(pixels, mask)
    mix = (mask * strength)[:, :, None]
    pixels = pixels * (1.0 - mix) + PRINT_TONE[None, None, :] * mix
    return Image.fromarray(np.clip(pixels, 0, 255).astype(np.uint8), "RGB")


def mount(element: str) -> Path:
    out = sheet_for(element)
    MOUNTED.mkdir(parents=True, exist_ok=True)
    path = MOUNTED / f"{element}.webp"
    out.save(path, "WEBP", quality=86, method=6)
    return path


def main() -> None:
    for element in ELEMENTS:
        path = mount(element)
        print(f"{path.relative_to(ROOT)}  {path.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
