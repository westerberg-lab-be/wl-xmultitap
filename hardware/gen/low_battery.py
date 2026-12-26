#!/usr/bin/env python3
"""Does the hub's "critical" battery warning show before its converter stops?

    python3 hardware/gen/low_battery.py

Adds up the pack's way from the cells to the converter and back ([low_battery] in hardware/power_limits.toml) and compares, for
two moments. **Take-over:** a pack that rested, just above the warning, is given the whole load at once, as when the other pack is
pulled; its reading at rest is its open voltage. **In use:** the pack carries the load already, and the board reads it behind the
resistor and the fuse. "Worst of everything" takes each piece at its worst; "worst likely" adds the pieces' distances from
typical as the root of the sum of their squares, which holds if they are independent.
"""

from __future__ import annotations

import math
import sys
import tomllib
from pathlib import Path

LIMITS = Path(__file__).resolve().parents[1] / "power_limits.toml"


def margins(b: dict, watts: float, case: str) -> dict[str, float]:
    """`case`: "typical", "worst" or "likely". The pack and the bay voltage at the stop, and the warning's margin before it, V."""
    ohm = b["ohm"]
    after = [k for k in ohm if k not in b["sensed_after"]]

    def at(stop: float, r: float) -> float:
        return stop + watts / stop * r

    def total(names, which):
        return sum(ohm[k][which] for k in names)

    out = {}
    for moment, names in (("take-over", list(ohm)), ("in use", after)):
        typical = at(b["stop_v"][0], total(names, "typical"))
        worst = at(b["stop_v"][1], total(names, "worst"))
        low = b["critical_v"][1]
        if case == "typical":
            need, margin = typical, b["critical_v"][0] - typical
        elif case == "worst":
            need, margin = worst, low - worst
        else:
            amps = watts / b["stop_v"][0]
            off = [at(b["stop_v"][1], total(names, "typical")) - typical] + [amps * (ohm[k]["worst"] - ohm[k]["typical"]) for k in names]
            need = typical + math.sqrt(sum(x * x for x in off))
            margin = b["critical_v"][0] - typical - math.sqrt(sum(x * x for x in off) + (b["critical_v"][0] - low) ** 2)
        out[moment], out[moment + " margin"] = need, margin
    return out


def main() -> int:
    b = tomllib.loads(LIMITS.read_text())["low_battery"]
    for k, r in b["ohm"].items():
        print(f"    {k:20} {r['typical'] * 1000:6.1f} {r['worst'] * 1000:6.1f} mohm  {r['why']}")
    print(f"    {'together':20} {sum(r['typical'] for r in b['ohm'].values()) * 1000:6.1f} {sum(r['worst'] for r in b['ohm'].values()) * 1000:6.1f} mohm")
    for what, w in b["watts"].items():
        for case in ("typical", "likely", "worst"):
            m = margins(b, w, case)
            raised = ""
            if m["take-over margin"] < 0:
                raised = f"; the threshold would have to be {math.ceil((b['threshold_v'] - m['take-over margin'] * b['reading_high']) * 100) / 100:.2f} V"
            print(f"{what:24} {w:4.2f} W {case:8} take-over: stops at {m['take-over']:.2f} V of pack, warning {m['take-over margin'] * 1000:+5.0f} mV before{raised}; "
                  f"in use: stops at {m['in use']:.2f} V at J101, warning {m['in use margin'] * 1000:+5.0f} mV before")
    return 0


if __name__ == "__main__":
    sys.exit(main())
