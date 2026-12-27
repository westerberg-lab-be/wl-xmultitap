"""The checker's start-up model: a sum by hand, and that it can say no."""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "hardware" / "gen"))
import supply_start as s  # noqa: E402

ONE = dict(ilim=(1.46,), peak=(2.2,), uvlo=(2.35,), soft=(0.0,), cap=(0.8,), eff=(0.75,), wait=(0.0,), delay=(0.01,), slope=(1.0,), load=(0.0,), pack=(16.0,), ohm=(1.3,), other=(0.3,))


def test_it_starts_and_the_boost_waits_for_the_supervisor():
    r = s.run(s.grid(**ONE), end=0.02)
    assert r["stops"][0] == r["fast"][0] == r["out"][0] == 0 and not r["latched"][0]
    assert 11.5 < r["up"][0] < 13.5  # 1 ms of delay, 10 of the supervisor, about 1 of the boost


def test_an_overload_by_hand_latches():
    """A load of 2 A for ever is over 1.46 A and under the fast trip: the timer ends it."""
    was = s.IPOS
    try:
        s.IPOS = 0.45  # x 13.95 V / 0.75 / 4.9 V = 1.71 A
        r = s.run(s.grid(**(ONE | dict(load=(1.0,)))), end=0.035)
    finally:
        s.IPOS = was
    assert r["latched"][0] and r["fast"][0] == 0


def test_a_weak_pack_stops_the_five_volt_converter():
    assert s.run(s.grid(**(ONE | dict(pack=(12.5,), ohm=(3.0,), other=(0.6,)))), end=0.02)["out"][0] > 0


def test_a_deep_dip_ends_in_a_new_start():
    r = s.run(s.grid(**(ONE | dict(load=(1.0,)))), end=0.045, dip=(0.0, 0.015, 0.02))
    assert r["stops"][0] >= 1 and not np.isnan(r["up"][0]) and r["up"][0] > 25


def test_the_ripple_adds_up():
    """With the inverter at its load the mean is the boost's peak less half its ripple, and that load."""
    mean, top = s.ripple(1.0, (2.2, 2.2), 0.0)
    d = 1 - 4.9 / 13.5
    assert abs(mean - (2.2 - 4.9 * d / (s.COIL * s.HZ) / 2 + 0.119)) < 0.12 and top > mean
