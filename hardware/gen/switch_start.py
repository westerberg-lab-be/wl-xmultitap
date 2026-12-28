#!/usr/bin/env python3
"""Does the +-14 V converter start behind its latching switch (U110)? A model in time, at every corner of the sheets.

    python3 hardware/gen/switch_start.py

The switch gives its set current and no more; an overload that lasts its deglitch latches it off (SLVS841G p.7, p.14). The converter
fills its output capacitors with whatever its own current limit lets through, however low its input falls, until the undervoltage
lockout stops it; then its input recovers and it starts again, its soft start from the beginning (SLVS493E sections 7.3.5, 7.3.7).
Averages over a switching period: no ringing, no loop, no temperature.

**In no sheet, so each is a corner here, for the bench to replace (XH-151):**

- how long the converter waits after a stop by its lockout, and whether its soft start begins anew (`wait_s`; 0.9 ms is read off
  Figure 8-45, after an enable);
- where the soft start's current limit begins (`soft`): "ramps up slowly to its nominal programmed value in about 1 ms", and
  Figure 8-45 shows it beginning above half;
- whether the switch's latch timer starts anew when the overload pauses for some microseconds: so both the longest overload
  without a pause and all of them added up are given;
- what the output capacitors hold at 14 V: half their name's value to 10 % over it;
- the converter's efficiency while it starts (`eff`; 75 % is hardware/spice/gen_benches.py's, 60 % a cautious guess);
- the lockout's hysteresis, 0.1 V here.

From the sheets: the switch's limit, resistance and timer (SLVS841G p.6, p.7), the converter's limits, lockout and soft start
(SLVS493E p.5, sections 7.3.5 and 7.3.7), the regulators' soft start, 14 ms (SBVS121E section 8.3.2); the loads from
hardware/power_limits.toml.
"""

from __future__ import annotations

import argparse
import itertools
import sys
from dataclasses import dataclass, replace  # noqa: F401  (replace: for the tests and for trying a cure)

LATCH_MS = (3.0, 7.5, 11.0)  # SLVS841G p.7, least, typical, most


@dataclass(frozen=True)
class Start:
    ios: float = 1.188         # A, the switch's least limit: 1200 mA at 20.0 kohm, 1 % more ohms (SLVS841G p.7)
    v5: float = 4.798          # V, +5V0's lowest (parts.md)
    ron: float = 0.135         # ohm, the switch's greatest (p.6)
    cin: float = 9.4e-6        # F, C114 and C115
    cpos: float = 48.8e-6      # F, C121 to C124, C129, C133, C137: their names' sum
    cneg: float = 28.8e-6      # F, C125 to C128, C141
    ilim: float = 2.2          # A, the converter's peak limit, 1.8 to 2.2 (SLVS493E p.5)
    soft: float = 0.0
    soft_s: float = 1e-3       # "about 1 ms"
    wait_s: float = 0.9e-3     # from enable to the first switching, Figure 8-45
    late_s: float = 0.0        # how much later than the boost the inverter is let go (their enables apart)
    uvlo: float = 2.35         # V, 2.1 to 2.7 (p.5)
    eff: float = 0.75          # UNVERIFIED (hardware/spice/gen_benches.py)
    ipos: float = 0.1277       # A, +14 V's greatest load (power_limits.toml), from the moment the regulators have 5 V
    ineg: float = 0.0314
    load_s: float = 0.0        # that load's own rise: 0 at the worst, 14 ms by the regulators' soft start (parts.md)
    vout: float = 13.95
    coil: float = 4.7e-6       # H
    hz: float = 1.38e6         # SLVS493E's typical switching frequency


def run(s: Start, dt: float = 1e-6, end: float = 0.06) -> dict:
    """Longest overload and all overloads, ms; when both outputs stand, ms (None: never); how often the lockout stopped it; the
    switch's own heat until then, mJ."""
    v, sense, vp, vn, t, since = s.v5, s.v5, s.v5 - 0.5, 0.0, 0.0, -1.0
    longest = total = now = fed = heat = 0.0
    trips, up = 0, None
    since = s.wait_s
    while t < end:
        pin = pneg = 0.0
        if since is None:
            if sense > s.uvlo + 0.1:
                since = t + s.wait_s
        elif sense < s.uvlo:
            since, trips = None, trips + 1
        elif t >= since:
            lim, low = (s.ilim * min(1.0, s.soft + (1 - s.soft) * x / s.soft_s) if x >= 0 else 0.0 for x in (t - since, t - since - s.late_s))
            d = max(0.0, 1 - v / (vp + 0.5))
            i = max(0.0, lim - v * d / (s.coil * s.hz) / 2)
            if vp >= s.vout:
                i = min(i, s.ipos * vp / (s.eff * max(v, 0.1)))
            pin = i
            d = (vn + 0.5) / (v + vn + 0.5)
            i = max(0.0, low - v * d / (s.coil * s.hz) / 2)
            if vn >= s.vout:
                i = min(i, s.ineg * vn / (s.eff * max(v, 0.1) * d))
            pneg = i * d
        feed = (s.v5 - v) / s.ron
        over = feed >= s.ios
        feed = min(feed, s.ios)
        fed = fed + dt if vp > 5 else 0.0
        load = min(1.0, fed / s.load_s) if s.load_s else 1.0
        vp += dt / s.cpos * (s.eff * v * pin / max(vp, 1.0) - (s.ipos * load if vp > 5 else 0))
        if vp < v - 0.5:
            vp = v - 0.5
        vn += dt / s.cneg * (s.eff * v * pneg / max(vn, 1.0) - (s.ineg * load if vn > 5 else 0))
        vn = max(vn, 0.0)
        v = max(0.0, v + dt / s.cin * (feed - pin - pneg))
        sense += dt / 10e-6 * (v - sense)  # R109 and C113
        now = now + dt if over else 0.0
        total += dt * over
        heat += dt * feed * (s.v5 - v) if up is None else 0.0
        longest = max(longest, now)
        t += dt
        if up is None and vp >= 0.98 * s.vout and vn >= 0.98 * s.vout:
            up = t
        if up is not None and t > up + 3e-3:
            break
    return {"longest": longest * 1e3, "total": total * 1e3, "up": None if up is None else up * 1e3, "trips": trips, "heat": heat * 1e3}


def corners(least: float, most: float, real: bool = False):
    """Every corner for a switch that limits between `least` and `most`: (what, Start). The capacitors at half their name's value (what is
    left at 14 V isn't known: UNVERIFIED) and at 10 % over it; `real`: the load only as fast as the regulators' own soft start lets it come."""
    for ios, ilim, uvlo, soft, more, eff, wait, load in itertools.product((least, most), (1.8, 2.2), (2.1, 2.7), (0.0, 0.6), (0.5, 1.1), (0.6, 0.75), (0.0, 0.9e-3), (14e-3,) if real else (0.0, 14e-3)):
        yield f"{ios:g} A, converter {ilim} A, lockout {uvlo} V, soft start from {soft:.0%}, capacitors x {more}, {eff:.0%}, restart after {wait * 1e3:g} ms, load over {load * 1e3:g} ms", \
            Start(ios=ios, ilim=ilim, uvlo=uvlo, soft=soft, cpos=Start.cpos * more, cneg=Start.cneg * more, eff=eff, wait_s=wait, load_s=load)


def ideal(amps: float) -> tuple[float, float]:
    """The sum by hand: the capacitors' energy, 10 % over their name, at the limit's whole power, less the load that has come by then; ms."""
    s, out = Start(), []
    e = 1.1 * (s.cpos * (s.vout ** 2 - (s.v5 - 0.5) ** 2) + s.cneg * s.vout ** 2) / 2
    for eff in (0.75, 0.6):
        full = (s.ipos + s.ineg) * s.vout / eff  # W, reached after 14 ms
        t = 0.0
        while (amps * 4.7 * t - full * t * t / 2 / 14e-3) * eff < e:
            t += 1e-5
        out.append(t * 1e3)
    return tuple(out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--limit", type=float, nargs=2, default=(1.188, 1.389), metavar=("LEAST", "MOST"), help="the switch's limit, A; 20 kohm is 1.188 1.389, 15 kohm 1.594 1.818")
    ap.add_argument("--real-load", action="store_true", help="leave out the corners whose whole load is there at once")
    a = ap.parse_args(argv)
    rows = [(run(s), what) for what, s in corners(*a.limit, a.real_load)]
    print(f"{len(rows)} corners, {a.limit[0]} to {a.limit[1]} A; an overload of {LATCH_MS[0]:g} ms at the least latches the switch")
    clean = sum(r["trips"] == 0 and r["longest"] < LATCH_MS[0] for r, _ in rows)
    print(f"  up in one go: {clean}; up after stops by the lockout: {sum(r['trips'] > 0 and r['up'] is not None for r, _ in rows)}; not up within 60 ms: {sum(r['up'] is None for r, _ in rows)}")
    print(f"  latched, if a pause starts the deglitch anew: {sum(r['longest'] >= LATCH_MS[0] for r, _ in rows)}; if it doesn't: {sum(r['total'] >= LATCH_MS[0] for r, _ in rows)}")
    n = ideal(a.limit[0])
    print(f"  if the input held 4.7 V while the switch limits, which it can't: {n[0]:.1f} ms at 75 %, {n[1]:.1f} at 60 %")
    for what in ("longest", "total", "heat"):
        r, name = max(rows, key=lambda x: x[0][what])
        print(f"  greatest {what}: {r['longest']:.2f} ms at a stretch, {r['total']:.2f} ms in all, {r['trips']} stops, {r['heat']:.0f} mJ in the switch, up " + (f"after {r['up']:.1f} ms" if r["up"] else "never") + f"; {name}")
    return int(clean < len(rows))


if __name__ == "__main__":
    sys.exit(main())
