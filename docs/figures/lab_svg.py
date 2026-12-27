"""The drawing helper of the diagrams: text as outlines in the lab's typefaces, boxes that refuse text which does not fit.

Copied from wl-xtilt's docs/figures/gen_diagrams.py at 4acc42f9c451e28e39f29751f3eb1d95a6db9cff (Apache-2.0, as this file);
declared in wl.yaml. Only the class and its colors are here; the diagrams are this repository's own.
"""
from __future__ import annotations

import os
from pathlib import Path
from xml.sax.saxutils import escape

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont

MEDIA = Path(__file__).resolve().parents[1] / "media"
STYLE = Path(os.environ.get("WL_STYLE", Path.home() / "GitHub/wl-style"))

NAVY, MAGENTA, TEAL = "#030711", "#C9187B", "#0A6E6B"
PAPER, INK, QUIET, HAIR = "#FAF8F3", "#16202E", "#55606F", "#8894A6"
SKY, SLATE, WHITE = "#67B2EA", "#6F809A", "#FFFFFF"

FONTS = {
    "sans": "static/IBMPlexSans-Regular.ttf", "semi": "static/IBMPlexSans-SemiBold.ttf",
    "mono": "IBMPlexMono-Regular.ttf", "serif": "static/Newsreader_36pt-Regular.ttf",
    "ital": "static/Newsreader_14pt-Italic.ttf",
}
_cache: dict = {}


def _font(name):
    if name not in _cache:
        f = TTFont(STYLE / "03-type/fonts" / FONTS[name])
        _cache[name] = (f, f.getGlyphSet(), f.getBestCmap(), f["head"].unitsPerEm)
    return _cache[name]


def text_width(s: str, size: float, font: str) -> float:
    _, gs, cmap, upm = _font(font)
    return sum(gs[cmap[ord(c)]].width for c in s) * size / upm


class Svg:
    def __init__(self, name, w, h, title, desc, ground=PAPER):
        self.name, self.w, self.h, self.boxes, self.out = name, w, h, [], []
        self.glyphs: dict = {}
        self.head = (f'<svg xmlns="http://www.w3.org/2000/svg" '
                     f'xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 {w} {h}" '
                     f'width="{w}" height="{h}" role="img">\n<title>{escape(title)}</title>\n'
                     f'<desc>{escape(desc)}</desc>\n')
        if ground:
            self.rect(0, 0, w, h, fill=ground, r=10)

    def add(self, s):
        self.out.append(s)

    def rect(self, x, y, w, h, fill="none", stroke="none", sw=1.5, r=6, dash=None):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.add(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{r}" '
                 f'fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}/>')

    def path(self, d, stroke=INK, sw=2.0, fill="none", dash=None, join="round"):
        x = f' stroke-dasharray="{dash}"' if dash else ""
        self.add(f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}" '
                 f'stroke-linejoin="{join}" stroke-linecap="round"{x}/>')

    def circle(self, x, y, r, fill, stroke="none", sw=0):
        self.add(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{fill}" stroke="{stroke}" '
                 f'stroke-width="{sw}"/>')

    def text(self, x, y, s, size=20, font="sans", fill=INK, anchor="start"):
        """`y` is the baseline. Returns the width."""
        _, gs, cmap, upm = _font(font)
        k, w = size / upm, text_width(s, size, font)
        x0 = x - {"start": 0, "middle": w / 2, "end": w}[anchor]
        box = (x0, y - 0.74 * size, x0 + w, y + 0.2 * size)
        assert box[0] >= 4 and box[2] <= self.w - 4 and box[1] >= 2 and box[3] <= self.h - 2, \
            f"{self.name}: {s!r} runs off the page {box}"
        for other, o in self.boxes:
            assert box[2] <= o[0] or o[2] <= box[0] or box[3] <= o[1] or o[3] <= box[1], \
                f"{self.name}: {s!r} overlaps {other!r}"
        self.boxes.append((s, box))
        uses, cx = [], 0
        for c in s:                              # each glyph is drawn once, then reused
            g, gid = gs[cmap[ord(c)]], f"{font}{ord(c):x}"
            if c != " ":
                if gid not in self.glyphs:
                    pen = SVGPathPen(gs, ntos=lambda v: str(round(v)))
                    g.draw(pen)
                    self.glyphs[gid] = pen.getCommands()
                uses.append(f'<use xlink:href="#{gid}" x="{cx:g}"/>')
            cx += g.width
        self.add(f'<g fill="{fill}" transform="translate({x0:.1f} {y:.1f}) '
                 f'scale({k:.5f} {-k:.5f})">{"".join(uses)}</g>')
        return w

    def lines(self, x, y, rows, size=20, font="sans", fill=INK, anchor="start", lead=1.32):
        for i, s in enumerate(rows):
            self.text(x, y + i * size * lead, s, size, font, fill, anchor)

    def arrow(self, pts, stroke=INK, sw=2.2, head=9):
        (x0, y0), (x1, y1) = pts[-2], pts[-1]
        n = ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5
        ux, uy = (x1 - x0) / n, (y1 - y0) / n
        bx, by = x1 - ux * head, y1 - uy * head
        body = pts[:-1] + [(bx, by)]
        self.path("M" + " L".join(f"{a:.1f} {b:.1f}" for a, b in body), stroke, sw)
        self.add(f'<path d="M{x1:.1f} {y1:.1f} L{bx - uy * head * .55:.1f} '
                 f'{by + ux * head * .55:.1f} L{bx + uy * head * .55:.1f} '
                 f'{by - ux * head * .55:.1f} Z" fill="{stroke}"/>')

    def block(self, x, y, w, h, title, rows=(), dark=False, size=21, sub=17, mono=False,
              accent=None):
        fill, fg, fg2 = (NAVY, PAPER, "#DCE1E8") if dark else (WHITE, INK, QUIET)
        self.rect(x, y, w, h, fill=fill, stroke=accent or (NAVY if dark else HAIR),
                  sw=2.4 if accent else 1.5)
        rows, titles = list(rows), title if isinstance(title, list) else [title]
        for s, f, z in [(t, "semi", size) for t in titles] + \
                       [(r, "mono" if mono else "sans", sub) for r in rows]:
            assert text_width(s, z, f) <= w - 12, f"{self.name}: {s!r} does not fit its box"
        total = len(titles) * size * 1.2 + len(rows) * sub * 1.32
        assert total <= h - 8, f"{self.name}: {title!r} is too tall for its box"
        cy = y + (h - total) / 2 + size * 0.92
        for t in titles:
            self.text(x + w / 2, cy, t, size, "semi", fg, "middle")
            cy += size * 1.2
        cy += (sub - size) * 0.6
        for r in rows:
            self.text(x + w / 2, cy, r, sub, "mono" if mono else "sans", fg2, "middle")
            cy += sub * 1.32

    def render(self) -> str:
        defs = "".join(f'<path id="{i}" d="{d}"/>' for i, d in self.glyphs.items())
        return f"{self.head}<defs>{defs}</defs>\n" + "\n".join(self.out) + "\n</svg>\n"

    def save(self):
        body = self.render()
        (MEDIA / f"{self.name}.svg").write_text(body)
        print(f"wrote docs/media/{self.name}.svg  {len(body) / 1024:.0f} KB")
