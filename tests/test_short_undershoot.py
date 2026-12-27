"""hardware/gen/short_undershoot.py, how far a short of +14V pulls the +-14 V converter's input below ground, held to sums by hand, to
the board's parts, and to what D106 is there for."""

from __future__ import annotations

import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "hardware" / "gen"))

import breaker_start as bs  # noqa: E402
import short_undershoot as su  # noqa: E402

OUT_MIN, OUT_PULSE_MIN, PULSE_US = -0.3, -0.8, 1.0  # U110's OUT, SLVSFC9C p.7


def test_the_coil_takes_the_capacitors_charge():
    """The coil's peak without a diode, by energy: what it carries when U110 opens, and half C V^2 of the input capacitors; it can't saturate here."""
    r = su.run("+14V", False, False, sat=None)
    at_trip = su.TRIP_A + 0.5e-6 * (su.V5 - 0.6) / su.COIL
    most = math.sqrt(at_trip**2 + (su.CIN + su.COUT) / su.COIL * su.V5**2)
    assert r["opened"] and 0.75 * most < r["coil"] < most


def test_the_model_has_the_boards_parts():
    assert su.TRIP_A == bs.FAST * bs.LIMIT_MOST and su.CIN == bs.CIN and su.COIL == bs.COIL
    law = su.diode(su.WARM)
    assert law(0.440) == pytest.approx(15.0) and law(0.510) == pytest.approx(30.0)  # DS8955 table 3, 25 degC
    assert su.diode(su.forward(125))(0.350) == pytest.approx(15.0)


def test_without_the_diode_a_short_of_14_v_breaks_the_sheets_limit():
    r = su.run("+14V", False, False)
    assert r["out"] < -2 and r["out08"] > 5


@pytest.mark.parametrize("celsius", [10.0, 25.0, 85.0])
def test_with_it_out_stays_above_the_pulse_limit(celsius):
    """Its worst corner. -0.3 V isn't held: up to 0.5 V below ground for some 30 us (parts.md says what that leaves over)."""
    r = su.run("+14V", True, False, celsius, trip=1.0e-6, share=1.0)
    assert -0.55 < r["out"] < OUT_MIN and r["out08"] == 0 and r["out03"] < 35


def test_a_small_diode_would_not_do():
    """A part of the size the board has already (DFLS160: 0.50 V at 1 A, DS30548; here the DFLS140's 0.51 and some 0.05 ohm on, DS30446)."""
    small = su.diode((0.30, 0.51, 0.75, 1.0), (0.05, 1.0, 5.0, 10.0))
    assert su.run("+14V", True, False, law=small)["out"] < OUT_PULSE_MIN


def test_a_short_right_at_the_input_is_over_within_a_microsecond():
    r = su.run("P14_5V", True, False)
    assert r["out03"] < PULSE_US and r["out"] > su.run("P14_5V", False, False)["out"]
