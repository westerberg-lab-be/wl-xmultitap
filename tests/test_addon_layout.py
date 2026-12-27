"""The add-on board as routed (hardware/addon/addon.kicad_pcb): KiCad's own design check with this board's own rules shown to
be loaded, the placement, and what the design (docs/superpowers/specs/2026-12-25-addon-board-design.md) asks of the copper."""

from __future__ import annotations

import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "hardware" / "gen"), str(ROOT / "tests")]

import addon_pcb  # noqa: E402
import board_read  # noqa: E402
import board_rules  # noqa: E402
import gen_pcb  # noqa: E402
from test_addon_schematic import CLI  # noqa: E402
from test_layout import board, courtyard_box  # noqa: E402

HERE = ROOT / "hardware" / "addon"
pytestmark = [pytest.mark.kicad, pytest.mark.skipif(CLI is None, reason="kicad-cli not found")]


def drc(tmp_path: Path, change=None) -> dict:
    """KiCad's report on a copy of the committed board, with `change` made to its text."""
    for ext in ("kicad_pcb", "kicad_pro", "kicad_dru", "kicad_sch"):
        shutil.copy(HERE / f"addon.{ext}", tmp_path)
    pcb = tmp_path / "addon.kicad_pcb"
    if change:
        pcb.write_text(change(pcb.read_text()))
    subprocess.run([CLI, "pcb", "drc", "--severity-all", "--schematic-parity", "--format", "json", "-o", str(tmp_path / "drc.json"), str(pcb)],
                   check=True, capture_output=True)
    return json.loads((tmp_path / "drc.json").read_text())


def test_drc_is_clean_with_this_boards_rules(tmp_path):
    r = drc(tmp_path)
    assert sum(board_rules.canary_rule("addon") in v["description"] for v in r["violations"]) == 1, "not checked with addon.kicad_dru"
    assert [v["description"] for v in r["violations"] if v["severity"] == "error"] == []
    assert r["unconnected_items"] == [] and r["schematic_parity"] == []


PLANTS = [(lead, "ADC_SCLK") for lead in addon_pcb.LEADS] + [("CLIPA_VP", "+5V_A"), ("PROBE_P", "PROBE_A"), ("CLIPA_SIG", "PULSE_1"),
                                                            ("PROBE_P", "PROBE_PA"), ("PROBE_N", "PROBE_NA")]


@pytest.mark.parametrize("lead, other", PLANTS)
def test_a_driven_net_beside_a_lead_is_caught(tmp_path, lead, other):
    """The control for the 3 mm rule, for every lead: short tracks of a net that may not be there, laid all round each of its
    pads. KiCad names a track once, for the first lead it meets, so one of them has to name this lead."""
    pads = [p for f in board("addon")["fps"].values() for p in f["pads"] if p["net"] == lead]
    spots = [(p["x"] + 2.2 * math.cos(a), p["y"] + 2.2 * math.sin(a)) for p in pads for a in (k * math.pi / 4 for k in range(8))]

    def plant(text: str) -> str:
        number = re.search(r'\(net (\d+) "' + re.escape(other) + r'"\)', text)  # a placed board has numbers, a saved one names
        net = f"(net {number[1]})" if number else f'(net "{other}")'
        seg = "".join(f'\t(segment\n\t\t(start {x - 0.1:.3f} {y:.3f})\n\t\t(end {x + 0.1:.3f} {y:.3f})\n\t\t(width 0.2)\n\t\t(layer "F.Cu")\n\t\t{net}\n'
                      f'\t\t(uuid "00000000-0000-4000-8000-{i:012x}")\n\t)\n' for i, (x, y) in enumerate(spots, 0xC11B0000))
        return text.rstrip()[:-1] + seg + ")\n"

    assert any(f"lead {lead} alone" in v["description"] for v in drc(tmp_path, plant)["violations"])


def test_parts_stand_where_the_generator_put_them():
    comps, at, w, h, *_ = gen_pcb.placement("addon")
    b = board("addon")
    assert b["outline"] == (0, 0, w, h) == (0, 0, addon_pcb.W, addon_pcb.H)
    assert set(b["fps"]) == set(at)
    for ref, (x, y, rot) in at.items():
        f = b["fps"][ref]
        assert (f["x"], f["y"]) == pytest.approx((x, y), abs=1e-3) and (f["rot"] - rot) % 360 == pytest.approx(0), ref


def test_supply_capacitors_stand_off_screws_edges_and_headers():
    b = board("addon")
    boxes = {r: courtyard_box(f) for r, f in b["fps"].items() if r[0] in "CJ"}

    def gap(a, c):
        return max(a[0] - c[2], c[0] - a[2], a[1] - c[3], c[1] - a[3])

    seen = 0
    for ref, box in boxes.items():
        nets = {p["net"] for p in b["fps"][ref]["pads"]}
        if ref[0] != "C" or not nets & {"+5V_A", "+3V3"}:
            continue
        seen += 1
        assert min(box[0], box[1], addon_pcb.W - box[2], addon_pcb.H - box[3]) >= addon_pcb.CRACK_EDGE - 0.3, ref
        for x, y in addon_pcb.HOLES.values():
            assert gap(box, (x, y, x, y)) >= gen_pcb.MOUNT_KEEP + addon_pcb.CRACK_HOLE - 0.3, ref
        assert min(gap(box, boxes[j]) for j in boxes if j[0] == "J") >= addon_pcb.CRACK_HEADER - 0.3, ref
    assert seen >= 17


def test_every_chip_has_its_capacitor_at_the_pin():
    """The converters' last RC at each input, and a capacitor at every chip's supply pin."""
    b = board("addon")

    def near(pad):
        return min(math.dist((pad["x"], pad["y"]), (p["x"], p["y"])) for r, f in b["fps"].items() if r[0] == "C" for p in f["pads"] if p["net"] == pad["net"])

    for u in (r for r in b["fps"] if r[0] == "U"):
        for pad in b["fps"][u]["pads"]:
            if str(pad["net"]) in ("+5V_A", "+3V3", "ADC_VBD", "VREF1", "VREF2", "CELL_3V3", "CELL_2V5", "SENS_SW"):
                assert near(pad) <= 5.0, (u, pad["num"], pad["net"], near(pad))
            if u in ("U104", "U105") and str(pad["net"]).endswith("_F"):
                assert near(pad) <= 9.0, (u, pad["num"], near(pad))


def test_the_grounds_meet_at_the_hub_header():
    b = board("addon")
    gnd = [(p["x"], p["y"]) for p in b["fps"]["J101"]["pads"] if p["net"] == "GND"]
    links = [r for r, f in b["fps"].items() if r[0] in "CD" and {p["net"] for p in f["pads"]} == {"AGND", "GND"}]
    assert len(links) == 2
    for r in links:
        assert min(math.dist(a, (p["x"], p["y"])) for a in gnd for p in b["fps"][r]["pads"] if p["net"] == "GND") < 13, r


def area(pts) -> float:
    return abs(sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]))) / 2


def tracks() -> list[tuple]:
    """(net, layer, x0, y0, x1, y1, width) of every track."""
    k = board_read.kid
    out = [(k(t, "net")[-1], k(t, "layer")[1], *(float(v) for v in (*k(t, "start")[1:3], *k(t, "end")[1:3], k(t, "width")[1])))
           for t in board_read.kids(board_read.sexpr((HERE / "addon.kicad_pcb").read_text()), "segment")]
    assert len(out) > 500
    return out


def test_the_leads_keep_out_and_the_ground_plane_are_there():
    """KiCad's check stays clean without either of them (the review of 2026-12-27 took both away)."""
    b = board("addon")
    keep = [z for z in b["zones"] if z["rule_area"] and z["name"] == "no tracks under the leads"]
    assert len(keep) == 1 and list(keep[0]["layers"]) == ["In2.Cu"]
    cx, cy = addon_pcb.PROBE_CUT
    assert {tuple(p) for p in keep[0]["pts"]} == {(0, 0), (cx, 0), (cx, cy), (addon_pcb.CLIP_X, cy), (addon_pcb.CLIP_X, addon_pcb.H), (0, addon_pcb.H)}
    block = next(z for z in (HERE / "addon.kicad_pcb").read_text().split("\n\t(zone") if '(name "no tracks under the leads")' in z)
    assert "(tracks not_allowed)" in block and "(copperpour not_allowed)" in block
    assert not [t for t in tracks() if t[1] == "In1.Cu"]
    plane = [z for z in b["zones"] if "In1.Cu" in z["layers"] and not z["rule_area"]]
    assert [z["net"] for z in plane] == ["AGND"]
    fills = [pts for layer, pts in plane[0]["fill"] if layer == "In1.Cu"]
    assert sum(area([tuple(p) for p in f]) for f in fills) > 0.9 * addon_pcb.W * addon_pcb.H


def test_nothing_driven_runs_beneath_a_lead():
    """Under the pads and tracks of a lead, on every layer: AGND and the lead's own few nets alone."""
    pads = [p for f in board("addon")["fps"].values() for p in f["pads"]]
    laid = tracks()
    seen = 0
    for lead, own in addon_pcb.LEADS.items():
        spots = [(p["x"], p["y"]) for p in pads if p["net"] == lead]
        seen += len(spots)
        for net, _, x0, y0, x1, y1, _ in laid:  # and every 0.25 mm along its tracks
            if net == lead:
                n = math.ceil(math.dist((x0, y0), (x1, y1)) / 0.25) or 1
                spots += [(x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n) for i in range(n + 1)]
        for net, layer, x0, y0, x1, y1, width in laid:
            if net in ("AGND", lead, *own):
                continue
            for x, y in spots:
                dx, dy = x1 - x0, y1 - y0
                k = max(0.0, min(1.0, ((x - x0) * dx + (y - y0) * dy) / ((dx * dx + dy * dy) or 1)))
                assert math.dist((x, y), (x0 + k * dx, y0 + k * dy)) - width / 2 > 1.5, (lead, net, layer, x, y)
    assert seen >= 20


def test_the_probes_shield_and_inputs_stand_off_the_ground_pour():
    text = (HERE / "addon.kicad_dru").read_text()
    assert addon_pcb.SHIELD_GAP >= 0.5 and addon_pcb.POUR_GAP >= 0.6
    assert '(rule "probe shield off AGND"' in text and '(rule "pour off the probe\'s inputs"' in text


def inside(x, y, pts) -> bool:
    hit = False
    for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            hit = not hit
    return hit


def test_no_5_volt_plane_under_the_leads_near_the_animal():
    b = board("addon")
    planes = [[tuple(p) for p in z["pts"]] for z in b["zones"] if z["net"] == "+5V_A"]
    assert planes and any(inside(100, 25, p) for p in planes)
    pads = [(p["x"], p["y"]) for f in b["fps"].values() for p in f["pads"] if p["net"] in addon_pcb.LEADS]
    assert len(pads) >= 20 and not [at for at in pads for p in planes if inside(*at, p)]
