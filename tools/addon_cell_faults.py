#!/usr/bin/env python3
"""What a chair cell's amplifier reads with a wire cut or shorted (the add-on board's design, sections 3 and 4).

ngspice, with the INA188 as its three amplifiers (the sheet's own drawing: 25 k feedback, 20 k around the last) whose
outputs stop short of the rails. TI's own model was not used, so this is SIMULATED on an idealized part, not measured: the
stop is swept over what the sheet allows (0.05 to 0.25 V), and the healthy band must stay clear of every fault at each.

    python3 tools/addon_cell_faults.py
"""

from __future__ import annotations

import re
import subprocess
import tempfile
from pathlib import Path

EXC, V5, G_R, BRIDGE = 2.5, 5.06, 200.0, 1000.0  # V, V, ohm, ohm (each half of a cell)
UV_N, RATED_N = 10.2, 490.0  # the design, section 3
ZERO_MV = 0.75  # a cell's own zero, 0.3 mV/V at 2.5 V [call: cheap cells; test I measures it]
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
Vret ret 0 0.124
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


if __name__ == "__main__":
    main()
