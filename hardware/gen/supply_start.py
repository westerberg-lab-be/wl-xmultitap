#!/usr/bin/env python3
"""The hub's start from the pack to +-14 V, in time: pack, 5 V converter, electronic fuse U110, supervisor U111, TPS65131.

    python3 hardware/gen/supply_start.py            # start-up, by pack voltage and load
    python3 hardware/gen/supply_start.py --dips     # +5V0 pulled down for a while, then let go
    python3 hardware/gen/supply_start.py --random   # a dip at any moment; --packs: the least pack that starts the hub
    python3 hardware/gen/supply_start.py --ripple   # the peaks of current in U110 against its fast trip

A second model, written by the board's checker from the data sheets, apart from breaker_start.py, which its builder wrote. Averages
over a switching period, but for --ripple, which follows both coils through every switching period. A calculation; no board exists.

**In no sheet, so each is a corner, for the bench to replace (XH-151):** what capacitors hold under voltage (half to 1.1 of their
name's value); the TPS65131's wait after enable or lockout (0 or 0.9 ms, Figure 8-45), where its soft start begins (0 or 60 % of
the limit) and its efficiency at its current limit (60 to 85 %); the spread of U110's rise (its typical slope, by the least and
greatest dVdt current); **the spread of its fast trip, of which the sheet gives only a typical 201 % of the limit**; the lockout's
hysteresis, 0.1 V; the 5 V converter's output stiffness, 30 A/V; the pack's and cable's resistance (power_limits.toml).

From the sheets: U110 SLVSFC9C p.8 to 12, 30, 34, 37; U111 SLVSES2J p.8, 9; TPS65131 SLVS493E p.5, 7.3.3 to 7.3.7; U103 SLVSFP4B p.5, 6, 20.
"""

from __future__ import annotations

import argparse
import itertools
import sys

import numpy as np

ILIM = (1.46, 1.85)        # A at 2.00 kohm: SLVSFC9C p.9, between its lines for 3.32 and 1.65 kohm
TIMER_MS = 4.6             # 0.9 x 10 nF x 1.286 V / 2.5 uA (p.10, Equation 6)
FAST = 2.01                # x the limit; typical, no spread given
VOUT = 13.95
CPOS, CNEG = 48.8e-6, 28.8e-6
CIN = 10.5e-6              # C114, C115, C152, C154
IPOS, INEG = 0.1277, 0.0314  # power_limits.toml
OTHER = {"nothing else": 0.10, "everything on": 0.477, "everything and the add-on": 0.63}  # A of +5V0 beside U110; 0.10 [call]; add-on 0.82 W
COIL, HZ = 4.7e-6, 1.38e6
CORNERS = dict(ilim=ILIM, peak=(1.8, 2.2), uvlo=(2.1, 2.7), soft=(0.0, 0.6), cap=(0.5, 1.1), eff=(0.6, 0.85), wait=(0.0, 0.9e-3),
               delay=(6.5e-3, 13.5e-3), slope=(0.37, 1.73), load=(0.0, 1.0))  # load: of +-14 V, at once with the regulators' 14 ms rise


def grid(**more) -> dict[str, np.ndarray]:
    axes = CORNERS | more
    rows = np.array(list(itertools.product(*axes.values())), float)
    return dict(zip(axes, rows.T))


def run(p: dict[str, np.ndarray], end: float = 0.045, dt: float = 1e-6, dip: tuple | None = None, joined: bool = True, trace=None, cutoff: bool = True) -> dict[str, np.ndarray]:
    """`p`: grid() with `pack` (V), `ohm`, `other` (A). `dip`: +5V0 held at this voltage, from, to. `joined` False: the supervisor away,
    boost and inverter let go together. Returns per corner: up (ms, nan never), over (longest overload, ms), most (A through U110, mean),
    fast (its fast trips), stops (of the TPS65131's lockout), out (the 5 V converter's lockouts), latched, low (least VBUS after the start)."""
    n = len(p["ilim"])
    z = lambda x=0.0: np.full(n, float(x))
    c5, cbus = 66e-6 * np.maximum(p["cap"], 0.7), 960e-6 * 0.8
    cin, cpos, cneg = CIN * p["cap"], CPOS * p["cap"], CNEG * p["cap"]
    vb, v5, v, sense, vp, vn, coil = p["pack"].copy(), z(), z(), z(), z(), z(), z()
    en5, on, latched, alive, reset = (np.zeros(n, bool) for _ in range(5))
    t5, ton, talive, tgood, tbad, hold = z(np.nan), z(np.nan), z(np.nan), z(np.nan), z(), z(-1)
    limited = np.zeros(n, bool)
    over, longest, most, up, low = z(), z(), z(), z(np.nan), z(99)
    fast, stops, outs, fed = z(), z(), z(), z()
    heat, tj = z(), z()
    g5 = 1 / (1 / 30 + (0.045 if cutoff else 0))  # A/V: the converter's stiffness and, since 2026-12-28, U112 between it and +5V0
    lim5 = 3.55  # least mean output of U103: 3.7 A of peak less half its ripple
    for k in range(int(end / dt)):
        t = k * dt
        # the 5 V converter: lockout by R107 and R108, 1 ms of delay, 60 us of soft start (its least is 0.7 ms, SLVSFP4B p.20; 60 us is harder on U110)
        rise = ~en5 & (vb > 12.40)  # EN alone, 1.01 V x 12.27: PG, which asks for 13.88 V, left out, so a restart comes too easily here
        en5 |= rise
        t5 = np.where(rise, t + 1e-3, t5)
        drop = en5 & (vb < p.get("stop", z(11.51)))
        outs += drop
        en5 &= ~drop
        ref = np.where(en5, np.clip((t - t5) / 60e-6, 0, 1) * 4.93, 0.0)
        i5 = np.clip((ref - v5) * g5, 0, np.minimum(lim5, np.maximum(vb - v5, 0) / 0.17))
        ib = v5 * i5 / 0.88 / np.maximum(vb, 1)
        vb += dt * ((p["pack"] - vb) / p["ohm"] - ib) / cbus
        # U110
        want = v5 > np.where(on, 3.49, 3.84)
        new = want & ~on & ~latched
        ton = np.where(new, t + 0.1e-3, ton)
        over = np.where(new, 0.0, over)
        limited &= ~new
        on = want & ~latched
        latched &= v5 > 1.4
        ramp = np.where(on, np.clip((t - ton) * (15.6e3 * p["slope"]), 0, None), 0.0)
        ramp = np.where(limited, 9.0, ramp)
        src = np.minimum(v5, ramp)
        # the TPS65131
        bad = sense < p["uvlo"]
        die = alive & bad
        stops += die
        alive &= ~die
        born = ~alive & (sense > p["uvlo"] + 0.1)
        talive = np.where(born, t + p["wait"], talive)
        alive |= born
        under = v < np.where(reset, 2.64, 2.67)
        tbad = np.where(under, tbad + dt, 0.0)
        reset &= ~(tbad > 30e-6)
        tgood = np.where(under, t, np.where(np.isnan(tgood), t, tgood))
        reset |= ~under & (t - tgood > p["delay"])
        boost = alive & (reset if joined else True)
        hold = np.where(boost & (hold < 0), np.maximum(t + (p["wait"] if joined else 0), talive), np.where(boost, hold, -1))

        def limit(since, run_):
            x = t - since
            return np.where(run_ & (x >= 0), p["peak"] * np.minimum(1.0, p["soft"] + (1 - p["soft"]) * x / 1e-3), 0.0)

        vv = np.maximum(v, 0.1)
        fed = np.where(vp > 3.5, fed + dt, 0.0)
        q = p["load"] * np.minimum(1, fed / 14e-3)
        d = np.clip(1 - vv / (vp + 0.5), 0, 1)
        ipk = limit(hold, boost)
        ib_ = np.where(ipk > 0, np.maximum(0, ipk - vv * d / (COIL * HZ) / 2), 0.0)
        ib_ = np.where(vp >= VOUT, np.minimum(ib_, IPOS * q * vp / (p["eff"] * vv)), ib_)
        d = (vn + 0.5) / (vv + vn + 0.5)
        in_ = np.maximum(0, limit(talive, alive) - vv * d / (COIL * HZ) / 2)
        in_ = np.where(vn >= VOUT, np.minimum(in_, INEG * q * vn / (p["eff"] * vv * d)), in_) * d
        coil = np.maximum(0, coil + dt / COIL * (v - vp - 0.4 - 0.06 * coil))  # through L102 and D101 when the boost doesn't switch
        pin = np.maximum(ib_, coil)
        # U110's current, solved with its capacitor
        g = 1 / 0.045
        a = dt / cin
        vnew = np.where(src > v, (v + a * (src * g - pin - in_)) / (1 + a * g), v - a * (pin + in_))
        isw = np.where(src > v, np.maximum(0, (src - vnew) * g), 0.0)
        cap = np.where(limited, p["ilim"], 99.0)
        isw, vnew = np.where(isw > cap, cap, isw), np.where(isw > cap, v + a * (cap - pin - in_), vnew)
        v = np.maximum(vnew, 0)
        trip = isw > FAST * p["ilim"]
        fast += trip
        limited |= trip
        ton = np.where(trip, t + 30e-6, ton)
        hold_off = limited & (t < ton)
        v = np.where(hold_off, np.maximum(0, v - a * isw), v)
        isw = np.where(hold_off, 0, isw)
        over = np.where(isw > p["ilim"] * 0.999, over + dt, 0.0)
        longest, most = np.maximum(longest, over), np.maximum(most, isw)
        # its die, as if nothing left it but by 1 K/W at once and 20 K/W with 3 ms (UNVERIFIED): only to see whether it could latch hot
        heat = isw * np.maximum(v5 - v, 0)
        tj += dt / 3e-3 * (20 * heat - tj)
        latched |= (over * 1e3 >= TIMER_MS) | (tj + heat > 80)
        v5 = np.maximum(0, v5 + dt / c5 * (i5 - isw - np.where(v5 > 3, p["other"], 0)))
        if dip:
            v5 = np.where((dip[1] <= t) & (t < dip[2]), np.minimum(v5, dip[0]), v5)
        sense += dt / 10e-6 * (v - sense)
        vp += dt / cpos * (np.where(ib_ > coil, p["eff"] * v * ib_ / np.maximum(vp, 1), coil) - IPOS * q * (vp > 1))
        vn += dt / cneg * (p["eff"] * v * in_ / np.maximum(vn, 1) - INEG * q * (vn > 1))
        vp, vn = np.maximum(vp, 0), np.maximum(vn, 0)
        good = (vp >= 0.97 * VOUT) & (vn >= 0.97 * VOUT)
        up = np.where(good, np.where(np.isnan(up), t, up), np.nan)
        low = np.where(en5, np.minimum(low, vb), low)
        if trace is not None:
            trace.append((t, vb[0], v5[0], v[0], vp[0], vn[0], isw[0], stops[0]))
    return dict(up=up * 1e3, over=longest * 1e3, most=most, fast=fast, stops=stops, out=outs, latched=latched, low=low)


def ripple(cap: float, peak: tuple[float, float], phase: float, esl: float = 1.0e-9, ohm: float = 0.028, vp: float = 13.0, vn: float = 13.95, inv: float = 0.119, supply: float = 4.9, cycles: int = 400) -> tuple[float, float]:
    """The greatest mean and the greatest momentary current in U110 while the boost runs at its peak limit and the inverter carries its load
    (`inv` A of mean input; None: at its limit too). `cap`: of CIN's name; `phase`: of a period between the two switches; `esl`, `ohm`: U110's way."""
    n, dt = 200, 1 / HZ / 200
    esr, c = 0.004, CIN * cap
    db, dn = 1 - supply / (vp + 0.5), (vn + 0.5) / (supply + vn + 0.5)
    rb, rn = supply * db / (COIL * HZ), supply * dn / (COIL * HZ)
    x = (np.arange(n) / n)
    boost = np.where(x < db, peak[0] - rb + rb * x / db, peak[0] - rb * (x - db) / (1 - db))
    top = peak[1] if inv is None else inv / dn + rn / 2
    y = (x + phase) % 1
    neg = np.where(y < dn, np.maximum(0, top - rn + rn * y / dn), 0.0)
    draw = boost + neg
    vc, i, mean, out = supply - ohm * draw.mean(), draw.mean(), [], 0.0
    ind = 4e-9 + esl
    for k in range(cycles * n):
        q = draw[k % n]
        # semi-implicit: the way's inductance and resistance into the capacitor and its own resistance
        i = (i + dt / ind * (supply - vc + esr * q)) / (1 + dt / ind * (ohm + esr))
        vc += dt / c * (i - q)
        if k >= (cycles - 20) * n:
            out = max(out, i)
            mean.append(i)
    return float(np.mean(mean)), float(out)


def table(name: str, r: dict) -> None:
    n = len(r["up"])
    first = (r["stops"] == 0) & (r["out"] == 0) & (r["fast"] == 0) & ~r["latched"] & ~np.isnan(r["up"])
    print(f"  {name:46} in one go {first.sum():4d} of {n}; not up {np.isnan(r['up']).sum():4d}; latched {r['latched'].sum():3d}; fast trips {(r['fast'] > 0).sum():3d}; lockout +-14 V {(r['stops'] > 0).sum():4d}, 5 V {(r['out'] > 0).sum():4d}; "
          f"over its limit {r['over'].max():4.2f} ms; most {r['most'].max():4.2f} A; up {np.nanmin(np.r_[r['up'], np.inf]):4.1f} to {np.nanmax(np.r_[r['up'], 0]):4.1f} ms; VBUS {r['low'].min():4.2f} V", flush=True)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--dips", action="store_true")
    ap.add_argument("--ripple", action="store_true")
    ap.add_argument("--packs", action="store_true", help="the least pack that starts the hub")
    ap.add_argument("--random", action="store_true", help="dips of +5V0 at any moment, during the start too")
    a = ap.parse_args(argv)
    if a.ripple:
        for what, inv in (("the inverter carrying its load", 0.119), ("the inverter at its limit too", None)):
            for cap, pk in itertools.product((0.5, 1.0), (1.95, 2.2)):
                m = [ripple(cap, (pk, pk), ph, inv=inv) for ph in np.arange(0, 1, 0.125)]
                print(f"  boost at {pk} A of peak, {what}, input capacitors x {cap}: mean {max(x[0] for x in m):.2f} A, peak {max(x[1] for x in m):.2f} A; fast trip typically at {FAST * ILIM[0]:.2f} A or more")
        return 0
    if a.packs:
        print("  at power-on: +3V3 only, 0.16 A beside U110; the lights and the add-on come later, by the firmware")
        for (what, ohm, stop), pack in itertools.product((("likely", 1.30, 11.05), ("worst", 1.45, 11.51)), (12.6, 12.8, 13.05, 13.2, 13.4, 13.6, 13.88, 14.47)):
            table(f"pack {pack} V, {what} resistance and lockout", run(grid(pack=(pack,), ohm=(ohm,), other=(0.16,), stop=(stop,))))
        return 0
    if a.random:
        rng = np.random.default_rng(1)
        p = {k: rng.choice(v, 4096) for k, v in CORNERS.items()} | {k: np.full(4096, x) for k, x in dict(pack=16.0, ohm=1.3, other=OTHER["everything on"]).items()}
        at = rng.uniform(1.1e-3, 25e-3, 4096)
        table("one dip at random: 1.5 to 3.6 V, 10 us to 10 ms", run(p, end=0.08, dip=(rng.uniform(1.5, 3.6, 4096), at, at + 10 ** rng.uniform(-5, -2, 4096))))
        return 0
    if a.dips:
        for volts, ms in itertools.product((0.0, 2.0, 2.6, 2.8, 3.2, 3.45, 3.6), (0.02, 0.1, 0.5, 3, 15)):
            p = grid(pack=(16.0,), ohm=(1.3,), other=(OTHER["everything on"],), slope=(1.0,), ilim=(ILIM[0],))
            table(f"+5V0 at {volts} V for {ms} ms", run(p, end=0.025 + ms / 1e3 + 0.03, dip=(volts, 0.025, 0.025 + ms / 1e3)))
        return 0
    for pack, (what, amps) in itertools.product((12.6, 13.05, 13.4, 14.0, 14.8, 16.8), OTHER.items()):
        table(f"pack {pack} V, {what}", run(grid(pack=(pack,), ohm=(1.45,), other=(amps,))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
