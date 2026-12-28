"""How far a supply that leaves the board swings below ground when its lead is shorted dead (docs/hardware/parts.md, "A supply lead shorted dead").

    python3 hardware/gen/lead_shorts.py [--all]

For each lead: the chip's pin (0.2 nF behind 0.5 nH and 50 mohm), the capacitors at what is left of them, the resistor, the lead with the greatest inductance taken [call]
and with twice that, and a short that closes in 1 ns. ngspice, no chip's own diode. The lowest voltage at the pin is printed against LEAST, what the chips bear. `--all`
goes through the shorter leads too. Typed in, not read from the boards: the figures below; tests/test_lead_shorts.py holds the resistors against the schematic.
"""

from __future__ import annotations

import re
import subprocess
import sys
import tempfile
from pathlib import Path

LEAST = -0.3  # V: TPS7A49 OUT, TLV702, TPS2553 and HDC3120 all say -0.3 (parts.md)
COPPER = (0.7, 2.0)  # times the board's own inductance as drawn [call]

# lead: V; the near capacitor (F left, ESR, its copper's H), the far one behind H; feeds while it is shorted, A; the resistor; the lead's H, longest last
RAILS = {
    "+5V_A": (4.97, (4e-6, 0.003, 1e-9), (4e-6, 8e-9), (0, 0.5), 1.0, (2e-8, 1e-7, 1e-6), 4e-9),
    "+3V3": (3.3, (0.7e-6, 0.003, 1.5e-9), (6e-6, 5e-9), (0, 0.86), 1.0, (2e-8, 1e-7, 1e-6), 4e-9),
    "BOOTH_5V": (5.0, (6.1e-6, 0.003, 0.75e-9), None, (0, 0.031), 3.3, (3e-7, 3e-6, 8e-6), 6e-9),
    "AMB_5V": (5.1, (13.3e-6, 0.008, 1.3e-9), (0.07e-6, 4.7e-9), (0, 0.15), 2.2, (3e-7, 3e-6, 8e-6), 2.5e-9),
    "HDC_VDD": (3.3, (0.7e-6, 0.010, 2.5e-9), None, (0,), 10.0, (3e-7, 3e-6, 8e-6), 15e-9),
}

# What the capacitor at each of the last three rails keeps at worst (tolerance, temperature, voltage; parts.md, "What the capacitors keep"),
# by its part number. A part that isn't here, or keeps less than RAILS takes, doesn't go in: tests/test_lead_shorts.py.
KEPT = {"BOOTH_5V": {"GRM31CR71E106KA12L": 6.1e-6}, "AMB_5V": {"C1210X226K8RACTU": 13.3e-6}, "HDC_VDD": {"GCJ188R71E105KA01D": 0.76e-6}}


def _cap(name: str, node: str, farad: float, esr: float, volts: float) -> str:
    return (f"C{name} {node} {name}1 {farad} IC={volts}\nR{name} {name}1 {name}2 {esr}\nL{name} {name}2 0 0.9n IC=0\n"
            f"Rd{name} {name}2 0 50\n")


def netlist(rail: str, lead: float, copper: float, feed: float, ohm: float | None = None, near: float | None = None) -> str:
    volts, (farad, esr, own), far, _, series, _, way = RAILS[rail]
    farad, series = near or farad, ohm if ohm is not None else series
    n = f"Lpin a up 0.5n IC=0\nRpin up u 0.05\nCpin u 0 0.2n IC={volts}\nL1 a a1 {own * copper} IC=0\n" + _cap("n", "a1", farad, esr, volts)
    n += f"Ifeed 0 a {feed}\nRfeed a 0 100k\n"
    if far:
        n += f"L2 a b {far[1] * copper} IC=0\nR2 a b 20\n" + _cap("f", "b", far[0], 0.01, volts)
    n += f"Lw a r {way * copper} IC=0\nRw a r 100\nRs r p {series}\nCp p 0 5p IC={volts}\nRp p 0 100k\n"
    n += f"Llead p k {lead} IC=0\nRlead k k2 0.05\nVs s 0 PWL(0 1u 1n 1u 2n 200)\nBs k2 0 I=V(k2)*V(s)\n"
    return ("a lead shorted\n" + n + ".options method=gear reltol=2e-4 abstol=1e-9 vntol=1e-6\n.tran 2n 80u 0 2n uic\n"
            ".measure tran low min v(u)\n.end\n")


def lowest(rail: str, lead: float, **k) -> float:
    """The lowest voltage at the chip, over the copper and the feeds."""
    out = []
    with tempfile.TemporaryDirectory() as d:
        for copper in COPPER:
            for feed in RAILS[rail][3]:
                f = Path(d) / "x.cir"
                f.write_text(netlist(rail, lead, copper, feed, **k))
                r = subprocess.run(["ngspice", "-b", str(f)], capture_output=True, text=True, timeout=120)
                m = re.search(r"^low\s*=\s*([-+0-9.eE]+)", r.stdout + r.stderr, re.M)
                if not m:
                    raise RuntimeError(f"{rail}: ngspice gave no result\n{(r.stdout + r.stderr)[-500:]}")
                out.append(float(m[1]))
    return min(out)


def main(argv: list[str]) -> int:
    bad = 0
    for rail, row in RAILS.items():
        leads = [*row[5], 2 * row[5][-1]] if "--all" in argv else [row[5][-1], 2 * row[5][-1]]
        got = [lowest(rail, x) for x in leads]
        bad += min(got) < LEAST
        print(f"{rail:9} " + "; ".join(f"{x * 1e6:g} uH {v:+.2f} V" for x, v in zip(leads, got)))
    print("every pin over -0.3 V" if not bad else f"{bad} under -0.3 V")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
