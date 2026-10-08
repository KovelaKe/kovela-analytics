"""Build assets/kovela-logo.svg: the K mark + "Kovela Analytics" drawn as outlines.

The wordmark is drawn as shapes (not text), so it looks right everywhere without the font
installed. It uses Red Hat Display, which is free (SIL Open Font License).

    1. Download the font file (one time):
       https://github.com/google/fonts/raw/main/ofl/redhatdisplay/RedHatDisplay%5Bwght%5D.ttf
    2. python tools/make_logo.py path/to/RedHatDisplay[wght].ttf

Needs fontTools (installed with matplotlib, or: python -m pip install fonttools).
"""

import sys
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

FONT = sys.argv[1]
OUT = Path(__file__).resolve().parent.parent / "assets" / "kovela-logo.svg"


def outline(text, weight, size, x0, baseline, tracking=0.0):
    """SVG path data for `text` at a font weight and size, starting at x0. Returns (path, end x)."""
    font = instancer.instantiateVariableFont(TTFont(FONT), {"wght": weight})
    upm = font["head"].unitsPerEm
    cmap, glyphs, metrics = font.getBestCmap(), font.getGlyphSet(), font["hmtx"]
    scale = size / upm
    x, paths = x0, []
    for ch in text:
        name = cmap[ord(ch)]
        pen = SVGPathPen(glyphs)
        glyphs[name].draw(TransformPen(pen, (scale, 0, 0, -scale, x, baseline)))
        paths.append(pen.getCommands())
        x += metrics[name][0] * scale + tracking * size
    return " ".join(paths), x


# The K mark, 40 x 40: violet tile, white K, yellow dot (same drawing as assets/kovela-mark.svg)
MARK = (
    '<rect width="40" height="40" rx="10" fill="#5B2DBE"/>'
    '<path d="M13.75 10v20M14.4 21.25L25 10.6M18.45 17.5L26.25 29.4" fill="none" stroke="#FFFFFF" '
    'stroke-width="4.1" stroke-linecap="round" stroke-linejoin="round"/>'
    '<circle cx="29.7" cy="8.45" r="2.8" fill="#FFD60A"/>'
)

word, end = outline("Kovela", 750, 23, 50, 28.5, tracking=-0.012)
sub, end2 = outline("Analytics", 450, 23, end + 7, 28.5, tracking=-0.005)
width = round(end2 + 2)
OUT.write_text(
    f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="40" viewBox="0 0 {width} 40">'
    f'{MARK}<path d="{word}" fill="#FFFFFF"/><path d="{sub}" fill="#B9A6EC"/></svg>',
    encoding="utf-8",
)
print("wrote", OUT)
