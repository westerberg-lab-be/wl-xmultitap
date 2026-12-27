#!/usr/bin/env python3
"""The hub's front connectors in its case (case design section 5 and 6): each one's height from its
maker's drawing, so the panel's cut-outs and the standoffs come from one place.

Heights are in mm above the bottom cover's inside face. Everything here is ARITH from the drawings
named; the case's own figures are to be confirmed on the case received (XH-084).

    python3 hardware/gen/case_fit.py          # the tables of the case design's section 6
    python3 hardware/gen/case_fit.py --draw   # docs/hardware/img/panel-sockets.svg, the front seen from outside
"""

from __future__ import annotations

import functools
import sys
from dataclasses import dataclass
from pathlib import Path

DRAWING = Path(__file__).resolve().parents[2] / "docs/hardware/img/panel-sockets.svg"

# The standoffs, bottom cover to the board's underside: a stock length of both parts, WE 970170365
# (WA-SPAII, polyamide, M3, 17.0 +-0.1 mm, 6 mm across flats; data sheet rev 001.003, 2023-09-28)
# under H1 to H3 and WE 970170321 (WA-SSTII, zinc-plated steel, M3, 17 mm, 5.5 mm across flats; rev
# 001.003, 2022-06-01) under H301. Both read 2026-12-23.
STANDOFF = 17.0
BOARD = 1.55  # finished, gen_pcb.HUB_STACKUP

# The opening between the front panel's two support frames (Takachi AUPE66-36-16, sheet 5: "Max dim.
# 302 +-0.5 x 32.6 +-0.3", centered on the panel; the case is 59 mm high inside, sheet 2).
OPENING_CENTER = 59.0 / 2
OPENING = 32.6
OPENING_TOL = 0.3
# The least room a body needs to an edge of the opening: its drawing's tolerance, the board's and the
# standoff's [call].
CLEAR = 1.0


@dataclass(frozen=True)
class Front:
    """One connector: `axis` and `top` above the board's top face, `below` its pins' reach under it."""

    axis: float
    top: float
    below: float  # pins, below the body's seat
    cutout: str
    source: str


FRONT = {
    # The body stands on the board: 12.5 mm from its underside to the axis and 12.5 to its top. The 3.6
    # mm of the same view is the pins' length below the body.
    "NC3FAAH2": Front(12.5, 25.0, 3.6, "Ø22 with the PUSH tab's notch, two Ø3.2, from the front upper left and lower right, ±9.9 mm", "Neutrik ST-NC3FAAH2 index B, 17.11.08"),
    "31-5431": Front(8.18, 15.6, 4.1, "Ø12.83, flat 11.7",
                     "Amphenol RF 31-5431 rev L, 2012-10-02"),
    "AFBR-2624Z": Front(4.2, 7.6, 3.8, "the port's outline", "Broadcom AV02-4369EN p.3"),
    "AFBR-1624Z": Front(4.2, 7.6, 3.8, "the port's outline", "Broadcom AV02-4369EN p.3"),
    "HFBR-1414TZ": Front(5.1, 10.2, 3.6, "3/8-32 UNEF barrel", "Broadcom AV02-0176EN p.10"),
}


@dataclass(frozen=True)
class Socket:
    """A round socket mounted on the panel itself: its center (x from the board's left edge, height above the cover's inside),
    its hole, the widest metal at the panel, front or rear, the plug's body in front, and its reach behind the panel."""

    label: str
    x: float
    axis: float
    hole: float
    metal: float
    plug: float
    behind: float
    part: str


# The booth's two sockets and the ambient cable's (the PI, 2026-12-27: round outside connectors, no RJ45, no Hirose HR30), read in
# the makers' drawings that day unless marked. The plugs' widths and all of the LIGHT's but its hole are UNVERIFIED. All three
# shells are bare on the panel's inside copper, so on the case; none is on a contact.
SOCKETS = (
    Socket("LEVER", 157.1, 29.2, 16.1, 20.8, 20.0, 8.0, "Phoenix 1419690, M12 A-coded, 8 poles"),
    Socket("BUTTON", 172.4, 39.5, 8.1, 11.5, 14.0, 7.6, "Tensility 54-00296, M8 A-coded, 3 poles"),
    Socket("LIGHT", 188.0, 37.0, 10.1, 16.0, 13.0, 9.0, "Phoenix 1424229, M8 A-coded, 8 poles"),
)
APART = 0.5  # the least between two plugs, or a plug and the next socket's metal [call]
TOOL = 2.0  # the least between two sockets' metal: a thin nut driver's wall [call]
XH_MATED = 9.8  # the ambient lead's plug in J1001, above the board (from memory, UNVERIFIED)


def socket_faults(sockets: tuple[Socket, ...] = SOCKETS) -> list[str]:
    """What stops the three from standing in the panel together, inside their room behind it, and in the opening."""
    import gen_pcb
    lo, hi = opening()
    left, right = room()
    out = []
    for s in sockets:
        r = s.metal / 2
        if s.x - r < left or s.x + r > right:
            out.append(f"{s.label}: {s.x - r:.1f} to {s.x + r:.1f} mm, outside the room of {left:.1f} to {right:.1f}")
        if s.axis - s.metal / 2 < max(lo, board_top()) or s.axis + s.metal / 2 > hi:
            out.append(f"{s.label}: its metal does not stand between the board and the opening's upper edge")
        if s.behind > gen_pcb.BOOTH_DEPTH:
            out.append(f"{s.label}: {s.behind} mm behind the panel, {gen_pcb.BOOTH_DEPTH} free")
        if s.x + r > left + gen_pcb.BOOTH_ROOM and s.axis - r < board_top() + XH_MATED:
            out.append(f"{s.label}: not above J1001's plug, so its wires have no room to bend")
    for i, a in enumerate(sockets):
        for b in sockets[i + 1:]:
            d = ((a.x - b.x) ** 2 + (a.axis - b.axis) ** 2) ** 0.5
            for what, need in (("metal", (a.metal + b.metal) / 2 + TOOL - APART), ("plugs", (a.plug + b.plug) / 2),
                               ("one's plug and the other's metal", max(a.plug + b.metal, a.metal + b.plug) / 2)):
                if d < need + APART:
                    out.append(f"{a.label} and {b.label}: {what} too close by {need + APART - d:.1f} mm")
    return out


@functools.cache
def room() -> tuple[float, float]:
    """The sockets' room along the panel, from the board's left edge: gen_pcb's booth room and the ambient socket's beside it."""
    import gen_pcb
    comps = gen_pcb.placement("hub")[0]
    front, _ = gen_pcb.pack_front(comps, gen_pcb.HUB_FRONT, gen_pcb.HUB_FRONT_GAP)
    return front[gen_pcb.BOOTH_FACE][0], front[gen_pcb.AMBIENT_FACE][0] + gen_pcb.AMBIENT_ROOM


# The XLR's PUSH tab (Neutrik ST-NC3FAAH2 index B, read 2026-12-23): not dimensioned, so scaled from the
# drawing's own 19.5 mm. It stands wholly in front of the panel and higher than the Ø22 hole reaches, and
# the panel goes on from the front, over it: hence a notch above the hole (hardware review 5's I-3).
TAB_TOP = 16.64  # above the axis
TAB_WIDTH = 10.0
TAB_FORWARD = 6.83  # its front, before the panel's rear face
XLR_HOLE = 22.0
NOTCH_WIDTH, NOTCH_TOP = 12.0, 17.5  # centered on the axis; its top above the axis [call]
NOTCH_CLEAR = 0.8  # the least room round the tab: more than 1:3 scaling and the drawing's ISO 2768-m can hide
PANEL_HIGH = 53.0  # centered on the case, like the opening


def notch_faults() -> list[str]:
    """What stops the panel from going on over the XLRs from the front, or leaves it too weak."""
    axis = board_top() + FRONT["NC3FAAH2"].axis
    out = []
    if NOTCH_TOP - TAB_TOP < NOTCH_CLEAR or (NOTCH_WIDTH - TAB_WIDTH) / 2 < NOTCH_CLEAR:
        out.append("the PUSH tab does not pass its notch")
    if OPENING_CENTER + PANEL_HIGH / 2 - (axis + NOTCH_TOP) < 5.0:
        out.append("less than 5 mm of panel left above the notch")
    if 9.9 - 3.2 / 2 - NOTCH_WIDTH / 2 < 2.0:
        out.append("less than 2 mm between the notch and the XLR's screw hole")
    return out


def tab_over_opening() -> float:
    """How far the tab's top stands above the frames' opening at its smallest, the board let down until the
    XLR's pins touch the opening's lower edge: what a tilt must win as the board goes in."""
    lo, hi = opening()
    pins = board_top() - FRONT["NC3FAAH2"].below
    return board_top() + FRONT["NC3FAAH2"].axis + TAB_TOP - (pins - lo) - hi


def board_top(standoff: float = STANDOFF) -> float:
    return standoff + BOARD


def opening() -> tuple[float, float]:
    """The opening's lower and upper edges, at its smallest."""
    half = (OPENING - OPENING_TOL) / 2
    return OPENING_CENTER - half, OPENING_CENTER + half


def spans(standoff: float = STANDOFF) -> dict[str, tuple[float, float, float]]:
    """Each connector's (body bottom, axis, body top) in the case."""
    z = board_top(standoff)
    return {name: (z, z + c.axis, z + c.top) for name, c in FRONT.items()}


def faults(standoff: float = STANDOFF) -> list[str]:
    """What does not pass the opening with CLEAR to spare: each body, and the pins under the board."""
    lo, hi = opening()
    out = []
    for name, (_, _, top) in spans(standoff).items():
        if top > hi - CLEAR:
            out.append(f"{name}: top at {top:.2f} mm, {hi - top:.2f} mm under the opening's edge at {hi:.2f}")
        pins = standoff + min(0.0, BOARD - FRONT[name].below)
        if pins < lo:
            out.append(f"{name}: pins at {pins:.2f} mm, below the opening's edge at {lo:.2f}")
    return out


def table(standoff: float = STANDOFF) -> list[str]:
    rows = ["| Connector | Axis | Body, bottom to top | Cut-out | Drawing |", "|---|---|---|---|---|"]
    for name, (lo, axis, hi) in spans(standoff).items():
        c = FRONT[name]
        rows.append(f"| {name} | {axis:.2f} | {lo:.2f} to {hi:.2f} | {c.cutout} | {c.source} |")
    return rows


def socket_table() -> list[str]:
    rows = ["| Socket | x | Axis | Hole | Widest metal | Part |", "|---|---|---|---|---|---|"]
    return rows + [f"| {s.label} | {s.x:.1f} | {s.axis:.1f} | Ø{s.hole:g} | {s.metal:g} | {s.part} |"
                   for s in SOCKETS]


# Every connector of the front by its axis: x from the board's left edge, parts up (the pads of gen_pcb.pack_front's places).
ALONG = {"J701": (15.0, "mic 1"), "J702": (43.0, "mic 2"), "J801": (65.85, "Tilt"), "J802": (83.55, "joystick X"),
         "J803": (101.25, "joystick Y"), "J804": (118.95, "photo 1"), "J805": (136.65, "photo 2"),
         "U401": (204.2, "fiber in"), "U402": (218.4, "fiber out"), "U503": (233.35, "edge 1"), "U504": (249.05, "edge 2")}
BOARD_LONG = 258.0
# The XLR's two screw holes, from its axis: (along the board's x, up). Neutrik ST-NC3FAAH2 index B draws the cut-out from the REAR,
# holes upper right and lower left; its view of the socket from the front has them upper left and lower right. The lower one is on
# the side of the contacts G and 1, as on the board.
XLR_SCREWS = ((9.9, 9.9), (-9.9, -9.9))
XLR_SCREW = 3.2


def draw() -> str:
    """The front of the case as somebody standing before it sees it: the three sockets' part to scale, the whole row below.

    The board lies parts up with its connectors at its y = 0 edge. From outside, x therefore grows from right to left: x = 0,
    the board's left edge, and the microphones are on the right, the fibers on the left (found 2026-12-27; the drawing was a view
    from inside until then). Only X() and along() turn a place on the board into a place in the picture."""
    k, x0, x1, top = 14.0, 128.0, 213.0, 59.0  # px a mm; the x shown; the height at the picture's upper edge
    w, h = (x1 - x0) * k, 71.0 * k
    ink, quiet, hair, navy, teal = "#16202E", "#55606F", "#8894A6", "#030711", "#0A6E6B"
    font = 'font-family="IBM Plex Sans, Helvetica, Arial, sans-serif"'
    X, Y = (lambda x: (x1 - x) * k), (lambda z: (top - z) * k)  # from outside: x grows to the left
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w:g} {h:g}" width="{w:g}" height="{h:g}" role="img" '
           'aria-label="Front of the case, seen from outside: the three round sockets to scale, and the whole row of connectors">',
           f'<rect width="{w:g}" height="{h:g}" fill="#FAF8F3"/>']
    lo, hi = opening()

    def line(xa, za, xb, zb, color, dash=""):
        out.append(f'<line x1="{X(xa):.1f}" y1="{Y(za):.1f}" x2="{X(xb):.1f}" y2="{Y(zb):.1f}" stroke="{color}" stroke-width="1.5"{dash}/>')

    def text(x, z, words, color=ink, size=17, anchor="middle", weight=400):
        out.append(f'<text x="{X(x):.1f}" y="{Y(z):.1f}" {font} font-size="{size}" font-weight="{weight}" fill="{color}" text-anchor="{anchor}">{words}</text>')

    def circle(s_x, z, d, stroke, fill="none", dash=""):
        out.append(f'<circle cx="{X(s_x):.1f}" cy="{Y(z):.1f}" r="{d / 2 * k:.1f}" fill="{fill}" stroke="{stroke}" stroke-width="2"{dash}/>')
    dash = ' stroke-dasharray="7 5"'
    for z, words in ((hi, "the case opening's upper edge, 45.7"), (board_top(), "the board's top face, 18.6")):
        line(x0, z, x1, z, hair)
        text(x1 - 0.6, z + (0.5 if z == hi else -1.5), words, quiet, 15, "start")
    for z in room():
        line(z, lo + 1.0, z, hi, hair, dash)
    line(176.0, board_top() + XH_MATED, 196.9, board_top() + XH_MATED, quiet)
    text(186.5, board_top() + 4.0, "J1001 with its plug, 10 mm behind", quiet, 15)
    circle(136.65, board_top() + FRONT["31-5431"].axis, 12.83, navy, "#FFFFFF")
    text(136.65, board_top() + FRONT["31-5431"].axis - 0.4, "BNC")
    z = board_top() + FRONT["AFBR-2624Z"].axis
    out.append(f'<rect x="{X(199.1 + 10.2):.1f}" y="{Y(z + 3.8):.1f}" width="{10.2 * k:.1f}" height="{7.6 * k:.1f}" fill="#FFFFFF" stroke="{navy}" stroke-width="2"/>')
    text(204.2, z - 0.4, "fiber")
    for s in SOCKETS:
        circle(s.x, s.axis, s.plug, hair, "none", dash)
        circle(s.x, s.axis, s.metal, teal)
        circle(s.x, s.axis, s.hole, navy, "#FFFFFF")
        text(s.x, s.axis + 0.1, s.label, ink, 15, weight=700)
        text(s.x, s.axis - 1.4, f"Ø{s.hole:g}", ink, 15)
        text(s.x, 53.5, f"x {s.x:.1f}, height {s.axis:.1f}", ink, 16)
    text(x1 - 0.6, 57.2, "Front of the case, seen from outside", ink, 20, "start", 700)
    text(x1 - 0.6, 55.5, "Millimeters: x from the board's left edge (parts up), which is on the right here; height above the bottom cover's inside",
         ink, 16, "start")
    for z, color, words in ((10.5, teal, "widest metal of a socket; every shell joins the case"),
                            (8.3, hair, "dashed: the plug's body in front (UNVERIFIED), and the sockets' room")):
        line(x1 - 0.6, z + 0.4, x1 - 3.0, z + 0.4, color, dash if color == hair else "")
        text(x1 - 3.6, z, words, ink, 16, "start")

    # The whole row, smaller: u px a mm, x = 0 on the right.
    u, base = 4.3, Y(-4.5)

    def along(x):
        return w / 2 + (BOARD_LONG / 2 - x) * u
    out.append(f'<text x="{X(x1 - 0.6):.1f}" y="{Y(3.4):.1f}" {font} font-size="16" font-weight="700" fill="{ink}">The whole row, same view</text>')
    out.append(f'<line x1="{along(BOARD_LONG):.1f}" y1="{base:.1f}" x2="{along(0):.1f}" y2="{base:.1f}" stroke="{hair}" stroke-width="1.5"/>')
    row = [(ref, x, words, 11.0 if ref[:2] == "J7" else 6.4 if ref[0] == "J" else 4.8) for ref, (x, words) in ALONG.items()]
    for n, (ref, x, words, rad) in enumerate(sorted(row + [(s.label, s.x, s.label.lower(), s.hole / 2) for s in SOCKETS], key=lambda c: c[1])):
        out.append(f'<circle id="{ref}" cx="{along(x):.1f}" cy="{base:.1f}" r="{rad * u:.1f}" fill="#FFFFFF" stroke="{teal if ref.isalpha() else navy}" stroke-width="2"/>')
        out.append(f'<text x="{along(x):.1f}" y="{base + (66 if n % 2 else 84):.1f}" {font} font-size="14" fill="{ink}" text-anchor="middle">{words}</text>')
    for x in (ALONG["J701"][0], ALONG["J702"][0]):
        for dx, up in XLR_SCREWS:
            out.append(f'<circle class="screw" cx="{along(x + dx):.1f}" cy="{base - up * u:.1f}" r="{XLR_SCREW / 2 * u:.1f}" fill="#FFFFFF" stroke="{navy}" stroke-width="2"/>')
    for x, words, anchor in ((0.0, "x = 0", "end"), (BOARD_LONG, f"x = {BOARD_LONG:g}", "start")):
        out.append(f'<text x="{along(x):.1f}" y="{base - 56:.1f}" {font} font-size="14" fill="{quiet}" text-anchor="{anchor}">{words}</text>')
    return "\n".join([*out, "</svg>"]) + "\n"


if __name__ == "__main__":
    if sys.argv[1:] == ["--draw"]:
        DRAWING.write_text(draw(), encoding="utf-8")
        sys.exit()
    print("\n".join(table() + [""] + socket_table()))
    print("\n".join(faults() + notch_faults() + socket_faults()) or "every connector passes the opening, and the three sockets their room")
