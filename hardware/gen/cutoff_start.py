#!/usr/bin/env python3
"""Does the hub's 5 V come up at the first try behind its cut-off U112, or can the two loop between starting and cutting?

    python3 hardware/gen/cutoff_start.py            # every corner
    python3 hardware/gen/cutoff_start.py --fit      # the loop's model against TI's own picture of a load step

A calculation, averaged over U103's switching period: TI's model of the TPS62913 is encrypted for PSpice and doesn't run here. Its loop is a
proportional and an integral part on the error, a lag, and the coil's slope. No sheet gives those, so they are fitted to SLVSFP4B figure 8-16
(2.4 A let go at 3.3 V: about +80 mV, then some 25 mV that fade in about 0.1 ms; read off the picture) and taken wide on both sides [call].
What makes it hard on the cut-off: U103's soft start at its least, 0.7 ms, or half of that [call]; its integral part running on past the current limit
(`wind`); its average limit at 3.2 and 3.4 A as well as its greatest peak limit, 5.1; no sinking of current, so nothing but the load brings a peak down; the +-14 V converter's start as blocks with vertical edges.
"""

from __future__ import annotations

import argparse
import itertools

import numpy as np

VOV, VBACK = (5.68, 5.89), (5.16, 5.37)   # U112's OVLO, rising and falling (parts.md)
CORNERS = dict(
    vset=(4.852, 5.119), kp=(15.0, 65.0), ti=(30e-6, 120e-6), lag=(0.35e-6, 1.5e-6), wind=(1.0, 1.5), l=(1.76e-6, 2.64e-6), top=(3.2, 3.4, 5.1),
    raw=(43e-6, 60e-6), far=(24e-6, 58e-6), tss=(0.35e-3, 0.7e-3), base=(0.1, 0.63), pack=(12.6, 16.8),
    rise=(0.66e3, 3.9e3))  # V/s, U112's output by C160: 2.0 V/ms typical (equation 4), by its current's 0.81 to 3.82 of 2.21 uA (p.10) and C160's 10 %
OHM = 1.45       # the pack, cold and worn, with its lead (supply_start.py's "worst")
RON = 0.045
BLOCKS = ((0.2e-3, 0.8e-3, 1.4), (2.1e-3, 3.1e-3, 2.6))  # s after +5V0 stands at 4.5 V, s, A: the inverter's start; the boost's, the greatest calculated (supply_start.py)
FAULT = (4.1e-3, 4.12e-3, 3.7)                           # and a dead short of +14 V, up to U110's fast trip


def corners(**fixed) -> dict[str, np.ndarray]:
    axes = CORNERS | {k: (v,) for k, v in fixed.items()}
    rows = np.array(list(itertools.product(*axes.values())), float)
    return dict(zip(axes, rows.T))


def run(p: dict, blocks=BLOCKS + (FAULT,), dt: float = 1e-7, end: float = 12.5e-3, vov: float = VOV[0], back: float = VBACK[0], trace: list | None = None) -> dict:
    """Per corner: P5V0_OUT's peak until U112 closes, and after; how often U112 cut; whether +5V0 stands at the end; VBUS at the lowest."""
    n = len(p["vset"])
    z = lambda x=0.0: np.full(n, float(x))
    vr, vo, il, seen, part, vb = z(), z(), z(), z(), z(), p["pack"] + 0.0
    ramp, cuts, over, wait, stood = z(), z(), z(), z(), z(np.inf)
    shut, ever, open_ = np.zeros(n, bool), np.zeros(n, bool), np.zeros(n, bool)
    first, later, low = z(), z(), vb.copy()
    for k in range(int(end / dt)):
        t = k * dt
        ref = p["vset"] * np.minimum(1, t / p["tss"])
        seen += dt / p["lag"] * (vr - seen)
        e = ref - seen
        part = np.clip(part + dt * p["kp"] / p["ti"] * e, 0, p["top"] * p["wind"])
        want = np.clip(p["kp"] * e + part, 0, p["top"])
        il += np.clip(want - il, -dt * np.maximum(vr, 0.3) / p["l"], dt * np.maximum(vb - vr, 0) / p["l"])
        vb += dt * ((p["pack"] - vb) / OHM - vr * il / 0.88 / vb) / (940e-6 * 0.8)
        over = np.where(vr > vov, over + dt, 0.0)
        cut = shut & (over > 1.2e-6)
        cuts += cut
        open_ |= cut
        wait = np.where(open_ & (vr < back), wait + dt, 0.0)
        open_ &= ~(wait > 90e-6)
        shut = (vr > np.where(shut, 3.49, 3.84)) & ~open_
        ever |= shut
        ramp = np.where(shut, ramp + dt * p["rise"], vo)
        i = np.where(shut, np.maximum(0, np.minimum(vr, ramp) - vo) / RON, 0.0)
        i = np.minimum(i, (il + 3.96))
        load = np.where(vo > 3, p["base"], 0.0)
        stood = np.where((vo > 4.5) & ~np.isfinite(stood), t, stood)
        for a, b, amps in blocks:
            load = load + np.where((t >= stood + a) & (t < stood + b) & (vo > 3.5), amps, 0.0)
        vr += dt * (il - i) / p["raw"]
        vo = np.maximum(0, vo + dt * (i - load) / p["far"])
        first, later, low = np.where(ever, first, np.maximum(first, vr)), np.where(ever, np.maximum(later, vr), 0.0), np.minimum(low, vb)
        if trace is not None:
            trace.append((t, vr[0], vo[0], il[0]))
    return dict(first=first, later=later, cuts=cuts, up=vo > 4.6, low=low, vo=vo)


def fit(kp: float = 100.0, ti: float = 60e-6, lag: float = 0.35e-6) -> list[tuple]:
    """TI's step: 3.3 V, 45 uF, 2.4 A let go at 0.3 A; the output over its rest, V, by time after the step."""
    v, il, seen, part, out, dt = 3.3, 2.7, 3.3, 2.7, [], 2e-8
    for k in range(int(200e-6 / dt)):
        seen += dt / lag * (v - seen)
        e = 3.3 - seen
        part += dt * kp / ti * e
        il += min(max(kp * e + part - il, -dt * v / 2.2e-6), dt * (12 - v) / 2.2e-6)
        v += dt * (il - 0.3) / 45e-6
        out.append((k * dt, v - 3.3))
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--fit", action="store_true")
    if ap.parse_args().fit:
        for kp in (25.0, 50.0, 100.0):
            o = fit(kp)
            print(f"kp {kp:g} A/V at 3.3 V: peak {max(x for _, x in o) * 1e3:.0f} mV; after 20, 50, 100 us {', '.join(f'{o[int(t / 2e-8)][1] * 1e3:.0f}' for t in (20e-6, 50e-6, 100e-6))} mV")
        return
    p = corners()
    r = run(p)
    print(f"{len(p['l'])} corners: +5V0 stands at the end in {r['up'].sum()}, U112 cut in {(r['cuts'] > 0).sum()}")
    print(f"P5V0_OUT at the most {r['first'].max():.2f} V before U112 closes, {r['later'].max():.2f} V after; the lowest cut {VOV[0]:.2f} V")
    for k in range(3):
        j = int(np.argsort(-r["later"])[k])
        print("  highest:", ", ".join(f"{a} {b[j]:g}" for a, b in p.items()), f"-> {r['later'][j]:.2f} V")
    real = (p["tss"] > 0.5e-3) & (p["wind"] == 1)
    print(f"With TI's least soft start and no run-on: {r['later'][real].max():.2f} V")


if __name__ == "__main__":
    main()
