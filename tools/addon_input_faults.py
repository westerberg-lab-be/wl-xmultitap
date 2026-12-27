#!/usr/bin/env python3
"""What a chair cell's and the breath probe's amplifiers read with a wire cut or shorted, or the probe's bare tip on a
grounded animal (the add-on board's design, sections 3 to 5).

ngspice, with the INA188 as its three amplifiers (the sheet's own drawing: 25 k feedback, 20 k around the last) whose
outputs stop short of the rails. TI's own model was not used, so this is SIMULATED on an idealized part, not measured: the
stop is swept over what the sheet allows (0.05 to 0.25 V), and the healthy band must stay clear of every fault at each.

    python3 tools/addon_input_faults.py
"""

from __future__ import annotations

import re
import subprocess
import tempfile
from pathlib import Path

EXC, V5, G_R, BRIDGE = 2.39, 5.06, 200.0, 1000.0  # V, V, ohm, ohm (each half of a cell)
UV_N, RATED_N = 9.7, 490.0  # the design, section 3
ZERO_MV = 0.72  # a cell's own zero, 0.3 mV/V at 2.39 V [call: cheap cells; test I measures it]
STOPS = (0.05, 0.15, 0.25)
CASES = ("healthy", "plus cut", "minus cut", "both cut", "plus to minus", "plus to supply", "plus to return", "minus to supply", "minus to return")

NOW = {"pull_p": 0.0, "pull_n": EXC, "ref": 1.0}  # what the board has: plus to AGND, minus to 2.5 V, zero at 1.0 V
BEFORE = {"pull_p": EXC, "pull_n": 0.0, "ref": 0.503}  # the first drawing


def output(case: str, newton: float, stop: float, pull_p: float, pull_n: float, ref: float, zero_mv: float = 0.0) -> float:
    """The amplifier's output in V."""
    dv = UV_N * 1e-6 * newton + zero_mv * 1e-3
    cut_p, cut_n = case in ("plus cut", "both cut"), case in ("minus cut", "both cut")
    short = {"plus to minus": "Rs p n 1", "plus to supply": "Rs p exc 1", "plus to return": "Rs p ret 1", "minus to supply": "Rs n exc 1",
             "minus to return": "Rs n ret 1"}.get(case, "")
    lim = f"{V5 / 2} + {V5 / 2 - stop}*tanh((1e4*({{}})-{V5 / 2})/{V5 / 2 - stop})"
    net = f"""* one cell
Vexc exc 0 {EXC}
Vret ret 0 0.119
Ep ep 0 vol='0.5*(v(exc)+v(ret))+{dv / 2}'
En en 0 vol='0.5*(v(exc)+v(ret))-{dv / 2}'
Rp ep p {1e12 if cut_p else BRIDGE / 2}
Rn en n {1e12 if cut_n else BRIDGE / 2}
Rpp p 0p 10meg
Vpp 0p 0 {pull_p}
Rpn n 0n 10meg
Vpn 0n 0 {pull_n}
{short}
R1 p ip 1k
R2 n in 1k
Rf1 o1 g1 25k
Rf2 o2 g2 25k
Rg g1 g2 {G_R}
B1 o1 0 V={lim.format('v(in)-v(g1)')}
B2 o2 0 V={lim.format('v(ip)-v(g2)')}
R3 o1 m 20k
R4 m out 20k
R5 o2 q 20k
R6 q r 20k
Vr r 0 {ref}
B3 out 0 V={lim.format('v(q)-v(m)')}
.control
option reltol=1e-5 gmin=1e-15 itl1=2000
op
print v(out)
.endc
.end
"""
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "a.cir"
        f.write_text(net)
        text = subprocess.run(["ngspice", "-b", str(f)], capture_output=True, text=True).stdout
    m = re.search(r"v\(out\) = ([-+\d.e]+)", text)
    assert m, text[-600:]
    return float(m[1])


# The breath probe: 30 M from +5V_A to its plus wire, 20 M from its minus wire to AGND, 200 k in series in each, gain 501.
UP, DOWN, SERIES, G_PROBE, MID = 30e6, 20e6, 200e3, 100.0, 2.048
PROBE_CASES = ("healthy", "plus cut", "minus cut", "both cut", "unplugged")


def probe(case: str, uv: float, stop: float, tip: float = 1e15) -> tuple[float, float]:
    """(the amplifier's output, the wires' level at its gain pin) in V, with `uv` from the junction and `tip` ohm from it to
    the hub's ground, as through an animal."""
    cut_p, cut_n = case in ("plus cut", "both cut", "unplugged"), case in ("minus cut", "both cut", "unplugged")
    lim = f"{V5 / 2} + {V5 / 2 - stop}*tanh((1e4*({{}})-{V5 / 2})/{V5 / 2 - stop})"
    net = f"""* the probe
Rt tip 0 {tip}
Et jp tip vol='{uv * 1e-6}'
Rjp jp p {1e13 if cut_p else 20}
Rjn tip n {1e13 if cut_n else 20}
Vcc cc 0 {V5}
Ru cc p {UP}
Rd n 0 {DOWN}
R1 p ip {SERIES}
R2 n in {SERIES}
Rf1 o1 g1 25k
Rf2 o2 g2 25k
Rg g1 g2 {G_PROBE}
B1 o1 0 V={lim.format('v(in)-v(g1)')}
B2 o2 0 V={lim.format('v(ip)-v(g2)')}
R3 o1 m 20k
R4 m out 20k
R5 o2 q 20k
R6 q r 20k
Vr r 0 {MID}
B3 out 0 V={lim.format('v(q)-v(m)')}
.control
option reltol=1e-5 gmin=1e-16 itl1=2000
op
print v(out) v(g1)
.endc
.end
"""
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "p.cir"
        f.write_text(net)
        text = subprocess.run(["ngspice", "-b", str(f)], capture_output=True, text=True).stdout
    got = [float(x) for x in re.findall(r"v\((?:out|g1)\) = ([-+\d.e]+)", text)]
    assert len(got) == 2, text[-600:]
    return got[0], got[1]


def probe_current_ua() -> dict[str, float]:
    """The greatest direct current in uA from the probe's bare tip into a grounded animal: in use, with one part failed or one
    bridge of solder, and with a fault that shows nowhere before a second one. ARITH, +5V_A at its highest, 5.27 V."""
    v, high, half = 5.27, 13.95, SERIES / 2
    return {
        "in use": v / UP * 1e6, "one 10 M resistor shorted": v / (UP - 10e6) * 1e6, "two 10 M resistors bridged": v / (UP - 20e6) * 1e6,
        "+5V_A's regulator failed, 13.95 V": high / UP * 1e6, "the amplifier, one input at its supply": v / SERIES * 1e6,
        "the amplifier, both inputs": 2 * v / SERIES * 1e6, "+5V_A bridged past one 100 k": v / half * 1e6,
        "one 100 k shorted in each wire, then the amplifier": 2 * v / half * 1e6,
        "the regulator failed, then the amplifier": 2 * high / SERIES * 1e6,
        "both of these": 2 * high / half * 1e6,
    }


def band(stop: float, **how) -> tuple[float, float]:
    """The healthy band: a cell from its worst zero, unloaded, to its rated load."""
    return output("healthy", 0, stop, zero_mv=-ZERO_MV, **how), output("healthy", RATED_N, stop, zero_mv=ZERO_MV, **how)


def main() -> None:
    for name, how in (("as first drawn", BEFORE), ("now", NOW)):
        print(name)
        for stop in STOPS:
            lo, hi = band(stop, **how)
            print(f"  outputs stop {stop:.2f} V from the rails: healthy {lo:.2f} to {hi:.2f} V; "
                  + "; ".join(f"{c} {output(c, 100, stop, **how):.2f}" for c in CASES[1:]))
    print("breath probe")
    for stop in STOPS:
        print(f"  {stop:.2f} V: " + "; ".join("{} {:.2f} (level {:.2f})".format(c, *probe(c, 0, stop)) for c in PROBE_CASES))
        print("    tip to ground through " + "; ".join("{:g} ohm {:.2f} (level {:.2f})".format(t, *probe("healthy", 1000, stop, t)) for t in (1e3, 1e6, 1e7, 1e8, 1e9)))
    print("  into a grounded animal, uA: " + "; ".join(f"{k} {v:.2f}" for k, v in probe_current_ua().items()))


if __name__ == "__main__":
    main()
