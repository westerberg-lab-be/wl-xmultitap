"""hardware/gen/switch_start.py, the start of the +-14 V converter behind its latching switch, held to sums by hand."""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "hardware" / "gen"))

import switch_start as ss  # noqa: E402


def test_with_a_switch_that_never_limits_it_starts_in_the_time_the_energy_takes():
    """An ideal feed, no ramp, no ripple, no load, the inverter's side next to nothing: C/2 (13.95^2 - 4.35^2) at 4.85 V x 2 A."""
    s = ss.Start(ios=99, ron=1e-3, cin=0.01, soft=1.0, wait_s=0.0, ipos=0.0, ineg=0.0, ilim=2.0, cneg=1e-9, coil=1.0, eff=1.0)
    want = 48.8e-6 / 2 * (13.95 ** 2 - (4.852 - 0.5) ** 2) / (4.852 * 2.0)
    got = ss.run(s)
    assert got["trips"] == 0 and got["total"] == 0
    assert got["up"] == pytest.approx(want * 1e3, rel=0.05)


def test_a_lasting_overload_is_seen_whole():
    """A load the switch can't carry, and a lockout that never trips: the overload lasts to the end."""
    got = ss.run(ss.Start(uvlo=-1.0, soft=1.0, wait_s=0.0, ipos=5.0), end=0.02)
    assert got["up"] is None and got["longest"] > 15


def test_an_inverter_let_go_later_comes_later():
    s = ss.Start(ios=99, load_s=14e-3)
    a, b = ss.run(s), ss.run(ss.replace(s, late_s=5e-3))
    assert a["trips"] == b["trips"] == 0 and 4 < b["up"] - a["up"] < 5.5


def test_the_switchs_limit_doesnt_carry_both_converters_at_theirs():
    """By hand: at 1.19 A the input can't stand while both ask for more, so the lockout stops it at least once."""
    assert ss.run(ss.Start())["trips"] > 0
