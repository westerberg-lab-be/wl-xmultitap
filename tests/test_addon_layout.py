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


@pytest.mark.parametrize("lead, other, dx", [("CLIPA_VP", "+5V_A", 0), ("PROBE_P", "PROBE_A", 0), ("PROBE_N", "ADC_SCLK", -2.7)])  # KiCad
# reports a track once, so the one beside PROBE_N lies out of PROBE_P's reach
def test_a_driven_net_beside_a_lead_is_caught(tmp_path, lead, other, dx):
    """The control for the 3 mm rule: a supply's, an amplifier's or a clock's track laid beside a lead's contact."""
    x, y = next((p["x"], p["y"]) for f in board("addon")["fps"].values() for p in f["pads"] if p["net"] == lead and p["type"] == "thru_hole")

    def plant(text: str) -> str:
        number = re.search(r'\(net (\d+) "' + re.escape(other) + r'"\)', text)  # a placed board has numbers, a saved one names
        net = f"(net {number[1]})" if number else f'(net "{other}")'
        seg = (f'\t(segment\n\t\t(start {x + dx - 0.4} {y + 3.2})\n\t\t(end {x + dx + 0.4} {y + 3.2})\n\t\t(width 0.3)\n\t\t(layer "B.Cu")\n\t\t{net}\n'
               '\t\t(uuid "00000000-0000-4000-8000-00000000c11b")\n\t)\n')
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
            if str(pad["net"]) in ("+5V_A", "+3V3", "ADC_VBD", "VREF", "CELL_3V3", "CELL_2V5"):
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


def test_no_5_volt_plane_under_the_clips_end():
    zones = [z for z in board("addon")["zones"] if z["net"] == "+5V_A"]
    assert zones and all(min(x for x, _ in z["pts"]) >= addon_pcb.CLIP_X for z in zones)
