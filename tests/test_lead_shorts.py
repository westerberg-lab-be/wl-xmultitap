"""A supply lead shorted dead leaves every chip's pin within what it bears (hardware/gen/lead_shorts.py), and the bus reads right with
`amb`'s chip on the lower supply (hardware/gen/bus_supplies.py). Simulations: no board exists."""

import copy
import csv
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "hardware" / "gen"))
import bus_supplies  # noqa: E402
import gen_fab  # noqa: E402
import lead_shorts as ls  # noqa: E402
from test_schematic import LEADS, netlists  # noqa: E402, F401

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.ngspice


def test_the_resistors_are_the_schematics():
    assert {inside: ohm for _, inside, _, ohm, *_ in LEADS} == {rail: row[4] for rail, row in ls.RAILS.items()}


@pytest.mark.parametrize("rail", ls.RAILS)
def test_no_pin_goes_too_far_below_ground(rail):
    """At the longest lead the pin stays at ground or above; with twice its inductance within the -0.3 V the sheets allow."""
    longest = ls.RAILS[rail][5][-1]
    assert ls.lowest(rail, longest) >= -0.01
    assert ls.lowest(rail, 2 * longest) >= ls.LEAST


@pytest.mark.parametrize("rail", ls.RAILS)
def test_without_the_resistor_it_does(rail):
    assert ls.lowest(rail, ls.RAILS[rail][5][-1], ohm=0.01) < -2


def _capacitor_faults(net, rail: str, bought: dict) -> list[str]:
    """The largest capacitor on the rail: known by its part number, keeps what the calculation takes, and nobody may swap it."""
    on = {r for r, *_ in net.nets[rail] if net.parts[r]["part"] == "C" and net.parts[r]["value"] != "100n"}
    kept = {r: ls.KEPT[rail].get(net.parts[r]["fields"].get("MPN"), 0.0) for r in on}
    ref = max(kept, key=kept.get)
    bad = [f"{ref} on {rail} keeps {kept[ref] * 1e6:g} uF"] if kept[ref] < ls.RAILS[rail][1][0] else []
    mpn = net.parts[ref]["fields"].get("MPN")
    return bad + ([f"{ref} may be substituted"] if bought.get(mpn, {}).get("Substitutes") != "No" else [])


@pytest.mark.parametrize("board, rail", [("hub", "BOOTH_5V"), ("hub", "AMB_5V"), ("air", "HDC_VDD")])
def test_the_capacitor_behind_the_resistor_keeps_enough(netlists, monkeypatch, board, rail):
    """And a substitute with less left at its voltage is refused, and so is one nobody read the sheet of."""
    net, bought = copy.deepcopy(netlists[board]), gen_fab.parts_bought()
    assert _capacitor_faults(net, rail, bought) == []
    for ref, *_ in net.nets[rail]:
        if net.parts[ref]["part"] == "C":
            net.parts[ref]["fields"]["MPN"] = "LESS"
    assert _capacitor_faults(net, rail, bought)
    monkeypatch.setitem(ls.KEPT[rail], "LESS", 0.9 * ls.RAILS[rail][1][0])
    assert any("keeps" in b for b in _capacitor_faults(net, rail, {"LESS": {"Substitutes": "No"}}))


def test_far_less_capacitance_fails():
    lead = ls.RAILS["AMB_5V"][5][-1]
    assert ls.lowest("AMB_5V", lead, near=0.5e-6) < ls.LEAST
    assert ls.lowest("BOOTH_5V", 2 * lead, near=2e-6) < ls.LEAST


def test_the_capacitor_at_the_converters_pin(netlists):
    """C109, 100 nF straight across U103's VIN and ground, must never be left out: without it the pin sees 19.1 V of its 18 when a short on a
    battery lead lets go (docs/hardware/parts.md). On the board, its own sort, protected on the order, and said so in the notes."""
    hub = netlists["hub"]
    assert hub.parts["C109"]["fields"]["MPN"] == "CGA2B3X7R1H104K050BE" and not hub.parts["C109"].get("dnp")
    assert {hub.net_of("C109", "1"), hub.net_of("C109", "2")} == {"VBUS", "GND"} == {hub.net_of("U103", "6"), hub.net_of("U103", "4")}
    assert gen_fab.parts_bought()["CGA2B3X7R1H104K050BE"]["Substitutes"] == "No"
    for f in ("hardware/hub/fab/README.md", "docs/hardware/order-2026-12-form.md"):
        assert "C109 must never be left out" in (ROOT / f).read_text(encoding="utf-8"), f
    with open(ROOT / "hardware/hub/fab/hub-bom-pcbway.csv", encoding="utf-8") as fh:
        assert any("C109" in r["Designator"].split(",") for r in csv.DictReader(fh))


def test_the_bus_with_unequal_supplies():
    """The lowest supply at `amb`, the longest cable, both directions: a one over 0.2 V, a zero under -0.2 V, no pin past its limit."""
    for who in ("hub", "amb"):
        got = bus_supplies.bench(4.47, 3.40, bus_supplies.DRIVE_OHM["least"], who, 3.0, 0.25, 0.01)
        assert got["one"] > bus_supplies.THRESHOLD_V and got["zero"] > bus_supplies.THRESHOLD_V, got
