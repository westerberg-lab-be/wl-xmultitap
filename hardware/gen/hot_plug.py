#!/usr/bin/env python3
"""How high the pack bus rises when a full V-mount pack goes in: the 5 V converter's pin (TPS62913, 18 V at the most) at every corner.

    python3 hardware/gen/hot_plug.py

One loop, solved in time: the pack, its cable's inductance, the fuse and the resistor, the bay's 100 nF, the MOSFET (its body diode
until the controller turns it on, or fully on from the start), then VBUS: the two 470 uF with their series resistance, and the
ceramic capacitors at the converter's pin. Nothing on the board draws current, which would only hold the bus lower. Corners: 0.1 to
10 uH of cable (about 1 uH a meter of pair); the resistor 5 % low and a pack and wires of no resistance; the bulk 20 % off with next to no
resistance of its own, 0.3 ohm (cold), or missing; the ceramics whole or down to a quarter. A calculation: no board exists, and no
pack was measured. The rows without the cable's resistor are not a case that is allowed: they show what it is for.
"""

from __future__ import annotations

import itertools
import sys

import numpy as np

FULL_V, MOST_V = 16.8, 17.0      # four cells at 4.20 V; at 4.25 V, a charger 50 mV a cell too high
PIN_MOST_V, PIN_WORK_V = 18.0, 17.0  # TPS62913 (SLVSFP4B p.4): absolute maximum, and recommended
CABLE_OHM = 1.0 * 0.95 + 0.123  # the resistor at -5 % and the cold fuse (case design, section 7)
BAY_F, BULK_F, CERAMIC_F = 100e-9, 940e-6, 20.1e-6
DIODE_V, DIODE_OHM = 0.6, 0.02   # the MOSFET's body diode; on, 0 V and the same resistance


def rise(pack: float, start: float, henry: float, ohm: float, bulk: float, esr: float, ceramic: float, diode_v: float,
         end: float | None = None) -> tuple[float, float]:
    """(the bus's highest voltage, the greatest current), from the bus at `start` when the pack makes contact."""
    # x = [cable current, bay, bulk capacitor behind its resistance, bus]; backward Euler, so no ringing is made up, at a
    # step short against the fastest swing that the bus sees; the diode's state is settled within each step
    fast = np.sqrt(henry * ceramic)
    dt = min(fast / 200, 2e-7)
    end = end or max(12 * ohm * (bulk + ceramic), 60 * fast, 60 * henry / ohm)
    g_esr = 1 / esr if bulk else 0.0

    def step(on: bool, h: float) -> tuple[np.ndarray, np.ndarray]:
        g = 1 / DIODE_OHM if on else 0.0
        m = np.array([[henry / h + ohm, 1, 0, 0],
                      [-1, BAY_F / h + g, 0, -g],
                      [0, 0, (bulk or 1) / h + g_esr, -g_esr],
                      [0, -g, -g_esr, ceramic / h + g + g_esr]])
        return np.linalg.inv(m), np.array([pack, g * diode_v, 0, -g * diode_v])

    keep = np.array([henry, BAY_F, bulk or 1, ceramic])
    x = np.array([0.0, start, start, start])
    top, amps, t, on = start, 0.0, 0.0, False
    h = dt
    solved = {k: step(k, h) for k in (False, True)}
    while t < end:
        for _ in range(3):
            inv, src = solved[on]
            new = inv @ (keep / h * x + src)
            want = new[1] - new[3] > diode_v if not on else (new[1] - new[3] - diode_v) > 0
            if want == on:
                break
            on = bool(want)
        x = new
        top, amps, t = max(top, x[3]), max(amps, x[0]), t + h
        if t > 60 * fast and h == dt and bulk:  # the quick part is over: the rest is one slow exponential
            h = min(ohm * (bulk + ceramic) / 400, 50 * dt)
            solved = {k: step(k, h) for k in (False, True)}
    return float(top), float(amps)


def corners(ohm: float) -> tuple[float, float]:
    """The worst of every corner with `ohm` in the loop: (volts at the pin, amperes)."""
    out = [rise(MOST_V, start, henry, ohm, bulk, esr, share * CERAMIC_F, d)
           for start, henry, (bulk, esr), share, d in itertools.product(
               (0.0, 12.0), (0.1e-6, 1e-6, 10e-6), ((0.8 * BULK_F, 0.005), (1.2 * BULK_F, 0.005), (0.8 * BULK_F, 0.3)), (0.25, 1.1), (0.0, DIODE_V))]
    return max(v for v, _ in out), max(a for _, a in out)


def main() -> int:
    v, a = corners(CABLE_OHM)
    print(f"every corner, a {MOST_V} V pack: the pin at {v:.2f} V at the most (allowed {PIN_MOST_V:g}, recommended {PIN_WORK_V:g}); {a:.1f} A at the most")
    bad = v >= PIN_MOST_V
    print("both 470 uF missing, the ceramics alone, by the cable's inductance:")
    for uh in (0.1, 1, 3, 10):
        w = max(rise(MOST_V, 0.0, uh * 1e-6, CABLE_OHM, 0.0, 1.0, s * CERAMIC_F, d)[0] for s in (0.25, 0.5, 1.1) for d in (0.0, DIODE_V))
        print(f"    {uh:4g} uH  {w:5.2f} V")
    v0, a0 = corners(0.123 + 0.05)
    print(f"without the cable's resistor (not allowed; 0.05 ohm of pack): {v0:.2f} V, {a0:.0f} A")
    v1, a1 = corners(0.05)
    print(f"and without the fuse, bridged: {v1:.2f} V, {a1:.0f} A")
    return bad


if __name__ == "__main__":
    sys.exit(main())
