#!/usr/bin/env python3
"""Does the ambient cable's bus still read right when `amb`'s bus chip runs on less than the hub's? (2026-12-28; ngspice)

    python3 hardware/gen/bus_supplies.py

Since 2026-12-28 a 2.2 ohm resistor and a Schottky stand in the cable's 5 V, so `amb`'s PCA9615 has up to 1.4 V less than the hub's. One
pair is simulated: both ends' terminations (604, 120, 604 ohm, 1 %), the cable as a 100 ohm line, both chips' 10 pF, the lead's drop in
the ground, and either chip driving a 1 MHz clock as two resistors: they give the sheet's 1.5 V (typical) or 1.0 V (least) across
54 ohm at 5 V (PCA9615 Rev. 2, 16 September 2021, p. 17; hardware/gen/sheet_ambient.py). A receiver sees a one over +0.2 V, a zero under -0.2 V, and takes a common
voltage of 0 V to its own supply. A calculation: no board exists; the cable's crosstalk and noise from outside are not in it.
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

THRESHOLD_V, PIN_MOST_V = 0.2, 5.5
R_BIAS, R_TERM = 604.0, 120.0
SUPPLIES = ((5.0, 5.0), (4.56, 3.71), (4.47, 3.40), (5.12, 3.71))  # hub, amb: as before; at 110 mA; the lowest; the widest apart
DRIVE_OHM = {"typical": 63.0, "least": 108.0}  # each of the two switches: (5 V / 1.5 V - 1) x 54 / 2, and with 1.0 V


def bench(hub: float, amb: float, ohm: float, who: str, metres: float, ground: float, tol: float) -> dict[str, float]:
    """The least one, the least zero (both as distances from 0 V), the pins' and the common voltage's extremes at the receiver."""
    bias, term = R_BIAS * (1 + tol), R_TERM * (1 - tol)
    far = "amb" if who == "hub" else "hub"
    ends = "\n".join(f"V{e} v{e} g{e} {v}\nRp{e} v{e} p{e} {bias}\nRt{e} p{e} m{e} {term}\nRm{e} m{e} g{e} {bias}\nCp{e} p{e} g{e} 10p\nCm{e} m{e} g{e} 10p"
                     for e, v in (("hub", hub), ("amb", amb)))
    text = f"""one pair of the ambient cable's bus
Rg ghub 0 1m
Vg gamb 0 {ground}
{ends}
Tp phub 0 pamb 0 Z0=50 TD={metres * 5e-9}
Tm mhub 0 mamb 0 Z0=50 TD={metres * 5e-9}
Vc c 0 PULSE(0 1 300n 5n 5n 495n 1u)
S1 p{who} x1 c 0 SW
R1 x1 g{who} {ohm}
S2 m{who} x2 c 0 SW
R2 x2 v{who} {ohm}
.model SW SW(VT=0.5 VH=0.1 RON=0.1 ROFF=1e8)
.tran 1n 4u 0 1n
.control
run
wrdata out.txt v(p{far},g{far}) v(m{far},g{far}) v(c)
.endc
.end
"""
    with tempfile.TemporaryDirectory() as tmp:
        Path(tmp, "b.cir").write_text(text)
        done = subprocess.run(["ngspice", "-b", "b.cir"], cwd=tmp, capture_output=True, text=True, timeout=120)
        out = Path(tmp, "out.txt")
        assert out.exists(), done.stdout[-600:] + done.stderr[-600:]
        a = np.loadtxt(out)
    t, p, m = a[:, 0], a[:, 1], a[:, 3]
    phase = (t - 300e-9) % 1e-6
    late = t > 1.2e-6
    zero, one = late & (phase > 0.2e-6) & (phase < 0.49e-6), late & (phase > 0.7e-6) & (phase < 0.99e-6)
    supply = amb if far == "amb" else hub
    return {"one": (p - m)[one].min(), "zero": -(p - m)[zero].max(), "pin": max(p.max(), m.max()), "low": min(p.min(), m.min()),
            "common": ((p + m) / 2).max() / supply}


def sweep() -> list[tuple]:
    rows = []
    for hub, amb in SUPPLIES:
        for who in ("hub", "amb"):
            got = [bench(hub, amb, ohm, who, m, g, tol) for ohm in DRIVE_OHM.values() for m in (1.5, 3.0) for g in (0.0, 0.25) for tol in (-0.01, 0.01)]
            rows.append((hub, amb, who, min(g["one"] for g in got), min(g["zero"] for g in got), max(g["pin"] for g in got),
                         min(g["low"] for g in got), max(g["common"] for g in got)))
    return rows


def main() -> int:
    bad = False
    print(f"hub V  amb V  drives   one, zero at the other end (each over {THRESHOLD_V:g} V)   pins   common voltage, share of the supply")
    for hub, amb, who, one, zero, pin, low, common in sweep():
        ok = one > THRESHOLD_V and zero > THRESHOLD_V and pin < PIN_MOST_V and low > -0.5 and common < 1
        bad |= not ok
        print(f"{hub:5.2f}  {amb:5.2f}  {who}      +{one:.3f}  -{zero:.3f} V   {low:+.2f} to {pin:.2f} V   {common:.2f}   {'ok' if ok else 'OVER'}")
    return bad


if __name__ == "__main__":
    sys.exit(main())
