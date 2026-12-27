"""A3, Tilt DC accuracy (design §13 stage 2): a steady supply at the Tilt BNC at 0.000,
0.125, 0.250, 1.000, 4.000 and 5.000 V, read by a multimeter, reads within 2 mV at the link; an open BNC reads within
5 mV; and the 0 / 0.125 / ≥ 0.250 V levels classify correctly through the comparator thresholds,
62 and 187 mV (plan Task 11).

The stand-in records with `tools/standin.py record --test a3` (the Tilt channel only). A steps
file (JSON) says what was applied when, in seconds from the run's first frame:

    {"steps": [{"from_s": 0.5, "to_s": 1.5, "volts": 0.125}, ..., {"from_s": 9, "to_s": 10, "open": true}]}

`volts` is what the multimeter read, within 10 mV of the point. The meter's own error counts against the hub: at
each point the hub must read within 2 mV less that error (`--meter-reading`, `--meter-floor`; the defaults are the
Rigol DM3068's data sheet, 0.004 % of the reading and 0.0005 % of its 20 V range: 0.30 mV at 5 V).

Each step's reading is the mean code over its span, as volts (5.000 V / 32768 a code, §8.3). A
level is "0" below 62 mV, "0.125" from 62 mV to below 187 mV, and "≥ 0.250" from 187 mV. Every
one of §13's six voltages and an open BNC must be in the file, each at least 0.1 s (a builder's
call, UNVERIFIED). The end-to-end limit at the NI (5 mV, §13 A3) is not read by this script.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bench  # noqa: E402

POINTS_V = (0.000, 0.125, 0.250, 1.000, 4.000, 5.000)  # §13 A3
LINK_ERR_V = 0.002  # §13 A3 (and §5.2), at the link
METER = (0.004e-2, 0.0005e-2 * 20.0)  # Rigol DM3068, 20 V range: share of the reading, and volts
NEAR_V = 0.010  # a step this near a point is that point [call]
OPEN_V = 0.005  # §13 A3, an open BNC
THRESHOLDS_V = (0.062, 0.187)  # plan Task 11's test_a3_levels_classify
MIN_STEP_S = 0.1  # UNVERIFIED: the builder's call
TILT = 2


def level(volts: float) -> str:
    """The level a reading classifies as through the two thresholds."""
    if volts < THRESHOLDS_V[0]:
        return "0"
    return "0.125" if volts < THRESHOLDS_V[1] else "≥0.250"


def limit(volts: float, meter: tuple[float, float] = METER) -> float:
    """How far off the hub may read at `volts` (V), the meter's error taken off §13's limit."""
    return LINK_ERR_V - (meter[0] * abs(volts) + meter[1])


def analyze(path, steps_path, meter: tuple[float, float] = METER) -> bench.Outcome:
    if not (min(meter) >= 0 and limit(max(POINTS_V), meter) > 0):
        raise bench.Refused(f"a meter of {meter[0]:.4%} and {meter[1] * 1e3:g} mV cannot judge ±{LINK_ERR_V * 1e3:g} mV")
    run = bench.load_unbroken(path, MIN_STEP_S, "one step", channels=(TILT,))
    try:
        steps = json.loads(Path(steps_path).read_text(encoding="utf-8"))["steps"]
    except (OSError, ValueError, KeyError) as e:
        raise bench.Refused(f"the steps file cannot be read: {e}") from e
    applied = [float(s["volts"]) for s in steps if not s.get("open")]
    absent = [f"{v:.3f} V" for v in POINTS_V if not any(abs(v - a) <= NEAR_V for a in applied)]
    if absent or not any(s.get("open") for s in steps):
        raise bench.Refused("the steps lack " + ", ".join(absent + ([] if any(s.get("open") for s in steps)
                                                                     else ["an open BNC"])) + " (§13 A3)")
    lines, failures, values = [f"{run.frames} frames, {run.seconds:.3f} s, unbroken"], [], {"steps": []}
    x = run.channels[TILT].astype(np.int32)
    for s in steps:
        rows = bench.segment(run, s["from_s"], s["to_s"], MIN_STEP_S, f"step {s}")
        if np.any(x[rows] == bench.NOT_MEASURED):
            raise bench.Refused(f"the Tilt channel is not measured during step {s}")
        v = float(np.mean(x[rows])) * bench.CODE_V
        if s.get("open"):
            ok = abs(v) <= OPEN_V
            lines.append(f"open BNC: {v * 1e3:+.2f} mV, level {level(v)}")
            values["steps"].append({"open": True, "volts": v, "level": level(v)})
            if not ok:
                failures.append(f"open BNC reads {v * 1e3:+.2f} mV, beyond ±{OPEN_V * 1e3:g} mV")
            if level(v) != "0":
                failures.append(f"open BNC classifies as {level(v)}, not 0")
            continue
        want = float(s["volts"])
        err = v - want
        expect = level(want) if want <= 0.250 else "≥0.250"
        values["steps"].append({"volts": want, "read": v, "error": err, "level": level(v)})
        lines.append(f"{want:.3f} V: reads {v:.5f} V, error {err * 1e3:+.2f} mV, level {level(v)}")
        if abs(err) > limit(want, meter):
            failures.append(f"{want:.3f} V: error {err * 1e3:+.2f} mV, beyond ±{limit(want, meter) * 1e3:.2f} mV")
        if level(v) != expect:
            failures.append(f"{want:.3f} V classifies as {level(v)}, not {expect}")
    limits = [f"±{LINK_ERR_V * 1e3:g} mV at the link at each of {', '.join(f'{v:.3f}' for v in POINTS_V)} V, less the "
              f"meter's error ({meter[0]:.4%} of the reading and {meter[1] * 1e3:g} mV): ±{limit(5.0, meter) * 1e3:.2f} mV at 5 V; an open BNC within ±{OPEN_V * 1e3:g} mV (§13 A3)",
              f"levels through {THRESHOLDS_V[0] * 1e3:g} and {THRESHOLDS_V[1] * 1e3:g} mV (plan Task 11)",
              f"each step ≥ {MIN_STEP_S:g} s (UNVERIFIED: the builder's call)"]
    return bench.judged(failures, lines, values, limits)


def main(argv=None) -> int:
    ap = bench.parser(__doc__)
    ap.add_argument("--steps", required=True, help="the steps file (JSON, see the description)")
    ap.add_argument("--meter-reading", type=float, default=METER[0] * 100, help="the multimeter's error, %% of the reading (default: %(default)g)")
    ap.add_argument("--meter-floor", type=float, default=METER[1] * 1e3, help="and its fixed part, mV (default: %(default)g)")
    a = ap.parse_args(argv)
    return bench.finish(Path(__file__).name, "a3", "Tilt DC accuracy", "§13 A3", a, [a.recording, a.steps],
                        lambda: analyze(a.recording, a.steps, (a.meter_reading / 100, a.meter_floor / 1e3)))


if __name__ == "__main__":
    sys.exit(main())
