#!/usr/bin/env python3
"""The hub's front panel (XH-072; case design section 6): a 2.4 mm circuit board without parts, in the place of the case's stock panel.

Every hole of a part that stands on the hub's board comes from that part's place on the board (gen_pcb.placement) and its height in the
case (case_fit), so the panel cannot drift from the board. The three round sockets' places are case_fit.SOCKETS.

    python3 hardware/gen/gen_panel.py            # writes hardware/panel/panel.kicad_pcb and its rules
    python3 hardware/gen/gen_panel.py --check    # exits 1 if the committed file is not this generator's
    python3 hardware/gen/gen_panel.py --table    # the holes, as a table
    python3 hardware/gen/gen_panel.py --print FILE.pdf   # full size on paper, to try the plugs: page 1 on A3, or pages 2 and 3 on A4 (needs rsvg-convert)

DIRECTION. F.Cu is the outside, seen as a person sees the case. The board lies parts up with its connectors at its edge y = 0, so that
person sees the board's x grow from right to LEFT: X() mirrors it. Millimeters: panel x from its left edge seen from outside, y down
from its upper edge; "height" is above the bottom cover's inside, as in case_fit.

Not final: every figure marked UNVERIFIED is measured on the parts and the case received before the panel is ordered
(docs/hardware/front-panel-needs.md).
"""

from __future__ import annotations

import json
import math
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import case_fit  # noqa: E402
import gen_pcb  # noqa: E402
import kicad_pcb as kp  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "panel"
NET = "CASE"
W, HIGH, THICK = 309.5, case_fit.PANEL_HIGH, 2.4  # the AUPE66-36-16's stock panel (its sheet 5), and the design's thickness [call]
CENTER = case_fit.OPENING_CENTER  # height of the panel's middle

# The screws, M2.5: the stock panel's four at 286 x 45.5 mm, and the frames tapped between them about every 24 mm (section 5). Two
# of the upper row's give way to the XLRs' PUSH notches; the gap over each is 26.6 mm (a deviation from "about 25" [call], measured by test 4).
SCREW_X, SCREW_Y, SCREW_HOLE, LAND = 286.0, 45.5, 2.9, 6.5
STEPS = 12
UPPER_MOVED = {10: 252.875, 11: 279.5}  # the upper row's step, counted from the left end -> its panel x

NUT_BNC, NUT_ST = 20.0, 19.0  # the copper-free rings: over a nut and washer's corners and 1 mm more. UNVERIFIED, no nut read
RING_XLR = 27.0  # square: the shell's 25 mm flange and 1 mm round it (Neutrik ST-NC3FAAH2 index B)
ST_HOLE = 9.525 + 0.3  # the 3/8-32 UNEF barrel's clearance [call]
FIBER_SIDE, FIBER_LATCH, FIBER_RING = 0.5, 2.0, 1.5  # round the AFBR's 10.2 x 7.6 mm nose, and more at its latch. UNVERIFIED
CORNER = 1.0  # the radius a 2 mm cutter leaves in an inside corner
WEB = 2.0  # the least FR4 between two cut-outs [call]
CU_EDGE = 0.5  # copper to a cut edge
BUTTON_FLATS = 7.2 + 0.1


@dataclass
class Hole:
    """One cut-out: its outline (a circle or a closed polygon, panel coordinates) and what its copper does."""

    ref: str
    label: str
    x: float
    y: float
    circle: float = 0.0  # diameter; 0 for a polygon
    poly: list = field(default_factory=list)
    keep: list = field(default_factory=list)  # outline of the copper-free ring on both faces; empty when the shell joins the case
    bare: float = 0.0  # diameter of the bare copper on the inside that the socket sits on
    small: list = field(default_factory=list)  # (x, y, diameter) of screw holes in the ring


def X(board_x: float) -> float:
    """Panel x of a place on the hub's board: mirrored, since the panel is seen from outside."""
    return W / 2 - (board_x - HUB_W / 2)


def Y(height: float) -> float:
    return HIGH / 2 - (height - CENTER)


HUB_W = 258.0  # asserted against the board's own outline in holes()


def _rect(x, y, w, h):
    return [(x - w / 2, y - h / 2), (x + w / 2, y - h / 2), (x + w / 2, y + h / 2), (x - w / 2, y + h / 2)]


def _round(pts, r=CORNER, n=6):
    """A closed outline's right-angled corners, rounded as the cutter leaves them."""
    out = []
    for i, p in enumerate(pts):
        a, b = pts[i - 1], pts[(i + 1) % len(pts)]
        ua, ub = [((q[0] - p[0]) / math.dist(p, q), (q[1] - p[1]) / math.dist(p, q)) for q in (a, b)]
        if abs(ua[0] * ub[0] + ua[1] * ub[1]) > 1e-6:
            out.append(p)
            continue
        c = (p[0] + r * (ua[0] + ub[0]), p[1] + r * (ua[1] + ub[1]))
        for k in range(n + 1):
            t = math.pi / 2 * k / n
            out.append((c[0] - r * (ub[0] * math.cos(t) + ua[0] * math.sin(t)), c[1] - r * (ub[1] * math.cos(t) + ua[1] * math.sin(t))))
    return out


def _circle(x, y, d, n=72):
    return [(x + d / 2 * math.cos(2 * math.pi * i / n), y + d / 2 * math.sin(2 * math.pi * i / n)) for i in range(n)]


def _xlr(x, y):
    """The 22 mm hole with the PUSH tab's notch above it, as one outline."""
    r, half = case_fit.XLR_HOLE / 2, case_fit.NOTCH_WIDTH / 2
    a = math.asin(half / r)
    n = 60
    arc = [(x + r * math.sin(a + (2 * math.pi - 2 * a) * i / n), y - r * math.cos(a + (2 * math.pi - 2 * a) * i / n)) for i in range(n + 1)]
    k, top, n = CORNER, y - case_fit.NOTCH_TOP, 6
    left = [(x - half + k - k * math.cos(math.pi / 2 * i / n), top + k - k * math.sin(math.pi / 2 * i / n)) for i in range(n + 1)]
    right = [(x + half - k + k * math.sin(math.pi / 2 * i / n), top + k - k * math.cos(math.pi / 2 * i / n)) for i in range(n + 1)]
    return [*left, *right, *arc]


def _flats(x, y, d, across, n=24):
    """A round hole with two upright flats."""
    r, h = d / 2, across / 2
    a = math.acos(h / r)
    right = [(x + r * math.sin(t), y - r * math.cos(t)) for t in (math.pi / 2 - a, math.pi / 2 + a)]
    left = [(x - r * math.sin(t), y - r * math.cos(t)) for t in (math.pi / 2 + a, math.pi / 2 - a)]
    out = [right[0], right[1]]
    lower = [(x + r * math.sin(t), y - r * math.cos(t)) for t in [math.pi / 2 + a + (math.pi - 2 * a) * i / n for i in range(1, n)]]
    upper = [(x + r * math.sin(t), y - r * math.cos(t)) for t in [3 * math.pi / 2 + a + (math.pi - 2 * a) * i / n for i in range(1, n)]]
    return [*out, *lower, *left, *upper]


# Seen from outside; the console's own names are still to be compared [call].
LABELS = {"J701": "MIC 1", "J702": "MIC 2", "J801": "TILT", "J802": "JOY X", "J803": "JOY Y", "J804": "PHOTO 1", "J805": "PHOTO 2",
          "U401": "TICK", "U402": "DATA", "U503": "EDGE 1", "U504": "EDGE 2"}
LABEL_Y, LABEL = 42.6, 2.2  # one row under everything, and the letters' height


def holes() -> list[Hole]:
    comps, at, w, *_ = gen_pcb.placement("hub")
    assert w == HUB_W, w
    top = case_fit.board_top()
    out = []

    def pads(ref):
        c = comps[ref]
        return {n: kp.place_point(*at[ref], *p[0]) for n, p in gen_pcb.geometry(c.lib, c.mod)[1].items()}

    for ref in ("J701", "J702"):
        p = pads(ref)
        x, y = X((p["1"][0] + p["2"][0]) / 2), Y(top + case_fit.FRONT["NC3FAAH2"].axis)
        r = RING_XLR / 2
        half, notch = case_fit.NOTCH_WIDTH / 2 + 1.5, case_fit.NOTCH_TOP + 1.5
        keep = [(x - r, y - r), (x - half, y - r), (x - half, y - notch), (x + half, y - notch), (x + half, y - r), (x + r, y - r), (x + r, y + r), (x - r, y + r)]
        # Neutrik ST-NC3FAAH2 index B: 19.8 mm apart both ways, upper left and lower right seen from the front.
        out.append(Hole(ref, LABELS[ref], x, y, poly=_xlr(x, y), keep=keep, small=[(x - 9.9, y - 9.9, 3.2), (x + 9.9, y + 9.9, 3.2)]))
    for ref in ("J801", "J802", "J803", "J804", "J805"):
        x, y = X(pads(ref)["1"][0]), Y(top + case_fit.FRONT["31-5431"].axis)
        # Round, without the maker's flat: its solder posts hold the socket against turning, and no drawing here says which way the flat faces.
        out.append(Hole(ref, LABELS[ref], x, y, circle=12.83, keep=_circle(x, y, NUT_BNC)))
    # The two Versatile Link noses share one window: with their latches' room, less than WEB would stand between two. Each nose runs from
    # -1.29 to 8.91 mm along the footprint's own y (F.Fab of KiCad's AFBR-16xxZ), its latch beyond the -1.29 end.
    ends = {ref: [X(kp.place_point(*at[ref], 9.4, v)[0]) for v in (-1.29 - FIBER_LATCH, -1.29, 8.91)] for ref in ("U401", "U402")}
    y = Y(top + case_fit.FRONT["AFBR-2624Z"].axis)
    lo, hi = (f(v for e in ends.values() for v in e) for f in (min, max))
    w_, h_, x = hi - lo + 2 * FIBER_SIDE, 7.6 + 2 * FIBER_SIDE, (lo + hi) / 2
    for ref, (_, a, b) in ends.items():
        first = ref == "U401"
        out.append(Hole(ref, LABELS[ref], (a + b) / 2, y, poly=_round(_rect(x, y, w_, h_)) if first else [],
                        keep=_rect(x, y, w_ + 2 * FIBER_RING, h_ + 2 * FIBER_RING) if first else []))
    for ref in ("U503", "U504"):
        p = pads(ref)
        x, y = X((p["1"][0] + p["4"][0]) / 2), Y(top + case_fit.FRONT["HFBR-1414TZ"].axis)
        out.append(Hole(ref, LABELS[ref], x, y, circle=ST_HOLE, keep=_circle(x, y, NUT_ST)))
    for s in case_fit.SOCKETS:
        x, y = X(s.x), Y(s.axis)
        h = Hole(s.label, s.label, x, y, bare=s.metal)
        if s.label == "BUTTON":
            h.poly = _flats(x, y, s.hole, BUTTON_FLATS)
        else:
            h.circle = s.hole
        out.append(h)
    return out


def screws() -> list[tuple[float, float]]:
    left = (W - SCREW_X) / 2
    pitch = SCREW_X / STEPS
    out = []
    for row, y in enumerate(((HIGH - SCREW_Y) / 2, (HIGH + SCREW_Y) / 2)):
        for i in range(STEPS + 1):
            x = left + i * pitch if row else UPPER_MOVED.get(i, left + i * pitch)
            out.append((round(x, 3), y))
    return out


def _inside(pts, x, y) -> bool:
    hit = False
    for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
        if (y0 > y) != (y1 > y) and x < (x1 - x0) * (y - y0) / (y1 - y0) + x0:
            hit = not hit
    return hit


def _gap(pts, x, y) -> float:
    """From a point to an outline; 0 inside it."""
    if _inside(pts, x, y):
        return 0.0
    best = 1e9
    for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
        dx, dy = x1 - x0, y1 - y0
        t = max(0.0, min(1.0, ((x - x0) * dx + (y - y0) * dy) / max(dx * dx + dy * dy, 1e-12)))
        best = min(best, math.hypot(x - x0 - t * dx, y - y0 - t * dy))
    return best


def stitches(hs: list[Hole]) -> list[tuple[float, float]]:
    """Vias that make one conductor of the two faces, on a 12 mm grid and wherever they clear everything by 1 mm."""
    out = []
    for i in range(int((W - 8) / 12) + 1):
        for y in (9.5, 21.0, 32.0, 39.0):
            x = 5.75 + 12 * i
            clear = all(_gap(h.keep, x, y) > 1.3 for h in hs if h.keep) and all(math.dist((h.x, h.y), (x, y)) > h.bare / 2 + 1.3 for h in hs if h.bare)
            if clear and abs(y - LABEL_Y) > 2.0 and all(math.dist(q, (x, y)) > LAND / 2 + 1.0 for q in screws()):
                out.append((round(x, 3), round(y, 3)))
    return out


STRIP = (CU_EDGE, 7.0)  # bare copper along the upper and lower edge of the inside, where the case's frame and gasket meet it


def build() -> str:
    hs = holes()
    kp.seed_uuids("panel")
    f, uid = kp._fmt, kp.uid
    out = []

    def poly(pts, layer, fill, width=0.05):
        body = " ".join(f"(xy {f(round(x, 4))} {f(round(y, 4))})" for x, y in pts)
        out.append(f'\t(gr_poly (pts {body}) (stroke (width {width}) (type solid)) (fill {"yes" if fill else "no"}) (layer "{layer}") (uuid "{uid()}"))')

    def circle(x, y, d, layer, fill, width=0.05):
        out.append(f'\t(gr_circle (center {f(round(x, 4))} {f(round(y, 4))}) (end {f(round(x + d / 2, 4))} {f(round(y, 4))}) (stroke (width {width}) (type solid)) '
                   f'(fill {"yes" if fill else "no"}) (layer "{layer}") (uuid "{uid()}"))')

    def text(words, x, y, size, layer="F.SilkS", just=""):
        out.append(f'\t(gr_text "{words}" (at {f(round(x, 3))} {f(round(y, 3))}) (layer "{layer}") (uuid "{uid()}") '
                   f'(effects (font (size {size} {size}) (thickness {round(size * 0.15, 3)})){just}))')

    def pad_part(ref, x, y, body):
        out.append(f'\t(footprint "{ref[0]}" (layer "F.Cu") (uuid "{uid()}") (at {f(round(x, 4))} {f(round(y, 4))})\n'
                   f'\t\t(property "Reference" "{ref}" (at 0 0 0) (layer "F.Fab") (hide yes) (uuid "{uid()}") (effects (font (size 1 1) (thickness 0.15))))\n'
                   f'\t\t(attr exclude_from_pos_files exclude_from_bom)\n\t\t{body}\n\t)')

    poly(_rect(W / 2, HIGH / 2, W, HIGH), "Edge.Cuts", False)
    for h in hs:
        if h.circle:
            circle(h.x, h.y, h.circle, "Edge.Cuts", False)
        elif h.poly:
            poly(h.poly, "Edge.Cuts", False)
        if h.bare:  # the socket's metal sits on bare copper, on the inside face
            circle(h.x, h.y, h.bare, "B.Mask", True)
        for i, (x, y, d) in enumerate(h.small):
            pad_part(f"M{h.ref[1:]}{i + 1}", x, y, f'(pad "" np_thru_hole circle (at 0 0) (size {d} {d}) (drill {d}) (layers "*.Cu" "*.Mask") (uuid "{uid()}"))')
        text(h.label, h.x, LABEL_Y, LABEL)
    for i, (x, y) in enumerate(screws(), 1):
        pad_part(f"H{i}", x, y, f'(pad "1" thru_hole circle (at 0 0) (size {LAND} {LAND}) (drill {SCREW_HOLE}) (layers "*.Cu" "*.Mask") '
                 f'(net 1 "{NET}") (zone_connect 2) (uuid "{uid()}"))')
    a, b = STRIP
    for y0, y1 in ((a, b), (HIGH - b, HIGH - a)):
        poly([(CU_EDGE, y0), (W - CU_EDGE, y0), (W - CU_EDGE, y1), (CU_EDGE, y1)], "B.Mask", True)
    text("wl-xmultitap", 24.0, 14.0, 3.0)
    text("INSIDE  -  wl-xmultitap front panel rev A", W / 2, 43.8, 1.5, "B.SilkS", " (justify mirror)")
    for x, y in stitches(hs):
        out.append(f'\t(via (at {f(x)} {f(y)}) (size 0.8) (drill 0.4) (layers "F.Cu" "B.Cu") (net 1) (uuid "{uid()}"))')
    e = CU_EDGE
    for layer in ("F.Cu", "B.Cu"):
        body = " ".join(f"(xy {f(x)} {f(y)})" for x, y in [(e, e), (W - e, e), (W - e, HIGH - e), (e, HIGH - e)])
        out.append(f'\t(zone (net 1) (net_name "{NET}") (layer "{layer}") (uuid "{uid()}") (name "{NET} {layer}") (hatch edge 0.5) (connect_pads yes (clearance {CU_EDGE})) '
                   f'(min_thickness 0.5) (filled_areas_thickness no) (fill yes (thermal_gap 0.5) (thermal_bridge_width 0.5) (island_removal_mode 0)) (polygon (pts {body})))')
    for h in hs:
        if h.keep:
            body = " ".join(f"(xy {f(round(x, 4))} {f(round(y, 4))})" for x, y in h.keep)
            out.append(f'\t(zone (net 0) (net_name "") (layers "F.Cu" "B.Cu") (uuid "{uid()}") (name "ring {h.ref}") (hatch edge 0.5) (connect_pads (clearance 0)) '
                       f'(min_thickness 0.25) (filled_areas_thickness no) (keepout (tracks not_allowed) (vias not_allowed) (pads allowed) (copperpour not_allowed) '
                       f'(footprints allowed)) (fill (thermal_gap 0.5) (thermal_bridge_width 0.5)) (polygon (pts {body})))')
    b_ = kp.Board("panel", W, HIGH)
    b_.net_code(NET)
    b_.graphics_text = out
    t = b_.render()
    assert t.count("(thickness 1.6)") == 1 and t.count("(thickness 1.51)") == 1 and t.count('(copper_finish "None")') == 1 and t.count(f'(net 1 "{NET}")') >= 1
    return (t.replace("(thickness 1.6)", f"(thickness {THICK})").replace("(thickness 1.51)", f"(thickness {round(THICK - 0.09, 3)})")
            .replace('(copper_finish "None")', '(copper_finish "ENIG")').replace('(color "Green")', '(color "Black")'))


def project() -> str:
    rules = {"min_clearance": 0.2, "min_track_width": 0.2, "min_copper_edge_clearance": CU_EDGE - 0.01, "min_via_diameter": 0.8, "min_through_hole_diameter": 0.4,
             "min_via_annular_width": 0.15, "min_hole_clearance": 0.25, "min_hole_to_hole": 0.5, "min_text_height": 1.0, "min_text_thickness": 0.15}
    return json.dumps({"board": {"design_settings": {"rules": rules, "rule_severities": {"lib_footprint_issues": "ignore"}}},
                       "meta": {"filename": "panel.kicad_pro", "version": 3}, "net_settings": {"classes": [{"name": "Default", "clearance": 0.2, "track_width": 0.2,
                       "via_diameter": 0.8, "via_drill": 0.4}], "meta": {"version": 4}}}, indent=2) + "\n"


def table() -> str:
    rows = ["| Label | Part | x from the panel's left edge, seen from outside | y from its upper edge |", "|---|---|---|---|"]
    return "\n".join(rows + [f"| {h.label} | {h.ref} | {h.x:.2f} | {h.y:.2f} |" for h in sorted(holes(), key=lambda h: h.x)])


INK, GRAY, HAIR, PAPER_TEAL = "#16202E", "#55606F", "#8894A6", "#0A6E6B"


def seam(hs: list[Hole]) -> float:
    """Where the two A4 sheets meet: the middle of the widest gap between two cut-outs that leaves each half room on its sheet."""
    ends = sorted((h.x - h.circle / 2, h.x + h.circle / 2) if h.circle else (min(x for x, _ in h.poly), max(x for x, _ in h.poly)) for h in hs if h.circle or h.poly)
    gaps = [(b[0] - a[1], (a[1] + b[0]) / 2) for a, b in zip(ends, ends[1:]) if 60 < (a[1] + b[0]) / 2 < W - 60]
    return max(gaps)[1]


def sheet(wide: float, high: float, x0: float, x1: float, note: str, cut: float | None = None) -> str:
    """One page in mm, SVG: the panel from x0 to x1 at its true size, seen from outside; `cut` is the seam's place."""
    hs = holes()
    ox, oy = (wide - (x1 - x0)) / 2 - x0, 48.0
    line = f'fill="none" stroke="{INK}" stroke-width="0.2"'
    ring = f'fill="none" stroke="{HAIR}" stroke-width="0.15" stroke-dasharray="1 1"'

    def words(x, y, t, size=3.2, color=INK, anchor="middle"):
        return f'<text x="{x:.3f}" y="{y:.3f}" font-family="IBM Plex Sans, Helvetica, Arial, sans-serif" font-size="{size}" fill="{color}" stroke="#FFFFFF" stroke-width="0.8" paint-order="stroke" text-anchor="{anchor}">{t}</text>'

    def path(pts, style):
        return f'<path d="M{" L".join(f"{x:.4f} {y:.4f}" for x, y in pts)} Z" {style}/>'

    body = [path(_rect(W / 2, HIGH / 2, W, HIGH), line)]
    for h in hs:
        if h.keep:
            body.append(path(h.keep, ring))
        if h.circle:
            body.append(f'<circle cx="{h.x:.4f}" cy="{h.y:.4f}" r="{h.circle / 2:.4f}" {line}/>')
        elif h.poly:
            body.append(path(h.poly, line))
        for x, y, d in h.small:
            body.append(f'<circle cx="{x:.4f}" cy="{y:.4f}" r="{d / 2}" {line}/>')
        if h.circle or h.poly and h.ref != "U401":
            body.append(f'<path d="M{h.x - 1.5:.4f} {h.y:.4f} h3 M{h.x:.4f} {h.y - 1.5:.4f} v3" {line}/>')
        body.append(words(h.x, LABEL_Y, h.label, 2.6))
    body += [f'<circle cx="{x:.4f}" cy="{y:.4f}" r="{SCREW_HOLE / 2}" {line}/>' for x, y in screws()]
    left, top = x0 + ox, oy + HIGH
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{wide}mm" height="{high}mm" viewBox="0 0 {wide} {high}">',
           f'<rect width="{wide}" height="{high}" fill="#FFFFFF"/>',
           f'<clipPath id="c"><rect x="{x0 - 0.2}" y="-1" width="{x1 - x0 + 0.4}" height="{HIGH + 2}"/></clipPath>',
           words(left, 16, "wl-xmultitap, front panel at full size", 6, INK, "start"),
           words(left, 23, note, 3.6, GRAY, "start"),
           words(left, 29, "Draft, for trying plugs only. Seen from outside. Cut out the solid lines; the dashed rings are free of copper.", 3.6, GRAY, "start"),
           f'<g transform="translate({ox:.4f} {oy})"><g clip-path="url(#c)">{"".join(body)}</g>']
    if cut is not None:
        out.append(f'<path d="M{cut:.4f} -6 V{HIGH + 6}" stroke="{PAPER_TEAL}" stroke-width="0.25" stroke-dasharray="3 1.5"/>')
        out.append(words(cut, -7.5, "both sheets meet here", 3.2, PAPER_TEAL))
    out.append("</g>")
    y = top + 22
    out.append(f'<path d="M{left} {y} h100 M{" M".join(f"{left + 10 * i} {y - (3 if i % 5 else 5)} V{y}" for i in range(11))}" {line}/>')
    out.append(words(left, y + 6, "100 mm. Measure it: if it is not 100.0, print again at 100 %, without &quot;fit to page&quot;.", 3.6, INK, "start"))
    out.append(f'<path d="M{wide - 18} {oy} v40 M{" M".join(f"{wide - 18} {oy + 10 * i} h-3" for i in range(5))}" {line}/>')
    out.append(words(wide - 18, oy + 46, "40 mm", 3.6))
    return "\n".join([*out, "</svg>"]) + "\n"


def sheets() -> list[str]:
    s = seam(holes())
    return [sheet(420, 297, 0, W, "A3, landscape. On A4, print pages 2 and 3 instead."),
            sheet(297, 210, 0, s + 15, "A4, landscape, left part. The right part is on page 3.", s),
            sheet(297, 210, s - 15, W, "A4, landscape, right part. Cut it at the teal line and lay it on page 2.", s)]


def to_pdf(path: Path) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        files = [Path(tmp) / f"{i}.svg" for i in range(3)]
        for f, t in zip(files, sheets()):
            f.write_text(t)
        subprocess.run(["rsvg-convert", "-f", "pdf", "-o", str(path), *map(str, files)], check=True)


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv == ["--table"]:
        print(table())
        return 0
    if len(argv) == 2 and argv[0] == "--print":
        to_pdf(Path(argv[1]))
        print(f"wrote {argv[1]}")
        return 0
    files = {OUT / "panel.kicad_pcb": build(), OUT / "panel.kicad_pro": project()}
    if argv == ["--check"]:
        stale = [p.name for p, t in files.items() if not p.exists() or p.read_text() != t]
        print("stale: " + ", ".join(stale) if stale else "the panel's files are the generator's")
        return bool(stale)
    OUT.mkdir(exist_ok=True)
    for p, t in files.items():
        p.write_text(t)
        print(f"wrote {p.relative_to(OUT.parents[1])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
