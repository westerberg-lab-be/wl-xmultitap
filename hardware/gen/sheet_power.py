"""Sheet "power": the two V-mount bays, an ideal diode per bay, bulk capacitance, the switching
pre-regulators and the low-noise linear regulators (design section 9). Values and their sources are
in docs/hardware/parts.md ("Power"); the arithmetic is there too.

    bay A, bay B -> LM74700-Q1 + SQ2318CES each -> VBUS (11-16.8 V, the pack bus)
    VBUS -> TPS62913 buck, 2.2 MHz fixed, on above about 13.9 V, off below 11.0 V -> +5V0
    +5V0 -> TPS259474L electronic fuse, 1.67 A, latches off -> P14_5V; a TLV809E lets the boost start after the inverter
    P14_5V -> TPS65131 boost and inverter, power save off -> +14V, -14V
    +14V -> TPS7A4901 x3 -> +12V_A (analog), +12V_PH (phantom, sheet "mics"), +5V_A (ADC)
    -14V -> TPS7A3001 -> -12V_A
    +5V0 -> TLV70233 -> +3V3 (MCU, fiber link, DAC, comparators); +5V0 also lights the edge LEDs

The four analog regulators' grounds (their GND pins, pads, dividers and capacitors) are AGND: they
stand on the analog side, in the ADC's corner, and only the pre-regulated +-14 V crosses the split
to them, beside the star point (Task 15e, review I-5).
"""

from __future__ import annotations

from hub_common import SOFT, Sheet

TITLE = "power"
FILE = "power.kicad_sch"

C0603 = "Capacitor_SMD:C_0603_1608Metric"
C0805 = "Capacitor_SMD:C_0805_2012Metric"
C1206 = "Capacitor_SMD:C_1206_3216Metric"
C1210 = "Capacitor_SMD:C_1210_3225Metric"
# The buck's output capacitors (Task 15e, review I-6): SLVSFP4B section 6.3 asks 40 uF effective at
# least (8.2.2.2.3, p.25), and its Table 8-1 uses three 22 uF. Three 22 uF 10 V X7R 1210s
# (KEMET C1210X226K8RACTU, soft-ended, 2026-12-27; Murata's GCM32ER71A226KE12L before): the maker's own curve for this part
# number loses 21 % at 5 V (its specification sheet, p.2, generated 2026-12-26), 17.4 uF; with -10 % tolerance and a further 13 % at a
# ripple of almost nothing (p.3), three keep about 41 uF (ARITH; parts.md; XH-058).
COUT = "22u 10V"
# U103's own output, before its cut-off U112 (branch hub-cutoff, 2026-12-28): the pack's voltage stands here if U103 fails with its upper
# switch shorted, so its capacitors bear 25 V. Everything else hangs on +5V0, behind U112.
RAW = "P5V0_OUT"
COUT_RAW = "22u 25V"
# The boost's and the inverter's rectifiers (Task 15e, review M-9): the inverter's sees VIN + |VNEG|,
# 5 + 14 = 19 V, against the MBRM120's 20 V. DFLS160 (Diodes Inc., DS30548 Rev. 10-2, November 2026;
# DFLS140 until 2026-12-27, out of stock): 60 V VRRM and 1.0 A IF(AV) (p.2), PowerDI123, the large pad the cathode (p.4, "Suggested Pad
# Layout": X1 2.40 cathode, X 1.05 anode), KiCad's D_PowerDI-123 alike.
RECTIFIER = ("DFLS160", {"MPN": "DFLS160-7"})
BACKFEED = ("MBR0520L", {"MPN": "MBR0520LT1G"})
# SMBJ12A (Vishay 88392): 12 V standoff, 13.3 to 14.7 V at 1 mA, 19.9 V at 30.2 A.
TVS = ("SMBJ12A", {"MPN": "SMBJ12A-E3/52"})
# The TPS65131's inductors, TDK's B82462G4 (6.3 x 6.3 x 3.0 mm; Isat 1.8 A min, 2.2 A typ; 40 mOhm max;
# B82462G4 data sheet, June 2026, p.4), on TDK's own land pattern (p.3; hardware review 2, B-1).
L_SWITCHER = "wl-xmultitap:L_TDK_B82462G4"
L_SWITCHER_MPN = "B82462G4472M000"  # SLVS493E Table 8-2; land pattern: TDK B82462G4 data sheet, June 2026, p.3
# The analog LDOs' HVSSOP-8 with TI's thermal vias in and beside the exposed pad (SBVS121E p.30; review
# 2, N-23): hub_lib.EP_VIAS.
LDO_FP = "wl-xmultitap:HVSSOP-8-1EP_3x3mm_P0.65mm_EP1.57x1.89mm_TIVias"
# The TPS65131's own 5 V, behind its current switch (U110, the sheet's last parts).
SWITCHED = "P14_5V"
BULK = "Capacitor_THT:CP_Radial_D10.0mm_P5.00mm"


def _bay(s: Sheet, bay: str) -> None:
    pack = f"BAY_{bay}"
    s.part("wl-xmultitap", "LM74700DDF", "LM74700-Q1",  # the 8-pin package: the 6-pin one has no stock (parts.md)
           {"5": pack, "8": "VBUS", "6": f"P_GATE_{bay}", "4": f"P_VCAP_{bay}", "1": pack, "2": "GND", "3": None, "7": None},
           "wl-xmultitap:DDF0008A", "U", {"MPN": "LM74700QDDFRQ1"})
    s.c("220n", f"P_VCAP_{bay}", pack)  # VCAP to ANODE, 0.1 uF minimum (SNOSD17G p.5): 100 nF keeps 0.077
    s.part("wl-xmultitap", "SQ2318CES", "SQ2318CES", {"1": f"P_GATE_{bay}", "2": pack, "3": "VBUS"},
           "Package_TO_SOT_SMD:SOT-23", "Q", {"MPN": "SQ2318CES-T1_GE3", "Note": "no substitute without asking: the avalanche rating matters"})
    # The pack's own voltage, read by GPIO26/27 (ADC0/1, not 5 V tolerant): 16.8 V reads 2.56 V.
    s.r("1M", pack, f"{pack}_SENSE")
    s.r("180k", f"{pack}_SENSE", "GND")
    s.c("100n", f"{pack}_SENSE", "GND")
    s.flag(pack)


def test_point(s: Sheet, net: str) -> str:
    """A bring-up test point on `net` (Task 15e, review M-7): a 1.5 mm pad on the top, no part."""
    return s.part("Connector", "TestPoint", net, {"1": net}, "TestPoint:TestPoint_Pad_D1.5mm", "TP")


def build(s: Sheet) -> None:
    # Both bays' wiring comes to the board at one connector (the plan's Task 15): the holders sit on
    # the case, reachable without moving it (design section 10), and each pack's return has its own pin.
    s.part("Connector_Generic", "Conn_01x04", "V-mount bays", {"1": "BAY_A", "2": "GND", "3": "GND", "4": "BAY_B"},
           "Connector_JST:JST_XH_B4B-XH-A_1x04_P2.50mm_Vertical", "J",
           {"MPN": "B4B-XH-A", "Note": "wired to the two V-mount plates, SWIT S-7000S, through a fuse and 1 ohm each"})
    _bay(s, "A")
    _bay(s, "B")
    s.newline()
    # Bulk on the pack bus: 2 x 470 uF (ARITH in parts.md: the swap is the ideal diodes' handover).
    s.cp("470u 25V", "VBUS", "GND", BULK)
    s.cp("470u 25V", "VBUS", "GND", BULK)
    s.flag("VBUS")
    s.flag("GND")

    # TPS62913 buck to +5V0. S-CONF to VIN: 2.2 MHz, no spread spectrum, no sync (SLVSFP4B Table 7-1).
    s.part("Regulator_Switching", "TPS62913", "TPS62913",
           {"6": "VBUS", "1": "P5V0_EN", "2": "P5V0_SW", "3": RAW, "4": "GND", "5": "P5V0_PG",
            "7": "GND", "8": "P5V0_NRSS", "9": "P5V0_FB", "10": "VBUS"},
           "Package_DFN_QFN:Texas_RPU0010A_VQFN-HR-10_2x2mm_P0.5mm", "U", {"MPN": "TPS62913RPUR"})
    s.c("10u 50V", "VBUS", "GND", C1210, SOFT["10u 50V", "1210"])
    s.c("10u 50V", "VBUS", "GND", C1210, SOFT["10u 50V", "1210"])
    s.c("100n 50V", "VBUS", "GND", "Capacitor_SMD:C_0402_1005Metric", SOFT["100n 50V", "0402"])  # across VIN and PGND (gen_pcb, N-15)
    s.l("2.2u", "P5V0_SW", RAW, "wl-xmultitap:L_Bourns_SRP3212A")  # Bourns' own layout (hub_lib)
    s.c(COUT_RAW, RAW, "GND", C1210, SOFT[COUT_RAW, "1210"])
    s.c(COUT_RAW, RAW, "GND", C1210, SOFT[COUT_RAW, "1210"])
    s.r("52.3k", RAW, "P5V0_FB")  # VOUT = 0.8 V x (1 + 52.3k/10k) = 4.98 V (ARITH)
    s.r("10k", "P5V0_FB", "GND")
    s.c("4.7n", "P5V0_NRSS", "GND")
    # EN/SYNC as the hub's undervoltage lockout (Task 15j, hardware review 5's m-4; V-mount packs since 2026-12-27; ARITH in
    # parts.md, "The rails"): off at 0.90 V x 12.3 = 11.05 V at the bus (10.64 to 11.51 V worst case). On at 13.88 V (13.05 to
    # 14.47): PG, low until +5V0 is up, sets the third resistor (the sheet's last) across the lower one.
    s.r("115k", "VBUS", "P5V0_EN", props={"Tolerance": "0.1%"})
    s.r("10.2k", "P5V0_EN", "GND", props={"Tolerance": "0.1%"})
    s.flag(RAW)
    s.newline()

    # TPS65131 boost (+14V) and inverter (-14V), after SLVS493E Figure 8-1 without Q1 (BSW open),
    # power save off (PSP = PSN = GND) so neither converter bursts at an audio rate.
    s.part("wl-xmultitap", "TPS65131", "TPS65131",
           {"1": "P14_LP", "24": "P14_LP", "2": "GND", "3": "GND", "4": "P14_VIN", "5": SWITCHED,
            "6": SWITCHED, "7": None, "8": "P14_ENP", "9": "GND", "10": "P14_VIN", "11": "GND",
            "12": None, "20": None, "13": "P14_LN", "14": "P14_LN", "15": "-14V", "16": "P14_FBN",
            "17": "P14_VREF", "18": "P14_CN", "19": "GND", "21": "P14_CP", "22": "P14_FBP",
            "23": "+14V", "25": "GND"},
           "wl-xmultitap:VQFN-24-1EP_4x4mm_P0.5mm_EP2.45x2.45mm_PasteOffVias", "U",
           {"MPN": "TPS65131RGER"})
    s.r("100", SWITCHED, "P14_VIN")  # R7
    s.c("100n", "P14_VIN", "GND")  # C3
    s.flag("P14_VIN")
    s.c("4.7u", SWITCHED, "GND", C0805)  # C1
    s.c("4.7u", SWITCHED, "GND", C0805)  # C2
    s.l("4.7u", SWITCHED, "P14_LP", L_SWITCHER, {"MPN": L_SWITCHER_MPN})
    s.two("D_Schottky", RECTIFIER[0], "+14V", "P14_LP", "Diode_SMD:D_PowerDI-123", "D", RECTIFIER[1])  # K, A
    s.r("909k", "+14V", "P14_FBP")  # VPOS = 1.213 V x (1 + 909k/86.6k) = 13.95 V (ARITH)
    s.r("86.6k", "P14_FBP", "GND")
    s.c("6.8p", "+14V", "P14_FBP")  # C9
    s.c("220n", "P14_VREF", "GND")  # C8
    s.r("105k", "P14_VREF", "P14_FBN")  # R4
    s.r("1.21M", "P14_FBN", "-14V")  # R3: VNEG = -1.213 V x 1.21M/105k = -13.98 V (ARITH)
    s.c("7.5p", "P14_FBN", "-14V")  # C10
    s.c("10n", "P14_CP", "GND")  # C6
    s.c("4.7n", "P14_CN", "GND")  # C7
    s.l("4.7u", "P14_LN", "GND", L_SWITCHER, {"MPN": L_SWITCHER_MPN})
    s.two("D_Schottky", RECTIFIER[0], "P14_LN", "-14V", "Diode_SMD:D_PowerDI-123", "D", RECTIFIER[1])  # K, A
    for rail in ("+14V", "-14V"):
        for _ in range(4):  # C4, C5: 4 x 4.7 uF each (Table 8-2)
            s.c("4.7u 25V", rail, "GND", C1206)
    s.flag("+14V")
    s.flag("-14V")
    s.newline()

    # The low-noise linear regulators. TPS7A49: VOUT = 1.194 V x (1 + R1/R2) (SBVS121E Equation 2).
    for rail, r1, mpn in (("+12V_A", "90.9k", "TPS7A4901DGNR"), ("+12V_PH", "90.9k", "TPS7A4901DGNR"),
                          ("+5V_A", "32.4k", "TPS7A4901DGNR")):
        tag = rail.strip("+").replace("V_", "V")
        s.part("wl-xmultitap", "TPS7A4901", "TPS7A4901",
               {"8": "+14V", "5": "+14V", "6": f"P{tag}_NR", "3": None, "7": None, "1": rail,
                "2": f"P{tag}_FB", "4": "AGND", "9": "AGND"},
               LDO_FP, "U", {"MPN": mpn})
        s.c("10u 25V", "+14V", "AGND", C1206)
        s.c("10u 25V", rail, "AGND", C1206)
        s.c("10n", f"P{tag}_NR", "AGND")
        s.r(r1, rail, f"P{tag}_FB")
        s.r("10k", f"P{tag}_FB", "AGND")
        s.c("10n", rail, f"P{tag}_FB")  # CFF, 10 nF (section 9.1.4)
    # TPS7A3001: -12 V from R1 = 93.1k, R2 = 10k (SBVS125D Table 2).
    s.part("wl-xmultitap", "TPS7A3001", "TPS7A3001",
           {"8": "-14V", "5": "-14V", "6": "P12VN_NR", "3": None, "7": None, "1": "-12V_A",
            "2": "P12VN_FB", "4": "AGND", "9": "AGND"},
           LDO_FP, "U", {"MPN": "TPS7A3001DGNR"})
    s.c("10u 25V", "-14V", "AGND", C1206)
    s.c("10u 25V", "-12V_A", "AGND", C1206)
    s.c("10n", "P12VN_NR", "AGND")
    s.r("93.1k", "-12V_A", "P12VN_FB")
    s.r("10k", "P12VN_FB", "AGND")
    s.c("10n", "-12V_A", "P12VN_FB")
    # +3V3: TLV70233 from +5V0 (SLVSAG6D p.3: IN 1, GND 2, EN 3, NC 4, OUT 5); a TPS7A2033, the same pins, until
    # 2026-12-27 (out of stock until May 2027; parts.md, "The replacements").
    s.part("Regulator_Linear", "TLV70233_SOT23-5", "TLV70233",
           {"1": "+5V0", "2": "GND", "3": "+5V0", "4": None, "5": "+3V3"},
           "Package_TO_SOT_SMD:SOT-23-5", "U", {"MPN": "TLV70233DBVR"})
    s.c("1u", "+5V0", "GND", props=SOFT["1u", "0603"])
    s.c("1u", "+3V3", "GND")
    s.c("10u", "+3V3", "GND", C0805)
    s.note("Pack bus VBUS: either pack runs the hub through its own ideal diode; no priority logic (section 9).",
           "Converters: TPS62913 at 2.2 MHz and TPS65131 in fixed-frequency mode; not synchronized to the frame",
           "rate, because the MCU that would clock them is powered by them (parts.md, XH-024).")
    s.newline()
    # Added in Task 15e, last so no earlier reference moves: the buck's third output capacitor (I-6)
    # and the digital side's rails' test points (M-7). The fiducials are the board's own (gen_pcb.py).
    s.c(COUT_RAW, RAW, "GND", C1210, SOFT[COUT_RAW, "1210"])
    for net in ("VBUS", "+5V0", "+14V", "-14V", "+3V3", "GND"):
        test_point(s, net)
    # Task 15j (hardware review 5), last so no earlier reference moves.
    # m-4: the lockout's hysteresis: PG (open drain, low while the buck is off or its output is low) to EN.
    s.r("93.1k", "P5V0_EN", "P5V0_PG")
    # m-2: a mic pin at +15 V feeds +12V_PH back; with the hub off its regulator's OUT may stand only 0.3 V
    # above IN (SBVS121E section 6.1). MBR0520LT1G: 0.300 V maximum at 100 mA (MBR0520LT1/D Rev. 7, October 2024,
    # p.2), against the 40 mA two pins feed.
    s.two("D_Schottky", BACKFEED[0], "+14V", "+12V_PH", "Diode_SMD:D_SOD-123", "D", BACKFEED[1])  # K, A
    # m-3: a mic pin forced to -15 V at once empties 44 uF of coupling capacitors into -12V_A: held by a
    # 12 V TVS, and its regulator's body by a Schottky to -14V, so U104's VNEG stays inside -17 V.
    s.two("D_Schottky", RECTIFIER[0], "-12V_A", "-14V", "Diode_SMD:D_PowerDI-123", "D", RECTIFIER[1])  # K, A
    s.two("D_Zener", TVS[0], "AGND", "-12V_A", "Diode_SMD:D_SMB", "D", TVS[1])  # K, A
    # The repair before the first order (December 2026), last so no earlier reference moves.
    # LM74700-Q1's section 11 (SNOSD17G p.22): "an input ceramic bypass capacitor higher than 22 nF" when the supply is more than
    # a few inches away, as each pack is: 100 nF from ANODE to ground at each controller.
    for bay in ("A", "B"):
        s.c("100n", f"BAY_{bay}", "GND", props=SOFT["100n", "0603"])
    # A dead short on +14 V runs from +5V0 through L102 and D101, past the TPS65131's own switch, and nothing ended it. An
    # electronic fuse before all of that converter (TI SLVSFC9C): over its limit until its timer has run it opens and stays open
    # (p.30), over twice the limit at once (p.34), until its input has gone away or EN has been under 0.45 V (p.38). EN hangs
    # on its input, so only the hub's own 5 V going away starts it again, and no firmware takes part.
    # It gives the start's current: a TPS2553-1 at 1.2 or 1.6 A didn't (parts.md, "The +-14 V converter's switch").
    s.part("wl-xmultitap", "TPS259474L", "TPS259474L",
           {"1": "P14_UVLO", "2": "GND", "3": "P14_FAULT_N", "4": "P14_PGTH", "5": "+5V0", "6": SWITCHED, "7": None, "8": "GND",
            "9": "P14_ILIM", "10": "P14_ITIMER"}, "wl-xmultitap:RPW0010A", "U", {"MPN": "TPS259474LRPWR"})
    s.c("1u", "+5V0", "GND", props=SOFT["1u", "0603"])
    s.r("2k", "P14_ILIM", "GND", props={"Tolerance": "0.1%"})  # 3334 / 2000 = 1.67 A (Equation 5, p.30)
    # PG, an open drain: low until the switch is fully on, and low once it has tripped (Table 7-5): to the MCU's GPIO16, up to its
    # own +3V3 and never to 5 V.
    s.r("10k", "P14_FAULT_N", "+3V3", "Resistor_SMD:R_0402_1005Metric")  # at the MCU's pin, where only an 0402 has room
    s.c("1u", SWITCHED, "GND")
    s.c("10n", "P14_ITIMER", "GND")  # 8.4 ms, 4.6 ms at the least (p.10, p.30)
    s.r("22k", "+5V0", "P14_UVLO")  # on at 3.84 V, off at 3.49 V; and EN stays under the 5 V its table recommends (p.7)
    s.r("10k", "P14_UVLO", "GND")
    s.r("22k", SWITCHED, "P14_PGTH")  # the same two: good over 3.84 V
    s.r("10k", "P14_PGTH", "GND")
    # Boost and inverter together ask 3.4 A of the 5 V converter at their start: more than it surely gives beside the rest. So ENP
    # waits for a supervisor, 6.5 to 13.5 ms after P14_5V has passed 2.64 V, when the inverter (ENN on P14_VIN) stands. This way
    # round because +14V already has 4.3 V through L102 and D101, while an idle inverter would leave -12V_A to float up.
    s.part("wl-xmultitap", "TLV809E", "TLV809E", {"1": "GND", "2": "P14_ENP", "3": SWITCHED}, "Package_TO_SOT_SMD:SOT-23", "U",
           {"MPN": "TLV809EC26DBZR"})
    s.c("220n", SWITCHED, "GND")  # "a minimum 0.1-uF" (SLVSES2, p.24)
    # When +14V or P14_5V is shorted, U110 opens but L102 still carries up to 15 A and pulls P14_5V below ground: 3 V and more, where
    # U110's OUT stands 0.3 V (SLVSFC9C p.7). The sheet asks for this diode, output to ground, "physically close to the OUT pins" (p.60).
    # It holds 0.45 V (hardware/gen/short_undershoot.py).
    s.two("D_Schottky", "STPS30L30DJF", SWITCHED, "GND", "wl-xmultitap:D_PowerFLAT_5x6", "D", {"MPN": "STPS30L30DJF-TR"})  # K, A
    # The cut-off (branch hub-cutoff, 2026-12-28), last so no earlier reference moves. U103 with its upper switch shorted, or R105 open, puts
    # the pack's voltage on its output, and no fuse opens below about 1 A. A second TPS259474L (SLVSFC9C) between that and all of +5V0:
    # - OVLO (2): over 5.68 to 5.89 V it opens, 1.2 us typical (p.9, p.11), and closes again under 5.16 to 5.37 V: always over what a sound U103
    #   holds, 5.12 V, so a mistaken cut ends by itself. This isn't latched, so a hub that was cut off goes to repair (docs/bring-up.md, "Battery rules").
    # - ILM (9): 750 ohm, 3.96 to 4.84 A (p.9), and at once over twice that (typical).
    # - dVdt (7): 1 nF, about 2 V/ms, so U103 starts into its own capacitors first.
    # Its peak behind it: docs/hardware/parts.md, "The 5 V cut-off". PG (3) goes nowhere: when it speaks, the MCU is dead.
    s.c(COUT_RAW, RAW, "GND", C1210, SOFT[COUT_RAW, "1210"])  # the fourth: 40 uF at U103 at the worst (SLVSFP4B p.4)
    s.part("wl-xmultitap", "TPS259474L", "TPS259474L",
           {"1": "P5V0_UVLO", "2": "P5V0_OVLO", "3": None, "4": "GND", "5": RAW, "6": "+5V0", "7": "P5V0_DVDT", "8": "GND",
            "9": "P5V0_ILIM", "10": "P5V0_ITIMER"}, "wl-xmultitap:RPW0010A", "U", {"MPN": "TPS259474LRPWR"})
    s.c("100n", RAW, "GND", props=SOFT["100n", "0603"])
    s.c(COUT, "+5V0", "GND", C1210, SOFT[COUT, "1210"])
    s.c(COUT, "+5V0", "GND", C1210, SOFT[COUT, "1210"])
    s.r("43k", RAW, "P5V0_OVLO", props={"Tolerance": "0.1%"})
    s.r("11.3k", "P5V0_OVLO", "GND", props={"Tolerance": "0.1%"})
    s.r("22k", RAW, "P5V0_UVLO")  # on at 3.84 V, off at 3.49 V, as U110; 5.3 V at the pin with a pack behind a dead U103, of 6.5
    s.r("10k", "P5V0_UVLO", "GND")
    s.r("750", "P5V0_ILIM", "GND")
    # 21 to 75 ms over the limit (p.10, p.30), 39 typical: longer than U110's 16, so an overload of the +-14 V opens U110 and leaves the hub on
    s.c("47n", "P5V0_ITIMER", "GND", props=SOFT["47n", "0603"])
    s.c("1n", "P5V0_DVDT", "GND")
    # When U112 opens, L101 still carries up to 31 A: without a clamp P5V0_OUT rings to 31 V (hardware/gen/cutoff.py), over the 28 its IN
    # bears (SLVSFC9C p.7) and the 25 of the capacitors. SMCJ17A: 17 V stand-off, over a full pack, so it is off again afterwards; 18.9 to
    # 20.9 V at 1 mA, 27.6 V at 54.3 A (Vishay 88394, 09-Jan-2024, p.2, read 2026-12-28).
    s.two("D_Zener", "SMCJ17A", RAW, "GND", "Diode_SMD:D_SMC", "D", {"MPN": "SMCJ17A-E3/57T"})  # K, A
    s.c("10n", "P5V0_UVLO", "GND")  # holds the pin under its 6.5 V while the peak lasts: it would see 7.8 at 25 V
    test_point(s, RAW)
