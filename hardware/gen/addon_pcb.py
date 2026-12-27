"""Place and route the add-on board (hardware/addon/) with the hub's own generators, which this file does not change: it
adds the board to their tables (board_rules, gen_pcb, route_pcb) when it is imported.

    python3 hardware/gen/addon_pcb.py --out PLACED.kicad_pcb          # placed only
    python3 hardware/gen/addon_pcb.py --krt DIR --krt-python PY [--try FILE]

The board, 190 x 50 mm, stands on its long edge behind the hub's board. Its headers are on the top edge, their cables going
to the rear panel; the clip is at the end away from the converters' clocks and the hub's USB port. Four layers: signals on
F.Cu and B.Cu, a solid AGND plane on In1.Cu, +5V_A on In2.Cu. No +5V_A plane lies under the clip's parts.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import board_rules  # noqa: E402
import fanout  # noqa: E402
import gen_pcb as g  # noqa: E402
import kicad_pcb as kp  # noqa: E402
import route_pcb  # noqa: E402

NAME = "addon"
W, H = 190.0, 50.0
HOLES = {"H1": (4.5, 4.5), "H2": (W - 4.5, 4.5), "H3": (4.5, H - 4.5), "H4": (W - 4.5, H - 4.5)}
FIDS = {"FID1": (11.5, H - 3.0), "FID2": (W - 11.5, H - 3.0), "FID3": (W - 11.5, 3.0)}
HEADERS = ("J108", "J109", "J106", "J102", "J103", "J104", "J105", "J107")  # left to right along the top edge
CLIP_X = 57.0  # the clip's end of the board: left of this, no +5V_A plane
# Each net that a sensor's lead near the animal hangs on, and the only nets that may come near it: its ground, its partners and
# what stands behind a limiting resistor of its own. Everything else, driven outputs and supplies alike, stays LEAD_GAP away.
# A bridge past both of a wire's resistors shows nowhere in use, so the far end of a pair is kept off the lead as well.
_CLIP = ("CLIPA_VP", "CLIPA_SIG", "CLIPA_RTN", "CLIPA_LEAD", "CLIPA_BACK", "CLIPA_MID", "WATCH_MID", "WATCH_IN", "CLIP_M")
_PROBE = ("PROBE_P", "PROBE_N", "PROBE_PM", "PROBE_NM", "PROBE_UP1", "PROBE_UP2", "PROBE_DN", "PROBE_SH", "PROBE_SM")
LEADS = {
    "CLIPA_VP": (*_CLIP, "PULSE_1"), "CLIPA_SIG": _CLIP, "CLIPA_RTN": _CLIP, "CLIPA_LEAD": (*_CLIP, "CLIPA_REF", "PULSE_1"), "CLIPA_BACK": _CLIP,
    "CLIPA_MID": (*_CLIP, "PULSE_1"),
    "PROBE_P": _PROBE, "PROBE_N": _PROBE, "PROBE_SH": _PROBE, "PROBE_SM": (*_PROBE, "PROBE_NA"),
    "PROBE_PM": (*_PROBE, "PROBE_PA", "PROBE_NA"), "PROBE_NM": (*_PROBE, "PROBE_PA", "PROBE_NA"),
}
PROBE_CUT = (72.0, 23.0)  # no +5V_A plane under the probe's leads: left of this x, above this y
LANE = 1.8  # mm kept free beside the converters' control pins
LEAD_GAP = 3.0  # the design, section 7
SHIELD_GAP = 0.5  # the probe's shield to AGND: a bridge there hides, and takes its 200 kohm away
POUR_GAP = 0.6  # the AGND pour to the probe amplifier's inputs: 2 Gohm of dirt there is about 5 degC
POURED = ("PROBE_P", "PROBE_N", "PROBE_PA", "PROBE_NA", "PROBE_PM", "PROBE_NM")
# A capacitor straight across +5V_A or +3V3 can crack into a soft short that only the hub's regulator limits: it stands off
# the screws, the board's edges and the headers people push plugs onto (courtyard to courtyard, mm).
CRACK_HOLE, CRACK_EDGE, CRACK_HEADER = 6.0, 5.0, 2.5

board_rules.CLASSES[NAME] = {
    "RAIL": (0.3, 0.15, ["HUB_5V", "HUB_3V3", "+5V_A", "+3V3", "SENS_SW", "SENS_5V", "CELL_3V3", "CELL_2V5", "CELL_EXC", "CELL_RTN", "FORCE_RTN", "PRESS_RTN", "ADC_VBD", "VREF1", "VREF2"]),
    "GROUND": (0.3, 0.15, ["AGND", "GND"]),
}
for table, value in ((board_rules.TRACK, 0.2), (board_rules.HOLE_TO_HOLE, 0.3), (board_rules.ANNULAR, 0.15), (board_rules.OWN_HOLES, []),
                     (board_rules.NECKS, {}), (board_rules.CANARY_REF, "H1")):
    table[NAME] = value


def rules() -> str:
    """The .kicad_dru: the shared rules, and the leads near the animal kept away from every net but their own few."""
    text = ""
    for lead, own in LEADS.items():
        near = " || ".join(f"B.NetName == '{n}'" for n in ("AGND", "unconnected-*", *own))
        text += f"""
(rule "lead {lead} alone"
  (condition "A.NetName == '{lead}' && !({near})")
  (constraint clearance (min {LEAD_GAP}mm)))
"""
    return board_rules.dru_text(NAME).replace("gen_hub.py from hardware/gen/board_rules.py", "gen_addon.py from hardware/gen/addon_pcb.py") + f"""
# The clip's and the probe's leads: nothing within {LEAD_GAP} mm but the nets listed, so that no one bridge gets past a limit.{text}
(rule "probe shield off AGND"
  (condition "A.NetName == 'PROBE_SH' && B.NetName == 'AGND'")
  (constraint clearance (min {SHIELD_GAP}mm)))

(rule "pour off the probe's inputs"
  (condition "({' || '.join(f"A.NetName == '{n}'" for n in POURED)}) && B.Type == 'Zone'")
  (constraint clearance (min {POUR_GAP}mm)))
"""


# The lab's four-layer build, wl-sync's: its figures are the board house's to confirm before an order.
STACKUP = kp.four_layer_stackup(outer_cu=0.035, inner_cu=0.035, prepreg=0.2, core=1.065, prepreg_material="FR4 prepreg",
                                core_material="FR4 core", epsilon_r=4.5, loss_tangent=0.02, mask=0.01, finish="ENIG")

g.NAME_LINE[NAME] = ("wl-xmultitap add-on rev A", 95.0, H - 1.9, 1.5)
g.SILK[NAME] = (("CLIP: VERSION A OR A MODULE, NEVER BOTH", 34.5, H - 1.9, 1.0), ("CLIP A", 21.6, 12.7, 1.0), ("CLIP MODULE", 45.8, 12.7, 1.0),
                ("PROBE", 61.0, 12.7, 1.0), ("FORCE", 77.2, 8.4, 1.0), ("PRESSURE", 91.3, 8.4, 1.0), ("CELLS 1 2", 109.2, 8.4, 1.0),
                ("CELLS 3 4", 128.2, 8.4, 1.0), ("TRIAL", 149.7, 8.4, 1.0), ("HUB J601", 176.0, 31.7, 1.0),
                ("HUB OFF BEFORE PLUGGING", 177.0, 33.4, 1.0))

# The test points in a row along the bottom edge, each with its name over it: net -> (name, x).
_ROW = (("AGND", "AGND"), None,  # no test point for the hub's GND: its track ran 147 mm beside AGND, one scratch from joining it
        ("V2R0", "2V0"), ("SENS_5V", "SENS5V"), ("SENS_I_M", "I SENS"), ("+5V_A", "5V A"), ("CELL_3V3", "CELL3V"),
        ("CELL_2V5", "CELL2V"), ("CELL_I_M", "I CELL"), ("V1R0", "1V0"), ("VREF1", "VREF1"), ("VREF2", "VREF2"), ("ADC_VBD", "VBD"), ("A5_GOOD", "5V OK"), ("+3V3", "3V3"),
        ("ADC_SDO", "SDO"), ("ADC_CONVST", "CONV"), ("ADC_SCLK", "SCLK"), ("ADC_MOSI", "MOSI"), ("ADC_CS", "CS"))
TEST_Y = 45.1
TESTS = {"CLIPA_REF": ("A REF", 20.0), **{net: (name, round(60.0 + 5.9 * i, 1)) for i, (net, name) in ((i, r) for i, r in enumerate(_ROW) if r)}}
g.SILK[NAME] += tuple((name, x, TEST_Y - 1.75, 0.8) for name, x in TESTS.values())

# The chips and the clip's ladder, each at a place of its own: (x, y, rotation).
FIXED = {
    "J101": (174.7, 12.2, 0),
    "U104": (162.0, 17.0, 0), "U105": (162.0, 36.0, 0),
    "U113": (64.0, 29.0, 0),
    "U109": (105.0, 22.0, 0), "U110": (114.6, 22.0, 0), "U111": (124.2, 22.0, 0), "U112": (133.8, 22.0, 0),
    "U114": (66.0, 39.5, 0), "U117": (80.0, 36.0, 0), "U118": (119.5, 38.0, 0), "U119": (142.5, 38.0, 0),
}
# Which strip of the board a part belongs to, by the nets it carries (first match); y from below the headers.
TOP = 13.7
STRIPS = (
    (r"WATCH_OUT|WATCH_REF", (2.0, 28.0, 36.0, 47.0)),  # the watch's driven output, away from the leads
    (r"MOD_", (36.0, TOP, 53.0, 30.0)),
    (r"WATCH|CLIPA|CLIP_M", (2.0, TOP, 36.0, 47.0)),
    (r"PULSE", (36.0, 26.0, 74.0, 47.0)),
    (r"PROBE", (57.0, 24.0, 78.0, 47.0)),
    (r"FORCE|SENS_|PRESS", (74.0, 9.5, 100.0, 47.0)),
    (r"CELL1", (99.5, 9.5, 110.0, 47.0)), (r"CELL2_[PNARO1F]|CELL2_2$", (109.0, 9.5, 120.0, 47.0)),
    (r"CELL3_[PNARO12F]$|CELL3_[PN]A|CELL3_RG", (118.5, 9.5, 129.5, 47.0)), (r"CELL4", (128.5, 9.5, 139.0, 47.0)),
    (r"CELL_", (98.0, 9.5, 140.0, 47.0)),
    (r"RADAR|V2R0|V1R0", (136.0, 9.5, 157.0, 47.0)),
    (r"ADC_|CHAIN|EXP_|VREF|A5_GOOD|MUX", (150.0, 9.5, 187.0, 47.0)),
)


def plan(comps):
    p = g.Placer(comps, W, H, margin=0.35, margins={"U104": 1.0, "U105": 1.0, "U117": 0.7, "U118": 0.7, "U119": 0.7}, edge=0.5)
    zones = g._bare_holes(p, HOLES, g.MOUNT_KEEP)
    for x, y in FIDS.values():
        k = g.FIDUCIAL_KEEP
        p.block((x - k, y - k, x + k, y + k))
    for text, x, y, s in (g.NAME_LINE[NAME], *g.SILK[NAME]):
        a, b = s * len(text) / 2, s / 2 + 0.2
        p.block((x - a, y - b, x + a, y + b))
        zones.append(g._no_via(x - a, y - b, x + a, y + b, f"text {text}"))
    x = 9.0
    for ref in HEADERS:
        box, _ = g.geometry(comps[ref].lib, comps[ref].mod)
        b = g.placed_box(box, 0, 0, 180)
        p.fix(ref, x - b[0], (-0.5 if comps[ref].lib.endswith("MC") else 0.6) - b[1], 180)
        x = max(x + b[2] - b[0] + 0.65, 71.8 if ref == "J106" else 0)
    for ref, at in FIXED.items():
        p.fix(ref, *at)
    for ref in [r for r in comps if r.startswith("TP")]:
        p.fix(ref, TESTS[comps[ref].pads["1"]][1], TEST_Y, 0)
    p.block((169.4, 10.6, 171.2, 13.8))  # the header's pin 1 mark

    def pin(ref, num):
        return kp.place_point(*p.at[ref], *g.geometry(comps[ref].lib, comps[ref].mod)[1][num][0])

    def pad_of(ref, net):
        return next(n for n, m in comps[ref].pads.items() if m == net)

    everywhere = (1.0, 9.0, W - 1.0, H - 1.0)
    left = lambda: [r for r in comps if r not in p.at]  # noqa: E731

    def beside(ref, targets, radius=6.0):
        with_strain(ref, lambda: p.place_near(ref, [[(pad_of(ref, net), at) for net, at in targets]], everywhere, radius=radius))

    strained = [p._cells(b) for b in strain(comps, p)]

    def with_strain(ref, place):
        """Place a supply's capacitor with the strained places shut to it."""
        mine = supply_cap(comps[ref])
        for r0, c0, r1, c1 in strained if mine else ():
            p.occ[r0:r1, c0:c1] += 1
        place()
        for r0, c0, r1, c1 in strained if mine else ():
            p.occ[r0:r1, c0:c1] -= 1

    def cap_at(ic, net, *values):
        """The lowest-numbered free capacitors of these values on `net`, at the chip's own pin of it."""
        p.relax(ic, 0.25, -1)
        for v in values:
            cap = min((r for r in left() if r[0] == "C" and comps[r].value == v and set(comps[r].pads.values()) == {net, "AGND"}), key=g._refkey)
            beside(cap, [(net, pin(ic, pad_of(ic, net)))], 5.0)
        p.relax(ic, 0.25, 1)

    # The two resistors in the ribbon's supply wires, beside the header, away from the converters.
    for rail, hub, y in (("+3V3", "HUB_3V3", 19.8), ("+5V_A", "HUB_5V", 23.4)):
        p.fix(_by(comps, p, "R", hub, rail), 184.6, y, 0)
    # The converters first: their own capacitors, then the last RC of every input at its pin.
    ref_net = {ic: comps[ic].pads["18"] for ic in ("U104", "U105")}
    for ic, net in ref_net.items():
        cap_at(ic, net, "100n", "10u")
        cap_at(ic, "+5V_A", "100n")
        cap_at(ic, "ADC_VBD", "100n", "1u")
        if ic == "U105":  # VBD's switch, at the capacitors of the converter beside it
            sw = next(r for r in left() if comps[r].value == "TPS22943" and "ADC_VBD" in comps[r].pads.values())
            vbd = [pin(q, pad_of(q, "ADC_VBD")) for q in p.at if q[0] == "C" and "ADC_VBD" in comps[q].pads.values() and p.at[q][1] > 27]
            p.place_near(sw, [[(pad_of(sw, "ADC_VBD"), at)] for at in vbd], everywhere, radius=8.0)
            cap_at(sw, "+3V3", "1u")
        # Its reference stands at that 10 uF, before the supply's bulkier capacitor takes the room.
        ref = next(r for r in left() if comps[r].value == "REF3440T" and net in comps[r].pads.values())
        big = next(q for q in p.at if q[0] == "C" and comps[q].value == "10u" and net in comps[q].pads.values())
        p.place_near(ref, [[(pad_of(ref, net), pin(big, pad_of(big, net)))]], everywhere, radius=14.0)
        cap_at(ref, "+5V_A", "100n")
        cap_at(ref, net, "100n")
        cap_at(ic, "+5V_A", "10u")
    for ic in ref_net:  # a lane for the control lines before the filters close in
        x0, y0, _, y1 = p._box_of(ic)
        p.block((x0 - LANE, y0, x0, y1))
    for ic in ref_net:
        for num, net in sorted(comps[ic].pads.items(), key=lambda kv: int(kv[0])):
            if not net.endswith("_F"):
                continue
            for kind in "CR":
                ref = next(r for r in left() if r[0] == kind and net in comps[r].pads.values())
                beside(ref, [(net, pin(ic, num))], 9.0)
    for ic in ("U109", "U110", "U111", "U112", "U113", "U114", "U117", "U118", "U119"):
        cap_at(ic, "+5V_A", "100n")
        if comps[ic].value == "INA188":
            rg = next(r for r in left() if r[0] == "R" and any(n.endswith("_RGA") for n in comps[r].pads.values())
                      and comps[ic].pads["1"] in comps[r].pads.values())
            beside(rg, [(comps[ic].pads["1"], pin(ic, "1")), (comps[ic].pads["8"], pin(ic, "8"))])
    # The two sensor switches, each with its input capacitor at its pin.
    for net, rail, region in (("SENS_SW", "+5V_A", (76.0, 11.0, 96.0, 30.0)), ("CELL_3V3", "+3V3", (134.0, 24.0, 142.0, 34.5))):
        ic = next(r for r in left() if comps[r].value.startswith("TPS2294") and net in comps[r].pads.values())
        p.place_free({ic: region})
        cap_at(ic, rail, "1u")
        if net == "SENS_SW":
            cap_at(ic, net, "1u")
            beside(_by(comps, p, "R", "SENS_SW", "SENS_5V"), [(net, pin(ic, "1"))], 9.0)
    # The cells' regulator beside their switch, the watcher by the converters, each with its own capacitors.
    for start, region, caps in (("LP5907", (130.0, 24.0, 146.0, 42.0), (("CELL_3V3", "1u", "1u"), ("CELL_2V5", "1u", "1u"))),
                                ("TPS3839", (168.0, 32.6, 187.0, 43.0), (("+5V_A", "100n"),))):
        ic = next(r for r in left() if comps[r].value.startswith(start))
        p.place_free({ic: region})
        for net, *values in caps:
            cap_at(ic, net, *values)
    r = _by(comps, p, "R", "CELL_2V5", "CELL_EXC")
    beside(r, [("CELL_2V5", pin(next(u for u in p.at if comps[u].value == "LP5907MFX-2.5"), "5"))], 8.0)
    # The way back between the grounds stands at the hub header's own ground pins.
    for ref in [r for r in left() if set(comps[r].pads.values()) == {"AGND", "GND"} and r[0] in "CD"]:
        num = next(n for n, m in comps[ref].pads.items() if m == "GND")
        p.place_near(ref, [[(num, pin("J101", "2" if ref[0] == "C" else "4"))]], everywhere, radius=12.0)
    # Each socket's suppressor at its header; the probe's shield has the narrow place between the headers.
    p.fix(next(r for r in left() if r[0] == "D" and set(comps[r].pads.values()) == {"PROBE_SH", "AGND"}), 60.0, 9.9, 0)
    for d in sorted((r for r in left() if comps[r].value == "ESD2CANFD24"), key=g._refkey):
        nets = [comps[d].pads["1"], comps[d].pads["2"]]
        j = next(j for j in HEADERS if set(nets) <= set(comps[j].pads.values()))
        beside(d, [(n, pin(j, pad_of(j, n))) for n in nets], 9.0)
    clip_ladder(comps, p)
    probe_ladder(comps, p)
    watch = next(r for r in left() if comps[r].value == "TLV3012")
    p.place_free({watch: (2.0, 28.0, 36.0, 43.0)})
    cap_at(watch, "+3V3", "100n")
    regions = {}
    for ref in left():
        nets = " ".join(sorted(set(comps[ref].pads.values()) - {"AGND", "GND", "+5V_A", "+3V3"}))
        hit = next((r for pat, r in STRIPS if any(re.search(pat, n) for n in nets.split())), (140.0, 9.5, 187.0, 47.0))
        regions[ref] = hit
    for ref in sorted((r for r in regions if supply_cap(comps[r])), key=g._refkey):
        with_strain(ref, lambda r=ref: p.place_free({r: regions.pop(r)}))
    p.place_free(regions)
    assert not set(comps) - set(p.at)
    p.at.update({r: (x, y, 0) for r, (x, y) in {**HOLES, **FIDS}.items()})
    e = board_rules.EDGE
    whole = [(e, e), (W - e, e), (W - e, H - e), (e, H - e)]
    cx, cy = PROBE_CUT
    right = [(cx, e), (W - e, e), (W - e, H - e), (CLIP_X, H - e), (CLIP_X, cy), (cx, cy)]
    zones = [("AGND", "In1.Cu", whole, "AGND In1.Cu", 0), ("+5V_A", "In2.Cu", right, "+5V_A In2.Cu", 0),
             ("AGND", "B.Cu", whole, "AGND B.Cu", 0), ("AGND", "F.Cu", whole, "AGND F.Cu", 0), *zones]
    return p.at, W, H, 4, STACKUP, zones, ground_vias(comps, p.at, zones)


def ground_vias(comps, at, zones) -> fanout.Copper:
    """A via of its own for each surface pad on AGND that has room for one, laid before the router: the router counts a pad joined
    by the pour on F.Cu, and its tracks then cut that pour to one spoke (five pads in the trial of 2026-12-27)."""
    pads = fanout.board_pads(comps, at)
    cu = fanout.Copper(fanout.PadField(pads))
    centers = {ref: at[ref][:2] for ref in comps}
    # Each converter's VBD pin to its capacitor, under the chip's body: every trial left one of the two open.
    where = {(q.ref, q.num): (q.x, q.y) for q in pads}
    for ic in ("U104", "U105"):
        x, y = where[ic, "16"]
        cx, cy = min(((q.x, q.y) for q in pads if q.ref[0] == "C" and q.net == "ADC_VBD" and abs(q.x - at[ic][0]) < 2.5), key=lambda c: abs(c[1] - y))
        fanout.power_joins(cu, [("ADC_VBD", [(x, y), (cx, y), (cx, cy)], 0.3)])
    for ref in ("U104", "U105", "U117", "U118", "U119"):  # the close-pitched chips' own ways out stay free
        fanout.signal_rays(cu, [q for q in pads if q.ref == ref and q.net != "AGND"], centers[ref], 1.6)
    kept = [[(min(x for x, _ in z[2]), min(y for _, y in z[2])), (max(x for x, _ in z[2]), max(y for _, y in z[2]))]
            for z in zones if z[0] == g.NO_VIA]
    holes = [(*xy, g.MOUNT_KEEP) for xy in HOLES.values()] + [(*xy, g.FIDUCIAL_KEEP) for xy in FIDS.values()]

    def region_ok(net, x, y, dia):
        r, e = dia / 2, board_rules.EDGE + dia / 2
        return (e <= x <= W - e and e <= y <= H - e
                and not any(a[0] - r < x < b[0] + r and a[1] - r < y < b[1] + r for a, b in kept)
                and all((x - hx) ** 2 + (y - hy) ** 2 > (k + r + 0.2) ** 2 for hx, hy, k in holes))

    for q in pads:
        if q.smd and q.net == "AGND" and q.ref[0] not in "HF":
            fanout.plane_via(cu, q, "AGND", lambda x, y: True, False, centers[q.ref], region_ok)
    return cu


def supply_cap(c) -> bool:
    return c.ref[0] == "C" and bool({"+5V_A", "+3V3"} & set(c.pads.values()))


def strain(comps, p) -> list:
    """Where the board bends: round each screw, along the edges, and round every header."""
    r = g.MOUNT_KEEP + CRACK_HOLE
    boxes = [(x - r, y - r, x + r, y + r) for x, y in HOLES.values()]
    e = CRACK_EDGE
    boxes += [(0, 0, W, e), (0, H - e, W, H), (0, 0, e, H), (W - e, 0, W, H)]
    for ref in (*HEADERS, "J101"):
        x0, y0, x1, y1 = p._box_of(ref)
        k = CRACK_HEADER
        boxes.append((x0 - k, y0 - k, x1 + k, y1 + k))
    return boxes


def _by(comps, p, kind, *nets):
    return next(r for r in sorted(comps, key=g._refkey) if r[0] == kind and r not in p.at and set(comps[r].pads.values()) == set(nets))


def probe_ladder(comps, p) -> None:
    """The probe's limiting resistors in five columns under its header, each column's lead end at the top."""
    for kind, a, b, x, y in (("R", "PROBE_SH", "PROBE_SM", 56.3, 16.2), ("R", "PROBE_SM", "AGND", 56.3, 20.6), ("R", "PROBE_N", "PROBE_NM", 59.0, 16.2), ("R", "PROBE_NM", "PROBE_NA", 59.0, 20.6),
                             ("C", "PROBE_N", "AGND", 60.7, 16.2), ("R", "PROBE_N", "PROBE_DN", 62.4, 16.2), ("R", "PROBE_DN", "AGND", 62.4, 20.6),
                             ("R", "PROBE_P", "PROBE_PM", 66.0, 16.2), ("R", "PROBE_PM", "PROBE_PA", 66.0, 20.6),
                             ("R", "PROBE_P", "PROBE_UP2", 69.0, 16.2), ("R", "PROBE_UP2", "PROBE_UP1", 69.0, 20.6), ("R", "PROBE_UP1", "+5V_A", 69.0, 25.0)):
        ref = _by(comps, p, kind, a, b)
        p.fix(ref, x, y, 270 if comps[ref].pads["1"] == a else 90)  # pin 1 is at the top at 270


def clip_ladder(comps, p) -> None:
    """Version A in a column under its header: leads at the top, the hub's supply at the bottom, so that the limiting
    resistors stand in line between them and nothing with a supply comes near a lead."""
    x1, x5 = p.at["J108"][0], p.at["J108"][0] - 4 * 3.81

    def by(kind, *nets):
        return next(r for r in sorted(comps, key=g._refkey) if r[0] == kind and r not in p.at and set(comps[r].pads.values()) == set(nets))

    for kind, nets, *at in (
        ("R", ("CLIPA_VP", "CLIPA_LEAD"), x1, 17.8, 90), ("R", ("CLIPA_LEAD", "CLIPA_REF"), x1, 22.4, 90),
        ("U", ("CLIPA_LM", "AGND"), x1 - 1.0, 32.0, 90), ("R", ("CLIPA_LM", "CLIPA_REF"), x1 - 1.0, 27.6, 90),
        ("D", ("CLIPA_REF", "AGND"), x1 - 6.0, 28.5, 90), ("D", ("CLIPA_REF", "AGND"), x1 - 9.6, 28.5, 90),
        ("C", ("CLIPA_REF", "AGND"), x1 + 3.0, 28.5, 90),
        ("R", ("CLIPA_REF", "CLIPA_FEED"), x1 + 3.0, 34.0, 90), ("R", ("CLIPA_FEED", "+5V_A"), x1 + 3.0, 38.6, 90),
        ("R", ("CLIPA_RTN", "CLIPA_BACK"), x5, 17.8, 270), ("R", ("CLIPA_BACK", "AGND"), x5, 22.4, 270)):
        p.fix(by(kind, *nets), *at)


g.SMALL_MOUNT.setdefault(NAME, g.MOUNT)
g.PLANS[NAME] = plan
# Signals on F.Cu and B.Cu, and where those are full on In2.Cu, across the +5V_A plane, which carries 30 mA. On two layers ten
# connections stayed open (the trial of 2026-12-27). Equal costs left the fewest open (3 of 3 to 10, the same evening).
route_pcb.LAYERS[NAME] = ["--layers", "F.Cu", "In2.Cu", "B.Cu", "--layer-costs", "1", "1", "1", "--no-power-tap-neckdown"]
# First the converters' inputs, which come from the whole length of the board, then the references and the control lines round the
# converters, each group locked before the next: the first order of about a dozen tried that joined everything (2026-12-27).
route_pcb.FIRST[NAME] = [
    ["SENS_SW", "FORCE_F", "SENS_5V_M", "CELL_2V5_M", "PROBE_LV_F", "PULSE_F", "PROBE_F", "PRESS_F", "CELL1_F", "CELL2_F", "CELL3_F", "CELL4_F",
     "RADAR1_F", "RADAR2_F", "SENS_I_M", "CLIP_M", "CELL_I_M"],
    ["V1R0", "V2R0", "ADC_VBD", "VREF1", "VREF2", "ADC_SCLK", "ADC_MOSI", "ADC_CS", "ADC_CONVST", "ADC_RESET_N", "ADC_SDO", "CHAIN_1", "CHAIN_2"]]

_shared_build = g.build


def build(board: str) -> str:
    text = _shared_build(board)
    if board != NAME:
        return text
    # The hub header's holes as its maker asks (1.02 mm), as gen_pcb.write_board does for the hub's J601.
    a = text.index('(property "Reference" "J101"')
    b = text.find("\n\t(footprint ", a)
    b = len(text) if b < 0 else b
    assert text[a:b].count("(drill 1)") == 12
    text = text[:a] + text[a:b].replace("(drill 1)", "(drill 1.02)") + text[b:]
    return text.rstrip()[:-1] + no_inner_tracks() + ")\n"


def no_inner_tracks() -> str:
    """No track on In2.Cu under the clip's end and the probe's leads: nothing driven passes beneath a lead near the animal."""
    cx, cy = PROBE_CUT
    pts = " ".join(f"(xy {x:g} {y:g})" for x, y in ((0, 0), (cx, 0), (cx, cy), (CLIP_X, cy), (CLIP_X, H), (0, H)))
    return f"""\t(zone
\t\t(net 0)
\t\t(net_name "")
\t\t(layers "In2.Cu")
\t\t(uuid "00000000-0000-4000-8000-0000add00001")
\t\t(name "no tracks under the leads")
\t\t(hatch edge 0.5)
\t\t(connect_pads (clearance 0))
\t\t(min_thickness 0.254)
\t\t(filled_areas_thickness no)
\t\t(keepout (tracks not_allowed) (vias allowed) (pads allowed) (copperpour not_allowed) (footprints allowed))
\t\t(fill (thermal_gap 0.5) (thermal_bridge_width 0.5))
\t\t(polygon (pts {pts}))
\t)
"""


g.build = build


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", type=Path, help="write the placed board here and stop")
    ap.add_argument("--krt", type=Path, help="a KiCadRoutingTools checkout, its router built")
    ap.add_argument("--krt-python", default=sys.executable, help="a Python with numpy, scipy and shapely")
    ap.add_argument("--try", dest="scratch", type=Path, metavar="FILE", help="write the routed board to FILE only")
    a = ap.parse_args(argv)
    if a.out:
        a.out.write_text(build(NAME))
        print(f"wrote {a.out}")
        return 0
    if a.krt is None:
        ap.error("--krt or --out is required")
    return route_pcb.route(NAME, a.krt.resolve(), a.krt_python, a.scratch)


if __name__ == "__main__":
    sys.exit(main())
