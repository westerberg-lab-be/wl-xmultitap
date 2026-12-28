#!/usr/bin/env python3
"""How the +-14 V converter starts behind each switch that was weighed for it, at every corner of the data sheets, side by side.

    python3 hardware/gen/breaker_start.py            the table in docs/hardware/parts.md, about a minute
    python3 hardware/gen/breaker_start.py --chosen   the one that is built only

Two kinds of switch: one that limits (TPS2553-1: it gives its set current and no more, and latches off when that lasts 3 ms) and one
that breaks (TPS259474L: it lets everything under twice its set current through until its timer has run). The converter as in
switch_start.py, whose list of what no sheet says holds here too: its waiting after a stop, where its soft start begins, its
efficiency at the start, its output capacitors at 14 V, and its lockout's hysteresis. Each is a corner here, both ways. New here: one
of its halves can wait for a supervisor; in regulation it draws for the load there is at that moment, not for the greatest; and the
output capacitors charge through the boost's coil and diode while the boost waits. A calculation: nothing here is measured (XH-151).
"""

from __future__ import annotations

import argparse
import itertools
import sys
from dataclasses import dataclass

import numpy as np

V5 = 4.798                       # V, +5V0's lowest (parts.md)
CIN = 9.4e-6                     # F, C114 and C115
CPOS, CNEG = 48.8e-6, 28.8e-6    # F, on +14V and -14V, their names' sum
IPOS, INEG = 0.1277, 0.0314      # A, the rails' greatest loads (power_limits.toml)
VOUT, DIODE, COIL, HZ = 13.95, 0.5, 4.7e-6, 1.38e6
OTHERS_A = 0.4785                # A, everything else on +5V0 (power_limits.toml)
BUCK_A, BUCK_PEAK_A = 3.0, 3.7   # TPS62913: its rating, and its least peak limit (SLVSFP4B p.6)

# TPS259474L with RILM 2.00 kohm, 0.1 % (SLVSFC9C). 3334 / R is 1.667 A; its table gives -15.4 to +14.5 % at 1.0 A and -10.9 to +8.9 %
# at 2.0 A (p.9), so in between: -12.5 % and +10.9 %.
LIMIT_LEAST, LIMIT_MOST = 1.459, 1.850
FAST = 2.0                       # times the limit: the fast trip (p.10, 201 % typical; Figure 6-17 from 2.0)
TIMER_MS = tuple(10e-9 * 0.9 * v / i * 1e3 for v, i in ((1.286, 2.5e-6),)) + (10e-9 * 1.51 / 1.8e-6 * 1e3, 10e-9 * 1.1 * 1.741 / 1.2e-6 * 1e3)
DELAY_S = (6.5e-3, 13.5e-3)      # TLV809EC26, its delay C (SLVSES2J p.9)
SEE_V = (2.64 * 0.98, 2.64 * 1.02)
RISE = (12e3, 28e3)              # V/s, how fast the breaker lets its output rise: 12.1 V/ms from 2.7 V, 28.1 from 12 V (p.11)
FOLD_V, FOLD = 1.9, 0.5          # while it rises it holds its limit too (p.33, note 3), and less of it under 1.9 V (p.10); how much less
                                 # the sheet doesn't say: half, UNVERIFIED


@dataclass(frozen=True)
class Case:
    name: str
    limits: tuple[float, ...]    # A, least and greatest
    ron: tuple[float, ...]
    breaks: bool                 # lets more through (True), or holds the current at its limit
    first: str = ""              # which half starts at once while the other waits: "inverter", "boost", or both ("")
    delays: tuple[float, ...] = (0.0,)
    cin: float = CIN


OLD, NEW = (0.135,), (0.020, 0.045)
CHOSEN = Case("breaker 1.67 A, inverter first", (LIMIT_LEAST,), NEW, True, "inverter", DELAY_S)
CASES = (
    Case("limiter 20 kohm, both at once (as it was)", (1.188, 1.389), OLD, False),
    Case("limiter 20 kohm, 100 uF more behind it", (1.188, 1.389), OLD, False, cin=CIN + 100e-6),
    Case("limiter 20 kohm, inverter first", (1.188, 1.389), OLD, False, "inverter", DELAY_S),
    Case("limiter 15 kohm, both at once", (1.594, 1.818), OLD, False),
    Case("limiter 15 kohm, inverter first", (1.594, 1.818), OLD, False, "inverter", DELAY_S),
    Case("breaker 1.67 A, both at once", (LIMIT_LEAST,), NEW, True),
    Case("breaker 1.67 A, boost first", (LIMIT_LEAST,), NEW, True, "boost", DELAY_S),
    CHOSEN,
)


def corners(case: Case) -> np.ndarray:
    """limit, resistance, the converter's peak limit, its lockout, where its soft start begins, the capacitors' share, efficiency,
    restart wait, the loads' own rise, the supervisor's delay, its threshold, the switch's own rise: a column a corner."""
    return np.array(list(itertools.product(case.limits, case.ron, (1.8, 2.2), (2.1, 2.7), (0.0, 0.6), (0.5, 1.1), (0.6, 0.75), (0.0, 0.9e-3),
                                           (0.0, 14e-3), case.delays, SEE_V if case.first else SEE_V[:1],
                                           RISE if case.breaks else RISE[1:]))).T


def run(case: Case, g: np.ndarray | None = None, dt: float = 1e-6, end: float = 0.045) -> dict[str, np.ndarray]:
    """For each corner: `up`, ms until both rails stand (nan: never); `stops` by the lockout; `over`, the longest time without a pause
    over the limit, ms; `mean`, the greatest current through the switch, A; `peak`, the sum of both coils' peaks, A; `alone`, the
    greatest current before the second half starts, A."""
    limit, ron, ilim, uvlo, soft, share, eff, wait, rise, delay, see, slew = corners(case) if g is None else g
    n = limit.size
    zero = np.zeros(n)
    v, sense, vp, vn, now, over, stops, mean, peak, alone, fed = (zero.copy() for _ in range(11))
    whole = np.zeros(n, bool)  # the switch fully on
    since, seen, up, on = np.full(n, np.inf), np.full(n, np.inf), np.full(n, np.nan), np.zeros(n, bool)
    cp, cn, t = CPOS * share, CNEG * share, 0.0
    while t < end and (np.isnan(up).any() or t < np.nanmax(up) * 1e-3 + 3e-3):
        alive = (sense > uvlo + 0.1) | (on & (sense >= uvlo))
        stops += on & ~alive
        since = np.where(alive, np.where(on, since, t + wait), np.inf)
        on = alive
        seen = np.where(sense > see, np.minimum(seen, t + delay), np.inf) if case.first else since
        late = np.maximum(since, seen + wait) if case.first else since
        s_pos, s_neg = (late, since) if case.first == "inverter" else (since, late)

        def half(start, fill, duty, load, target):
            """(mean, peak) coil current of one half: at its limit until its rail stands, then what the load takes."""
            running = t >= start
            top = ilim * np.minimum(1.0, soft + (1 - soft) * np.clip(t - np.where(running, start, 0), 0, None) / 1e-3)
            ripple = v * duty / (COIL * HZ)
            i = np.maximum(0.0, top - ripple / 2)
            need = load * fill / (eff * np.maximum(v, 0.1))
            held = (fill >= target) & (need < i)
            i = np.where(fill >= target * 1.002, 0.0, np.where(held, need, i))
            return np.where(running, i, 0.0), np.where(running, np.where(held, i + ripple / 2, top), 0.0)

        fed = np.where(vp > 3, fed + dt, 0.0)
        share_now = np.where(rise > 0, np.minimum(1.0, fed / np.maximum(rise, 1e-9)), 1.0)
        want_p, want_n = np.where(vp > 3, IPOS * share_now, 0.0), np.where(vn > 5, INEG * share_now, 0.0)
        d = (vn + DIODE) / (v + vn + DIODE)
        i_pos, k_pos = half(s_pos, vp, np.maximum(0.0, 1 - v / (vp + DIODE)), want_p, VOUT)
        i_neg, k_neg = half(s_neg, vn, d, want_n / d, VOUT)
        i_neg = i_neg * d
        idle = np.maximum(0.0, v - DIODE - vp) / 0.1  # through the coil and D101; 0.1 ohm: UNVERIFIED, it only sets the ripple of a slow rise
        drawn = i_pos + i_neg + idle
        source = np.minimum(V5, slew * t)
        a = dt / case.cin
        feed = (source - (v + a * (source / ron - drawn)) / (1 + a / ron)) / ron
        whole |= (source >= V5) & (feed <= limit)
        feed = np.where(whole & case.breaks, feed, np.minimum(feed, limit * np.where(case.breaks & (v < FOLD_V), FOLD, 1.0)))
        v = np.maximum(0.0, v + a * (feed - drawn))
        vp += dt / cp * (eff * v * i_pos / np.maximum(vp, 1.0) + idle - want_p)
        vn = np.maximum(0.0, vn + dt / cn * (eff * v * i_neg / np.maximum(vn, 1.0) - want_n))
        sense += dt / 10e-6 * (v - sense)  # R109 and C113
        now = np.where(feed >= limit * 0.999, now + dt, 0.0)
        over, mean, peak = np.maximum(over, now), np.maximum(mean, feed), np.maximum(peak, k_pos + k_neg)
        alone = np.where(t < np.maximum(s_pos, s_neg), np.maximum(alone, feed), alone)
        t += dt
        up = np.where(np.isnan(up) & (vp >= 0.98 * VOUT) & (vn >= 0.98 * VOUT), t * 1e3, up)
    return {"up": up, "stops": stops, "over": over * 1e3, "mean": mean, "peak": peak, "alone": alone}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--chosen", action="store_true", help="only the switch that is built")
    a = ap.parse_args(argv)
    print(f"the breaker's timer: {TIMER_MS[0]:.1f} ms least, {TIMER_MS[1]:.1f} typical, {TIMER_MS[2]:.1f} most; its fast trip from {FAST * LIMIT_LEAST:.2f} A")
    print(f"the 5 V converter: {BUCK_A} A rated, {BUCK_PEAK_A} A its least peak limit, of which {OTHERS_A:.2f} A go elsewhere")
    print(f"{'':44}corners  in one go  not up  over its limit  mean  peak   up after")
    for case in (CHOSEN,) if a.chosen else CASES:
        r = run(case)
        ok = (r["stops"] == 0) & np.isfinite(r["up"])
        when = f"{np.nanmin(r['up']):.1f} to {np.nanmax(r['up']):.1f} ms" if np.isfinite(r["up"]).any() else "-"
        print(f"{case.name:44}{ok.size:7}{ok.sum():11}{np.isnan(r['up']).sum():8}{r['over'].max():12.2f} ms{r['mean'].max():5.2f}{r['peak'].max():6.2f} A  {when}")
        if case is CHOSEN:
            print(f"{'':4}before the boost starts, at the most {r['alone'].max():.2f} A")
    return 0


if __name__ == "__main__":
    sys.exit(main())
