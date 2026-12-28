#!/usr/bin/env python3
"""The 5 V cut-off (U112) when U103's upper switch shorts, or R105 opens: how high +5V0 goes, for how long, and what U103's side does.

    python3 hardware/gen/cutoff.py            # the table, every corner
    python3 hardware/gen/cutoff.py --step     # the same with the time step halved: the figures must stay

A model in time. The pack (16.8 V) and VBUS's two 470 uF feed L101 through U103's shorted switch; U103's four capacitors stand before U112, by
their maker's curve; behind it C157 and C158, then 36 mm of B.Cu to U109, U110 and the rest. U112 opens on overvoltage or on its fast trip.

**No sheet gives these, so each is a corner or a guess marked [call]:** the greatest times of U112's two paths and the spread of its fast trip
(typical only, SLVSFC9C p.10, p.11: 1.2 us, 0.5 us, 201 % of the limit); so "slow" doubles both times and lets the trip come at 3 times the limit.
The coil far past its saturation: Isat 4.8 A is 30 % down, then on along the same curve to 15 to 30 % of its value [call]. How low the shorted switch's
resistance is: 5 mOhm to U103's own 57 [call]. The copper's inductance, by its width and height over the plane (ARITH).
Not in the model: U103's lower switch, which would hold it down or blow the fuse, and U104's own input capacitors behind U110, which would lower the peak.
"""

from __future__ import annotations

import argparse
import itertools

import numpy as np

PACK = 16.8
BUS = 940e-6 * 0.8
CURVE_V = (0, 1, 2.5, 3.3, 5, 6, 8, 10, 12, 15, 16.8, 20, 24, 40)      # C1210X226K3RACTU: KEMET's specsheet, generated 2026-12-28, p.2, read
CURVE = (1, .977, .909, .85, .625, .52, .392, .312, .26, .208, .186, .154, .128, .10)  # off the picture; beyond 25 V [call]
RAW_N, RAW_ESR = 4, 0.004 / 4
CNEAR = 22e-6 * 0.79                                                    # C157, C158 each at 5 V: C1210X226K8RACTU, -21 %
WAY_R, WAY_L = 0.0025 + 0.001, 2.5e-9                                   # P5V0_OUT, 16 mm of 3.1 mm wide copper, and the capacitors' own
FAR_R, FAR_L, FAR_C = 0.006, 3.5e-9, 1.4e-6                             # B.Cu, 36 mm of 4.5 mm; C145 and C151, 1 uF each at 5 V and at their least
V5 = (4.852, 5.119)                                                     # +5V0 before the fault (parts.md)
# D107 across P5V0_OUT, V at 1 mA and ohm: SMCJ17A (Vishay 88394): 20.9 V at the most, 27.6 V at 54.3 A, +0.090 %/degC, here at 65 degC
TVS = (20.9 * (1 + 0.0009 * 40), (27.6 - 20.9) / 54.3)
V33_C = 20e-6                                                           # +3V3's own capacitors, at the least [call]
LIMITS = (6.0, 6.5, 7.0)                                                  # V: U109, U104, U1002; U111; U1001 (absolute maximums)
CASES = {  # overvoltage path s, fast trip s, its ratio to the limit
    "as the sheet's typical times": (1.2e-6, 0.5e-6, (2.01,)),
    "typical times, trip at 3 times the limit": (1.2e-6, 0.5e-6, (3.0,)),
    "both times doubled": (2.4e-6, 1.0e-6, (2.01, 3.0)),
    "no fast trip, 1.2 us": (1.2e-6, 1.0, (9.0,)),
    "no fast trip, 2.4 us": (2.4e-6, 1.0, (9.0,)),
}
CORNERS = dict(l=(1.76e-6, 2.2e-6, 2.64e-6), floor=(0.15, 0.30), raw=(0.765, 1.10), near=(0.765, 1.10), vov=(5.51, 5.72), ilim=(3.96, 4.84),
               ohm=(0.005 + 0.061, 0.057 + 0.073), ron=(0.0282, 0.045), load=(0.1, 1.08), v5=V5, i0=(0.0, 3.0))


def corners(ratios, **fixed) -> dict[str, np.ndarray]:
    axes = CORNERS | {"ratio": ratios} | {k: (v,) for k, v in fixed.items()}
    rows = np.array(list(itertools.product(*axes.values())), float)
    return dict(zip(axes, rows.T))


def run(p: dict, ov: float, fast: float, dt: float = 2e-9, end: float = 60e-6, u109_shorts_at: float | None = None, trace: list | None = None) -> dict:
    """Per corner: peak at U109 and at U112's OUT, us over 6 V (from the charge left and the load), the raw side's peak, the current cut, by which path."""
    n = len(p["l"])
    z = lambda x=0.0: np.full(n, float(x))
    itvs = pk_tvs = z()
    raw0, vbus, coil, vraw = 22e-6 * RAW_N * p["raw"], z(PACK), p["load"] + p["i0"], p["v5"] + 0.0
    near = 2 * CNEAR * p["near"]
    vn, vf, iway, ifar, v33 = p["v5"] - p["load"] * p["ron"], None, p["load"] + 0.0, p["load"] + 0.0, z(3.22)
    vf = vn - p["load"] * FAR_R
    on, over, trip, cut, by = np.ones(n, bool), z(np.inf), z(np.inf), z(), z()
    high = {lim: z() for lim in LIMITS}
    pk_far, pk_near, pk_raw, pk33, short = vf.copy(), vn.copy(), vraw.copy(), v33.copy(), np.zeros(n, bool)
    t = 0.0
    while t < end:
        ind = p["l"] * np.maximum(p["floor"], 1 / (1 + 0.43 * (coil / 4.8) ** 2))
        into = coil - iway
        node = vraw + RAW_ESR * into
        itvs = np.maximum(0, node - TVS[0]) / (TVS[1] + RAW_ESR)
        into, node, pk_tvs = into - itvs, node - RAW_ESR * itvs, np.maximum(pk_tvs, itvs)
        coil = np.maximum(0, coil + dt * (vbus - p["ohm"] * coil - node) / ind)
        vbus += dt * ((PACK - vbus) / 1.1 - coil) / BUS
        vraw += dt * into / (raw0 * np.interp(vraw, CURVE_V, CURVE))
        near_node = vn + 0.002 * (iway - ifar)
        iway = np.where(on, iway + dt * (node - near_node - (WAY_R + p["ron"]) * iway) / WAY_L, 0.0)
        ifar = ifar + dt * (near_node - vf - FAR_R * ifar) / FAR_L
        vn += dt * (iway - ifar) / near
        load = np.where(vf > 0.5, p["load"], 0.0)
        if u109_shorts_at is not None:
            short |= vf > u109_shorts_at
            i33 = np.where(short, np.maximum(0, vf - v33) / 0.2, 0.0)  # through its burnt pass transistor, 0.2 ohm [call]
            v33 += dt * i33 / V33_C
            load = load + i33
        vf += dt * (ifar - load) / FAR_C
        t += dt
        for lim in LIMITS:
            high[lim] += dt * (np.maximum(vf, vn) > lim)
        over = np.where((node > p["vov"]) & ~np.isfinite(over), t, over)
        trip = np.where((iway > p["ratio"] * p["ilim"]) & ~np.isfinite(trip), t, trip)
        a, b = t >= over + ov, t >= trip + fast
        off = on & (a | b)
        cut, by = np.where(off, iway, cut), np.where(off, np.where(b, 2, 1), by)
        on &= ~off
        pk_far, pk_near, pk_raw, pk33 = np.maximum(pk_far, vf), np.maximum(pk_near, near_node), np.maximum(pk_raw, node), np.maximum(pk33, v33)
        if trace is not None:
            trace.append((t, node[0], vn[0], vf[0], coil[0], iway[0], v33[0]))
    # what stands over a limit in the run, and then until the load has drained the rest
    over = {lim: 1e6 * (high[lim] + np.maximum(0, vn - lim) * near / p["load"]) for lim in LIMITS}
    return dict(u109=pk_far, out=pk_near, raw=pk_raw, v33=pk33, over=over, cut=cut, by=by, open=~on, tvs=pk_tvs, left=itvs, rest=node)


def release(lag: float, amps: float, c: float, v5: float = 5.119, l: float = 2.64e-6, rest: float = 0.1) -> float:
    """The highest P5V0_OUT when a load of `amps` lets go: the coil goes on for `lag`, then falls to the rest at V / L; `c` holds the difference.

    TI's own picture (SLVSFP4B figure 8-16, 2.4 A let go at 3.3 V) shows about +80 mV, which is a lag of 0.7 us with 45 uF (ARITH, read off the picture)."""
    dt, i, v = 1e-9, amps, v5
    t = 0.0
    while i > rest:
        if t > lag:
            i -= dt * v / l
        v += dt * (i - rest) / c
        t += dt
    return v


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--step", action="store_true")
    dt = 1e-9 if ap.parse_args().step else 2e-9
    print("U103's upper switch shorted, pack at 16.8 V; the worst of every corner")
    for name, (ov, fast, ratios) in CASES.items():
        p = corners(ratios)
        r = run(p, ov, fast, dt)
        dead = run(p, ov, fast, dt, u109_shorts_at=6.0)
        assert r["open"].all(), "the cut-off is still closed"
        assert r["left"].max() < 1e-3, f"its clamp still conducts {r['left'].max():.3g} A"
        times = "; ".join(f"over {lim:g} V {r['over'][lim].max():.0f} us, {r['over'][lim][p['load'] > 1].max():.0f} at 1.08 A" for lim in LIMITS)
        print(f"{name}: +5V0 {max(r['u109'].max(), r['out'].max()):.2f} V ({times}); cut at up to {r['cut'].max():.0f} A; P5V0_OUT {r['raw'].max():.1f} V, "
              f"D107 {r['tvs'].max():.0f} A; with U109 shorted at 6 V +3V3 {dead['v33'].max():.2f} V", flush=True)
    least = min(CORNERS["vov"])
    both = 4 * 22e-6 * 0.625 * 0.765 + 2 * CNEAR * 0.765
    print(f"Never cut by mistake: the lowest cut {least:.2f} V, P5V0_OUT's highest at rest {V5[1]:.3f} V")
    for what, amps in (("a cable of 150 mA lets go", 0.25), ("the 14 V supply's fault, 3.7 A", 3.8), ("U103's own greatest, 5.1 A", 5.1)):
        for lag in (0.7e-6, 1.5e-6):
            v = release(lag, amps, both)
            print(f"  {what}, the loop {lag * 1e6:.1f} us late: {v:.2f} V, {least - v:.2f} V under the cut")


if __name__ == "__main__":
    main()
