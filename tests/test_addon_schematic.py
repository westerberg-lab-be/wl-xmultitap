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

import addon_pcb  # noqa: E402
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
    stop = {"AGND", "GND", "+5V_A", "+3V3", "CELL_2V5", "CELL_EXC", "SENS_5V", "V2R0", "V0R5", "VREF1", "VREF2"}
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
        assert net.at(u, 17) == "+5V_A"
        for pin, hub in ((15, "EXP_CONVST"), (10, "EXP_SCLK"), (12, "EXP_MOSI"), (11, "EXP_CS")):
            assert net.between(net.at(u, pin), hub) == ["330"]
    # A reference of its own for each: 10 uF is required at REF+, and one REF3440 takes 10 at most.
    refs = net.of("REF3440T")
    assert [net.at(first, 18), net.at(second, 18)] == ["VREF1", "VREF2"] == sorted(net.at(r, 6) for r in refs)
    assert {(net.at(r, 4), net.at(r, 2)) for r in refs} == {("+5V_A", "AGND")}
    # VBD only behind a switch that the 4.38 V watcher of +5V_A opens (SBAS363E p.44).
    sup, = net.of("TPS3839DBZ")
    sw, = [u for u in net.of("TPS22943") if net.at(u, 1) == net.at(first, 16)]
    assert net.at(second, 16) == net.at(sw, 1) and net.at(sw, 5) == "+3V3" and net.at(sw, 4) == net.at(sup, 2) and net.at(sup, 3) == "+5V_A"
    assert net.parts[sup]["fields"]["MPN"] == "TPS3839K50DBZR"


def test_the_two_grounds_meet_only_in_the_diodes_and_one_capacitor(net):
    gnd = [(r, p) for r, p in net.nets["GND"] if not r.startswith("#")]
    j = net.fn("hub J601")
    assert {p for r, p in gnd if r == j} == {"2", "4"} and {p for (r, p), n in net.pins.items() if r == j and n == "AGND"} == {"10", "12"}
    others = {(net.parts[r]["part"], net.parts[r]["value"]) for r, _ in gnd if r != j and not r.startswith("TP")}
    assert others == {("BAV199", "BAV199"), ("C", "10n")}


def test_no_socket_gives_more_than_its_supply(net):
    """Section 0's table of shorted cables, and the return resistors of inputs 14 and 16."""
    f, p = net.fn("lever force"), net.fn("breath pressure")
    sens, = [u for u in net.of("TPS22941") if net.at(u, 5) == "+5V_A"]
    assert net.at(f, 1) == net.at(p, 1) == "SENS_5V" and net.between(net.at(sens, 1), "SENS_5V") == ["10"] and net.at(sens, 4) == "AGND"  # ON is active low
    # Force's return goes through pressure's: 22.1 ohm for force, 4.7 for pressure, summed at input 14.
    assert net.between(net.at(f, 3), net.at(p, 5)) == ["17.4"] and net.between(net.at(p, 5), "AGND") == ["4.7"]
    assert not net.between(net.at(f, 3), "AGND") and net.between(net.at(f, 3), adc_net(net, 14)) == ["100"]
    cell, = [u for u in net.of("TPS22941") if u != sens]
    ldo, = net.of("TPS7A4901")
    assert net.at(cell, 5) == "+3V3" and net.at(cell, 4) == "AGND"  # ON is active low
    assert net.at(ldo, 8) == net.at(ldo, 5) == net.at(cell, 1)
    # 36 V at its input (SBVS121E p.5) keeps the pack's voltage off the cells, and so off the animal, when the hub's converter fails.
    a, b = net.between(net.at(ldo, 1), net.at(ldo, 2)), net.between(net.at(ldo, 2), "AGND")
    assert (a, b) == (["11k"], ["10k"]) and 2.45 < 1.176 * 2.1 and 1.212 * 2.1 < 2.56  # its reference's limits (p.6)
    for s in ("chair cells 1 and 2", "chair cells 3 and 4"):
        assert net.at(net.fn(s), 1) == "CELL_EXC" and net.between("CELL_EXC", net.at(ldo, 1)) == ["4.7"] and net.between(net.at(net.fn(s), 6), "AGND") == ["4.99"]
        # Plus wires to AGND, minus wires to the sockets' 2.5 V (tools/addon_input_faults.py says why not the other way).
        for pin, end, other in ((2, "AGND", "CELL_EXC"), (3, "CELL_EXC", "AGND"), (4, "AGND", "CELL_EXC"), (5, "CELL_EXC", "AGND")):
            assert net.between(net.at(net.fn(s), pin), end) == ["10M"] and not net.between(net.at(net.fn(s), pin), other)
    # No supply net on the trial or the probe socket.
    for s in ("trial", "breath probe"):
        ref = net.fn(s)
        assert not {n for (r, _), n in net.pins.items() if r == ref} & {"+5V_A", "+3V3", "SENS_5V", "CELL_2V5", "CELL_EXC"}


def test_neither_version_of_the_clip_is_fitted(net):
    marked = {r: d["fields"]["Version"] for r, d in net.parts.items() if "Version" in d["fields"]}
    assert set(marked.values()) == {"clip A", "clip A watch", "clip module", "if hum"}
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


# Every pin of every fitted chip but the converters' inputs and the amplifiers' signals (tested above by their paths),
# by the number in its maker's sheet. "-" is a pin left open.
CHIP_PINS = {
    "TPS3839DBZ": [{1: "AGND", 2: "A5_GOOD", 3: "+5V_A"}],  # SBVS193D
    "TPS22943": [{1: "ADC_VBD", 2: "AGND", 3: "-", 4: "A5_GOOD", 5: "+3V3"}],
    "TPS22941": [{1: "SENS_SW", 2: "AGND", 3: "-", 4: "AGND", 5: "+5V_A"}, {1: "CELL_3V3", 2: "AGND", 3: "-", 4: "AGND", 5: "+3V3"}],  # SLVS832D
    "TPS7A4901": [{1: "CELL_2V5", 2: "CELL_FB", 3: "-", 4: "AGND", 5: "CELL_3V3", 6: "CELL_NR", 7: "-", 8: "CELL_3V3", 9: "AGND"}],
    "REF3440T": [{1: "-", 2: "AGND", 3: "-", 4: "+5V_A", 5: "-", 6: "VREF1"}, {1: "-", 2: "AGND", 3: "-", 4: "+5V_A", 5: "-", 6: "VREF2"}],  # SBAS804G, Figure 5-2
    "ADS8332": [{8: "ADC_RESET_N", 10: "ADC_SCLK", 11: "ADC_CS", 12: "ADC_MOSI", 14: "AGND", 15: "ADC_CONVST", 16: "ADC_VBD",
                 17: "+5V_A", 18: ref, 19: "AGND", 20: "AGND", 23: "AGND"} for ref in ("VREF1", "VREF2")],
    "INA188": 4 * [{4: "AGND", 5: "V1R0", 7: "+5V_A"}] + [{4: "AGND", 5: "V2R0", 7: "+5V_A"}],  # SBOS632 p.3
    "MCP6004": 3 * [{4: "+5V_A", 11: "AGND"}],  # DS20001733L Table 3-1
}


def test_every_chip_pin_is_where_its_sheet_and_the_design_put_it(net):
    for part, want in CHIP_PINS.items():
        got = []
        for ref in net.of(part):
            got.append({p: "-" if net.at(ref, p).startswith("unconnected-") else net.at(ref, p) for p in want[0]})
        key = lambda d: sorted((p, n) for p, n in d.items())  # noqa: E731
        assert sorted(got, key=key) == sorted(want, key=key), part


def test_each_cell_and_the_probe_have_their_own_amplifier_the_right_way_round(net):
    """Socket contact -> series resistor -> the INA188's pin 3 (plus) or 2 (minus); the gain resistor; the clamps."""
    amps = {}
    for function, plus, minus, series, gain in (("chair cells 1 and 2", 2, 3, "1k", "200"), ("chair cells 1 and 2", 4, 5, "1k", "200"),
                                                ("chair cells 3 and 4", 2, 3, "1k", "200"), ("chair cells 3 and 4", 4, 5, "1k", "200"),
                                                ("breath probe", 1, 2, "100k 100k", "100")):
        j = net.fn(function)
        hits = [u for u in net.of("INA188") if through(net, net.at(j, plus), net.at(u, 3)) == series.split()
                and through(net, net.at(j, minus), net.at(u, 2)) == series.split()]
        assert len(hits) == 1, (function, plus, minus, hits)
        u, = hits
        amps[u] = function
        assert net.between(net.at(u, 1), net.at(u, 8)) == [gain]
        probe = function == "breath probe"
        assert net.between(net.at(u, 3), net.at(u, 2), "C") == (["100p"] if probe else ["10n"])
        for pin in (2, 3):
            if not probe:
                clamped(net, net.at(u, pin))
    assert len(amps) == 5
    j = net.fn("breath probe")
    assert net.at(j, 3) == "PROBE_SH"


def clamped(net, name: str) -> None:
    """One BAV199: its joint on the net, anode on AGND, cathode on +5V_A."""
    d, = [r for r, p in net.nets[name] if net.parts[r]["part"] == "BAV199" and p == "3"]
    assert (net.at(d, 1), net.at(d, 2)) == ("AGND", "+5V_A"), d


def through(net, a: str, b: str) -> list[str]:
    """The resistors from net `a` to net `b`: one, or two in line over a net that nothing else but a third such pair shares."""
    one = net.between(a, b)
    if one:
        return one
    for n in net.nets:
        if n not in (a, b) and len(net.nets[n]) == 2 and net.between(a, n) and net.between(n, b):
            return net.between(a, n) + net.between(n, b)
    return []


def test_the_breath_probe_can_send_little_into_an_animal_and_tells_a_touching_tip(net):
    """Everything on the probe's two wires: 30 M to the supply, 20 M to AGND, 200 k to the amplifier, a suppressor to AGND and
    a capacitor that is not fitted. Nothing else, so that no other part can feed them."""
    j = net.fn("breath probe")
    plus, minus = net.at(j, 1), net.at(j, 2)

    def far(n: str, rail: str) -> list[str]:
        """Every resistor in line from `n` to `rail`, over nets of two pins."""
        for r, p in sorted(net.nets[n]):
            if net.parts[r]["part"] != "R":
                continue
            line, here, last = [net.parts[r]["value"]], net.at(r, 3 - int(p)), r
            while here != rail and len(net.nets[here]) == 2:
                last, q = next((x, y) for x, y in net.nets[here] if x != last)
                line, here = line + [net.parts[last]["value"]], net.at(last, 3 - int(q))
            if here == rail:
                return line
        return []

    assert far(plus, "+5V_A") == ["10M"] * 3 and far(minus, "AGND") == ["10M"] * 2
    shield = net.at(j, 3)  # through as much as a wire: nothing on the socket is the hub's ground itself
    assert far(shield, "AGND") == ["100k"] * 2 and {net.parts[r]["part"] for r, _ in net.nets[shield]} <= {"R", "ESD2CANFD24", net.parts[j]["part"]}
    for w in (plus, minus):
        others = {net.parts[r]["part"] for r, _ in net.nets[w]} - {"R", "TestPoint", "ESD2CANFD24", net.parts[j]["part"]}
        assert others <= {"C"} and sum(net.parts[r]["part"] == "R" for r, _ in net.nets[w]) == 2
        for r, _ in net.nets[w]:
            if net.parts[r]["part"] == "C":
                assert net.parts[r]["fields"]["Version"] == "if hum"
    level, = [u for u in net.of("MCP6001")]
    amp, = [u for u in net.of("INA188") if through(net, plus, net.at(u, 3))]
    assert net.between(net.at(amp, 1), net.at(level, 3)) == net.between(net.at(amp, 8), net.at(level, 3)) == ["200k"]  # both, or hum leaks in
    assert net.at(level, 1) == net.at(level, 4)
    assert net.between(net.at(level, 1), adc_net(net, 4)) == ["330"]
    assert (net.at(level, 5), net.at(level, 2)) == ("+5V_A", "AGND")  # DS20001733L Table 3-1, SOT-23-5


def test_a_touching_tip_and_a_cut_lead_leave_the_level_band():
    """The probe's faults, simulated: input 4's valid band is the design's section 4."""
    if shutil.which("ngspice") is None:
        pytest.skip("ngspice not found")
    sys.path.insert(0, str(ROOT / "tools"))
    import addon_input_faults as cf

    low, high = 0.365 * cf.V5, 0.445 * cf.V5  # the ratio to +5V_A, at the voltage simulated
    for stop in (cf.STOPS[0], cf.STOPS[-1]):
        for uv in (-1000, 0, 1000):
            out, level = cf.probe("healthy", uv, stop)
            assert low < level < high and 0.5 < out < 4.5
            for tip in (1e3, 1e5, 1e6, 1e7):
                assert cf.probe("healthy", uv, stop, tip)[1] < low - 0.5
        for case in cf.PROBE_CASES[1:]:
            assert cf.probe(case, 0, stop)[1] > high + 0.1, case
    # The control: the amplifier's own output does not tell a touching tip.
    assert 0.5 < cf.probe("healthy", 0, cf.STOPS[-1], 1e3)[0] < 4.5
    assert cf.probe_current_ua()["in use"] < 0.2


def test_the_dividers_and_the_reference_voltages(net):
    for function, pin in (("lever force", 2), ("breath pressure", 3), ("trial", 1), ("trial", 7)):
        sig = net.at(net.fn(function), pin)
        node, = [n for n in net.nets if net.between(sig, n) == ["78.7k"]]
        assert net.between(node, "AGND") == ["316k"], function
        clamped(net, node)
    two = adc_net(net, 2)
    assert net.between("SENS_5V", two) == ["1k"] and net.between(two, "AGND") == ["3.01k"] and net.between(two, "AGND", "C") == ["1u"]
    assert 4.096 * (1 + 3.01) / 3.01 > 5.27 * 1.02  # +5V_A at its highest (5.06 V, 2.5 % and its divider's 1 %) is still inside
    assert net.between(adc_net(net, 3), "CELL_EXC") == ["1k"] and net.between(adc_net(net, 16), net.at(net.fn("chair cells 1 and 2"), 6)) == ["100"]
    for n in (3, 14, 16):
        assert net.between(adc_net(net, n), "AGND", "C") == ["1u"]
    for name, low, volts in (("V2R0", "10k", 2.048), ("V1R0", "3.24k", 1.002)):
        buf, = [u for u in net.of("MCP6004") for a, b, o in ((3, 2, 1), (5, 6, 7), (10, 9, 8), (12, 13, 14))
                if net.at(u, o) == name and net.at(u, b) == name]
        node, = [net.at(buf, a) for a, b, o in ((3, 2, 1), (5, 6, 7), (10, 9, 8), (12, 13, 14)) if net.at(buf, o) == name]
        assert net.between(node, "VREF1") == ["10k"] and net.between(node, "AGND") == [low]
        k = float(low[:-1])
        assert abs(4.096 * k / (10 + k) - volts) < 0.002


def test_no_input_floats_and_every_supply_has_its_capacitors(net):
    first, second = chain(net)
    for name, rail, ohm in (("ADC_CS", "ADC_VBD", "10k"), ("ADC_CONVST", "ADC_VBD", "10k"), ("ADC_RESET_N", "ADC_VBD", "10k"), ("ADC_SCLK", "AGND", "100k"),
                            ("ADC_MOSI", "AGND", "100k"), ("A5_GOOD", "AGND", "100k"), (net.at(second, 9), "AGND", "100k"),
                            (net.at(second, 13), "AGND", "100k")):
        assert net.between(name, rail) == [ohm], name
    assert net.between(net.at(second, 13), "EXP_MISO") == ["33"]
    caps = {n: net.between(n, "AGND", "C") for n in ("+5V_A", "ADC_VBD", "VREF1", "VREF2", "SENS_SW", "SENS_5V", "CELL_3V3", "CELL_2V5", "+3V3")}
    assert net.between("ADC_VBD", "AGND") == ["2.2k"] and caps["ADC_VBD"] == ["100n", "100n", "1u", "1u"]
    assert caps["VREF1"] == caps["VREF2"] == ["100n", "100n", "10u"]  # SBAS363E 9.4.1; SBAS804G 9.2.2.1
    assert caps["+5V_A"].count("10u") == 3 and caps["+5V_A"].count("100n") == 1 + 2 + 2 + 5 + 3 + 1  # watcher, references, converters, INA188, MCP6004, MCP6001
    assert caps["SENS_SW"] == ["1u"] and caps["SENS_5V"] == [] and caps["CELL_3V3"] == caps["CELL_2V5"] == ["1u"] * 4  # the TPS7A4901: 2.2 to 10 uF on each side (SBVS121E p.5), 3.06 left of four


def test_a_shorted_cable_overheats_no_resistor(net):
    """80 mA is the most a TPS22943 lets through, for good (SLVS832D p.6); an 0603 takes 0.1 W, a 1206 0.25."""
    for r, d in net.parts.items():
        if d["value"] in ("17.4", "4.7", "110") and r.startswith("R") and "CELL_EXC" not in (net.at(r, 1), net.at(r, 2)):
            assert d["footprint"].endswith("R_1206_3216Metric") and d["fields"]["MPN"].startswith("RC1206FR"), r
    assert 0.080 ** 2 * 4.7 < 0.1 / 2  # the one before the cells' sockets, an 0603
    assert 0.080 ** 2 * 17.4 < 0.25 / 2 and 5.27 ** 2 / 110 < 0.2525


@pytest.mark.skipif(shutil.which("ngspice") is None, reason="ngspice not found")
def test_a_cut_or_shorted_cell_wire_never_reads_as_a_load(net):
    sys.path.insert(0, str(ROOT / "tools"))
    import addon_input_faults as cf

    low, high = 0.5, 2.75  # the design's limits for a cell's amplifier, V
    for stop in (cf.STOPS[0], cf.STOPS[-1]):
        a, b = cf.band(stop, **cf.NOW)
        assert low < a - 0.2 and b + 0.2 < high
        for case in cf.CASES[1:]:
            v = cf.output(case, 100, stop, **cf.NOW)
            assert (not low < v < high) or case == "plus to minus", (case, v)
    # The control: the circuit first drawn hid a cut minus wire.
    assert low < cf.output("minus cut", 100, cf.STOPS[-1], **cf.BEFORE) < 2.9  # the limit then


OUTPUTS = {"MCP6004": (1, 7, 8, 14), "MCP6001": (1,), "INA188": (1, 6, 8), "TLV3012": (1, 5), "REF3440T": (6,), "ADS8332": (13, 21, 22),
           "TPS22943": (1,), "TPS22941": (1,), "TPS7A4901": (1,), "TPS3839DBZ": (2,)}


def test_a_lead_near_the_animal_may_only_stand_beside_harmless_nets(net):
    """What the 3 mm rule lets near a lead (addon_pcb.LEADS): no supply, no chip's output, and no amplifier's input pin past both of
    a wire's resistors. The far end of the lead's own single resistor is the exception: a bridge there shorts only that one."""
    supplies = {"HUB_5V", "HUB_3V3", "+5V_A", "+3V3", "SENS_SW", "SENS_5V", "CELL_3V3", "CELL_2V5", "CELL_EXC", "ADC_VBD", "VREF1", "VREF2", "V1R0", "V2R0", "CLIPA_FEED", "MOD_5V"}
    driven = {net.at(u, pin) for part, pins in OUTPUTS.items() for u in net.of(part) for pin in pins}
    inputs = {net.at(u, pin) for u in net.of("INA188") for pin in (2, 3)}
    middles = {"PROBE_PM", "PROBE_NM", "PROBE_SM", "CLIPA_LEAD", "CLIPA_BACK", "CLIPA_MID"}
    on_socket = {net.at(net.fn("breath probe"), p) for p in (1, 2, 3)} | {net.at(net.fn("clip, version A"), p) for p in (1, 3, 5)}
    assert set(addon_pcb.LEADS) == on_socket | middles
    for lead, near in addon_pcb.LEADS.items():
        for other in near:
            assert other in net.nets, (lead, other)
            assert other not in supplies | driven, (lead, other)
            assert lead in middles or other not in inputs, (lead, other)
    # Where a bridge would skip a whole limit, or hide: the clip's reference beside the middle only, the pulse beside the supply only.
    assert {k for k, near in addon_pcb.LEADS.items() if "CLIPA_REF" in near} == {"CLIPA_LEAD"}
    assert {k for k, near in addon_pcb.LEADS.items() if "PULSE_1" in near} == {"CLIPA_VP", "CLIPA_LEAD", "CLIPA_MID"}


def lowest(ohm, farad, henry, wire, volts=2.5, dt=2e-9):
    """How far a supply's capacitors swing below ground when the wire they feed is shorted; steps of 2 ns."""
    v, i, least = volts, 0.0, volts
    for _ in range(round(4e-5 / dt)):
        i += dt * (v - i * (ohm + wire)) / henry
        v -= dt * i / farad
        least = min(least, v)
    return least


def test_a_cell_cable_shorted_to_its_shield_leaves_the_regulator_above_its_limit(net):
    """The capacitors' charge swings through the cable's inductance: -0.3 V is the TPS7A4901's least at its output (SBVS121E p.5)."""
    ohm = float(net.between("CELL_2V5", "CELL_EXC")[0])
    corners = [(c, h, w) for c in (0.7e-6, 2.2e-6, 4.4e-6) for h in (0.3e-6, 3e-6, 6e-6) for w in (0.05, 0.2)]
    assert min(lowest(ohm, *c) for c in corners) > -0.1
    assert min(lowest(0.0, *c) for c in corners) < -1.5  # the control: as the board stood before its review
    # The step is fine enough (another board's check passed wrongly on a coarse one, 2026-12-28): half of it moves nothing by 5 mV.
    assert all(abs(lowest(o, 0.7e-6, h, 0.05) - lowest(o, 0.7e-6, h, 0.05, dt=1e-9)) < 5e-3 for o in (0.0, ohm) for h in (0.3e-6, 6e-6))
    # No capacitor on the sockets' side, where nothing would damp it; the same for force and pressure, behind their 10 ohm.
    assert not net.between("CELL_EXC", "AGND", "C") and not net.between("SENS_5V", "AGND", "C")
    assert min(lowest(10.0, *c, volts=5.06) for c in ((0.35e-6, 6e-6, 0.05), (1.1e-6, 6e-6, 0.05), (0.35e-6, 0.3e-6, 0.05))) > -0.1


def test_a_shorted_ribbon_leaves_this_boards_supplies_above_ground(net):
    """1 ohm between the header and everything this board has on each supply: no part of it hangs on the ribbon's side."""
    j = net.fn("hub J601")
    for pin, hub, rail in ((9, "HUB_5V", "+5V_A"), (8, "HUB_3V3", "+3V3")):
        assert net.at(j, pin) == hub and net.between(hub, rail) == ["1"]
        r, = [r for r, _ in net.nets[hub] if not r.startswith("#") and r != j]
        assert net.parts[r]["footprint"].endswith("R_1206_3216Metric")
        assert net.parts[r]["fields"]["MPN"] == "CRCW12061R00FKEAHP"  # 0.75 W: the hub's regulator can put 0.74 into it, shorted
        # The ribbon's 0.3 m at 1 uH/m [call], and twice that, with 80 % of the capacitors' value: they give -0.3 V a wide berth.
        farad = 0.8 * sum({"100n": 0.1e-6, "1u": 1e-6, "10u": 10e-6}[net.parts[c]["value"]] for c, _ in net.nets[rail] if c[0] == "C")
        assert farad > 1.5e-6 and min(lowest(1.0, farad, h, 0.02, volts=v) for h in (0.3e-6, 0.6e-6) for v in (3.35, 5.06)) > -0.05, (rail, farad)


def test_every_supply_capacitor_is_soft_ended(net):
    """The lab's standard for new boards (2026-12-27): a cracked capacitor on a supply must not become a heater. Every other
    capacitor stands behind a resistor."""
    soft = {"100n": "C0603X104K5RACTU", "1u": "GCJ188R71E105KA01D", "10u": "12105C106K4Z2A"}
    seen = 0
    for ref, d in net.parts.items():
        if d["part"] != "C":
            continue
        nets = {net.at(ref, 1), net.at(ref, 2)}
        if d["value"] in soft:
            seen += 1
            assert d["fields"]["MPN"] == soft[d["value"]] and d["fields"]["Termination"].startswith("soft"), ref
            assert d["footprint"].endswith("1210_3225Metric" if d["value"] == "10u" else "0603_1608Metric"), ref
        elif nets == {"CELL_2V5", "CELL_FB"}:  # cracked, it makes the regulator give its 1.2 V and no more, behind 10 k: input 3 shows it
            assert net.between("CELL_FB", "AGND") == ["10k"]
        else:
            assert not nets & {"+5V_A", "+3V3", "ADC_VBD", "VREF1", "VREF2", "SENS_SW", "SENS_5V", "CELL_3V3", "CELL_2V5"}, (ref, nets)
    assert seen > 30


def test_nothing_feeds_a_converter_that_has_no_supply(net):
    """With +3V3 up and +5V_A not, an input may lie at up to 3.3 V: 10 mA at most into the chip, so 330 ohm or more on the way
    from every net that does not come from +5V_A. The rest are amplifiers and dividers behind +5V_A itself."""
    behind_5v = {"SENS_5V"} | {net.at(u, o) for u in net.of("MCP6004") for o in (1, 7, 8, 14)} | {net.at(u, 1) for u in net.of("MCP6001")}
    ohm = {"330": 330, "1k": 1e3, "3.01k": 3010, "100": 100, "100k": 1e5, "10M": 1e7, "10k": 1e4}
    checked = 0
    for n in range(1, 17):
        node = adc_net(net, n)
        for ref, p in net.nets[node]:
            if net.parts[ref]["part"] != "R" or "Version" in net.parts[ref]["fields"]:
                continue
            other = net.at(ref, 3 - int(p))
            if other in behind_5v or other in ("AGND", "FORCE_RTN", "CELL_RTN"):  # the returns stand 5 to 22 ohm from AGND
                continue
            checked += 1
            assert ohm[net.parts[ref]["value"]] >= 330, (n, other, net.parts[ref]["value"])
    assert checked == 1  # the cells' 2.5 V
