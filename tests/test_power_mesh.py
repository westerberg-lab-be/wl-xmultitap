"""Check E's solver and its report (hardware/gen/copper_mesh.py, power_mesh.py): shapes whose resistance is known, then the boards."""

import copy
import math
import re
import sys
import tomllib
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "hardware" / "gen"))

import board_heat as bh  # noqa: E402
import copper_mesh as cm  # noqa: E402
import fab_read as fr  # noqa: E402
import low_battery as lb  # noqa: E402
import power_mesh as pm  # noqa: E402
import read_back as rb  # noqa: E402

STACK = cm.Stack([35.0, 35.0], [0.0, 1.5], 18.0, 2e-5)
SQUARE = 2e-5 / 0.035  # ohm a square


def _between(mesh, one, two, layers=((0,), (0,))):
    b = np.zeros(mesh.n)
    p, q = mesh.pad(one, list(layers[0])), mesh.pad(two, list(layers[1]))
    np.add.at(b, p, 1 / len(p))
    np.add.at(b, q, -1 / len(q))
    v = mesh.solve(b)
    return v[p].mean() - v[q].mean(), v


@pytest.mark.parametrize("angle", [0, 20, 45, 73])
@pytest.mark.parametrize("width,h", [(0.5, 0.1), (0.25, 0.05), (3.0, 0.1)])
def test_a_track_at_any_angle_has_its_resistance(angle, width, h):
    """The drop between two places far from the ends, over squares = length / width."""
    a = math.radians(angle)
    d = np.array([math.cos(a), math.sin(a)])
    line = fr.Shape(fr.capsule(0, 0, *(20 * d), width), True, "stroke")
    mesh = cm.Mesh([[line]], [], cm.Stack([35.0], [0.0], 18.0, 2e-5), h)
    _, v = _between(mesh, fr.circle(0, 0, width / 2), fr.circle(*(20 * d), width / 2))
    drop = v[mesh.pad(fr.circle(*(5 * d), width / 3), [0])].mean() - v[mesh.pad(fr.circle(*(15 * d), width / 3), [0])].mean()
    assert drop == pytest.approx(SQUARE * 10 / width, rel=0.05)
    k = mesh.sheet(v)[0]
    r, c = mesh.grid.cell(*(10 * d))
    assert k[r - 1:r + 2, c - 1:c + 2].mean() == pytest.approx(1 / width, rel=0.12)


def test_a_ring_between_two_circles():
    """ln(r2 / r1) / 2 pi squares, a shape no straight-line sum gives."""
    disc = fr.Shape(fr.circle(0, 0, 10, 400), True, "flash")
    hole = fr.Hole(0, 0, 2.0, True)
    mesh = cm.Mesh([[disc]], [hole], cm.Stack([35.0], [0.0], 18.0, 2e-5), 0.1)
    b = np.zeros(mesh.n)
    rim = fr.Grid.window(mesh.grid, fr.circle(0, 0, 9.9, 400))
    inner = fr.Grid.window(mesh.grid, fr.circle(0, 0, 9.7, 400))
    edge = np.zeros(mesh.shape[1:], bool)
    edge[rim[0], rim[1]] |= rim[2]
    edge[inner[0], inner[1]] &= ~inner[2]
    k = mesh.node[0][edge]
    np.add.at(b, k, -1 / len(k))
    b[mesh.via_node[0, 0]] += 1
    v = mesh.solve(b)
    assert v[mesh.via_node[0, 0]] - v[k].mean() == pytest.approx(SQUARE * math.log(9.8 / 1.0) / 2 / math.pi, rel=0.03)


def test_vias_carry_the_layer_change_and_do_not_share_equally():
    """Two strips joined by two vias in a row: each barrel's wall, and more in the via that is met first."""
    strips = [[fr.Shape(np.array([[0, 0], [10, 0], [10, 1], [0, 1]], float), True, "region")],
              [fr.Shape(np.array([[8, 0], [20, 0], [20, 1], [8, 1]], float), True, "region")]]
    holes = [fr.Hole(8.5, 0.5, 0.3, True), fr.Hole(9.5, 0.5, 0.3, True)]
    mesh = cm.Mesh(strips, holes, STACK, 0.05)
    _, v = _between(mesh, np.array([[0, 0], [.3, 0], [.3, 1], [0, 1]]), np.array([[19.7, 0], [20, 0], [20, 1], [19.7, 1]]), ((0,), (1,)))
    i = mesh.barrel_currents(v)
    assert i.sum() == pytest.approx(1, rel=1e-3)
    one = 2e-5 * 1.5 / (math.pi * 0.318 * 0.018)
    dv = v[mesh.via_node[0, 0]] - v[mesh.via_node[0, 1]]
    assert dv == pytest.approx(one * i[0], rel=1e-6)
    single = cm.Mesh(strips, holes[:1], STACK, 0.05)
    _, v = _between(single, np.array([[0, 0], [.3, 0], [.3, 1], [0, 1]]), np.array([[19.7, 0], [20, 0], [20, 1], [19.7, 1]]), ((0,), (1,)))
    assert single.barrel_currents(v)[0] == pytest.approx(1, rel=1e-3)


def test_open_copper_is_refused():
    two = [[fr.Shape(fr.rect(2, 1), True, "region"), fr.Shape(fr.rect(2, 1) + np.array([4, 0]), True, "region")]]
    mesh = cm.Mesh(two, [], cm.Stack([35.0], [0.0], 18.0, 2e-5), 0.1)
    with pytest.raises(ValueError, match="no way back"):
        _between(mesh, fr.rect(1, 1), fr.rect(1, 1) + np.array([4, 0]))


def _hub(files=None):
    cu = pm.Copper("hub", files)
    spec = {"rail": {"+3V3": cu.limits["hub"]["rail"]["+3V3"]}}
    res = pm.Result()
    pm.shorts(cu, spec, res, only={"U201.1"})
    return cu, res


def test_a_neck_cut_into_a_plane_is_found():
    """The control: +3V3's plane, inside the hub, cut all round its regulator's vias but for 0.2 mm."""
    whole = _hub()[1]
    assert whole.faults == []
    files = rb.unzip((ROOT / "hardware/hub/fab/hub-gerber.zip").read_bytes())
    name = next(n for n in files if "In3_Cu" in n)
    x0, x1, y0, y1, at = 221.8, 227.6, -87.0, -78.0, -82.0
    path = [(x0, at - 0.2), (x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, at + 0.2)]  # a 0.2 mm slot: its round ends leave 0.2 mm
    draw = "".join(f"X{round(x * 1e6)}Y{round(y * 1e6)}D0{1 if i else 2}*\n" for i, (x, y) in enumerate(path))
    cut = files | {name: files[name].replace("M02*", f"%LPC*%\n%ADD99C,0.2*%\nD99*\n{draw}M02*")}
    assert "4.6" in files[name][:400]
    _, res = _hub(cut)
    assert len(res.faults) == 1
    s = res.shorts[0]
    assert s["layer"] == "In3.Cu" and math.hypot(s["x"] - x0, s["y"] - at) < 0.3
    assert s["width"] == pytest.approx(0.2, rel=0.35)


def _inside(poly, x, y):
    x0, y0 = poly.min(axis=0)
    x1, y1 = poly.max(axis=0)
    return x0 <= x <= x1 and y0 <= y <= y1


def test_a_track_of_the_hub_by_a_sum_of_its_pieces():
    """One result by another way: BOOTH_5V's 31 mA from U902.1 to R927.1, length over width of its tracks and its barrels, a
    network of a few dozen resistors from the board file."""
    text = (ROOT / "hardware/hub/hub.kicad_pcb").read_text()
    um, near = {"F.Cu": 33.4, "B.Cu": 33.4}, {}
    rho = 1.724e-5 * (1 + 0.0039 * 65)

    def join(a, b, ohm):
        near.setdefault(a, []).append((b, ohm))
        near.setdefault(b, []).append((a, ohm))

    num = r"([\d.]+)"
    cu = pm.Copper("hub")
    pads = [p for ps in cu.pads.values() for p in ps if p.net == "BOOTH_5V"]
    tracks = []
    for b in re.findall(r"\n\t\(segment\n.*?\n\t\)", text, re.S):
        if '(net "BOOTH_5V")' in b:
            ends = tuple(map(float, re.search(rf"start {num} {num}\)\s*\(end {num} {num}", b).groups()))
            tracks.append((re.search(r'layer "(.*?)"', b)[1], float(re.search(rf"width {num}", b)[1]), ends[:2], ends[2:]))
    for layer, w, a, b in tracks:
        stops = {p for la, _, *ends in tracks if la == layer for p in ends if abs(math.dist(a, p) + math.dist(p, b) - math.dist(a, b)) < 1e-6}
        stops = sorted(stops, key=lambda p: math.dist(a, p))  # another track may start on the way
        for p, q in zip(stops, stops[1:]):
            way = [(p[0] + (q[0] - p[0]) * f, p[1] + (q[1] - p[1]) * f) for f in np.linspace(0, 1, 201)]
            bare = np.mean([not any(_inside(o.poly, x, -y) for o in pads if layer in o.layers) for x, y in way])  # a pad is wide copper
            join((layer, *p), (layer, *q), 1e-7 + bare * rho * math.dist(p, q) / w / (um[layer] * 1e-3))
    for b in re.findall(r"\n\t\(via\n.*?\n\t\)", text, re.S):
        if '(net "BOOTH_5V")' in b:
            x, y = map(float, re.search(rf"at {num} {num}", b).groups())
            d = float(re.search(rf"drill {num}", b)[1])
            join(("F.Cu", x, y), ("B.Cu", x, y), rho * 1.449 / (math.pi * (d + 0.018) * 0.018))
    at = {p: min((k for k in near if k[0] == "F.Cu"), key=lambda k: math.hypot(k[1] - cu.pads[p][0].x, k[2] + cu.pads[p][0].y)) for p in ("U902.1", "R927.1")}
    for p in pads:  # tracks that meet on a pad
        on = [k for k in near if k[0] in p.layers and _inside(p.poly, k[1], -k[2])]
        for k in on[1:]:
            join(on[0], k, 1e-7)
    ids = {k: i for i, k in enumerate(near)}
    net = np.zeros((len(ids), len(ids)))
    for k, ways in near.items():
        for n, r in ways:
            net[ids[k], ids[k]] += 1 / r
            net[ids[k], ids[n]] -= 1 / r
    push = np.zeros(len(ids))
    push[ids[at["U902.1"]]], push[ids[at["R927.1"]]] = 0.031, -0.031
    v = np.linalg.lstsq(net, push, rcond=None)[0]
    hand = (v[ids[at["U902.1"]]] - v[ids[at["R927.1"]]]) * 1000
    res = pm.Result()
    pm.drops(cu, {"rail": {"BOOTH_5V": cu.limits["hub"]["rail"]["BOOTH_5V"]}}, res, [])
    assert res.drops[0]["fall"] == pytest.approx(hand, rel=0.05)


@pytest.mark.parametrize("name", ["air", "amb"])
def test_the_small_boards_pass(name):
    assert pm.check(name).faults == []


def test_a_rail_behind_a_resistor_still_counts_its_way_back():
    """The add-on's supplies begin behind 1 ohm (2026-12-28), a part without a ground pin: their loads' return read 0.00 mV."""
    class Pads:
        def __init__(self, **nets):
            self.pads = {k.replace("_", ".", 1): [type("P", (), {"net": v})] for k, v in nets.items()}

    cu = Pads(J101_9="HUB", J101_10="AGND", R1_1="HUB", R1_2="+5V", R2_1="ALONE")
    spec = {"return": {"nets": ["AGND"]}, "rail": {
        "HUB": {"source": ["J101.9"], "loads": [{"pins": ["R1.1"], "gnd": [], "from": "+5V"}]},
        "+5V": {"source": ["R1.2"], "loads": []}, "ALONE": {"source": ["R2.1"], "loads": []}}}
    assert pm.return_pin(cu, spec, "+5V") == pm.return_pin(cu, spec, "HUB") == "J101.10"
    assert pm.return_pin(cu, spec, "ALONE") is None  # and drops() makes that a fault


def test_the_lockout_counts_the_boards_own_copper():
    """11.51 V at the bus and 6.54 W: 12.419 V of pack by tests/test_schematic.py's 1.60 ohm, and 0.568 A more volts for each ohm of copper."""
    limits = tomllib.loads(pm.LIMITS.read_text())
    need, margin = pm.lockout(limits, 6.54, 0.0)
    assert need == pytest.approx(12.419, abs=1e-3) and margin == pytest.approx(0.371, abs=1e-3)
    assert pm.lockout(limits, 6.54, 0.1)[1] == pytest.approx(margin - 0.0568, abs=1e-3)


def test_the_second_estimate_of_a_buried_track():
    """0.5 mm of 24.9 um at 4.8 A: 40 mW a mm, through 0.21 mm of laminate under 0.92 mm: 30 degC."""
    cu = pm.Copper("hub")
    assert pm.laminate_rise(cu, 2, 4.8 / 0.5, 0.5) == pytest.approx(30.4, abs=0.5)


def test_the_plate_of_board_heat_against_sums_by_hand():
    """Heat spread evenly leaves by both faces, P / (2 h A); a current's heat is the pins' loss,
    and all of it reaches the air."""
    cu = pm.Copper("amb")
    plate = bh.Plate(cu, 0.2)
    even = np.full(plate.n, 0.5 / plate.n)
    t = plate.relax(even)
    area = (plate.node[0] >= 0).sum() * 0.2 ** 2 * 1e-6
    assert t.mean() == pytest.approx(0.5 / (2 * pm.CONVECTION * area), rel=0.01)
    mesh, v, b = bh.flow(cu, ["U102.5"], [(["C105.1"], 0.73)])
    q = bh.joule(plate, mesh, v, b)
    assert q.sum() == pytest.approx(b @ v, rel=1e-6)
    assert plate.loss @ plate.relax(q) == pytest.approx(q.sum(), rel=1e-3)


def test_a_burst_by_hand():
    """Heat spread as each cell holds it warms the whole board alike, q t / C, with next to nothing lost in 0.01 s; at the
    resistance of the copper's own temperature it grows by (e^x - 1) / x. And a long burst comes to the steady answer."""
    cu = pm.Copper("air")
    plate = bh.Plate(cu, 0.2)
    q = plate.hold / plate.hold.sum()  # 1 W
    a = plate.alpha
    at = lambda c: 1 + a * (c - 20)  # noqa: E731
    want = 1.0 * 50 / plate.hold.sum()
    x = want * a / at(plate.hot_c)
    got = plate.burst(q * 5000, 0.01, plate.hot_c)
    assert got.mean() == pytest.approx(want * (math.exp(x) - 1) / x, rel=0.03)
    cold = copy.copy(plate)
    cold.alpha = 0.0
    assert cold.burst(q, 1e6, 65.0).max() == pytest.approx(plate.relax(q).max(), rel=0.01)


def test_the_low_battery_sum_by_hand():
    """One path of 1 ohm, 0.5 behind the reading, 5 W, a stop at 5 V: 1 A, so 6 V of pack and 5.5 V at the reading."""
    b = {"stop_v": [5.0, 5.0], "critical_v": [6.5, 6.2], "sensed_after": ["a"],
         "ohm": {"a": {"typical": 0.5, "worst": 0.5}, "b": {"typical": 0.5, "worst": 0.9}}}
    m = lb.margins(b, 5.0, "typical")
    assert [round(x, 6) for x in m.values()] == [6.0, 0.5, 5.5, 1.0]
    assert lb.margins(b, 5.0, "worst")["take-over margin"] == pytest.approx(6.2 - 6.4)
    assert lb.margins(b, 5.0, "likely")["take-over margin"] == pytest.approx(0.5 - math.hypot(0.4, 0.3))


def test_a_faults_heat_by_the_formulas_themselves():
    """A 1 mm track of 35 um outside, 5 A: by IPC-2221, 0.048 x dT^0.44 x (mil^2)^0.725, 28 degC; for 1 ms, Onderdonk's, far less."""
    area = 0.035 / 0.0254 ** 2
    assert pm.fault_rise(1.0, 5.0, 0.035, False, 1e9, 45) == pytest.approx((5 / 0.048 / area ** 0.725) ** (1 / 0.44))
    assert pm.fault_rise(1.0, 5.0, 0.035, False, 1e-3, 45) == pytest.approx(0.111, abs=0.001)
    assert pm.fault_rise(2.0, 5.0, 0.035, False, 1e9, 45) == pytest.approx((5 / 0.048 / (area / 2) ** 0.725) ** (1 / 0.44)), "half the width"


@pytest.mark.parametrize("amps", [0.5, 4.0])
def test_a_shorted_rail_with_a_neck_known_by_hand(amps):
    """The whole way through `shorts`: air's supply track, 0.20 mm, filed down to 0.10 mm over 2 mm on a copy, and the rise by
    IPC-2221 worked out here, below 1 A and above it. (Shorts once came out too hot below 1 A and too cool above.)"""
    files = rb.unzip((ROOT / "hardware/air/fab/air-gerber.zip").read_bytes())
    name = "air-F_Cu.gtl"
    files |= {name: files[name].replace("M02*", "%LPC*%\n%ADD99R,0.1X2*%\nD99*\nX6550000Y-12000000D03*\nM02*")}
    limits = tomllib.loads(pm.LIMITS.read_text())
    limits["air"]["rail"]["HDC_VDD"]["limit_ma"] = amps * 1000
    cu, res = pm.Copper("air", files, limits), pm.Result()
    pm.shorts(cu, limits["air"], res, only={"U101.5"})
    s = res.shorts[0]
    assert math.hypot(s["x"] - 6.5, 0) < 0.15 and -13.1 < s["y"] < -10.9
    assert s["width"] == pytest.approx(0.10, rel=0.08)
    mil2 = 0.10 * 0.0334 / 0.0254 ** 2
    rise = (amps / 0.048 / mil2 ** 0.725) ** (1 / 0.44)
    assert s["temp"] - 65 == pytest.approx(rise, rel=0.15), "8 % of width is 14 % of rise"
