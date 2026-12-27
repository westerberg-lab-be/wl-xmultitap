"""tools/addon_board.py: the filter and noise arithmetic against closed forms, and the design's tables against it."""

import math
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import addon_board as ab  # noqa: E402

DOC = (ROOT / "docs/superpowers/specs/2026-12-25-addon-board-design.md").read_text(encoding="utf-8")


def test_a_filter_delay_at_dc_is_its_closed_form():
    # A unity-gain Sallen-Key's delay at DC is (R1 + R2) C2; a one-pole's is RC.
    dc = 2 * ab.SK_R * ab.SK_C2
    assert ab.analog_delay(0.01)[0] == pytest.approx(dc, rel=1e-6)
    assert ab.analog_delay(0.01, tc=True)[0] == pytest.approx(dc + 2 * ab.TC_RS * ab.TC_CD, rel=1e-6)
    assert ab.lag_delay(0.001, 0.1) == pytest.approx(0.1, rel=1e-6)


def test_the_running_means_gain_is_the_sum_it_stands_for():
    f = 50.0
    direct = abs(sum(complex(math.cos(a), -math.sin(a)) for a in (2 * math.pi * f * ab.SCAN * k for k in range(ab.MEAN_N)))) / ab.MEAN_N
    w = 2 * math.pi * f
    assert ab.gain(f) == pytest.approx(direct * abs(ab._sk(w, ab.SK_R, ab.SK_R, ab.SK_C1, ab.SK_C2)), rel=1e-9)


def test_every_rail_holds_the_add_on_and_the_read_fits_the_frame():
    for rail in ("+3V3", "+5V_A", "+12V_A"):
        assert ab.addon_load(rail, 2) < ab.room(rail)  # the radar runs from its own battery (design section 6)
    assert ab.READ_START > ab.CONV
    assert ab.READ_START + ab.READ_BITS / ab.SCLK < ab.FRAME
    assert ab.frame_us(16) < 20 < ab.frame_us(16, 12.5e6)
    assert 1 / ab.SCAN >= 2000


def test_a_hard_short_of_a_cable_takes_no_rail_down():
    peak, mean = ab.sensor_short_ma()
    assert peak < ab.LDO_MAX["+5V_A"] and ab.junction_c("+5V_A", mean) < ab.junction_c("+5V_A", peak) < ab.TJ_MAX
    assert f"{peak:.0f} mA of 150 for 20 ms and {mean:.0f} mA on average" in DOC and f"about {ab.junction_c('+5V_A', mean):.0f} °C on the average" in DOC
    # A leak under the limit: seen well before the TPS7A49's absolute maximum of 125 degC (SBVS121E 6.1), and said so.
    assert ab.leak_c(ab.leak_seen_ma()) < 110 and ab.leak_c(73) < ab.TJ_MAX < ab.leak_c(75) < ab.leak_c(80) < 129.5
    assert f"a leak of {ab.leak_seen_ma():.0f} mA on" in DOC and f"about {ab.leak_c(ab.leak_seen_ma()):.0f} °C and the highest" in DOC
    # A healthy board never leaves the band; a signal on its supply and a cut probe do, whatever the supply (the review of 2026-12-28).
    low, high = ab.input2_v()
    assert ab.IN2_BAND[0] + 0.05 < low < high < ab.IN2_BAND[1] - 0.05
    err = 2 * 0.01 * ((1 - ab.DIVIDER) + (1 - 3.01 / 4.01))  # both dividers, 1 % parts, against each other
    assert 1 - err > ab.FORCE_TOP and 4.5 / 5 * (1 + err) < ab.FORCE_TOP
    for a5 in (ab.A5_MIN, ab.A5_MAX):
        rail = a5 - ab.RIBBON_R * ab.addon_load("+5V_A", 2) / 1e3
        assert (rail - 0.25) / rail * (1 - ab.IN2_ERR) > ab.PROBE_TOP + 0.03  # the INA188 stops up to 0.25 V short of its supply
    assert "from 4.70 to 5.35 V" in DOC and "98 % of input 2" in DOC and "90 % of input 2" in DOC
    # Both switches retry (TPS22941): the regulator's rating holds while it conducts, its heat on the average.
    peak, mean = ab.cell_short_ma()
    assert peak < ab.LDO_MAX["+3V3"] and ab.junction_c("+3V3", mean) < ab.TJ_MAX < ab.junction_c("+3V3", peak)
    assert f"{peak:.0f} mA" in DOC and f"about {ab.junction_c('+3V3', mean):.0f} °C" in DOC
    # A leak just under the limit never trips it. That heat is over the limit and accepted, in words (section 0).
    assert f"without end, about {ab.junction_c('+3V3', peak):.0f} °C" in DOC and "**Accepted [call]:**" in DOC
    assert ab.addon_load("+12V_A") == 0


def test_the_clips_fault_currents_are_ohms_law():
    # Below its clamp the feed is one loop; above it, the clamp's voltage across the rest.
    assert ab.fed(5.0, 1000.0, 9.9, 1000.0) == pytest.approx(2.5)
    assert ab.fed(5.0, 1000.0, 2.0, 1000.0) == pytest.approx(2.0)
    a, b = ab.faults_a(), ab.faults_b()
    assert max(v for v, _, _ in a.values()) == ab.ZENER_MAX
    assert max(g for _, _, g in a.values()) == pytest.approx(5.06, abs=0.01)
    assert max(i for _, i, _ in a.values()) < 4.3 and max(i for _, i, _ in b.values()) < 4.8
    # The barrier shorted to +5V_A stacks the two supplies.
    assert b["barrier shorted to +5V_A"][2] == pytest.approx((3.3 + 5.06) / 1049.8 * 1e3)
    assert ab.b_volts(3.3) < ab.VREF and ab.b_volts(0) > 0.7


def test_the_designs_parts_table_is_the_scripts():
    rows = {m[1]: (int(m[2]), float(m[3])) for m in re.finditer(r"^\| `([^`]+)` \| (\d+) \| ([\d.]+) \|", DOC, re.M)}
    assert rows == {n: (q, p) for n, q, p in ab.PARTS + ab.PARTS_A + ab.PARTS_B}
    common = ab.parts_price()
    for extra in (ab.PARTS_A, ab.PARTS_B):
        assert f"${common + ab.parts_price(extra):.2f}" in DOC


def test_the_m12_contact_table_shares_supply_and_returns_and_only_the_known_signals():
    """Section 3: one layout. Where two plugs do share a live signal contact, another check must tell them apart."""
    pins = {}
    for line in DOC.split("### Sockets")[1].split("**A plug in the wrong socket**")[0].splitlines():
        if m := re.match(r"^\| ([\d, and]+) \| (.*) \|$", line):
            for pin in re.findall(r"\d", m[1]):
                pins[int(pin)] = [c.strip() for c in m[2].split("|")]
    assert sorted(pins) == list(range(1, 9)) and all(len(c) == 5 for c in pins.values())
    assert pins[3] == ["supply, 5 V", "supply, 5 V", "supply, 2.4 V", "empty", "supply, 5 V"]
    assert all(pins[p] == ["return"] * 5 for p in (5, 7, 8))
    sockets = ("force", "pressure", "cells", "trial", "lever")
    signals = {s: {p for p in pins if pins[p][i].startswith("signal")} for i, s in enumerate(sockets)}
    assert signals == {"force": {1}, "pressure": {2}, "cells": {1, 2, 4, 6}, "trial": {2, 6}, "lever": {6}}
    assert pins[2][4] == "supply sense" and pins[1][4] == "presence"
    # The kiosk's front socket has 5 V on 3, an output on 4, an input on 5, ground on 7 and 8 (wl-xarcade): its output may meet
    # nothing but a cell's passive bridge.
    assert [s for s in sockets if 4 in signals[s]] == ["cells"]


def test_input_14_tells_a_wrong_plug_where_the_signal_would_be_believed():
    low, high = ab.HEALTHY_14
    alone = [ab.input14_mv(0, p) for p in ab.PRESS_MA]
    # Cells in the force or the pressure socket, the other sensor there or not.
    for other in (0.0, *ab.PRESS_MA):
        assert ab.input14_mv(ab.CELL_PAIR_5V, other) > 5 * high
    for other in (0.0, ab.FORCE_MA):
        assert ab.input14_mv(other, ab.CELL_PAIR_5V) > high + 20
    # The trial plug brings no current: what is left lies outside the window for "both in their band".
    assert ab.input14_mv(ab.FORCE_MA, 0) < low - 15 and max(alone) < low - 15
    # Pressure in the force socket and trial in the pressure socket: outside the window for pressure alone.
    assert ab.input14_mv(ab.PRESS_MA[0], 0) > max(alone) + 50
    assert f"| {low:.0f} to {high:.0f} mV | both" in DOC and f"| {alone[0]:.0f} to {alone[1]:.0f} mV | pressure" in DOC


def test_the_designs_delay_table_is_the_scripts():
    for label, tc in (("Pulse", False), ("Breath, probe", True)):
        row = next(line for line in DOC.splitlines() if line.startswith(f"| {label}"))
        got = [float(x) for x in re.findall(r"\d+\.\d+", row.split("|")[3])][:3]
        assert got == [round(ab.analog_delay(f, tc)[0] * 1e3, 3) for f in (1, 10, 50)]


def test_the_designs_totals_hold_each_amplifiers_delay():
    probe = ab.total_delay(10, True)[0] + ab.ina_delay(ab.INA_G_TC)
    cells = ab.total_delay(10)[0] + ab.ina_delay(ab.INA_G_CELL)
    assert f"**{probe * 1e3:.2f} ms ± 0.04**" in DOC and f"**{cells * 1e3:.2f} ms ± 0.03**" in DOC
    assert ab.cell_clip_n(ab.INA_G_CELL) > ab.CELL_N


def test_the_designs_hidden_faults_are_the_scripts():
    worst = max(ab.hidden().values(), key=lambda x: x[2] if x[0] < 200 else 0)
    assert f"| **{worst[0]:.1f}** | {worst[1]:.1f} | **{worst[2]:.1f}** |" in DOC


def test_the_choice_table_holds_each_versions_worst_hidden_pair_and_mains():
    choice = DOC.split("### To choose from")[1].split("## 8.")[0]
    a, b = next(line for line in choice.splitlines() if line.startswith("| Hidden first fault")).split("|")[2:4]
    pairs = {v: [x for k, x in ab.hidden().items() if k.startswith(v) and x[0] < 200 and "both zeners" not in k] for v in "AB"}
    for cell, v in ((a, "A"), (b, "B")):
        told = [float(x) for x in re.findall(r"\d+\.\d", cell)]
        for i in range(3):
            assert any(t == pytest.approx(max(x[i] for x in pairs[v]), abs=0.0501) for t in told)
    mains = next(line for line in choice.splitlines() if line.startswith("| Mains on")).split("|")
    assert f"{ab.MAINS_V / ab.BODY * 1e6:,.0f} µA" in mains[2]
    assert f"{ab.barrier_ua(ab.BARRIER_B + sum(ab.STRAY_B.values())):.1f} µA" in mains[3]


def test_the_proposed_watch_tells_a_healthy_lead_from_a_shorted_one():
    _, least, greatest = ab.watch_trip()
    assert ab.A_CLAMP * 1.01 < least and greatest < ab.A_RAIL * 0.98


def test_the_designs_power_figures_are_the_scripts():
    assert f"{ab.watts():.2f} W" in DOC
    for base in ab.HUB_W:
        assert f"{ab.hours(base, ab.watts()):.1f} h" in DOC
