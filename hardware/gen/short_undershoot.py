#!/usr/bin/env python3
"""How far P14_5V goes below ground when +14V or P14_5V itself is shorted dead, and for how long, with and without its Schottky diode D106.

    python3 hardware/gen/short_undershoot.py            the table in docs/hardware/parts.md, a few minutes

+14V short: U110 opens, but by then L102 carries current; it empties C114 and C115 and goes on past zero, through whatever conducts
first: D106, or the insides of U110, U104 and U111, which this model leaves out (so without D106 it shows more than there would be).
P14_5V short: the copper between U110 and the short does the same for a tenth of a microsecond. Voltages at U110's OUT and at C114.
Parts from their data sheets, the copper from the board; what no sheet says is a corner, both ways: how the coil saturates, how much
of a ceramic capacitor is left at its voltage, how fast U110 opens, how good the short is. +5V0 is stiff and U110 a resistor however
great the current, both to the bad side. A calculation: nothing here is measured (XH-151).
"""

from __future__ import annotations

import itertools
import sys
from math import exp, log

import numpy as np
from scipy.integrate import solve_ivp

V5 = 5.148                    # V, +5V0's highest (parts.md)
RON = 0.020                   # ohm, U110's least (SLVSFC9C p.9)
TRIP_A = 2 * 1.850            # A, twice the greatest limit: the fast trip (p.10)
TRIP_S = (0.25e-6, 1.0e-6)    # s: 500 ns typical (p.12); half and twice of it, UNVERIFIED
FALL_S = (50e-9, 200e-9)      # s, from there until no current flows: no sheet says, UNVERIFIED
COUT, COUT_L, COUT_R = 1.1e-6, 0.8e-9, 0.010     # C152 and C154, at U110
CIN, CIN_L, CIN_R = 9.4e-6, 0.6e-9, 0.003        # C114 and C115; their inductance and resistance with the vias: UNVERIFIED
SHARE = (0.6, 1.0)            # of a ceramic capacitor at its voltage: UNVERIFIED
C14 = 18.8e-6                 # F, at D101
COIL, COIL_DCR = 4.7e-6, 0.030  # L102: 40 mohm at the most
SATURATES = (None, 2.2)       # A, where L102 has begun to saturate (typical); None: never, the other end
SOFT = 0.2                    # of its inductance is left far beyond that: UNVERIFIED
WAY_L, WAY_R = 2.5e-9, 0.004  # P14_5V from U110 to C114: 27 mm of 4 mm wide copper 0.12 mm over the plane, and its vias
SHORT_R, SHORT_L = (0.002, 0.050), 2e-9
DIODE_L, DIODE_C = 1.5e-9, 3.0e-9  # D106's: 9 mm of 2.1 mm wide copper, its lands and vias, UNVERIFIED; its capacitance (DS8955 figure 6)
MU = 1e-6                     # time in microseconds

# STPS30L30DJF, greatest forward voltage: DS8955 rev 2, table 3 at 15 A and 30 A, figure 7 below.
AMPS = (0.1, 1.0, 10.0, 15.0, 30.0)
WARM = (0.250, 0.305, 0.410, 0.440, 0.510)      # 25 degC
HOT = (0.075, 0.160, 0.300, 0.350, 0.450)       # 125 degC


def forward(celsius: float) -> tuple[float, ...]:
    return tuple(w + (h - w) * (celsius - 25) / 100 for w, h in zip(WARM, HOT))


def diode(volts: tuple[float, ...], amps: tuple[float, ...] = AMPS):
    logs = [log(a) for a in amps]

    def i(v: float) -> float:
        k = 0
        while k < len(volts) - 2 and v > volts[k + 1]:
            k += 1
        slope = (logs[k + 1] - logs[k]) / (volts[k + 1] - volts[k])
        if v > volts[-1]:  # beyond the last point as a resistance
            return amps[-1] * (1 + slope * (v - volts[-1]))
        return exp(max(-40.0, logs[k] + slope * (v - volts[k])))
    return i


def coil_amps(flux: float, sat: float | None) -> float:
    """L102's current from its flux (V s)."""
    i = flux / COIL
    return i if sat is None or i <= sat else sat + (i - sat) / SOFT


def run(short: str, near: bool, far: bool, celsius: float = 25.0, *, trip=0.5e-6, fall=100e-9, share=1.0, sat=2.2, bad=0.002,
        law=None, load: float = 1.5, end: float = 80.0) -> dict[str, float]:
    """`short`: "+14V", "P14_5V" at C114, or "OUT", P14_5V at U110. `near`, `far`: a diode at U110, at C114."""
    law = law or diode(forward(celsius))
    cout, cin, c14 = COUT * share, CIN * share, C14 * share * 0.7
    use = (near, far)
    opened = [None]

    def fuse(t, vo):
        full = (V5 - vo) / RON
        if opened[0] is None or t < opened[0]:
            return full
        return min(full, full * max(0.0, 1 - (t - opened[0]) * MU / fall))

    # o: U110's OUT; p: C114
    def f(t, y):
        vo, io, vco, iw, vp, ip, vcp, flux, v14, ish, d0, j0, d1, j1 = y
        il = coil_amps(flux, sat)
        amps14 = max(0.0, il)
        lx = v14 + drop(amps14) + COIL_DCR * il
        so, sp = (0.0, ish) if short == "P14_5V" else (ish, 0.0) if short == "OUT" else (0.0, 0.0)
        vs = {"+14V": v14, "P14_5V": vp, "OUT": vo}[short]
        out = (
            (fuse(t, vo) - io - iw + d0 - so) / 4e-9,
            (vo - vco - COUT_R * io) / COUT_L,
            io / cout,
            (vo - vp - WAY_R * iw) / WAY_L,
            (iw - ip - il + d1 - sp) / 4e-9,
            (vp - vcp - CIN_R * ip) / CIN_L,
            ip / cin,
            vp - lx if il > 0 or vp > lx else 0.0,
            (amps14 - (ish if short == "+14V" else 0.0)) / c14,
            (vs - bad * ish) / SHORT_L,
            (-vo - j0) / DIODE_L if use[0] else 0.0,
            (d0 - law(j0)) / DIODE_C if use[0] else 0.0,
            (-vp - j1) / DIODE_L if use[1] else 0.0,
            (d1 - law(j1)) / DIODE_C if use[1] else 0.0,
        )
        return [MU * q for q in out]

    v0 = V5 - RON * load
    y = [v0, 0, v0, load, v0 - WAY_R * load, 0, v0 - WAY_R * load, load * COIL, 14.0, 0, 0, -v0, 0, -v0]

    def reaches(t, y):
        return fuse(t, y[0]) - TRIP_A
    reaches.terminal, reaches.direction = True, 1
    a = solve_ivp(f, (0, end), y, method="LSODA", events=reaches, max_step=0.05, rtol=1e-5, atol=1e-7)
    ts, ys = [a.t], [a.y]
    if a.t_events[0].size:
        opened[0] = a.t[-1] + trip / MU
        stops = (a.t[-1], opened[0], opened[0] + fall / MU, opened[0] + 3, end)
        for t0, t1 in zip(stops, stops[1:]):
            a = solve_ivp(f, (t0, t1), ys[-1][:, -1], method="LSODA", max_step=0.002 if t1 < opened[0] + 4 else 0.05, rtol=1e-5, atol=1e-7)
            ts.append(a.t), ys.append(a.y)
    t, y = np.concatenate(ts), np.concatenate(ys, axis=1)
    dt = np.diff(t, prepend=0)

    def below(v, lim):
        return float(dt[v < lim].sum())
    return {"out": float(y[0].min()), "in": float(y[4].min()), "out03": below(y[0], -0.3), "out08": below(y[0], -0.8),
            "in03": below(y[4], -0.3), "in08": below(y[4], -0.8), "coil": float(max(coil_amps(q, sat) for q in y[7])),
            "diode": float(max(y[10].max(), y[12].max())), "opened": opened[0] is not None}


def drop(i: float) -> float:
    """D101's forward voltage as the DFLS140's, 0.51 V at 1 A (DS30446 p.2); the DFLS160 on the board since 2026-12-27 has 0.50 (DS30548 p.2). Above 2 A UNVERIFIED."""
    return 0.0 if i <= 0 else min(0.3, 3 * i) if i < 0.1 else 0.51 + 0.06 * log(i) + 0.035 * i if i > 0.4 else 0.3 + (i - 0.1) * 0.57


def corners(short: str):
    """Every corner that counts for this short: the coil only for +14V, U110's fall only for P14_5V."""
    far = short == "+14V"
    for trip, fall, share, sat, bad in itertools.product(TRIP_S, FALL_S[:1] if far else FALL_S, SHARE, SATURATES if far else (2.2,), SHORT_R):
        yield {"trip": trip, "fall": fall, "share": share, "sat": sat, "bad": bad}


def worst(short: str, near: bool, far: bool, celsius: float) -> dict[str, float]:
    """Over the corners: the lowest voltages, the longest times, the greatest currents."""
    runs = [run(short, near, far, celsius, **c) for c in corners(short)]
    return {k: (min if k in ("out", "in") else max)(r[k] for r in runs) for k in runs[0]}


def main() -> int:
    print("short on  diode at      degC   U110's OUT  under -0.3  under -0.8 V   at C114   coil  diode")
    for short, near, far, celsius in (("+14V", 0, 0, 25), ("+14V", 1, 0, 10), ("+14V", 1, 0, 25), ("+14V", 1, 0, 85), ("+14V", 0, 1, 25),
                                      ("+14V", 1, 1, 25), ("P14_5V", 0, 0, 25), ("P14_5V", 1, 0, 25), ("OUT", 0, 0, 25), ("OUT", 1, 0, 25)):
        r = worst(short, near, far, celsius)
        where = {(0, 0): "none", (1, 0): "U110", (0, 1): "C114", (1, 1): "both"}[near, far]
        print(f"{short:9} {where:10}{celsius:8}{r['out']:10.2f} V{r['out03']:9.1f} us{r['out08']:11.2f} us{r['in']:9.2f} V{r['coil']:6.1f}{r['diode']:6.1f} A", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
