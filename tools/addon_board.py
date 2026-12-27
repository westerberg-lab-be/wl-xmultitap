#!/usr/bin/env python3
"""The add-on board's arithmetic (docs/superpowers/specs/2026-12-25-addon-board-design.md): power per rail and
hours of battery, the converters' time in the frame, each signal's delay, noise, and fault currents.

Everything printed is ARITH from data-sheet figures and the marked [call]s below; nothing is measured. The hub's
present load is read from hardware/spice/gen_benches.py (LOADS), so the two cannot drift apart.

    python3 tools/addon_board.py
"""

from __future__ import annotations

import itertools
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "hardware" / "spice"), str(ROOT / "hardware" / "gen")]

import gen_benches  # noqa: E402

# --- Power -----------------------------------------------------------------------------------------------------
V14, V5 = 13.95, 4.98  # the pre-regulated rails (parts.md, "The rails")
BUCK_EFF, BOOST_EFF = gen_benches.BUCK_EFF, gen_benches.BOOST_EFF  # UNVERIFIED, the builder's
HUB_W = (1.5, 2.0)  # the hub's typical load (design section 9), itself an estimate
PACK_WH = 98.0  # SWIT PB-M98S, 14.4 V and 6.8 Ah (its maker's page, read 2026-12-27); all of it used: a real run is some hours less
# What one mA taken from a rail costs at the pack bus, in mW. The LDOs are linear: a mA is a mA before them.
COST = {"+5V_A": V14 / BOOST_EFF / BUCK_EFF, "+12V_A": V14 / BOOST_EFF / BUCK_EFF, "+3V3": V5 / BUCK_EFF}

FRAME = 20e-6
CCLK_MIN = 10.5e6  # ADS8332's slowest internal clock (SBAS363E 9.4.2)
READ_START, SCLK, READ_BITS = 14e-6, 12.5e6, 48  # [call]; 150 MHz / 12; two converters, 24 clocks each
CONV = (18 + 3) / CCLK_MIN  # a conversion, and the wake from auto-nap
AWAKE = (FRAME - READ_START + CONV) / FRAME  # the read's channel command wakes the converter
IA_NAP, IA_NAP_MAX, IA_ON, IA_ON_MAX = 0.39, 0.50, 6.6, 7.75  # mA at VA = 5 V (SBAS363E p.11)


def adc_ma(on: float, nap: float) -> float:
    return nap + (on - nap) * AWAKE


EXC_V, BRIDGE_R, CELLS = 2.39, 402.0, 4  # 2.5 V less 4.7 ohm x 24 mA
BRIDGES_MA = CELLS * EXC_V / BRIDGE_R * 1e3
A_RAIL, A_CLAMP, A_FEED = 5.06, 4.096, 300.0  # version A's clip supply: two 150 Ohm into a 4.096 V shunt reference
A_MA = (A_RAIL - A_CLAMP) / A_FEED * 1e3  # drawn whatever the clip takes
# (rail, typical mA, greatest mA in use, what); the clip as version A
ADDON = (
    ("+5V_A", 2 * adc_ma(IA_ON, IA_NAP), 2 * adc_ma(IA_ON_MAX, IA_NAP_MAX), "two ADS8332 at 50 kS/s, auto-nap"),
    ("+5V_A", 2 * 0.07 + 0.41 + 0.51, 2 * 0.095 + 0.41 + 0.51, "two REF3440, the dividers of 2.0 and 1.0 V, and the converters' two 20 kOhm reference inputs"),
    ("+5V_A", 5 * 1.4, 5 * 1.6, "five INA188"),
    ("+5V_A", 13 * 0.10, 13 * 0.17, "three MCP6004 and the probe's MCP6001"),
    ("+5V_A", 3.0 + 3.8, 3.0 + 5.5, "lever force and breath pressure"),
    ("+5V_A", A_MA, A_MA * 1.15, "the pulse clip, version A"),
    ("+3V3", BRIDGES_MA, BRIDGES_MA * 1.02 * 402 / 396, "four bridges at 2.39 V"),
    ("+3V3", 0.5 + 1.5, 1.5 + 1.5, "the converters' digital side, and its 2.2 kOhm bleeder"),
)
RADAR = ("+3V3", 75.0, 75.0, "the radar, if the hub fed it")
LDO_MAX = {"+5V_A": 150.0, "+12V_A": 150.0, "-12V_A": 200.0, "+3V3": 300.0}  # mA, data sheets p.1
THETA = {"+5V_A": 63.4, "+12V_A": 63.4, "+3V3": 249.2}  # degC/W: TPS7A49 DGN, TLV702 DBV (SLVSAG6D p.4)
DROP = {"+5V_A": V14 - 5.06, "+12V_A": V14 - 12.05, "+3V3": V5 - 3.3}
CASE_C, TJ_MAX = 45.0, 125.0  # the air in the case [call], as the hub's own checks take it
# The two sensor switches (the cells', and force and pressure's), TPS22941 (SLVS832D p.4, 5): mA at most; s on at most and off at least while a short lasts.
CELL_LIM, CELL_ON, CELL_OFF = 80.0, 20e-3, 40e-3


def hub_load(rail: str) -> float:
    return sum(ma for r, ma, _ in gen_benches.LOADS if r == rail)


def addon_load(rail: str, col: int = 1, radar: bool = False) -> float:
    return sum(row[col] for row in ADDON + ((RADAR,) if radar else ()) if row[0] == rail)


def room(rail: str) -> float:
    """mA a rail still has for the add-on: its regulator's rating or its heat, less the hub's greatest load."""
    heat = (TJ_MAX - CASE_C) / THETA[rail] / DROP[rail] * 1e3
    return min(LDO_MAX[rail], heat) - hub_load(rail)


def cell_short_ma() -> tuple[float, float]:
    """mA on +3V3 with a chair-cell cable shorted: while the switch conducts, and averaged over its retries. The
    limit holds for both cell sockets together, so the bridges' own current is inside it."""
    rest = hub_load("+3V3") + addon_load("+3V3", 2) - BRIDGES_MA * 1.02 * 402 / 396
    return rest + CELL_LIM, rest + CELL_LIM * CELL_ON / (CELL_ON + CELL_OFF)


def sensor_short_ma() -> tuple[float, float]:
    """The same on +5V_A with a force or pressure cable shorted (the two sensors' own current counted on top)."""
    rest = hub_load("+5V_A") + addon_load("+5V_A", 2)
    return rest + CELL_LIM, rest + CELL_LIM * CELL_ON / (CELL_ON + CELL_OFF)


# A leak just under the switch's limit never trips it. The 10 ohm behind the force and pressure switch shows it on input 2.
SENS_R, SENS_USE, A5_MIN, A5_MAX = 10.0, 3.0 + 5.5, 5.06 * 0.975, 5.27  # ohm; mA in use; +5V_A at the hub's regulator, least (SBVS121E) and most
RIBBON_R, IN2_BAND, IN2_ERR = 2.0, (4.70, 5.35), 0.005  # ohm, 1 at each end; input 2's valid band in V [call]; its 1 % divider's error
FORCE_TOP, PROBE_TOP = 0.98, 0.90  # of input 2: above it a force or pressure signal is on its supply, and the probe is cut (section 4) [call]
V14_MAX = 14.84  # V: the hub's highest, from its own check's 129 degC at 136 mA and 45 degC (wl-xcon, 2026-12-27)


def leak_seen_ma() -> float:
    """The leak (mA) from which input 2 is out of its band on the board that shows it last, one with the highest +5V_A."""
    before = A5_MAX - RIBBON_R * addon_load("+5V_A", 2) / 1e3 - SENS_R * SENS_USE / 1e3
    return (before - IN2_BAND[0] / (1 + IN2_ERR)) / (RIBBON_R + SENS_R) * 1e3


def input2_v() -> tuple[float, float]:
    """What input 2 reads on a healthy board, least and most: the regulator, the ribbon's resistors, the 10 ohm and the divider."""
    low = A5_MIN - RIBBON_R * addon_load("+5V_A", 2) / 1e3 - SENS_R * SENS_USE / 1e3
    return low * (1 - IN2_ERR), A5_MAX * (1 + IN2_ERR)


def leak_c(ma: float) -> float:
    """The +5V_A regulator's junction with that leak, at the highest +14 V."""
    return CASE_C + (hub_load("+5V_A") + addon_load("+5V_A", 2) + ma) / 1e3 * (V14_MAX - 5.06) * THETA["+5V_A"]


def watts(radar: bool = False, col: int = 1) -> float:
    return sum(row[col] * COST[row[0]] for row in ADDON + ((RADAR,) if radar else ())) / 1e3


def hours(base: float, extra: float = 0.0) -> float:
    return PACK_WH / (base + extra)


# --- The filters -------------------------------------------------------------------------------------------------
SCAN = 8 * FRAME  # each input is converted once in eight frames
SK_R, SK_C1, SK_C2 = 63.4e3, 4.7e-9, 3.3e-9  # two-pole Sallen-Key, unity gain, near Bessel
R_TOL, C_TOL = 0.01, 0.05
TC_RS, TC_CD = 200e3, 100e-12  # the thermocouple's two series resistors (2 x 100 k each) and the capacitor between them
MEAN_N = 8  # the firmware's running mean
# From the conversion, at tick n, to tick n + 2, which begins the period of the frame that carries it; held fixed [call].
# Not in it: that tick to the frame's first bit (at most 20 us, a target), and the frame's 16.4 us on the wire.
HANDOVER = 2 * FRAME


def _sk(w: float, r1: float, r2: float, c1: float, c2: float) -> complex:
    return 1 / complex(1 - w * w * r1 * r2 * c1 * c2, w * (r1 + r2) * c2)


def _rc(w: float, rc: float) -> complex:
    return 1 / complex(1, w * rc)


def _phase_delay(h: complex, w: float) -> float:
    return -math.atan2(h.imag, h.real) / w


def analog_delay(f: float, tc: bool = False) -> tuple[float, float, float]:
    """Phase delay in seconds at f: nominal, least and greatest over the parts' tolerances."""
    w, out = 2 * math.pi * f, []
    ends = [(1.0,) * 6] + list(itertools.product(*[(1 - t, 1 + t) for t in (R_TOL, R_TOL, C_TOL, C_TOL, R_TOL, C_TOL)]))
    for a, b, c, d, e, g in ends:
        h = _sk(w, SK_R * a, SK_R * b, SK_C1 * c, SK_C2 * d)
        if tc:
            h *= _rc(w, 2 * TC_RS * e * TC_CD * g)
        out.append(_phase_delay(h, w))
    return out[0], min(out), max(out)


MEAN_DELAY = (MEAN_N - 1) / 2 * SCAN


def total_delay(f: float, tc: bool = False) -> tuple[float, float, float]:
    return tuple(x + MEAN_DELAY + HANDOVER for x in analog_delay(f, tc))


def gain(f: float, tc: bool = False) -> float:
    w = 2 * math.pi * f
    g = abs(_sk(w, SK_R, SK_R, SK_C1, SK_C2)) * (abs(_rc(w, 2 * TC_RS * TC_CD)) if tc else 1)
    x = math.pi * f * SCAN
    return g * abs(math.sin(MEAN_N * x) / (MEAN_N * math.sin(x)))


def alias_db(f: float = 100.0) -> float:
    """The analog filter where the first band that folds onto 0 to f begins."""
    return 20 * math.log10(abs(_sk(2 * math.pi * (1 / SCAN - f), SK_R, SK_R, SK_C1, SK_C2)))


# --- Noise and range ---------------------------------------------------------------------------------------------
VREF = 4.096
ADC_NOISE = VREF / 2 / math.sqrt(2) / 10 ** (90.5 / 20)  # V rms, SNR 90.5 dB (SBAS363E p.9)
LINK_LSB = 5.0 / 32768
DIVIDER = 316 / (78.7 + 316)  # the 0 to 5 V inputs; Thevenin 63.0 kOhm
INA_G_CELL, INA_G_TC = 1 + 50e3 / 200, 1 + 50e3 / 100
INA_GBW = 1.5e6  # Hz: 15 kHz at a gain of 100, 1.5 kHz at 1,000 (typical, SBOS632); no limits are given
CELL_TOP, CELL_ZERO = 2.6, 1.0  # V at a cell's amplifier: where it clips (UNVERIFIED), and at no load
INA_E, INA_PP = 12.5e-9, 0.25e-6  # V/rtHz at 1 kHz, and Vpp 0.1 to 10 Hz (INA188, SBOS632)
INA_I = 440e-15  # A/rtHz at 1 kHz, typical, in each input (the same sheet); taken as flat below that [call]
INA_IOS = 2.5e-9  # A, greatest at 25 degC
INA_DRIFT = 0.2e-6  # V/degC, greatest (SBOS632 p.1); the INA826 first drawn has 2
CELL_N = 50 * 9.80665
CELL_UV_N = 2e-3 * EXC_V / CELL_N * 1e6  # uV per newton
FORCE_N = 25 * 4.44822  # the lever's cell, FX293X-100A-0025-L: 25 lbf over 4 V
TYPE_T = 41e-6  # V per degC near 30 degC, UNVERIFIED: the usual table value


def adc_noise(bw: float) -> float:
    """The converter's noise in 0 to bw, taken as white to half the scan rate."""
    return ADC_NOISE * math.sqrt(bw * SCAN * 2)


def johnson(r: float) -> float:
    return math.sqrt(4 * 1.380649e-23 * 300 * r)


def ina_noise(bw: float, g: float, rs: float) -> float:
    """`rs` is both wires' resistance together; each input's current noise runs through half of it."""
    white = math.hypot(INA_E, 118e-9 / g, johnson(rs), INA_I * rs / 2 * math.sqrt(2)) * math.sqrt(bw)
    return math.hypot(white, INA_PP / 6.6, adc_noise(bw) / g)


def chair_noise_n(bw: float) -> float:
    """Newtons rms in the sum of the four cells."""
    return ina_noise(bw, INA_G_CELL, 350 + 2e3) / (CELL_UV_N * 1e-6) * math.sqrt(CELLS)


SENSE_EXC, SENSE_FORCE, SENSE_PRESS = 4.99, 22.1, 4.7  # Ohm, in the return wires [call]; force's is 17.4 and then pressure's 4.7
FORCE_MA, PRESS_MA = 3.0, (3.8, 5.5)  # typical; typical and greatest (test I measures them)
CELL_PAIR_5V = 2 * 5.0 / BRIDGE_R * 1e3  # mA: a two-cell plug in a 5 V socket


def input14_mv(force_ma: float, press_ma: float) -> float:
    """mV on input 14 for the currents that leave the force and the pressure socket."""
    return force_ma * SENSE_FORCE + press_ma * SENSE_PRESS


HEALTHY_14 = tuple(input14_mv(FORCE_MA, p) for p in PRESS_MA)


# --- The clip, version A: from the hub's +5V_A ---------------------------------------------------------------------
BODY = 1000.0  # [call]
A_LEAD, A_RETURN, A_SIGNAL = 200.0, 200.0, 78.4e3  # two resistors each
ZENER_MAX = 5.6  # the second clamp, 5.1 V 5 % and its rise at 28 mA [call]
MAINS_V, MAINS_HZ = 230.0, 50.0


def fed(vs: float, r1: float, clamp: float, rest: float) -> float:
    """mA through `rest` from vs behind r1, with a clamp at the node between."""
    return min(vs * rest / (r1 + rest), clamp) / rest * 1e3


def faults_a() -> dict[str, tuple[float, float, float]]:
    """Fault: open volts on the lead; mA through BODY between the leads; mA through BODY to the hub's ground."""
    z, b = ZENER_MAX, BODY
    out = {}

    def row(name, vs=A_RAIL, r1=A_FEED, clamp=A_CLAMP, lead=A_LEAD, ret=A_RETURN):
        out[name] = (min(vs, clamp), fed(vs, r1, clamp, lead + b + ret), fed(vs, r1, clamp, lead + b))

    row("none")
    row("shunt reference open", clamp=z)
    row("half the feed resistor shorted", r1=A_FEED / 2)
    row("whole feed bridged", r1=0.001, clamp=z)
    row("half a lead resistor shorted", lead=A_LEAD / 2)
    row("both lead resistors bridged", lead=0.0)
    row("half the return resistor shorted", ret=A_RETURN / 2)
    row("whole return bridged", ret=0.0)
    row("+5V_A regulator failed, 13.95 V", vs=V14)
    row("+5V_A regulator and shunt's clamp gives way", vs=V14, clamp=z)
    row("+5V_A on the supply lead itself", r1=0.001, clamp=z, lead=0.0)
    row("+3V3 on a lead itself", vs=3.3, r1=0.001, clamp=z, lead=0.0)
    return out


# --- Version B: its own battery and an HCNR201 ------------------------------------------------------------------------
B_FRESH, B_SUPPLY = 3 * 1.65, 3.3  # three alkaline AA, unloaded and new [call]; its regulator
B_CLAMP = 6.5  # 6.2 V zener, 5 %, behind a fuse (UNVERIFIED, and unproven while the fuse blows)
B_WRONG = 12.6  # three lithium-ion cells of the same size, full
B_LEAD = B_RETURN = 49.8  # two of 24.9 Ohm each
B_WARN, B_CUT = 3.75, 3.45  # V at the battery [call]
B_ZERO, B_SPAN = 3e-6, 12e-6  # A in the photodiode at 0 V, and for 3.3 V more [call]
B_R1, B_R2 = B_SUPPLY / 12e-6, 240e3
B_C1, B_C2, B_CIN = 100e-12, 100e-12, 100e-12
B_R3, B_K1 = 175.0, (0.0032, 0.0072)  # LED resistor and its own slope; K1, 0.36 % falling at low current, to 0.72 % (UNVERIFIED)
B_LOAD = 2.0 + 2.0 + 0.3  # mA: the clip at 3.1 V (UNVERIFIED), the LED at half scale, the rest
B_MAH = 1500.0  # to 1.15 V a cell, UNVERIFIED
Q_E = 1.602e-19
BARRIER_B = 0.6e-12 + 0.6e-12  # HCNR201's greatest, and as much for the battery flag's coupler (UNVERIFIED)
STRAY_B = {"holder and the side's copper": 5e-12, "clip lead beside the other leads": 10e-12, "animal and chair to the hub's leads": 5e-12}  # [call]


def faults_b() -> dict[str, tuple[float, float, float]]:
    b, n = BODY, 1e3
    both, one = b + B_LEAD + B_RETURN, b + B_LEAD
    return {
        "none": (B_SUPPLY, B_SUPPLY / both * n, 0.0),
        "regulator failed, fresh cells": (B_FRESH, B_FRESH / both * n, 0.0),
        "both lead resistors bridged": (B_SUPPLY, B_SUPPLY / (b + B_RETURN) * n, 0.0),
        "battery on a lead itself": (B_FRESH, B_FRESH / (b + B_RETURN) * n, 0.0),
        "wrong cells": (B_SUPPLY, B_SUPPLY / both * n, 0.0),
        "barrier shorted to AGND": (B_SUPPLY, B_SUPPLY / both * n, B_SUPPLY / one * n),
        "barrier shorted to the hub's amplifier input": (B_SUPPLY, B_SUPPLY / both * n, A_RAIL / B_R2 * n),
        "barrier shorted to +5V_A": (B_SUPPLY + A_RAIL, B_SUPPLY / both * n, (B_SUPPLY + A_RAIL) / one * n),
    }


def hidden() -> dict[str, tuple[float, float, float]]:
    """A first fault that nothing shows, then a second: volts, mA between the leads, mA to the hub's ground."""
    b, n, z = BODY, 1e3, ZENER_MAX
    both, one = b + B_LEAD + B_RETURN, b + B_LEAD
    return {
        "A: +5V_A on the supply lead, then its regulator": (V14, V14 / (b + A_RETURN) * n, V14 / b * n),
        "A: reference open, then +5V_A's regulator": (z, fed(V14, A_FEED, z, A_LEAD + b + A_RETURN), fed(V14, A_FEED, z, A_LEAD + b)),
        "A: one lead resistor shorted, then +5V_A's regulator and the reference with it":
            (z, fed(V14, A_FEED, z, A_LEAD / 2 + b + A_RETURN), fed(V14, A_FEED, z, A_LEAD / 2 + b)),
        "A: one return resistor shorted, then +5V_A on a lead": (A_RAIL, A_RAIL / (b + A_RETURN / 2) * n, A_RAIL / b * n),
        "A: both zeners open, then +5V_A's regulator and the reference with it":
            (V14, fed(V14, A_FEED, 99, A_LEAD + b + A_RETURN), fed(V14, A_FEED, 99, A_LEAD + b)),
        "B: barrier at AGND, then a battery on a lead": (B_FRESH, B_FRESH / (b + B_RETURN) * n, B_FRESH / b * n),
        "B: barrier at +5V_A, then a battery on a lead": (B_FRESH + A_RAIL, B_FRESH / (b + B_RETURN) * n, (B_FRESH + A_RAIL) / b * n),
        "B: barrier at +5V_A, then +5V_A's regulator": (B_SUPPLY + V14, B_SUPPLY / both * n, (B_SUPPLY + V14) / one * n),
        "B: barrier at AGND, then 230 V on the hub's ground": (MAINS_V, B_SUPPLY / both * n, MAINS_V / (b + B_RETURN) * n),
        "B: clamp open, then wrong cells": (B_SUPPLY, B_SUPPLY / both * n, 0.0),
        "B: regulator failed, then wrong cells": (B_CLAMP, B_CLAMP / both * n, 0.0),
        "B: regulator failed, then wrong cells, until the fuse is open": (B_WRONG, B_WRONG / both * n, 0.0),
        "B: battery on the supply lead, then wrong cells": (B_CLAMP, B_CLAMP / (b + B_RETURN) * n, 0.0),
        "B: battery on the supply lead, then wrong cells, until the fuse is open": (B_WRONG, B_WRONG / (b + B_RETURN) * n, 0.0),
    }


def watch_trip() -> tuple[float, float, float]:
    """Volts on version A's supply lead that trip the proposed TLV3012: nominal, least, greatest (1 % resistors, the reference's limits)."""
    top, low, ref, ref_lo, ref_hi = 260e3, 100e3, 1.242, 1.208, 1.276  # TLV3012 data sheet
    return (ref * (1 + top / low), ref_lo * (1 + top * 0.99 / (low * 1.01)), ref_hi * (1 + top * 1.01 / (low * 0.99)))


def b_volts(clip: float) -> float:
    """At the converter for a clip's output in volts."""
    return (B_ZERO + clip / B_R1) * B_R2


def b_delay() -> tuple[float, float]:
    """Seconds the barrier's stages add: nominal, and half their spread (R 1 %, C 5 %, K1 over its range)."""
    slow = [B_C1 * B_R3 / k for k in B_K1]
    fixed = A_SIGNAL * B_CIN + B_R2 * B_C2
    return fixed + sum(slow) / 2, fixed * (R_TOL + C_TOL) + (max(slow) - min(slow)) / 2


def b_noise(bw: float) -> float:
    """V rms at the clip's output, 0 to bw. The LED's own low-frequency noise cancels in the servo as far as
    the two photodiodes match; what is left is UNVERIFIED."""
    i = B_ZERO + 1.65 / B_R1
    white = math.hypot(math.sqrt(4 * Q_E * i) * B_R1, math.sqrt(2) * johnson(B_R1), 2 * 28e-9) * math.sqrt(bw)
    return math.hypot(white, 2 * 6.1e-6 / 6.6, adc_noise(bw) * B_R1 / B_R2)


def barrier_ua(c: float, v: float = MAINS_V, f: float = MAINS_HZ) -> float:
    return 2 * math.pi * f * c * v * 1e6


# --- Parts (one board; DigiKey, one piece, USD, read 2026-12-25; the design's section 10 is held to this list) ------
PARTS = (
    ("ADS8332IPW", 2, 23.02), ("INA188IDR", 5, 5.01), ("MCP6004-I/ST", 3, 0.53), ("REF3440TIDBVR", 2, 4.32),
    ("TPS22943DCKR", 1, 1.41), ("TPS3839K50DBZR", 1, 0.53), ("LP5907MFX-2.5/NOPB", 1, 0.89),
    ("BAV199LT1G", 14, 0.16),
    ("BHR-12-VUA", 1, 0.61), ("FCS-12-SG", 2, 0.43), ("HR30-6R-6S(71)", 1, 11.76),
    ("MPJ-T-F", 1, 5.71),
)
UNPRICED = (("TPS22941DCKR", 2), ("MCP6001T-I/OT", 1), ("B3B-PH-K", 1), ("ESD2CANFD24DBZRQ1", 10))  # no price or stock read at DigiKey
M12_SOCKETS, M12_EACH = 5, 25.18  # Phoenix 1419690, proposed for the lab; RSP Supply's page, 2026-12-27
PARTS_A = (("LM4040B41IDBZR", 1, 0.84), ("BZT52C5V1-TP", 2, 0.14))
PARTS_B = (
    ("HCNR201-500E", 1, 6.59), ("MCP6002-I/SN", 2, 0.42), ("TPS7A4901DGNR", 1, 3.68), ("1SMA5920BT3G", 1, 0.56), ("F0603G0R10FNTR", 1, 1.08), ("TLV3012AIDBVR", 2, 3.24),
    ("VO617A-3X007T", 1, 0.42), ("BSS84-7-F", 1, 0.26), ("BX0013/1", 1, 28.07), ("LR6XWA/BXU", 3, 0.49),
)
PARTS_C = (("MEJ2S0505SC", 1, 10.42), ("AMC1311DWV", 1, 9.67))


def parts_price(parts=PARTS) -> float:
    return sum(n * p for _, n, p in parts)


def ina_delay(g: float) -> float:
    """Seconds the amplifier's own bandwidth adds, taken as one pole."""
    return g / (2 * math.pi * INA_GBW)


def cell_clip_n(g: float) -> float:
    return (CELL_TOP - CELL_ZERO) / g / (CELL_UV_N * 1e-6)


def lag_delay(f: float, tau: float) -> float:
    """Phase delay of a sensor's own first-order lag, in seconds."""
    return math.atan(2 * math.pi * f * tau) / (2 * math.pi * f)


def junction_c(rail: str, ma: float) -> float:
    return CASE_C + ma / 1e3 * DROP[rail] * THETA[rail]


# MEJ2S0505SC: its sheet's figures hold from 10 % of 400 mA; taken at 75 % efficiency there, which flatters it. UNVERIFIED.
ISO_MIN_MA = 0.1 * 400 / 0.75


# --- The frame ----------------------------------------------------------------------------------------------------
def frame_us(n_ch: int, baud: float = 25e6) -> float:
    return (9 + 2 * n_ch) * 10 / baud * 1e6


def main() -> None:
    print("Rail     hub max  room   add-on typ / max  with radar   (mA)")
    for rail in ("+3V3", "+5V_A", "+12V_A"):
        print(f"{rail:7} {hub_load(rail):7.1f} {room(rail):6.1f} {addon_load(rail):8.1f} / {addon_load(rail, 2):.1f}"
              f" {addon_load(rail, 2, True):10.1f}   {COST[rail]:.1f} mW per mA")
    for radar in (False, True):
        w = watts(radar)
        print(f"add-on{' and radar' if radar else ''}: {w:.2f} W; hours " + ", ".join(
            f"{hours(b):.1f} -> {hours(b, w):.1f} at {b} W" for b in HUB_W))
    print(f"bridges: {BRIDGES_MA:.1f} mA, {BRIDGES_MA * COST['+3V3']:.0f} mW; at 5 V from +5V_A "
          f"{CELLS * 5 / BRIDGE_R * 1e3:.1f} mA, {CELLS * 5 / BRIDGE_R * 1e3 * COST['+5V_A']:.0f} mW")
    print(f"greatest load: {watts(False, 2):.2f} W, with radar {watts(True, 2):.2f} W")
    end = (READ_START + READ_BITS / SCLK) * 1e6
    print(f"frame: conversion {CONV * 1e6:.2f} us, read {READ_BITS / SCLK * 1e6:.2f} us, ends at {end:.2f}; "
          f"converters awake {AWAKE:.0%}; link {frame_us(16):.1f} us at 16 channels")
    print(f"each input {1 / SCAN:.0f} times a second; alias {alias_db():.1f} dB")
    for name, tc in (("0-5 V inputs, chair", False), ("breath probe", True)):
        for f in (1, 10, 50):
            a, t = analog_delay(f, tc), total_delay(f, tc)
            print(f"{name:20} {f:3} Hz: analog {a[0] * 1e3:.3f} ({a[1] * 1e3:.3f} to {a[2] * 1e3:.3f}), total "
                  f"{t[0] * 1e3:.3f} ({t[1] * 1e3:.3f} to {t[2] * 1e3:.3f}) ms, gain {gain(f, tc):.4f}")
    print(f"mean {MEAN_DELAY * 1e3:.2f} ms, handover {HANDOVER * 1e3:.2f} ms; gain at 100 Hz {gain(100):.3f}")
    print(f"ADC noise {ADC_NOISE * 1e6:.0f} uV; in 50 Hz {adc_noise(50) * 1e6:.1f} uV, 100 Hz {adc_noise(100) * 1e6:.1f} uV")
    print(f"pulse in 50 Hz: {adc_noise(50) / DIVIDER * 1e6:.1f} uV at the clip; divider {DIVIDER:.4f}")
    print(f"lever in 100 Hz: {adc_noise(100) / DIVIDER / 4 * FORCE_N * 1e3:.2f} mN; link step {LINK_LSB / 4 * FORCE_N * 1e3:.1f} mN")
    n = ina_noise(20, INA_G_TC, 2 * TC_RS)
    print(f"probe in 20 Hz: {n * 1e9:.0f} nV, {n / TYPE_T * 1e3:.1f} mdegC; gain {INA_G_TC:.0f}, range "
          f"+-{(VREF / 2 - 0.15) / INA_G_TC * 1e3:.2f} mV")
    print(f"chair: {CELL_UV_N:.1f} uV/N, gain {INA_G_CELL:.0f}, {chair_noise_n(20) * 1e3:.0f} mN in 20 Hz, "
          f"{chair_noise_n(50) * 1e3:.0f} mN in 50 Hz; cell full scale {CELL_UV_N * CELL_N * INA_G_CELL / 1e6:.2f} V")
    print(f"chair, a cell's excitation lost: {EXC_V / BRIDGE_R * SENSE_EXC * 1e3:.0f} of {BRIDGES_MA * SENSE_EXC:.0f} mV")
    print(f"cells clip at {cell_clip_n(INA_G_CELL):.0f} N ({cell_clip_n(1 + 50e3 / 124):.0f} at a gain of 404); link's greatest sum {4.75 / 4e-3:.0f} N")
    print(f"amplifier's own delay: probe {ina_delay(INA_G_TC) * 1e3:.3f} ms, total {(total_delay(10, True)[0] + ina_delay(INA_G_TC)) * 1e3:.2f}; "
          f"cells {ina_delay(INA_G_CELL) * 1e3:.3f} ms, total {(total_delay(10)[0] + ina_delay(INA_G_CELL)) * 1e3:.2f}")
    peak, mean = sensor_short_ma()
    print(f"+5V_A with one sensor cable shorted: {peak:.0f} mA for {CELL_ON * 1e3:.0f} ms at most, {mean:.0f} mA on average; "
          f"junction {junction_c('+5V_A', mean):.0f} degC on the average, {junction_c('+5V_A', peak):.0f} if it stayed on")
    print(f"drift for 10 degC: {INA_DRIFT * 10 / (CELL_UV_N * 1e-6):.2f} N a cell; INA826 {2e-6 * 10 / (CELL_UV_N * 1e-6):.1f} N; "
          f"probe {INA_DRIFT * 10 / TYPE_T:.3f} degC; range +-{(VREF / 2 - 0.25) / INA_G_TC / TYPE_T:.0f} degC, "
          f"less {INA_IOS * TC_RS / TYPE_T:.0f} degC of offset at most from the amplifier's own input currents")
    print(f"return sense: force {3 * SENSE_FORCE:.0f} mV, pressure {3.8 * SENSE_PRESS:.0f} to {5.5 * SENSE_PRESS:.0f} mV")
    for t, name in ((0.1, "IT-18, 0.1 s"), (5e-3, "SDP816, 5 ms")):
        print(f"{name}: own delay " + ", ".join(f"{lag_delay(f, t) * 1e3:.1f} ms at {f} Hz" for f in (1, 10, 50)))
    for r in (False, True):
        ma = hub_load("+3V3") + addon_load("+3V3", 2, r)
        print(f"+3V3 regulator at {ma:.0f} mA{' (radar)' if r else ''}: junction {junction_c('+3V3', ma):.0f} degC")
    print(f"a leak on the force or pressure cable shows from {leak_seen_ma():.0f} mA, at {leak_c(leak_seen_ma()):.0f} degC and the highest +14 V; at 80 mA {leak_c(80):.0f} degC")
    peak, mean = cell_short_ma()
    print(f"a chair-cell cable shorted: +3V3 at {peak:.0f} mA for {CELL_ON * 1e3:.0f} ms at most, {mean:.0f} mA on average; "
          f"junction {junction_c('+3V3', mean):.0f} degC on the average, {junction_c('+3V3', peak):.0f} if it stayed on")
    typ = peak - CELL_LIM + 65
    print(f"a leak just under the switch's limit, steady: {junction_c('+3V3', peak):.0f} degC at 80 mA, {junction_c('+3V3', typ):.0f} at 65")
    bridges = BRIDGES_MA * 1.02 * 402 / 396
    print(f"start-up: {(40 - bridges) * 5 / 3.3:.0f} uF at most behind the switch; cells on +5V_A instead: "
          f"{BRIDGES_MA * (COST['+5V_A'] - COST['+3V3']) / 1e3:.2f} W more, "
          f"{hub_load('+5V_A') + addon_load('+5V_A', 2) - 3.0 - 5.5 + bridges + 80:.0f} mA with a force or pressure cable shorted")
    print(f"input 14: healthy {HEALTHY_14[0]:.0f} to {HEALTHY_14[1]:.0f} mV; cells in the force socket {input14_mv(CELL_PAIR_5V, 0):.0f}, "
          f"in the pressure socket {input14_mv(0, CELL_PAIR_5V):.0f}; pressure in the force socket {input14_mv(PRESS_MA[0], 0):.0f} to {input14_mv(PRESS_MA[1], 0):.0f}")
    boost = sum(hub_load(r) + addon_load(r, 2) for r in ("+12V_A", "+12V_PH", "+5V_A") if r in COST or hub_load(r))
    print(f"M12 sockets: {M12_SOCKETS} x ${M12_EACH} = ${M12_SOCKETS * M12_EACH:.0f}; rings {M12_SOCKETS * 23} mm; the boost converter at most {boost:.0f} mA; not priced: {UNPRICED}")
    iso = ISO_MIN_MA * COST["+5V_A"] / 1e3
    print(f"isolated converter at its least load: {ISO_MIN_MA:.0f} mA, {iso:.2f} W; hours {hours(2.0, watts() + iso):.1f} at 2.0 W")
    print(f"version A draws {A_MA:.1f} mA, {A_MA * COST['+5V_A']:.0f} mW; short of its leads "
          f"{A_RAIL / (A_FEED + A_LEAD + A_RETURN) * 1e3:.1f} mA; without it hours {hours(2.0, watts() - A_MA * COST['+5V_A'] / 1e3):.1f}")
    for name, table in (("A", faults_a()), ("B", faults_b()), ("hidden", hidden())):
        for k, (v, i, g) in table.items():
            print(f"{name}: {k}: {v:.2f} V, {i:.1f} mA between leads, {g:.2f} mA to hub ground")
    print(f"A: AGND lost, ground lead at 1.25 V: {1.25 / (BODY + A_RETURN) * 1e3:.1f} mA; signal lead {A_RAIL / A_SIGNAL * 1e3:.2f} mA, "
          f"at 13.95 V {V14 / A_SIGNAL * 1e3:.2f} mA")
    print(f"mains on the hub's ground, A: {MAINS_V / (BODY + A_RETURN) * 1e3:.0f} mA rms, "
          f"{MAINS_V * math.sqrt(2) / (BODY + A_RETURN) * 1e3:.0f} peak; B {barrier_ua(BARRIER_B):.2f} uA in the couplers, {barrier_ua(BARRIER_B + sum(STRAY_B.values())):.2f} with stray; C {barrier_ua(5.5e-12):.2f} uA")
    print(f"the same through a touched shield, no resistor: {MAINS_V / BODY * 1e3:.0f} mA rms, {MAINS_V * math.sqrt(2) / BODY * 1e3:.0f} peak")
    print(f"A, the proposed watch on the supply lead: trips at {', '.join(f'{v:.2f}' for v in watch_trip())} V (nominal, least, greatest)")
    print("B at the converter: " + ", ".join(f"{b_volts(v):.2f} V for {v} V" for v in (0, 0.3, 1.65, 3.3)))
    d, e = b_delay()
    print(f"B: delay adds {d * 1e3:.3f} +- {e * 1e3:.3f} ms; noise in 50 Hz {b_noise(50) * 1e6:.1f} uV; "
          f"LED {15e-6 / B_K1[0] * 1e3:.1f} mA at most; {B_MAH / B_LOAD:.0f} h")
    print(f"parts: common {parts_price():.2f}, A {parts_price(PARTS_A):.2f}, B {parts_price(PARTS_B):.2f}, C {parts_price(PARTS_C):.2f}; "
          f"with A {parts_price() + parts_price(PARTS_A):.2f}, with B {parts_price() + parts_price(PARTS_B):.2f}")
    print(f"isolated converter: {barrier_ua(4e-12, 5, 45e3):.1f} uA per 5 V at 45 kHz through 4 pF")


if __name__ == "__main__":
    main()
