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


def switch_faults(parts) -> list[str]:
    """Between +5V0 and the whole +-14 V converter: a TPS2553 with -1 at its end (SLVS841G p.4: "-1" latches off, the plain
    one starts again by itself), nothing of the converter left on +5V0, its input capacitors behind the switch."""
    bad = []
    switches = [r for r, (_, _, p) in parts.items() if p.get("1") == BEFORE and p.get("6") == AFTER]
    if len(switches) != 1:
        return [f"switches from {BEFORE} to {AFTER}: {switches}"]
    value, mpn, pins = parts[switches[0]]
    if not (mpn.startswith("TPS2553DBV") and mpn.endswith("-1") and value == "TPS2553-1"):
        bad.append(f"{switches[0]} is {value} {mpn}: not the kind that latches off")
    if pins["3"] != BEFORE or pins["2"] != "GND":
        bad.append(f"{switches[0]}: EN on {pins['3']}, GND on {pins['2']}")
    ohms = [v for v, _, p in parts.values() if set(p.values()) == {pins["5"], "GND"}]
    if ohms != ["20k"]:
        bad.append(f"RILIM {ohms}")
    coil = [r for r, (_, _, p) in parts.items() if r[0] == "L" and "P14_LP" in p.values()]
    if [set(parts[r][2].values()) for r in coil] != [{AFTER, "P14_LP"}]:
        bad.append(f"the boost's coil {coil} is not behind the switch")
    chip = _one(parts, _1="P14_LP", _24="P14_LP")
    fed = {n for n in parts[chip][2].values() if n in (BEFORE, AFTER)}
    if fed != {AFTER}:
        bad.append(f"{chip} is fed from {fed}")
    caps = [v for v, _, p in parts.values() if v.startswith("4.7u") and set(p.values()) == {AFTER, "GND"}]
    if len(caps) != 2:
        bad.append(f"{len(caps)} input capacitors of 4.7 uF behind the switch, not 2")
    return bad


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
# Every track and via of the finished board but FAULT's, its pull-up's way to +3V3 and BUTTON_N's, as they lay before FAULT was
# brought to the MCU (2026-12-26); whoever routes the hub again writes the new one. BUTTON_N's three that gave way, and the four instead.
OTHERS = "b26cd8d81c89c75cc834a7306f5e3c42b75e2db06edb77e50286fc837dbec780"
BUTTON_WAY = [(185.4, 72.4), (186.5, 71.3), (187.7, 71.3), (188.4, 70.6), (188.5, 70.6)]
BUTTON_PINS = {("U201", "29"), ("U901", "2"), ("R911", "2")}


def fault_faults(parts) -> list[str]:
    """U110's FAULT (pin 4) on the MCU's GPIO16 (pin 27) and nothing else but one 10 kOhm up to +3V3: 5 V on it would reach the pin."""
    on = {(r, n) for r, (_, _, p) in parts.items() for n, net in p.items() if net == FAULT}
    ups = {r for r, n in on} - {"U110", "U201"}
    bad = [] if {("U110", "4"), ("U201", "27")} <= on and len(on) == 3 and len(ups) == 1 else [f"{FAULT} on {sorted(on)}"]
    for r in ups:
        if parts[r][0] != "10k" or set(parts[r][2].values()) != {FAULT, "+3V3"}:
            bad.append(f"{r}: {parts[r][0]} on {sorted(parts[r][2].values())}")
    return bad


def joined(b, net) -> int:
    """How many pieces the tracks, vias and pads of `net` fall into."""
    nodes = [((v["x"], v["y"]), None, v["d"] / 2) for v in b["vias"] if v["net"] == net]
    nodes += [((p["x"], p["y"]), "F.Cu", min(p["w"], p["h"]) / 2) for fp in b["fps"].values() for p in fp["pads"] if p["net"] == net]
    pieces = [{(at, layer, r)} for at, layer, r in nodes]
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


def others(b) -> str:
    """A digest of every other track and via."""
    own = {(224.225, 73.2), (225.075, 73.2)}  # R124's way to the +3V3 plane
    lines = [f"{n} {la} {w:.3f} {sorted([tuple(p), tuple(q)])}" for n, la, w, p, q in b["tracks"]
             if n not in (FAULT, "BUTTON_N") and {tuple(p), tuple(q)} != own]
    lines += [f"{v['net']} {v['x']} {v['y']} {v['d']}" for v in b["vias"] if v["net"] not in (FAULT, "BUTTON_N") and (v["x"], v["y"]) not in own]
    return hashlib.sha256("\n".join(sorted(lines)).encode()).hexdigest()


# -- the new footprint's lands -----------------------------------------------------------------------------------------
# DDF0008A's example board layout (4222047/E, SNOSD17G p.31, read 2026-12-26): each land's center and size, mm, seen from above.
DDF = {"1": (-1.3, -0.975), "2": (-1.3, -0.325), "3": (-1.3, 0.325), "4": (-1.3, 0.975),
       "5": (1.3, 0.975), "6": (1.3, 0.325), "7": (1.3, -0.325), "8": (1.3, -0.975)}
DDF_LAND = (1.05, 0.45)
DDF_NAMES = {"1": "EN", "2": "GND", "3": "NC", "4": "VCAP", "5": "ANODE", "6": "GATE", "7": "NC", "8": "CATHODE"}  # Table 5-2 p.4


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


def test_each_anode_has_its_capacitor():
    assert anode_faults(_parts(), tl.board("hub")) == []


def test_the_bays_way_to_the_converter_is_wide():
    assert bay_faults(tl.board("hub")) == []


def test_the_switchs_fault_reaches_the_mcu():
    assert fault_faults(_parts()) == []
    assert joined(tl.board("hub"), FAULT) == 1


def test_only_the_buttons_track_gave_way():
    """BUTTON_N keeps its pins, its filter and its protection (those stand before U901), and all but a detour of its way."""
    b = tl.board("hub")
    assert {(r, n) for r, (_, _, p) in _parts().items() for n, net in p.items() if net == "BUTTON_N"} == BUTTON_PINS
    way = {frozenset((tuple(p), tuple(q))) for n, la, _, p, q in b["tracks"] if n == "BUTTON_N" and la == "B.Cu"}
    assert {frozenset(s) for s in zip(BUTTON_WAY, BUTTON_WAY[1:])} <= way and joined(b, "BUTTON_N") == 1
    assert others(b) == OTHERS


def test_the_batterys_pins_can_be_soldered_by_hand():
    assert solder_faults(tl.board("hub")) == []


def test_the_ddf_lands_are_the_sheets():
    fps = [fp for fp in tl.board("hub")["fps"].values() if fp["value"] == "LM74700-Q1"]
    assert len(fps) == 2
    for fp in fps:
        assert fp["lib_id"] == "wl-xmultitap:DDF0008A" and land_faults(fp) == []
    assert {p.number: p.name for p in (*hub_lib.LM74700DDF.left, *hub_lib.LM74700DDF.right)} == DDF_NAMES


def test_the_switch_holds_the_greatest_load_and_its_drop_leaves_the_converter_its_least_input():
    """TPS2553-1 at 20 kOhm: IOS 1200 mA least, 1375 greatest over temperature (SLVS841G p.7), 135 mOhm greatest (p.6). The
    converter: 2.7 V least (SLVS493E p.4), its loads as power_limits.toml has them."""
    import tomllib
    rails = tomllib.loads((ROOT / "hardware" / "power_limits.toml").read_text())["hub"]["rail"]
    load = sum(x["ma"] for x in rails[AFTER]["loads"])
    assert rails[AFTER]["limit_ma"] == 1375 and load * 1.9 < 1200 * 0.99
    into = next(x for x in rails[BEFORE]["loads"] if x["pins"] == ["U110.1"])
    assert into["ma"] == load and into["from"] == AFTER
    assert abs(rails[BEFORE]["v"] - 0.135 * load / 1000 - rails[AFTER]["v"]) < 0.006
    assert all(x["need"] == 2.7 for x in rails[AFTER]["loads"])


# -- the breaks --------------------------------------------------------------------------------------------------------

def test_each_check_sees_its_break():
    def parts(ref, **change):
        p = copy.deepcopy(_parts())
        v, m, pins = p[ref]
        p[ref] = (change.get("value", v), change.get("mpn", m), pins | change.get("pins", {}))
        return p

    assert "latches" in switch_faults(parts("U110", mpn="TPS2553DBVR"))[0]
    assert "coil" in switch_faults(parts("L102", pins={"1": BEFORE}))[0]
    assert "1 input" in switch_faults(parts("C115", pins={"1": BEFORE}))[0]
    assert "fed from" in switch_faults(parts("U104", pins={"5": BEFORE}))[0]
    assert switch_faults(parts("U110", pins={"6": BEFORE}))
    assert "RILIM" in switch_faults(parts("R123", value="49.9k"))[0]

    b = tl.board("hub")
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
    assert fault_faults(parts("U201", pins={"27": "nc"})) and fault_faults(parts("U110", pins={"4": "nc"}))
    for net in (FAULT, "BUTTON_N"):
        for i in [i for i, t in enumerate(b["tracks"]) if t[0] == net]:  # any one of its tracks gone
            gap = {**b, "tracks": b["tracks"][:i] + b["tracks"][i + 1:]}
            assert joined(gap, net) > 1 or math.dist(*b["tracks"][i][3:5]) < 0.3, b["tracks"][i]
    moved = {**b, "tracks": [(n, la, w, (p[0] + 0.05, p[1]), q) if i == 0 else (n, la, w, p, q) for i, (n, la, w, p, q) in enumerate(b["tracks"])]}
    assert b["tracks"][0][0] not in (FAULT, "BUTTON_N") and others(moved) != OTHERS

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
