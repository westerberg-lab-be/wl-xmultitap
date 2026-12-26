"""hardware/gen/breaker_start.py, the start of the +-14 V converter behind its electronic fuse, held to sums by hand, to the board and to
the loads declared elsewhere."""

import sys
import tomllib
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "hardware" / "gen"))

import breaker_start as bs  # noqa: E402


@pytest.fixture(scope="module")
def chosen():
    return bs.run(bs.CHOSEN)


def test_it_starts_in_one_go_at_every_corner_with_room(chosen):
    """No stop by the lockout; over the limit for less than a third of the fuse's shortest timer, and under its fast trip."""
    assert (chosen["stops"] == 0).all() and np.isfinite(chosen["up"]).all()
    assert chosen["over"].max() * 3 < bs.TIMER_MS[0]
    assert chosen["peak"].max() < bs.FAST * bs.LIMIT_LEAST


def test_the_5_v_converter_can_give_it(chosen):
    """With everything else on +5V0: under its rating on the average, and under its least peak limit at the coils' peaks."""
    assert chosen["mean"].max() + bs.OTHERS_A < bs.BUCK_A
    assert chosen["peak"].max() + bs.OTHERS_A < bs.BUCK_PEAK_A


def test_it_still_starts_with_a_limit_a_sixth_lower():
    g = bs.corners(bs.CHOSEN)
    g[0] *= 5 / 6
    r = bs.run(bs.CHOSEN, g)
    assert (r["stops"] == 0).all() and r["over"].max() < bs.TIMER_MS[0]


def test_the_other_ways_do_not(chosen):
    """What was built before never starts in one go; nor does the fuse alone, both halves at once, at every corner."""
    for case in (bs.CASES[0], bs.CASES[5]):
        r = bs.run(case)
        assert (r["stops"] > 0).any(), case.name
    assert (bs.run(bs.CASES[0])["stops"] > 0).all()


def test_with_a_switch_that_gives_all_it_takes_the_energys_time():
    """One corner, an ideal feed, no ramp, full efficiency: the inverter's rail alone, C V^2 / 2 at 4.85 V x the coil's mean current while
    the switch is closed, summed by hand over the output's rise."""
    case = bs.Case("ideal", (99.0,), (1e-3,), True, "inverter", (1.0,), cin=0.01)
    g = np.array([[99.0], [1e-3], [2.0], [-1.0], [1.0], [1.0], [1.0], [0.0], [1e9], [0.0], [2.6], [1e9]])
    r = bs.run(case, g)
    want, vn = 0.0, 0.0
    while vn < 0.98 * bs.VOUT:  # dt = C dV / I_out, I_out = (I_peak - ripple / 2) (1 - duty) without losses
        d = (vn + bs.DIODE) / (bs.V5 + vn + bs.DIODE)
        i = (2.0 - bs.V5 * d / (bs.COIL * bs.HZ) / 2) * d * bs.V5 / max(vn, 1.0)
        want += bs.CNEG * 0.001 / i
        vn += 0.001
    boost = bs.CPOS * (bs.VOUT ** 2 - 4.35 ** 2) / 2 / (bs.V5 * 1.7)
    assert max(want, boost * 0.8) * 1e3 * 0.95 < r["up"][0] < (want + boost) * 1e3 * 1.05


def test_its_figures_are_the_boards_and_the_loads():
    rail = tomllib.loads((ROOT / "hardware" / "power_limits.toml").read_text())["hub"]["rail"]
    assert sum(x["ma"] for x in rail["+14V"]["loads"]) == pytest.approx(bs.IPOS * 1e3, abs=0.2)
    assert sum(abs(x["ma"]) for x in rail["-14V"]["loads"]) == pytest.approx(bs.INEG * 1e3, abs=0.2)
    assert rail["+5V0"]["v"] == bs.V5
    assert sum(x["ma"] for x in rail["+5V0"]["loads"] if x.get("from") != "P14_5V") == pytest.approx(bs.OTHERS_A * 1e3, abs=0.2)
    assert bs.LIMIT_LEAST < 3334 / 2000 < bs.LIMIT_MOST and bs.TIMER_MS[0] < bs.TIMER_MS[1] < bs.TIMER_MS[2]
