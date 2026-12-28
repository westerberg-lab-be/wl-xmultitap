"""The pack going in (hardware/gen/hot_plug.py): the solver against sums by hand, then the corners the board rests on."""

import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "hardware" / "gen"))
import hot_plug as hp  # noqa: E402

PULSE_A = 28.0  # SQ2318CES, pulsed drain current: Vishay 62470, S22-1013 Rev. A, 12-Dec-2022, p.1


def test_a_ringing_loop_known_by_hand():
    """10 uH, 20.1 uF and 0.3 ohm, no bulk, no diode drop: a series RLC overshoots by exp(-pi z / sqrt(1 - z^2)).
    The solver's own small capacitor and the diode that lets no current back move it by a few hundredths."""
    henry, farad, ohm = 10e-6, 20.1e-6, 0.3
    z = ohm / 2 * math.sqrt(farad / henry)
    want = 17.0 * (1 + math.exp(-math.pi * z / math.sqrt(1 - z * z)))
    top, _ = hp.rise(17.0, 0.0, henry, ohm, 0.0, 1.0, farad, 0.0)
    assert top == pytest.approx(want, rel=0.02)


def test_the_first_current_by_hand():
    """Into 940 uF with hardly any inductance: the pack over the resistance."""
    _, amps = hp.rise(17.0, 0.0, 0.1e-6, 1.0, hp.BULK_F, 0.005, 5e-6, 0.0)
    assert amps == pytest.approx(17.0 / (1.0 + hp.DIODE_OHM + 0.005), rel=0.02)


def test_the_converters_pin_stays_inside_its_limits():
    volts, amps = hp.corners(hp.CABLE_OHM)
    assert volts <= hp.PIN_WORK_V + 0.01 and amps < PULSE_A


def test_the_cables_resistor_is_what_does_it():
    """The check can fail: without the resistor the current passes the transistor's pulse, and with the fuse bridged too the
    converter's pin passes its greatest."""
    volts, amps = hp.corners(0.123 + 0.05)
    assert volts < hp.PIN_MOST_V and amps > PULSE_A
    volts, amps = hp.corners(0.05)
    assert volts > hp.PIN_MOST_V and amps > PULSE_A
