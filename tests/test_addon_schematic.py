"""The add-on board's schematic (hardware/addon/) against its design and the makers' pin tables.

The netlist is KiCad's own export. What is expected here is written out by physical pin number, from the data sheets
and the design's tables (docs/superpowers/specs/2026-12-25-addon-board-design.md), and not taken from the generator."""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from collections import deque
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "hardware" / "gen"), str(ROOT / "tests")]

import gen_addon  # noqa: E402
from hub_common import footprint_dir  # noqa: E402
from test_schematic import Netlist, parse_sexpr  # noqa: E402

SCH = ROOT / "hardware" / "addon" / "addon.kicad_sch"
MAC_CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
CLI = shutil.which("kicad-cli") or (MAC_CLI if Path(MAC_CLI).exists() else None)
pytestmark = [pytest.mark.kicad, pytest.mark.skipif(CLI is None, reason="kicad-cli not found")]


class Net:
    def __init__(self, path: Path):
        n = Netlist(parse_sexpr(path.read_text(encoding="utf-8")))
        self.parts = n.parts
        self.pins = {(ref, pin): name for name, nodes in n.nets.items() for ref, pin, *_ in nodes}
        self.nets = {name: [(ref, pin) for ref, pin, *_ in nodes] for name, nodes in n.nets.items()}
        assert len(self.parts) > 200 and len(self.nets) > 100

    def of(self, part: str) -> list[str]:
        return sorted(r for r, d in self.parts.items() if d["part"] == part)

    def fn(self, function: str) -> str:
        found = [r for r, d in self.parts.items() if d["fields"].get("Function") == function]
        assert len(found) == 1, (function, found)
        return found[0]

    def at(self, ref: str, pin: int | str) -> str:
        return self.pins[(ref, str(pin))]

    def named(self, name: str) -> str:
        assert name in self.nets, name
        return name

    def between(self, a: str, b: str, kind: str = "R") -> list[str]:
        """Values of the two-pin parts that stand between two nets."""
        return sorted(self.parts[r]["value"] for r, p in self.nets[a] if re.fullmatch(kind + r"\d+", r)
                      and self.at(r, "2" if p == "1" else "1") == b)


@pytest.fixture(scope="module")
def net(tmp_path_factory) -> Net:
    out = tmp_path_factory.mktemp("addon") / "addon.net"
    subprocess.run([CLI, "sch", "export", "netlist", "-o", str(out), str(SCH)], check=True, capture_output=True)
    return Net(out)


def path(net: Net, start: str, goal: str, through: str = "R") -> list[str]:
    """The nets from start to goal through series resistors and amplifiers (INA188 in to out, MCP6004 in+ to out)."""
    stop = {"AGND", "GND", "+5V_A", "+3V3", "CELL_2V5", "SENS_5V", "V2R0", "V0R5", "VREF"}
    amp = {("INA188", "3"): "6", ("INA188", "2"): "6", ("MCP6004", "3"): "1", ("MCP6004", "5"): "7", ("MCP6004", "10"): "8", ("MCP6004", "12"): "14"}
    seen, todo = {start: None}, deque([start])
    while todo:
        n = todo.popleft()
        if n == goal:
            out = []
            while n is not None:
                out.append(n)
                n = seen[n]
            return out[::-1]
        for ref, pin in net.nets[n]:
            d = net.parts[ref]
            far = None
            if d["part"] == "R":
                far = net.at(ref, "2" if pin == "1" else "1")
            elif (d["part"], pin) in amp:
                far = net.at(ref, amp[(d["part"], pin)])
            if far and far not in seen and far not in stop:
                seen[far] = n
                todo.append(far)
    return []


# The design's section 2: converter input -> (function of the socket, its contact on this board's header).
SIGNALS = {1: ("lever force", 2), 5: ("clip module", 3), 6: ("breath probe", 1), 7: ("breath pressure", 3), 8: ("chair cells 1 and 2", 2),
           9: ("chair cells 1 and 2", 4), 10: ("chair cells 3 and 4", 2), 11: ("chair cells 3 and 4", 4), 12: ("trial", 1), 13: ("trial", 7)}
# TSSOP-24 (SBAS363E p.4): IN0 is pin 24, IN1 to IN7 are pins 1 to 7.
IN_PIN = {1: 24, 2: 1, 3: 2, 4: 3, 5: 4, 6: 5, 7: 6, 8: 7}


def adc_net(net: Net, n: int) -> str:
    first, second = chain(net)
    return net.at(first if n <= 8 else second, IN_PIN[(n - 1) % 8 + 1])


def chain(net: Net) -> tuple[str, str]:
    """(the converter whose result goes through the other, the one that drives the hub)."""
    a, b = net.of("ADS8332")
    drives = [u for u in (a, b) if net.between(net.at(u, 13), "EXP_MISO")]
    assert len(drives) == 1
    return (a, b) if drives == [b] else (b, a)


def test_the_committed_files_are_the_generators():
    assert gen_addon.main(["--check"]) == 0


def test_every_sensor_reaches_its_own_converter_input_and_no_other(net):
    ins = {n: adc_net(net, n) for n in range(1, 17)}
    assert len(set(ins.values())) == 16
    for n, (function, pin) in SIGNALS.items():
        start = net.at(net.fn(function), pin)
        reached = {k for k in (1, 5, 6, 7, 8, 9, 10, 11, 12, 13) if path(net, start, ins[k])}
        assert reached == {n}, (function, pin, reached)


def test_the_filters_have_the_designs_values(net):
    for n in SIGNALS:
        out = adc_net(net, n)
        (r, _), = [(ref, p) for ref, p in net.nets[out] if ref.startswith("R")]
        assert net.parts[r]["value"] == "330"
        amp = next(net.at(r, p) for p in "12" if net.at(r, p) != out)
        # amplifier output: its own inverting input, and the 4.7 nF back to the first node
        assert sum(net.parts[ref]["part"] == "MCP6004" for ref, _ in net.nets[amp]) == 2
        (c, p), = [(ref, p) for ref, p in net.nets[amp] if ref.startswith("C")]
        node1 = net.at(c, "2" if p == "1" else "1")
        plus = [net.at(ref, "2" if p == "1" else "1") for ref, p in net.nets[node1] if ref.startswith("R") and net.parts[ref]["value"] == "63.4k"]
        node2 = [x for x in plus if any(net.parts[ref]["part"] == "MCP6004" for ref, _ in net.nets[x]) and net.between(x, "AGND", "C") == ["3.3n"]]
        assert net.parts[c]["value"] == "4.7n" and len(node2) == 1, (n, node1, node2)


def test_the_chain_the_supplies_and_the_reference(net):
    first, second = chain(net)
    assert net.between(net.at(first, 13), net.at(second, 9)) == ["1k"]  # SDO -> CDI: pin 9, not the "Pin 10" of Table 5
    assert net.between(net.at(first, 9), "AGND") == ["10k"]
    for u in (first, second):
        assert net.at(u, 22) == net.at(u, 21) and {net.at(u, p) for p in (14, 19, 20, 23)} == {"AGND"}
        assert net.at(u, 17) == "+5V_A" and net.at(u, 18) == "VREF"
        for pin, hub in ((15, "EXP_CONVST"), (10, "EXP_SCLK"), (12, "EXP_MOSI"), (11, "EXP_CS")):
            assert net.between(net.at(u, pin), hub) == ["330"]
    ref, = net.of("REF3440T")
    assert (net.at(ref, 4), net.at(ref, 2), net.at(ref, 6)) == ("+5V_A", "AGND", "VREF")
    # VBD only behind a switch that the 4.38 V watcher of +5V_A opens (SBAS363E p.44).
    sup, = net.of("TPS3839DBZ")
    sw, = [u for u in net.of("TPS22943") if net.at(u, 1) == net.at(first, 16)]
    assert net.at(second, 16) == net.at(sw, 1) and net.at(sw, 5) == "+3V3" and net.at(sw, 4) == net.at(sup, 2) and net.at(sup, 3) == "+5V_A"
    assert net.parts[sup]["fields"]["MPN"] == "TPS3839K50DBZR"


def test_the_two_grounds_meet_only_in_the_diodes_and_one_capacitor(net):
    gnd = [(r, p) for r, p in net.nets["GND"] if not r.startswith("#")]
    j = net.fn("hub J601")
    assert {p for r, p in gnd if r == j} == {"2", "4"} and {p for (r, p), n in net.pins.items() if r == j and n == "AGND"} == {"10", "12"}
    others = {(net.parts[r]["part"], net.parts[r]["value"]) for r, _ in gnd if r != j}
    assert others == {("BAV199", "BAV199"), ("C", "10n")}


def test_no_socket_gives_more_than_its_supply(net):
    """Section 0's table of shorted cables, and the return resistors of inputs 14 and 16."""
    f, p = net.fn("lever force"), net.fn("breath pressure")
    sens, = [u for u in net.of("TPS22943") if net.at(u, 5) == "+5V_A"]
    assert net.at(f, 1) == net.at(p, 1) == net.at(sens, 1) and net.at(sens, 4) == "+5V_A"
    assert net.between(net.at(f, 3), "AGND") == ["22"] and net.between(net.at(p, 5), "AGND") == ["4.7"]
    cell, = net.of("TPS22941")
    ldo, = net.of("LP5907MFX-2.5")
    assert net.at(cell, 5) == "+3V3" and net.at(cell, 4) == "AGND"  # ON is active low
    assert net.at(ldo, 1) == net.at(cell, 1)
    for s in ("chair cells 1 and 2", "chair cells 3 and 4"):
        assert net.at(net.fn(s), 1) == net.at(ldo, 5) and net.between(net.at(net.fn(s), 6), "AGND") == ["4.99"]
        for pin, end in ((2, "CELL_2V5"), (3, "AGND"), (4, "CELL_2V5"), (5, "AGND")):
            assert net.between(net.at(net.fn(s), pin), end) == ["10M"]
    # No supply net on the trial or the probe socket.
    for s in ("trial", "breath probe"):
        ref = net.fn(s)
        assert not {n for (r, _), n in net.pins.items() if r == ref} & {"+5V_A", "+3V3", "SENS_5V", "CELL_2V5"}


def test_neither_version_of_the_clip_is_fitted(net):
    marked = {r: d["fields"]["Version"] for r, d in net.parts.items() if "Version" in d["fields"]}
    assert set(marked.values()) == {"clip A", "clip A watch", "clip module"}
    text = SCH.read_text(encoding="utf-8")
    fitted = {}
    for block in re.split(r"\n\t\(symbol\n", text)[1:]:
        ref = re.search(r'\(property "Reference" "([^"]+)"', block)[1]
        fitted[ref] = "(dnp no)" in block
    assert {r for r in marked if fitted[r]} == set()
    assert {r for r, ok in fitted.items() if not ok} == set(marked)
    # Everything from a clip socket up to the nets it shares with the rest of the board is left off: walk there and look.
    shared = {"AGND", "+5V_A", "+3V3", net.named("PULSE_1"), net.named("CLIP_M")}
    for function, least in (("clip, version A", 20), ("clip module", 4)):
        j = net.fn(function)
        todo, seen, parts = [net.at(j, p) for (r, p) in net.pins if r == j], set(), {j}
        while todo:
            n = todo.pop()
            if n in shared or n in seen:
                continue
            seen.add(n)
            for ref, _ in net.nets[n]:
                if not ref.startswith("TP"):
                    parts.add(ref)
                    todo += [name for (r, _), name in net.pins.items() if r == ref]
        assert len(parts) >= least, (function, parts)
        assert parts <= set(marked), (function, "fitted:", parts - set(marked))


def test_version_a_has_two_resistors_in_every_limit(net):
    j = net.fn("clip, version A")
    for start, goal, want in ((net.at(j, 1), "CLIPA_REF", ["100", "100"]), ("+5V_A", "CLIPA_REF", ["150", "150"]), (net.at(j, 5), "AGND", ["100", "100"])):
        mids = [m for m in net.nets if m not in ("AGND", "+5V_A") and net.between(start, m) and net.between(m, goal)]
        assert any(sorted(net.between(start, m) + net.between(m, goal)) == want for m in mids), (start, goal, mids)
        assert not net.between(start, goal), "one resistor alone"
    assert [net.at(j, p).startswith("unconnected") for p in "24"] == [True, True]


def test_every_symbol_pin_has_its_pad(net):
    pads = {}
    for ref, d in net.parts.items():
        lib, name = d["footprint"].split(":")
        root = ROOT / "hardware" / "lib" if lib == "wl-xmultitap" else footprint_dir()
        if name not in pads:
            pads[name] = set(re.findall(r'\(pad "([^"]+)"', (root / f"{lib}.pretty" / f"{name}.kicad_mod").read_text(encoding="utf-8")))
            assert pads[name]
        assert {p for (r, p) in net.pins if r == ref} == pads[name], (ref, d["footprint"])


def test_no_inside_plug_fits_the_hubs_battery_or_ambient_header(net):
    """Same box: the hub has JST XH with 4 poles (14 V) and, from its next revision, 7."""
    xh = [d["footprint"] for d in net.parts.values() if "JST_XH" in d["footprint"]]
    poles = sorted(int(re.search(r"_1x(\d+)_", f)[1]) for f in xh)
    assert poles == [3, 5, 6, 6, 8]


def test_the_parts_drawn_are_the_parts_listed(net):
    """The design's list (tools/addon_board.py) against the drawing: the same chips, as many of each."""
    sys.path.insert(0, str(ROOT / "tools"))
    import addon_board as ab

    drawn: dict[str, int] = {}
    for d in net.parts.values():
        if d["fields"].get("Version") in (None, "clip A") and d["part"] not in ("R", "C", "TestPoint"):
            drawn[d["fields"].get("MPN", "")] = drawn.get(d["fields"].get("MPN", ""), 0) + 1
    listed = {n: q for n, q, *_ in ab.PARTS + ab.PARTS_A + ab.UNPRICED}
    for off_board in ("FCS-12-SG", "HR30-6R-6S(71)", "MPJ-T-F"):  # the ribbon's plugs and the panel sockets
        listed.pop(off_board)
    listed["ESD2CANFD24DBZRQ1"] += 1  # version A's own
    assert {k: v for k, v in drawn.items() if k and "XH-A" not in k} == listed
