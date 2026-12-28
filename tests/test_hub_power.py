"""The hub's power repair before its first order (December 2026; docs/hardware/checks-2026-12.md, "What the repair changed"):
the latch-off switch before the +-14 V converter, the LM74700-Q1's DDF package with 100 nF at each anode, and the bays' wide way
to the 5 V converter. Every check is a function that lists faults, and is given a broken board here too, which it must catch."""

from __future__ import annotations

import copy
import hashlib
import math
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "hardware" / "gen"), str(ROOT / "tests")]

import board_rules  # noqa: E402
import gen_pcb  # noqa: E402
import hub_lib  # noqa: E402
import test_layout as tl  # noqa: E402

pytestmark = pytest.mark.kicad

BEFORE, AFTER = "+5V0", "P14_5V"


@lru_cache(maxsize=1)
def _parts():
    """ref -> (value, MPN, {pin: net}) from the schematic's netlist."""
    return {r: (c.value, c.fields.get("MPN", ""), dict(c.pads)) for r, c in gen_pcb.read_netlist("hub").items()}


def _one(parts, **pins):
    """The one part of `parts` with these pins on these nets."""
    found = [r for r, (_, _, p) in parts.items() if all(p.get(k[1:]) == n for k, n in pins.items())]
    assert len(found) == 1, (pins, found)
    return found[0]


# The +-14 V converter's electronic fuse, TPS259474L (SLVSFC9C), and the supervisor that lets its boost start, by pin: Table 5-1
# p.5 there; TLV809E, SLVSES2J.
FUSE = {"1": "P14_UVLO", "2": "GND", "3": "P14_FAULT_N", "4": "P14_PGTH", "5": BEFORE, "6": AFTER, "8": "GND", "9": "P14_ILIM",
        "10": "P14_ITIMER"}
SUPERVISOR = {"1": "GND", "2": "P14_ENP", "3": AFTER}
ROUND_IT = {("P14_ILIM", "GND"): ["2k"], ("P14_ITIMER", "GND"): ["10n"], (BEFORE, "P14_UVLO"): ["22k"], ("P14_UVLO", "GND"): ["10k"],
            (AFTER, "P14_PGTH"): ["22k"], ("P14_PGTH", "GND"): ["10k"]}


def switch_faults(parts) -> list[str]:
    """Between +5V0 and the whole +-14 V converter: a TPS259474L, whose last letter says that it latches off (p.4; ...4A starts again by
    itself, for ever), its parts round it, nothing of the converter left on +5V0, its input capacitors behind the switch; and the
    inverter free to start with its supply while the boost waits for the supervisor."""
    bad = []
    switches = [r for r, (_, _, p) in parts.items() if p.get("5") == BEFORE and p.get("6") == AFTER and "24" not in p]
    if len(switches) != 1:
        return [f"switches from {BEFORE} to {AFTER}: {switches}"]
    value, mpn, pins = parts[switches[0]]
    if not (mpn.startswith("TPS259474L") and value == "TPS259474L"):
        bad.append(f"{switches[0]} is {value} {mpn}: not the kind that latches off")
    bad += [f"{switches[0]}.{n} on {pins[n]}, not {net}" for n, net in FUSE.items() if pins[n] != net]
    for (a, b), want in ROUND_IT.items():
        got = [v for r, (v, _, p) in parts.items() if r[0] in "RC" and set(p.values()) == {a, b} and v != "1u"]
        if got != want:
            bad.append(f"{a} to {b}: {got}, not {want}")
    coil = [r for r, (_, _, p) in parts.items() if r[0] == "L" and "P14_LP" in p.values()]
    if [set(parts[r][2].values()) for r in coil] != [{AFTER, "P14_LP"}]:
        bad.append(f"the boost's coil {coil} is not behind the switch")
    chip = _one(parts, _1="P14_LP", _24="P14_LP")
    fed = {n for n in parts[chip][2].values() if n in (BEFORE, AFTER)}
    if fed != {AFTER}:
        bad.append(f"{chip} is fed from {fed}")
    if (parts[chip][2]["8"], parts[chip][2]["10"]) != ("P14_ENP", "P14_VIN"):  # ENP, ENN: SLVS493E p.3
        bad.append(f"{chip}: the boost is enabled by {parts[chip][2]['8']}, the inverter by {parts[chip][2]['10']}")
    waits = [r for r, (_, _, p) in parts.items() if p == SUPERVISOR]
    if [parts[r][1] for r in waits] != ["TLV809EC26DBZR"] or sum("P14_ENP" in p.values() for _, _, p in parts.values()) != 2:
        bad.append(f"P14_ENP is driven by {waits}")
    caps = [v for v, _, p in parts.values() if v.startswith("4.7u") and set(p.values()) == {AFTER, "GND"}]
    if len(caps) != 2:
        bad.append(f"{len(caps)} input capacitors of 4.7 uF behind the switch, not 2")
    return bad


CLAMP_MM = 7.0  # from OUT to the diode's cathode: "physically close to the OUT pins" (SLVSFC9C p.63); 5.7 as built, no room nearer


def clamp_faults(parts, b) -> list[str]:
    """What holds P14_5V when L102 pulls it below ground (hardware/gen/short_undershoot.py): one STPS30L30DJF, cathode (1) on P14_5V
    and anode (2) on ground, close to U110's OUT by copper at least 2 mm wide, with two vias to the planes at each anode land."""
    at = [r for r, (_, m, p) in parts.items() if r[0] == "D" and AFTER in p.values()]
    if [(parts[r][1], parts[r][2]) for r in at] != [("STPS30L30DJF-TR", {"1": AFTER, "2": "GND"})]:
        return [f"across {AFTER}: " + ", ".join(f"{parts[r][1]} {parts[r][2]}" for r in at)]
    pads = b["fps"][at[0]]["pads"]
    k, a = [p for p in pads if p["num"] == "1"], [p for p in pads if p["num"] == "2"]
    out = next(p for p in b["fps"][_one(parts, _5=BEFORE, _6=AFTER, _9="P14_ILIM")]["pads"] if p["num"] == "6")
    bad = [] if min(tl._gap(p, out) for p in k) <= CLAMP_MM else [f"{at[0]} {min(tl._gap(p, out) for p in k):.1f} mm from OUT"]
    wide = [t for t in b["tracks"] if t[0] == AFTER and t[2] >= 2.0 and min(math.dist(t[3], (p["x"], p["y"])) for p in k) < 2.5]
    if not wide:
        bad.append(f"{at[0]}: its cathode's copper is narrow")
    for p in a:
        n = sum(v["net"] == "GND" and abs(v["y"] - p["y"]) < 0.01 and abs(v["x"] - p["x"]) < 2.5 for v in b["vias"])
        if n < 2:
            bad.append(f"{at[0]}: {n} vias at the anode at y {p['y']:.2f}")
    return bad


def seconds_to_reset(parts, pack: float = 16.8, converter_ma: float = 2.5, stops: float = 10.64, resets: float = 0.45 * 3.2) -> float:
    """The longest from both packs out until U110 forgets a trip (its EN under 0.45 V, SLVSFC9C p.9, so +5V0 under 1.44 V), at the lightest load:
    VBUS falls to the lockout's lowest by the 5 V converter's own current alone, half of its 5 mA typical (SLVSFP4B p.5); then +5V0, and
    +3V3 behind its regulator, through the two dividers on +5V0 alone. Every capacitor whole and 20 % over its name."""
    unit = {"u": 1e-6, "n": 1e-9, "p": 1e-12}

    def farads(*nets):
        vals = [v.split()[0] for r, (v, _, p) in parts.items() if r[0] == "C" and set(p.values()) & set(nets) and set(p.values()) & {"GND", "AGND"}]
        return 1.2 * sum(float(v[:-1]) * unit[v[-1]] for v in vals)

    def ohms(ref):
        v = parts[ref][0]
        return float(v.rstrip("k")) * (1e3 if v.endswith("k") else 1)

    down = 1 / sum(1 / (ohms(a) + ohms(c)) for a, c in (("R105", "R106"), ("R125", "R126")))
    return farads("VBUS") * (pack - stops) / (converter_ma * 1e-3) + farads(BEFORE, "+3V3") * down * math.log(5.148 / resets)


def anode_faults(parts, b) -> list[str]:
    """At each bay's LM74700-Q1: 100 nF from ANODE (5) to ground, within 2 mm of EN (1, the same net) and GND (2)."""
    bad = []
    for bay in ("BAY_A", "BAY_B"):
        u = _one(parts, _5=bay, _8="VBUS")
        caps = [r for r, (v, _, p) in parts.items() if v == "100n" and set(p.values()) == {bay, "GND"}]
        if len(caps) != 1:
            bad.append(f"{bay}: {len(caps)} capacitors of 100 nF to ground")
            continue
        for pin, net in (("1", bay), ("2", "GND")):
            at = {r: [p for p in b["fps"][r]["pads"] if p["num"] == pin or (r == caps[0] and p["net"] == net)] for r in (u, caps[0])}
            gap = tl._gap(at[u][0], next(p for p in at[caps[0]] if p["net"] == net))
            if gap > tl.SMALL_CAP_MM:
                bad.append(f"{bay}: {caps[0]} {gap:.2f} mm from {u}.{pin}")
    return bad


# -- the bays' way -----------------------------------------------------------------------------------------------------
WIDTH_MM = 2.0  # least copper across the current's way
VIAS = 6        # at each change of layer
STEP = 0.05


def _filled(poly: np.ndarray, xs: np.ndarray, ys: np.ndarray) -> np.ndarray:
    """Which points of the grid lie in `poly`, by the even-odd rule, a row at a time."""
    (x1, y1), (x2, y2) = poly.T, np.roll(poly, -1, axis=0).T
    out = np.zeros((len(ys), len(xs)), bool)
    for i, y in enumerate(ys + 1e-7):
        k = (y1 > y) != (y2 > y)
        if k.any():
            cut = np.sort(x1[k] + (y - y1[k]) * (x2[k] - x1[k]) / (y2[k] - y1[k]))
            out[i] = np.searchsorted(cut, xs) % 2 == 1
    return out


# The stretches of B.Cu the bays' current runs along, from J101's pins to U103's vias: net, the axis it runs along (0: x), from,
# to, and the band it runs in. Gate and ground vias stand in them, so a cross-section's width is the sum of its copper.
STRETCHES = [("BAY_A", 0, 233.2, 244.0, (107.95, 111.35)), ("BAY_B", 0, 228.4, 251.9, (111.35, 114.6)), ("BAY_B", 1, 110.6, 113.0, (252.0, 256.2)),
             ("VBUS", 0, 227.8, 247.0, (104.7, 108.0)), ("VBUS", 1, 84.8, 105.6, (243.7, 252.0))]


def least_width(b, net, axis, start, end, band) -> float:
    along, across = np.arange(start, end, STEP), np.arange(*band, STEP)
    xs, ys = (along, across) if axis == 0 else (across, along)
    img = np.zeros((len(ys), len(xs)), bool)
    for z in b["zones"]:
        for layer, poly in z["fill"] if z["net"] == net else []:
            if layer == "B.Cu" and len(poly):
                img |= _filled(poly, xs, ys)
    return float(img.sum(axis).min() * STEP)


def bay_faults(b) -> list[str]:
    bad = []

    def pad(ref, num):
        return next(p for p in b["fps"][ref]["pads"] if p["num"] == num)

    def cluster(net, at, within):
        return [(v["x"], v["y"]) for v in b["vias"] if v["net"] == net and math.dist((v["x"], v["y"]), at) <= within and v["d"] >= board_rules.VIA]

    out = [(v["x"], v["y"]) for v in b["vias"] if v["net"] == "VBUS" and 244.5 < v["x"] < 246.1 and 79.7 < v["y"] < 83.9]
    if len(out) < VIAS:
        bad.append(f"VBUS up to the converter: {len(out)} vias")
    for bay, fet in (("BAY_A", "Q101"), ("BAY_B", "Q102")):
        s, d = pad(fet, "2"), pad(fet, "3")
        up, down = cluster(bay, (s["x"], s["y"]), 5.2), cluster("VBUS", (d["x"], d["y"]), 2.4)
        for what, vias in ((f"{bay} up to {fet}", up), (f"VBUS down from {fet}", down)):
            if len(vias) < VIAS:
                bad.append(f"{what}: {len(vias)} vias")
    for stretch in STRETCHES:
        if (w := least_width(b, *stretch)) < WIDTH_MM:
            bad.append(f"{stretch[0]} on B.Cu from {stretch[2]} to {stretch[3]} mm: {w:.2f} mm wide")
    return bad


def solder_faults(b) -> list[str]:
    """The battery's through-hole pins on B.Cu can be soldered with an iron: round each, 0.4 mm out from the pad, the zone's copper
    is its spokes only, 2 to 4 of 0.5 mm, 1 mm in all at the least for a bay's 1.15 A."""
    bad = []
    for ref, num in (("J101", "1"), ("J101", "4"), ("C105", "1"), ("C106", "1")):
        p = next(p for p in b["fps"][ref]["pads"] if p["num"] == num)
        assert p["net"] in ("BAY_A", "BAY_B", "VBUS")
        fills = [poly for z in b["zones"] if z["net"] == p["net"] for layer, poly in z["fill"] if layer == "B.Cu" and len(poly)]
        w, h, reach, copper = p["w"] / 2, p["h"] / 2, 0.4, 0.0
        for along, out, turn in ((w, h, False), (h, w, True)):
            s = np.arange(-0.6 * along, 0.6 * along, STEP)  # the corners left out: two pads are oval
            for side in (-1, 1):
                xs, ys = (np.array([side * (out + reach)]), s) if turn else (s, np.array([side * (out + reach)]))
                copper += STEP * np.any([_filled(f, xs + p["x"], ys + p["y"]) for f in fills], axis=0).sum()
        if not 0.9 <= copper <= 2.2:
            bad.append(f"{ref}.{num}: {copper:.2f} mm of copper round it")
    return bad


# -- the switch's FAULT --------------------------------------------------------------------------------------------------
FAULT = "P14_FAULT_N"
# Every other track and via of the finished board, as it lay before FAULT was brought to the MCU and before the electronic fuse came
# (2026-12-26): all but these nets, and but the supplies in the fuse's corner. Whoever routes the hub again writes the new one.
# BUTTON_N's three that gave way, and the four instead.
MOVED = ("P14_FAULT_N", "BUTTON_N", "P14_ILIM", "P14_ITIMER", "P14_UVLO", "P14_PGTH", "P14_ENP")
CORNERS = {("GND",): (211.0, 70.0, 217.0, 77.0),                          # D106's anode
           ("GND", "+3V3", "+5V0", "P14_5V"): (217.0, 65.0, 234.0, 82.0),  # the fuse's
           ("+3V3",): (195.5, 67.7, 196.6, 68.6),                           # R124, by C208's via
           ("P14_VIN",): (237.0, 100.0, 238.5, 101.6),                     # U104's two enables
           ("BAY_A", "BAY_B"): (215.5, 97.0, 244.0, 114.0)}                # the ways to the bays' dividers and past their controllers, wider since the second check
# New on 2026-12-27, every track and via compared with the board before (5125 of 5282 the same). What else changed: the ambient
# cable's five lines, TICK_RX, which made room for them, two of GND's vias with their stubs (D1001's and C108's, moved with them), and the
# soft-ended capacitors' P5V0_EN, P5V0_FB, P5V0_PG and VBUS's 0.5 mm tracks at C108. VBUS's 30 wide vias, the bays' and every other net: unchanged.
# Again on 2026-12-28, for the resistors in the supplies' leads: only AMB_5V, BOOTH_5V, EXP_3V3, EXP_5V_A, their far sides, +5V_A at R603,
# a little of EXP_MISO, and one via each of +3V3 and GND. On the branch hub-cutoff only +5V0, P5V0_OUT, U112's own nets and GND's vias.
OTHERS = "959b4f15bc18865841c65bf2b12972d5e58622ffc999c305639b31a5cf42a449"
BUTTON_WAY = [(185.4, 72.4), (186.5, 71.3), (187.7, 71.3), (188.4, 70.6), (188.5, 70.6)]
BUTTON_PINS = {("U201", "29"), ("U901", "2"), ("R911", "2")}


def fault_faults(parts) -> list[str]:
    """U110's PG (pin 3), low once it has tripped, on the MCU's GPIO16 (pin 27) and nothing else but one 10 kOhm up to +3V3: 5 V on it would reach the pin."""
    on = {(r, n) for r, (_, _, p) in parts.items() for n, net in p.items() if net == FAULT}
    ups = {r for r, n in on} - {"U110", "U201"}
    bad = [] if {("U110", "3"), ("U201", "27")} <= on and len(on) == 3 and len(ups) == 1 else [f"{FAULT} on {sorted(on)}"]
    for r in ups:
        if parts[r][0] != "10k" or set(parts[r][2].values()) != {FAULT, "+3V3"}:
            bad.append(f"{r}: {parts[r][0]} on {sorted(parts[r][2].values())}")
    return bad


def joined(b, net) -> int:
    """How many pieces the tracks, vias and pads of `net` fall into."""
    nodes = [((v["x"], v["y"]), None, v["d"] / 2) for v in b["vias"] if v["net"] == net]
    nodes += [((p["x"], p["y"]), "F.Cu", min(p["w"], p["h"]) / 2) for fp in b["fps"].values() for p in fp["pads"] if p["net"] == net]
    pieces = [{(at, layer, r)} for at, layer, r in nodes]
    for fp in b["fps"].values():  # a pin of two lands that overlap (U110's corners) is one
        pads = [p for p in fp["pads"] if p["net"] == net]
        for p in pads:
            for q in pads:
                if p is not q and p["num"] == q["num"] and all(abs(p[c] - q[c]) < (p[s] + q[s]) / 2 for c, s in (("x", "w"), ("y", "h"))):
                    pieces.append({((v["x"], v["y"]), "F.Cu", 0.01) for v in (p, q)})
    for n, layer, _, p, q in b["tracks"]:
        if n == net:
            pieces.append({(tuple(p), layer, 0.01), (tuple(q), layer, 0.01)})
    k = 0
    while k < len(pieces):
        near = [j for j in range(k + 1, len(pieces)) if any((la is None or lb is None or la == lb) and math.dist(a, c) <= max(r, s)
                for a, la, r in pieces[k] for c, lb, s in pieces[j])]
        for j in reversed(near):
            pieces[k] |= pieces.pop(j)
        k += not near
    return len(pieces)


# Each bay's way to its divider: the resistor, where the bay's own copper takes it over (two vias there, two at the resistor). A short at
# the resistor draws 12.7 A (13.5 with the 3 A fuse) until the bay's fuse opens, 0.5 s at the slowest; 0.5 mm wide it came to 266 degC of 260
# (docs/hardware/checks-2026-12.md); what these widths come to is there too.
BRANCHES = {"BAY_A": ("R101", (243.5, 109.2)), "BAY_B": ("R103", (225.4, 109.2))}
BRANCH_WIDTH = {"In2.Cu": 1.2, "F.Cu": 0.8}


def branch_faults(b) -> list[str]:
    out = []
    for net, (ref, bay) in BRANCHES.items():
        pad = next(p for p in b["fps"][ref]["pads"] if p["net"] == net)
        for what, at in (("the bay", bay), (ref, (pad["x"], pad["y"]))):
            n = sum(v["net"] == net and math.dist((v["x"], v["y"]), at) < 1.5 for v in b["vias"])
            if n < 2:
                out.append(f"{net}: {n} via at {what}")
        for n, layer, w, p, q in b["tracks"]:
            on_the_way = min(p[0], q[0]) < 230 and max(p[1], q[1]) < 108 or layer == "In2.Cu" and math.dist(p, q) > 1  # not the vias' own link
            if n == net and on_the_way and w < BRANCH_WIDTH.get(layer, 1.2) - 1e-6:
                out.append(f"{net}: {w} mm on {layer} at {p}")
        # the end of the way past the bay's controller: VCAP's capacitor
        cap = next(p for ref in ("C101", "C103") for p in b["fps"][ref]["pads"] if p["net"] == net)
        if max(w for n, _, w, *ends in b["tracks"] if n == net and any(math.dist(e, (cap["x"], cap["y"])) < 0.01 for e in ends)) < 0.8:
            out.append(f"{net}: the way to VCAP's capacitor is narrower than 0.8 mm")
    return out


def others(b) -> str:
    """A digest of every other track and via."""
    def ours(net, *points):
        return net in MOVED or any(net in nets and all(x0 <= x <= x1 and y0 <= y <= y1 for x, y in points) for nets, (x0, y0, x1, y1) in CORNERS.items())

    lines = [f"{n} {la} {w:.3f} {sorted([tuple(p), tuple(q)])}" for n, la, w, p, q in b["tracks"] if not ours(n, p, q)]
    lines += [f"{v['net']} {v['x']} {v['y']} {v['d']}" for v in b["vias"] if not ours(v["net"], (v["x"], v["y"]))]
    return hashlib.sha256("\n".join(sorted(lines)).encode()).hexdigest()


# -- the new footprint's lands -----------------------------------------------------------------------------------------
# DDF0008A's example board layout (4222047/E, SNOSD17G p.31, read 2026-12-26): each land's center and size, mm, seen from above.
DDF = {"1": (-1.3, -0.975), "2": (-1.3, -0.325), "3": (-1.3, 0.325), "4": (-1.3, 0.975),
       "5": (1.3, 0.975), "6": (1.3, 0.325), "7": (1.3, -0.325), "8": (1.3, -0.975)}
DDF_LAND = (1.05, 0.45)
DDF_NAMES = {"1": "EN", "2": "GND", "3": "NC", "4": "VCAP", "5": "ANODE", "6": "GATE", "7": "NC", "8": "CATHODE"}  # Table 5-2 p.4


# RPW0010A (4225183/A, SLVSFC9C p.73, read 2026-12-26), the same way; a corner pin's L is two lands.
RPW = sorted([("5", -0.25, 0.0, 0.3, 2.4), ("6", 0.25, 0.0, 0.3, 2.4),
              ("2", -0.9, -0.225, 0.6, 0.25), ("3", -0.9, 0.225, 0.6, 0.25), ("8", 0.9, 0.225, 0.6, 0.25), ("9", 0.9, -0.225, 0.6, 0.25),
              ("1", -0.9, -0.7, 0.6, 0.3), ("1", -0.725, -0.925, 0.25, 0.55), ("4", -0.9, 0.7, 0.6, 0.3), ("4", -0.725, 0.925, 0.25, 0.55),
              ("7", 0.9, 0.7, 0.6, 0.3), ("7", 0.725, 0.925, 0.25, 0.55), ("10", 0.9, -0.7, 0.6, 0.3), ("10", 0.725, -0.925, 0.25, 0.55)])
RPW_NAMES = {"1": "EN/UVLO", "2": "OVLO", "3": "PG", "4": "PGTH", "5": "IN", "6": "OUT", "7": "DVDT", "8": "GND", "9": "ILM", "10": "ITIMER"}


# ST's PowerFLAT 5x6 for one diode (DS8955 rev 2 p.6 figure 10, read 2026-12-26), with 1 the cathode and to the left: its land and the ends of its
# four fingers, and the four anodes.


def flat_faults(fp) -> list[str]:
    """D106's lands against figure 10, `fp` at 180 degrees: overall 6.7 mm, the cathode 4.6 x 4.1 and its fingers' outer edges, 0.8 mm
    between, the anodes 0.65 x 1.25 at 1.27 mm."""
    box = [(p["num"], round(fp["x"] - p["x"] - p["w"] / 2, 3), round(fp["x"] - p["x"] + p["w"] / 2, 3), round(abs(fp["y"] - p["y"]), 3), p["h"]) for p in fp["pads"] if p["num"]]
    k, a = [q for q in box if q[0] == "1"], [q for q in box if q[0] == "2"]
    land = max(k, key=lambda q: q[4])
    fingers = sorted((round(y + h / 2, 2), round(y - h / 2, 2)) for _, x0, _, y, h in k if x0 == -3.35)
    seen = {"land": land[1:], "fingers": fingers, "anodes": sorted(q[1:] for q in a)}
    want = {"land": (-2.8, 1.3, 0.0, 4.6), "fingers": [(0.95, 0.31)] * 2 + [(2.3, 1.58)] * 2, "anodes": [(2.1, 3.35, 0.635, 0.65)] * 2 + [(2.1, 3.35, 1.905, 0.65)] * 2}
    return [f"{n}: {seen[n]}" for n in want if seen[n] != want[n]]


def rpw_faults(fp) -> list[str]:
    """`fp`: a footprint at 0 or 180 degrees, as test_layout reads it."""
    s = {0: 1, 180: -1}[fp["rot"] % 360]
    got = sorted((p["num"], round(s * (p["x"] - fp["x"]), 3), round(s * (p["y"] - fp["y"]), 3), p["w"], p["h"]) for p in fp["pads"] if p["num"])
    return [f"{a} is not {b}" for a, b in zip(got, RPW) if a[0] != b[0] or max(abs(x - y) for x, y in zip(a[1:], b[1:])) > 0.002] + \
        ([] if len(got) == len(RPW) else [f"{len(got)} lands"])


def land_faults(fp) -> list[str]:
    """`fp`: a footprint as test_layout reads it."""
    t = math.radians(fp["rot"])
    bad = [] if {p["num"] for p in fp["pads"]} == set(DDF) else ["pins " + " ".join(p["num"] for p in fp["pads"])]
    for p in fp["pads"]:
        x, y = DDF.get(p["num"], (0, 0))
        at = (fp["x"] + x * math.cos(t) + y * math.sin(t), fp["y"] - x * math.sin(t) + y * math.cos(t))
        if math.dist(at, (p["x"], p["y"])) > 0.002 or max(abs(p["w"] - DDF_LAND[0]), abs(p["h"] - DDF_LAND[1])) > 1e-6:
            bad.append(f"pin {p['num']}: {p['w']} x {p['h']} at ({p['x']:.3f}, {p['y']:.3f}), not at ({at[0]:.3f}, {at[1]:.3f})")
    return bad


# -- the board itself --------------------------------------------------------------------------------------------------

def test_the_14_v_converter_stands_behind_a_switch_that_latches_off():
    assert switch_faults(_parts()) == []


def test_a_short_of_14_v_finds_a_diode_across_the_converters_input():
    assert clamp_faults(_parts(), tl.board("hub")) == []
    assert flat_faults(tl.board("hub")["fps"]["D106"]) == []


def test_ten_seconds_without_packs_reset_the_switch():
    """docs/bring-up.md 1.3, the staff's line: 6.3 s from a full V-mount pack, with nothing drawing but the converter itself; every hub draws more."""
    assert 4 < seconds_to_reset(_parts()) < 10 / 1.5
    assert seconds_to_reset({**_parts(), "R125": ("220k", "", {}), "R126": ("100k", "", {}), "R105": ("523k", "", {}), "R106": ("100k", "", {})}) > 10


def test_each_anode_has_its_capacitor():
    assert anode_faults(_parts(), tl.board("hub")) == []


def test_the_bays_way_to_the_converter_is_wide():
    assert bay_faults(tl.board("hub")) == []


def test_the_switchs_word_reaches_the_mcu_and_the_boosts_enable_its_pin():
    assert fault_faults(_parts()) == []
    for net in MOVED:
        assert joined(tl.board("hub"), net) == 1, net


def pulled_up_at_the_mcu(b) -> bool:
    """A break anywhere from (196, 69) on, over the 32 mm to the switch, leaves the pin at its pull-up: high, not floating."""
    near = {**b, "tracks": [t for t in b["tracks"] if max(t[3][0], t[4][0]) < 196], "vias": [v for v in b["vias"] if v["x"] < 196],
            "fps": {r: b["fps"][r] for r in ("U201", "R124")}}
    return joined(near, FAULT) == 1


def test_the_pull_up_stands_at_the_mcu():
    b = tl.board("hub")
    assert pulled_up_at_the_mcu(b)
    assert not pulled_up_at_the_mcu({**b, "vias": [v for v in b["vias"] if (v["net"], v["x"]) != (FAULT, 194.3)]})


def test_only_the_buttons_track_gave_way():
    """BUTTON_N keeps its pins, its filter and its protection (those stand before U901), and all but a detour of its way."""
    b = tl.board("hub")
    assert {(r, n) for r, (_, _, p) in _parts().items() for n, net in p.items() if net == "BUTTON_N"} == BUTTON_PINS
    way = {frozenset((tuple(p), tuple(q))) for n, la, _, p, q in b["tracks"] if n == "BUTTON_N" and la == "B.Cu"}
    assert {frozenset(s) for s in zip(BUTTON_WAY, BUTTON_WAY[1:])} <= way and joined(b, "BUTTON_N") == 1
    assert others(b) == OTHERS


def test_the_bays_dividers_ways_carry_a_short_until_the_fuse_opens():
    assert branch_faults(tl.board("hub")) == []


def test_the_batterys_pins_can_be_soldered_by_hand():
    assert solder_faults(tl.board("hub")) == []


def test_the_ddf_lands_are_the_sheets():
    fps = [fp for fp in tl.board("hub")["fps"].values() if fp["value"] == "LM74700-Q1"]
    assert len(fps) == 2
    for fp in fps:
        assert fp["lib_id"] == "wl-xmultitap:DDF0008A" and land_faults(fp) == []
    assert {p.number: p.name for p in (*hub_lib.LM74700DDF.left, *hub_lib.LM74700DDF.right)} == DDF_NAMES


def test_the_fuses_lands_are_the_sheets():
    fp = tl.board("hub")["fps"]["U110"]
    assert fp["lib_id"] == "wl-xmultitap:RPW0010A" and rpw_faults(fp) == []
    assert {p.number: p.name for p in (*hub_lib.TPS259474L.left, *hub_lib.TPS259474L.right) if p} == RPW_NAMES


def test_the_fuses_paste_is_the_sheets_stencil():
    """Two openings of 0.28 x 1.06 mm a bar, 82 % of it, and the corners' 0.025 mm narrower, 93 % (SLVSFC9C p.74)."""
    import re
    text = hub_lib.footprints()["RPW0010A.kicad_mod"]
    sizes = [tuple(map(float, m)) for m in re.findall(r'\(pad "" smd rect\n\t\t\(at [-\d. ]+\)\n\t\t\(size ([\d.]+) ([\d.]+)\)', text)]
    assert sorted(sizes) == sorted([(0.28, 1.06)] * 4 + [(0.6, 0.275)] * 4 + [(0.225, 0.375)] * 4)
    assert 4 * 0.28 * 1.06 / (2 * 0.3 * 2.4) == pytest.approx(0.82, abs=0.01)
    assert text.count('"F.Paste"') == 12 + 4  # and pins 2, 3, 8, 9 whole


def test_the_switch_holds_the_greatest_load_and_its_drop_leaves_the_converter_its_least_input():
    """TPS259474L at 2 kOhm: its limit's least and greatest are breaker_start's, 45 mOhm greatest (SLVSFC9C p.9). The converter: 2.7 V
    least (SLVS493E p.4), its loads as power_limits.toml has them."""
    import tomllib

    import breaker_start as bs
    rails = tomllib.loads((ROOT / "hardware" / "power_limits.toml").read_text())["hub"]["rail"]
    load = sum(x["ma"] for x in rails[AFTER]["loads"])
    assert rails[AFTER]["limit_ma"] == bs.LIMIT_MOST * 1000 and load * 2.4 < bs.LIMIT_LEAST * 1000
    into = next(x for x in rails[BEFORE]["loads"] if x["pins"] == ["U110.5"])
    assert into["ma"] == load and into["from"] == AFTER
    assert abs(rails[BEFORE]["v"] - 0.045 * load / 1000 - rails[AFTER]["v"]) < 0.006
    assert all(x["need"] == 2.7 for x in rails[AFTER]["loads"])


# -- the breaks --------------------------------------------------------------------------------------------------------

def test_each_check_sees_its_break():
    def parts(ref, **change):
        p = copy.deepcopy(_parts())
        v, m, pins = p[ref]
        p[ref] = (change.get("value", v), change.get("mpn", m), pins | change.get("pins", {}))
        return p

    assert "latches" in switch_faults(parts("U110", mpn="TPS259474ARPWR"))[0]
    assert "coil" in switch_faults(parts("L102", pins={"1": BEFORE}))[0]
    assert "1 input" in switch_faults(parts("C115", pins={"1": BEFORE}))[0]
    assert "fed from" in switch_faults(parts("U104", pins={"5": BEFORE}))[0]
    assert switch_faults(parts("U110", pins={"6": BEFORE}))
    assert "P14_ILIM" in switch_faults(parts("R123", value="750"))[0]
    assert "P14_ITIMER" in switch_faults(parts("C153", value="1n"))[0]
    assert "U110.9" in switch_faults(parts("U110", pins={"9": "P14_ITIMER"}))[0]
    assert "enabled by P14_VIN" in switch_faults(parts("U104", pins={"8": "P14_VIN"}))[0]
    assert "enabled by P14_VIN" in switch_faults(parts("U104", pins={"8": "P14_VIN", "10": "P14_ENP"}))[0]
    assert "driven by" in switch_faults(parts("U111", mpn="TLV809EA26DBZR"))[0]

    b = tl.board("hub")
    assert "'1': 'GND'" in clamp_faults(parts("D106", pins={"1": "GND", "2": AFTER}), b)[0]
    assert "DFLS160-7" in clamp_faults(parts("D106", mpn="DFLS160-7"), b)[0]
    assert clamp_faults(parts("D106", pins={"1": "+5V0"}), b) == ["across P14_5V: "]
    far = copy.deepcopy(b)
    for p in far["fps"]["D106"]["pads"]:
        p["x"] -= 2
    assert "7.7 mm from OUT" in clamp_faults(_parts(), far)[0]
    assert "narrow" in clamp_faults(_parts(), {**b, "tracks": [t for t in b["tracks"] if t[2] < 2]})[0]
    assert len(clamp_faults(_parts(), {**b, "vias": [v for v in b["vias"] if v["x"] != 211.7]})) == 4
    wrong = copy.deepcopy(b["fps"]["D106"])
    next(p for p in wrong["pads"] if p["num"] == "2")["h"] = 0.6
    assert [f.split(":")[0] for f in flat_faults(wrong)] == ["anodes"]
    for cap, bay in (("C149", "BAY_A"), ("C150", "BAY_B")):
        assert anode_faults(parts(cap, pins={"1": "VBUS"}), b) == [f"{bay}: 0 capacitors of 100 nF to ground"]
        far = copy.deepcopy(b)
        for p in far["fps"][cap]["pads"]:
            p["y"] -= 9
        assert len(anode_faults(_parts(), far)) == 2

    few = copy.deepcopy(b)
    few["vias"] = [v for i, v in enumerate(b["vias"]) if v["net"] not in ("BAY_A", "BAY_B", "VBUS") or i % 3 == 0]
    assert sum("vias" in f for f in bay_faults(few)) == 5
    for net, spot, n in (("BAY_A", (240.0, 109.6), 1), ("BAY_B", (240.0, 113.0), 1), ("VBUS", (249.3, 96.0), 1)):  # each zone cut to 1.6 mm
        thin = copy.deepcopy(b)
        for z in thin["zones"]:
            if z["net"] == net:
                z["fill"] = [(la, _pinched(poly, spot, 1.6, net == "VBUS") if la == "B.Cu" else poly) for la, poly in z["fill"]]
        assert sum("wide" in f for f in bay_faults(thin)) == n, net

    assert "+5V0" in fault_faults(parts("R124", pins={"2": "+5V0"}))[0]
    assert fault_faults(parts("U201", pins={"27": "nc"})) and fault_faults(parts("U110", pins={"3": "nc"}))
    for net in MOVED:
        for i in [i for i, t in enumerate(b["tracks"]) if t[0] == net]:  # any one of its tracks gone
            gap = {**b, "tracks": b["tracks"][:i] + b["tracks"][i + 1:]}
            assert joined(gap, net) > 1 or math.dist(*b["tracks"][i][3:5]) < 0.3, b["tracks"][i]
    moved = {**b, "tracks": [(n, la, w, (p[0] + 0.05, p[1]), q) if i == 0 else (n, la, w, p, q) for i, (n, la, w, p, q) in enumerate(b["tracks"])]}
    assert b["tracks"][0][0] not in (*MOVED, "GND", "+3V3", "+5V0", "P14_5V", "P14_VIN") and others(moved) != OTHERS

    thin = {**b, "tracks": [(n, la, 0.5 if n.startswith("BAY") else w, p, q) for n, la, w, p, q in b["tracks"]]}
    assert {f.split(":")[0] for f in branch_faults(thin)} == set(BRANCHES)
    one = {**b, "vias": [v for v in b["vias"] if (v["net"], v["x"]) != ("BAY_A", 219.7)]}
    assert branch_faults(one) == ["BAY_A: 1 via at R101"]

    solid, cut = copy.deepcopy(b), copy.deepcopy(b)
    for net in ("BAY_A", "BAY_B", "VBUS"):  # solid to the pin; and no copper at all
        solid["zones"].append({"net": net, "fill": [("B.Cu", np.array([(230, 60), (258, 60), (258, 115), (230, 115)], float))]})
    cut["zones"] = []
    assert len(solder_faults(solid)) == len(solder_faults(cut)) == 4

    fp = copy.deepcopy(next(fp for fp in b["fps"].values() if fp["value"] == "LM74700-Q1"))
    fp["pads"][0]["x"] += 0.05
    assert len(land_faults(fp)) == 1
    fp["pads"][1]["h"] = 0.4
    assert len(land_faults(fp)) == 2
    fp["pads"][2]["num"], fp["pads"][3]["num"] = "4", "3"
    assert len(land_faults(fp)) == 4


def _pinched(poly: np.ndarray, spot, width: float, upright: bool) -> np.ndarray:
    """`poly` with its points within 3 mm of `spot` along the way drawn in to `width`, and points put there first."""
    along, across = (1, 0) if upright else (0, 1)
    pts = []
    for a, b in zip(poly, np.roll(poly, -1, axis=0)):
        n = max(1, int(math.dist(a, b) / 0.25))
        pts += [a + (b - a) * k / n for k in range(n)]
    pts = np.array(pts)
    near = abs(pts[:, along] - spot[along]) < 3
    pts[near, across] = np.clip(pts[near, across], spot[across] - width / 2, spot[across] + width / 2)
    return pts
