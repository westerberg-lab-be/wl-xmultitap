"""The add-on board's one sheet (hardware/addon/addon.kicad_sch): the booth's sensors on the hub's J601.

    sockets (leads from the rear panel) -> protection -> front ends -> two ADS8332 in a chain -> J601

The design, with every value's reason: docs/superpowers/specs/2026-12-25-addon-board-design.md. `INPUTS` is its table
of converter inputs (section 2); the M12 sockets' contacts stand in section 3, and this board carries headers.

One ground plane, AGND. GND comes only to the header, two diodes and one capacitor: they meet at the hub's star point.
The clip near the animal is NOT settled here. Version A's parts are drawn and marked "not fitted"; version B, or an
amplifier of its own, goes on a small board of its own at the header "clip module", so that its barrier crosses no copper
of this board.
"""

from __future__ import annotations

from addon_lib import LIB
from hub_common import Sheet
from sheet_panel import HEADER
from sheet_power import LDO_FP

C0603 = "Capacitor_SMD:C_0603_1608Metric"
SOT23 = "Package_TO_SOT_SMD:SOT-23"
YAGEO, MURATA, PANASONIC, TI = "YAGEO", "Murata Electronics", "Panasonic Electronic Components", "Texas Instruments"

# Converter input (design section 2) -> the net at its pin. 1 to 8 are the first chip's IN0 to IN7, 9 to 16 the second's.
INPUTS = {1: "FORCE_F", 2: "SENS_5V_M", 3: "CELL_2V5_M", 4: "PROBE_LV_F", 5: "PULSE_F", 6: "PROBE_F", 7: "PRESS_F", 8: "CELL1_F",
          9: "CELL2_F", 10: "CELL3_F", 11: "CELL4_F", 12: "RADAR1_F", 13: "RADAR2_F", 14: "SENS_I_M", 15: "CLIP_M", 16: "CELL_I_M"}
IN_PINS = ("24", "1", "2", "3", "4", "5", "6", "7")  # IN0 to IN7 (SBAS363E p.4)

_CAPS = {"22p": "GCM1885C1H220JA16D", "100p": "GCM1885C1H101JA16D", "1n": "GCM1885C1H102JA16D", "3.3n": "GCM1885C1H332JA16D", "4.7n": "GCM1885C1H472JA16D",
         "10n": "GCM188R71H103KA37D", "100n": "C0603X104K5RACTU", "1u": "GCJ188R71E105KA01D", "10u": "12105C106K4Z2A"}
# Soft-ended (the lab's standard for new boards, 2026-12-27): 100 nF 50 V X7R, KEMET C1013 p.1 and 8; 1 uF 25 V X7R, Murata; 10 uF
# 50 V X7R, KYOCERA AVX. Chosen by wl-xarcade and wl-orchestrator from the makers' sheets, their second reading still to come. An
# ordinary part must not be fitted instead. The others are on signals, behind 330 ohm or more: a crack there heats nothing.
SOFT = {"100n": "KEMET", "1u": MURATA, "10u": "KYOCERA AVX"}
C1210 = "Capacitor_SMD:C_1210_3225Metric"


def _code(v: str) -> str:
    for u in ("k", "M"):
        if v.endswith(u):
            return v[:-1].replace(".", u.upper()) + ("" if "." in v else u.upper())
    return v.replace(".", "R") if "." in v else v + "R"


class Addon:
    """The sheet with this board's own way of naming a passive's part number."""

    def __init__(self, s: Sheet):
        self.s = s

    def r(self, value: str, a: str, b: str, version: str | None = None, size: str = "0603") -> str:
        props = {"MPN": f"RC{size}FR-07{_code(value)}L", "Manufacturer": YAGEO, "Tolerance": "1%"}
        if value == "1":  # pulse-rated, 0.75 W, the hub's own choice for its end of the ribbon (its sheet read by wl-xcon, 2026-12-28)
            props = {"MPN": "CRCW12061R00FKEAHP", "Manufacturer": "Vishay Dale", "Tolerance": "1%"}
        if value == "150":  # YAGEO's: none at DigiKey, 2026-12-26 (hub_common._PRECISE)
            props = {"MPN": "ERA-3AEB151V", "Manufacturer": PANASONIC, "Tolerance": "0.1%"}
        if value == "0":
            props = {"MPN": "RC0603JR-070RL", "Manufacturer": YAGEO}
        if version:
            props["Version"] = version
        fp = {"0603": "Resistor_SMD:R_0603_1608Metric", "1206": "Resistor_SMD:R_1206_3216Metric"}[size]
        return self.s.part("Device", "R", value, {"1": a, "2": b}, fp, "R", props, dnp=version is not None)

    def c(self, value: str, a: str, b: str, version: str | None = None) -> str:
        props = {"MPN": _CAPS[value], "Manufacturer": SOFT.get(value, MURATA)}
        if value in SOFT:
            props["Termination"] = "soft (flexible); no ordinary part instead"
        if version:
            props["Version"] = version
        return self.s.part("Device", "C", value, {"1": a, "2": b}, C1210 if value == "10u" else C0603, "C", props, dnp=version is not None)

    def u(self, sym: str, nets: dict, fp: str, mpn: str, maker: str, prefix: str = "U", lib: str = LIB, version: str | None = None) -> str:
        props = {"MPN": mpn, "Manufacturer": maker}
        if version:
            props["Version"] = version
        return self.s.part(lib, sym, sym, nets, fp, prefix, props, dnp=version is not None)

    def header(self, kind: str, function: str, nets: list[str | None], version: str | None = None) -> str:
        n = len(nets)
        fp, mpn, maker = {
            "xh": (f"Connector_JST:JST_XH_B{n}B-XH-A_1x{n:02d}_P2.50mm_Vertical", f"B{n}B-XH-A", "JST"),
            "ph": (f"Connector_JST:JST_PH_B{n}B-PH-K_1x{n:02d}_P2.00mm_Vertical", f"B{n}B-PH-K", "JST"),
            "mc": (f"Connector_Phoenix_MC:PhoenixContact_MC_1,5_{n}-G-3.81_1x{n:02d}_P3.81mm_Horizontal", f"MC 1,5/{n}-G-3,81",
                   "Phoenix Contact")}[kind]
        props = {"Function": function, "Manufacturer": maker}
        # Phoenix's type name is no order code (it has commas); its number is still to be looked up.
        props["Type" if kind == "mc" else "MPN"] = mpn
        if version:
            props["Version"] = version
        return self.s.part("Connector_Generic", f"Conn_01x{n:02d}", function, {str(i + 1): x for i, x in enumerate(nets)}, fp, "J",
                           props, dnp=version is not None)

    def esd(self, a: str, b: str | None, version: str | None = None) -> None:
        self.u("ESD2CANFD24", {"1": a, "2": b, "3": "AGND"}, SOT23, "ESD2CANFD24DBZRQ1", TI, "D", "wl-xmultitap", version)

    def clamp(self, net: str, version: str | None = None) -> None:
        """Low-leakage diodes from `net` to AGND and to +5V_A."""
        self.u("BAV199", {"3": net, "2": "+5V_A", "1": "AGND"}, SOT23, "BAV199LT1G", "onsemi", "D", version=version)

    def reference(self, net: str) -> None:
        """One converter's own 4.096 V, with 100 nF at its output; the 10 uF stands at the converter's REF+."""
        self.u("REF3440T", {"4": "+5V_A", "3": None, "1": None, "6": net, "5": None, "2": "AGND"}, "Package_TO_SOT_SMD:SOT-23-6", "REF3440TIDBVR", TI)
        self.c("100n", "+5V_A", "AGND")
        self.c("100n", net, "AGND")

    def divider(self, sensor: str, node: str) -> None:
        """x 0.80 into the filter's first node: 78.7 k and 316 k look like 63.0 k."""
        self.r("78.7k", sensor, node)
        self.r("316k", node, "AGND")
        self.clamp(node)

    def quad(self, amps: list[tuple[str, str, str]]) -> None:
        """Four amplifiers: (in+, in-, out) each."""
        pins = (("3", "2", "1"), ("5", "6", "7"), ("10", "9", "8"), ("12", "13", "14"))
        nets = {p: n for ps, ns in zip(pins, amps) for p, n in zip(ps, ns)}
        self.u("MCP6004", {**nets, "4": "+5V_A", "11": "AGND"}, "Package_SO:TSSOP-14_4.4x5mm_P0.65mm", "MCP6004-I/ST", "Microchip Technology")
        self.c("100n", "+5V_A", "AGND")

    def filter(self, name: str) -> tuple[str, str, str]:
        """The two-pole low-pass (63.4 k, 4.7 n, 3.3 n) from node NAME_1 to the converter's pin; returns its amplifier.
        The first resistor stands before NAME_1: a divider's 63.0 k, or 63.4 k from an amplifier."""
        self.r("63.4k", f"{name}_1", f"{name}_2")
        self.c("4.7n", f"{name}_1", f"{name}_O")
        self.c("3.3n", f"{name}_2", "AGND")
        self.r("330", f"{name}_O", f"{name}_F")
        self.c("1n", f"{name}_F", "AGND")
        return f"{name}_2", f"{name}_O", f"{name}_O"

    def ina(self, inp: str, inn: str, rg: str, out: str, ref: str, tag: str) -> None:
        self.u("INA188", {"3": inp, "2": inn, "1": f"{tag}_RGA", "8": f"{tag}_RGB", "7": "+5V_A", "6": out, "5": ref, "4": "AGND"},
               "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm", "INA188IDR", TI)
        self.r(rg, f"{tag}_RGA", f"{tag}_RGB")
        self.c("100n", "+5V_A", "AGND")


def build(s: Sheet) -> None:
    b = Addon(s)
    # --- J601's ribbon. The nets on it carry the hub's names; behind 330 ohm (10 mA into a converter without supply; its sheet gives no such limit, UNVERIFIED) this board's.
    b.s.part("Connector_Generic", "Conn_02x06_Odd_Even", "hub J601", {**HEADER, "9": "HUB_5V", "8": "HUB_3V3"}, "Connector_IDC:IDC-Header_2x06_P2.54mm_Vertical", "J",
             {"MPN": "BHR-12-VUA", "Function": "hub J601"})
    for net in ("HUB_5V", "HUB_3V3", "+5V_A", "+3V3", "AGND", "GND"):
        s.flag(net)
    for hub in ("EXP_CONVST", "EXP_SCLK", "EXP_MOSI", "EXP_CS"):
        b.r("330", hub, hub.replace("EXP_", "ADC_"))
    b.r("33", "ADC_SDO", "EXP_MISO")
    b.u("BAV199", {"3": "AGND", "2": "GND", "1": "GND"}, SOT23, "BAV199LT1G", "onsemi", "D")  # both ways between the grounds
    b.c("10n", "AGND", "GND")  # the way back for the digital edges
    b.c("10u", "+5V_A", "AGND")
    b.c("10u", "+3V3", "AGND")
    s.newline()

    # --- The converters' supplies: VBD only once +5V_A stands (SBAS363E p.44).
    b.u("TPS3839DBZ", {"1": "AGND", "2": "A5_GOOD", "3": "+5V_A"}, SOT23, "TPS3839K50DBZR", TI, lib="Power_Supervisor")
    b.c("100n", "+5V_A", "AGND")
    b.r("100k", "A5_GOOD", "AGND")  # with no +5V_A the watcher's output is undefined: VBD stays off
    b.u("TPS22943", {"5": "+3V3", "4": "A5_GOOD", "2": "AGND", "1": "ADC_VBD", "3": None}, "Package_TO_SOT_SMD:SOT-353_SC-70-5", "TPS22943DCKR", TI)
    b.c("1u", "+3V3", "AGND")
    b.reference("VREF1")
    s.newline()

    # --- The two converters. Chip 1's result goes through chip 2: SDO -> 1 k -> CDI, pin 9.
    for chip, (cdi, sdo) in enumerate((("CHAIN_IN", "CHAIN_1"), ("CHAIN_2", "ADC_SDO"))):
        nets = {pin: INPUTS[8 * chip + i + 1] for i, pin in enumerate(IN_PINS)}
        mux = f"MUX{chip + 1}"
        b.u("ADS8332", {**nets, "23": "AGND", "22": mux, "21": mux, "18": f"VREF{chip + 1}", "19": "AGND", "17": "+5V_A", "16": "ADC_VBD",
                        "8": "ADC_RESET_N", "15": "ADC_CONVST", "11": "ADC_CS", "10": "ADC_SCLK", "12": "ADC_MOSI", "13": sdo, "9": cdi,
                        "20": "AGND", "14": "AGND"}, "Package_SO:TSSOP-24_4.4x7.8mm_P0.65mm", "ADS8332IPW", TI)
        # 1 uF at VBD, not the sheet's 10: with the 2.2 k below it then falls with +5V_A at power-down
        # (over it by 0.4 to 0.8 V for some milliseconds at the very end, calculated; bring-up measures it).
        # The capacitors of its reference, which is its own: 10 uF is required at REF+ (SBAS363E 9.4.1), and one REF3440 is stable with
        # 10 uF at most (SBAS804G p.7), beside the 0.1 uF its own sheet asks for (9.2.2.1).
        for net, val in (("+5V_A", "10u"), ("+5V_A", "100n"), ("ADC_VBD", "1u"), ("ADC_VBD", "100n"), (f"VREF{chip + 1}", "10u"), (f"VREF{chip + 1}", "100n")):
            b.c(val, net, "AGND")
    b.r("10k", "CHAIN_IN", "AGND")
    b.r("1k", "CHAIN_1", "CHAIN_2")
    b.c("22p", "CHAIN_2", "AGND")
    b.r("100k", "CHAIN_2", "AGND")  # both outputs float while the chips are not selected
    b.r("100k", "ADC_SDO", "AGND")
    b.r("2.2k", "ADC_VBD", "AGND")
    b.r("10k", "ADC_VBD", "ADC_RESET_N")
    b.c("10n", "ADC_RESET_N", "AGND")
    # 10 k, to win against the RP2350's own pull-down (36 k at least) before its firmware sets the pins.
    b.r("10k", "ADC_VBD", "ADC_CS")
    b.r("10k", "ADC_VBD", "ADC_CONVST")
    b.r("100k", "ADC_SCLK", "AGND")
    b.r("100k", "ADC_MOSI", "AGND")
    s.newline()

    # --- Lever force and breath pressure: one switch that retries, as the cells' does (steady, a short would hold the hub's
    # regulator at 122 degC in 45 degC air); each its own return resistor.
    b.u("TPS22941", {"5": "+5V_A", "4": "AGND", "2": "AGND", "1": "SENS_SW", "3": None}, "Package_TO_SOT_SMD:SOT-353_SC-70-5", "TPS22941DCKR", TI)
    b.c("1u", "+5V_A", "AGND")
    b.c("1u", "SENS_SW", "AGND")
    # A leak under the switch's limit (80 mA) never trips it and heats the hub's regulator: across 10 ohm it takes input 2 out of
    # its band, so that the hub can say "unplug the sensors now". In use the sensors' 9 mA drop 0.09 V, which input 2 divides out.
    b.r("10", "SENS_SW", "SENS_5V")
    # No capacitor on the sockets' side: one of 1 uF there swings to -4 V when a cable is shorted to its shield, and the switch's output
    # with it to -0.7 V, where -0.3 is its limit (SLVS832D, 7.1; ARITH). The switch's own stands before the resistor.
    b.header("xh", "lever force", ["SENS_5V", "FORCE_SIG", "FORCE_RTN"])
    b.header("xh", "breath pressure", ["SENS_5V", None, "PRESS_SIG", None, "PRESS_RTN"])
    b.esd("FORCE_SIG", "SENS_5V")
    b.esd("PRESS_SIG", "SENS_5V")
    # Input 14 is the sum of 22.1 ohm x force and 4.7 ohm x pressure: force's return goes through pressure's. A shorted
    # force cable just under the switch's limit keeps 80 mA flowing: 0.11 W, so a 1206.
    b.r("17.4", "FORCE_RTN", "PRESS_RTN", size="1206")
    b.r("4.7", "PRESS_RTN", "AGND", size="1206")
    # The monitors have 100 ohm and 1 uF: the converter's own charge, taken 6,250 times a second, then moves them by 0.1 mV.
    b.r("100", "FORCE_RTN", "SENS_I_M")
    b.c("1u", "SENS_I_M", "AGND")
    # Input 2 at x 0.75, full at 5.46 V: +5V_A is 5.06 V nominal and up to 5.27 (0.75 ms).
    b.r("1k", "SENS_5V", "SENS_5V_M")
    b.r("3.01k", "SENS_5V_M", "AGND")
    b.c("1u", "SENS_5V_M", "AGND")
    b.divider("FORCE_SIG", "FORCE_1")
    b.divider("PRESS_SIG", "PRESS_1")
    s.newline()

    # --- The chair's cells: a switch that retries, 2.5 V, four amplifiers.
    b.u("TPS22941", {"5": "+3V3", "4": "AGND", "2": "AGND", "1": "CELL_3V3", "3": None}, "Package_TO_SOT_SMD:SOT-353_SC-70-5", "TPS22941DCKR", TI)
    b.c("1u", "+3V3", "AGND")  # at each switch's input (SLVS832D 9.1.4)
    # Four on each side of the regulator, two of each at the end of this file: it wants 2.2 to 10 uF (SBVS121E p.5), and four keep 3.06
    # with their tolerance and temperature taken off; three would keep 2.30, before the voltage takes its part.
    b.c("1u", "CELL_3V3", "AGND")
    b.c("1u", "CELL_3V3", "AGND")
    # It bears 36 V (SBVS121E p.5), so that the cells stay at 2.5 V when a failed converter in the hub puts the pack's 16.8 V on +3V3:
    # the animal sits on them (the design, section 0). 1.194 V x (1 + 11k/10k) = 2.51 V (Equation 2); its divider, the capacitors
    # of its reference and its feedback, and two more 1 uF on each side stand at the end of this file.
    b.u("TPS7A4901", {"8": "CELL_3V3", "5": "CELL_3V3", "6": "CELL_NR", "3": None, "7": None, "1": "CELL_2V5", "2": "CELL_FB", "4": "AGND",
                      "9": "AGND"}, LDO_FP, "TPS7A4901DGNR", TI, lib="wl-xmultitap")
    b.c("1u", "CELL_2V5", "AGND")
    b.c("1u", "CELL_2V5", "AGND")
    b.r("4.99", "CELL_RTN", "AGND")
    b.r("100", "CELL_RTN", "CELL_I_M")
    b.c("1u", "CELL_I_M", "AGND")
    # The sockets hang on CELL_EXC, 4.7 ohm behind the regulator (the resistor stands at the end of this file): input 3 reads there,
    # what the bridges get.
    # 1 k: the cells' 2.5 V stands before +5V_A does, and then feeds a converter without supply: 1.9 mA at most.
    b.r("1k", "CELL_EXC", "CELL_2V5_M")
    b.c("1u", "CELL_2V5_M", "AGND")
    for a, c in ((1, 2), (3, 4)):
        b.header("xh", f"chair cells {a} and {c}", ["CELL_EXC", f"CELL{a}_P", f"CELL{a}_N", f"CELL{c}_P", f"CELL{c}_N", "CELL_RTN"])
    b.esd("CELL_EXC", "CELL_RTN")
    for n in (1, 2, 3, 4):
        p, m = f"CELL{n}_P", f"CELL{n}_N"
        b.esd(p, m)
        # Any cut wire takes the amplifier to its low end (tools/addon_input_faults.py); the other way round, a cut minus
        # wire reads 2.6 to 3.0 V, a believable load.
        b.r("10M", p, "AGND")
        b.r("10M", m, "CELL_EXC")
        b.r("1k", p, f"{p}A")
        b.r("1k", m, f"{m}A")
        b.clamp(f"{p}A")
        b.clamp(f"{m}A")
        b.c("10n", f"{p}A", f"{m}A")
        b.ina(f"{p}A", f"{m}A", "200", f"CELL{n}_A", "V1R0", f"CELL{n}")
        b.r("63.4k", f"CELL{n}_A", f"CELL{n}_1")
    s.newline()

    # --- The breath probe, a thermocouple, drawn as if its tip were bare and touched an animal at the hub's ground. 30 M to
    # +5V_A and 20 M to AGND set its level (2.0 V) and pull a cut lead apart; 200 k a wire limit what a failed amplifier can
    # send. No clamps to +5V_A here: each would be one more part whose failure feeds the lead, and 200 k protects as well.
    b.header("ph", "breath probe", ["PROBE_P", "PROBE_N", "PROBE_SH"])  # the shield, through resistors of its own (drawn last)
    b.esd("PROBE_P", "PROBE_N")
    b.r("10M", "+5V_A", "PROBE_UP1")
    b.r("10M", "PROBE_UP1", "PROBE_UP2")
    b.r("10M", "PROBE_UP2", "PROBE_P")
    b.r("10M", "PROBE_N", "PROBE_DN")
    b.r("10M", "PROBE_DN", "AGND")
    for w in "PN":
        b.r("100k", f"PROBE_{w}", f"PROBE_{w}M")
        b.r("100k", f"PROBE_{w}M", f"PROBE_{w}A")
    b.c("100p", "PROBE_PA", "PROBE_NA")
    b.ina("PROBE_PA", "PROBE_NA", "100", "PROBE_A", "V2R0", "PROBE")
    # Mains hum: the lead hangs on 12 M, and its own metre may be unshielded. Fitted only if the bench asks for it; it then
    # sends its charge (1 nF at 2 V) through whatever the tip touches.
    b.c("1n", "PROBE_N", "AGND", "if hum")
    b.r("63.4k", "PROBE_A", "PROBE_1")
    # The level itself, midway between the amplifier's two gain pins: a tip that touches pulls it down. From one pin alone, hum
    # common to both wires would leak into the reading (0.5 degC at 0.12 V, the review of 2026-12-27).
    b.r("200k", "PROBE_RGA", "PROBE_L")
    b.r("200k", "PROBE_RGB", "PROBE_L")
    b.c("10n", "PROBE_L", "AGND")
    b.u("MCP6001", {"3": "PROBE_L", "4": "PROBE_LEVEL", "1": "PROBE_LEVEL", "5": "+5V_A", "2": "AGND"}, "Package_TO_SOT_SMD:SOT-23-5",
        "MCP6001T-I/OT", "Microchip Technology")
    b.c("100n", "+5V_A", "AGND")
    b.r("330", "PROBE_LEVEL", "PROBE_LV_F")
    b.c("1n", "PROBE_LV_F", "AGND")
    # Half the reference, and 1.0 V under the cells: each behind an amplifier, since the INA188's REF pin needs a stiff source.
    b.r("10k", "VREF1", "V2R0_IN")
    b.r("10k", "V2R0_IN", "AGND")
    b.c("100n", "V2R0_IN", "AGND")
    b.r("10k", "VREF1", "V1R0_IN")
    b.r("3.24k", "V1R0_IN", "AGND")
    b.c("100n", "V1R0_IN", "AGND")
    s.newline()

    # --- Trial inputs (the radar on its own battery): no supply goes out.
    b.header("xh", "trial", ["RADAR1", "AGND", None, None, None, None, "RADAR2", "AGND"])
    b.esd("RADAR1", "RADAR2")
    b.divider("RADAR1", "RADAR1_1")
    b.divider("RADAR2", "RADAR2_1")
    s.newline()

    # --- The clip. Neither version is chosen: everything here is drawn "not fitted", marked with its version.
    clip_version_a(b)
    b.header("mc", "clip module", ["MOD_5V", "AGND", "MOD_PULSE", "AGND", "MOD_FLAG"], "clip module")
    b.r("120", "+5V_A", "MOD_5V", "clip module", size="1206")  # 0.23 W into a short, of 0.25
    b.r("63.4k", "MOD_PULSE", "PULSE_1", "clip module")
    b.r("10k", "MOD_FLAG", "CLIP_M", "clip module")
    b.clamp("PULSE_1")
    b.c("10n", "CLIP_M", "AGND")
    # With no version fitted, input 5 rests at 0 V; 10 M beside 63 k moves the filter by nothing that counts.
    b.r("10M", "PULSE_1", "AGND")
    b.r("10M", "CLIP_M", "AGND")
    s.newline()

    # --- Ten filters and the two reference buffers, in three packages.
    amps = [b.filter(n) for n in ("FORCE", "PRESS", "PULSE", "PROBE", "CELL1", "CELL2", "CELL3", "CELL4", "RADAR1", "RADAR2")]
    amps += [("V2R0_IN", "V2R0", "V2R0"), ("V1R0_IN", "V1R0", "V1R0")]
    for i in range(0, 12, 4):
        b.quad(amps[i:i + 4])
    b.reference("VREF2")  # last, so that every other chip keeps its number
    # The probe's shield, last for the same reason: 200 k to AGND, as each of its wires has, so that a hub ground gone wrong
    # sends microamperes and not a milliampere through an animal that touches it (wl-xspectator's question, 2026-12-27).
    b.r("100k", "PROBE_SH", "PROBE_SM")
    b.r("100k", "PROBE_SM", "AGND")
    b.esd("PROBE_SH", "PROBE_SH")
    # Between the cells' regulator with its capacitors and the sockets, last too: with nothing here, a supply wire shorted to the shield
    # swings the regulator's output to -2 V through the cable's inductance; -0.3 V is its limit (SNVS798, 5.1). With 4.7 ohm it
    # stays at 0 V or more, and at -0.03 V with twice the inductance assumed (6 uH, 0.05 ohm, 0.7 uF; ARITH).
    b.r("4.7", "CELL_2V5", "CELL_EXC")
    # In each supply wire of the ribbon, last too: with the ribbon shorted, this board's own capacitors would swing its 5 V to -4.4 V and
    # its 3.3 V to -3.0 V, where its chips bear -0.3. With 1 ohm both stay at 0 V or more, to 1 uH (ARITH). A 1206, for the pulse: 5 A, some 20 us.
    b.r("1", "HUB_5V", "+5V_A", size="1206")
    b.r("1", "HUB_3V3", "+3V3", size="1206")
    # The rest of the cells' regulator, last so that every other part keeps its number.
    b.c("1u", "CELL_3V3", "AGND")
    b.c("1u", "CELL_2V5", "AGND")
    b.c("10n", "CELL_NR", "AGND")
    b.c("10n", "CELL_2V5", "CELL_FB")
    b.r("11k", "CELL_2V5", "CELL_FB")
    b.r("10k", "CELL_FB", "AGND")
    b.c("1u", "CELL_3V3", "AGND")
    b.c("1u", "CELL_2V5", "AGND")
    s.newline()
    for net in ("+5V_A", "ADC_VBD", "VREF1", "VREF2", "V2R0", "V1R0", "SENS_5V", "CELL_3V3", "CELL_2V5", "CLIPA_REF", "+3V3",
                "A5_GOOD", "SENS_I_M", "CELL_I_M", "ADC_CONVST", "ADC_SCLK", "ADC_MOSI", "ADC_CS", "ADC_SDO", "AGND"):
        s.part("Connector", "TestPoint", net, {"1": net}, "TestPoint:TestPoint_Pad_D1.5mm", "TP")
    s.note("wl-xmultitap add-on board: the booth's sensors on the hub's J601. Generated by hardware/gen/gen_addon.py.",
           "The clip's version is not chosen: its parts are not fitted, and no board goes near an animal before the owner decides.",
           "CLIP: version A's parts OR a module at 'clip module', NEVER BOTH: any part of A would be a path around B's barrier.",
           "Never plug this board into an unkeyed J601 (the design, section 0).")


def clip_version_a(b: Addon) -> None:
    """Design section 7, version A: fed by the hub through resistors in pairs, so no one bridge gets past a limit."""
    v = "clip A"
    b.r("150", "+5V_A", "CLIPA_FEED", v)
    b.r("150", "CLIPA_FEED", "CLIPA_REF", v)
    b.r("0", "CLIPA_REF", "CLIPA_LM", v)  # taken out for the bench check of the two zeners
    b.u("LM4040", {"1": "CLIPA_LM", "2": "AGND", "3": "AGND"}, SOT23, "LM4040B41IDBZR", TI, version=v)
    for _ in range(2):
        b.s.part("Device", "D_Zener", "5.1V", {"1": "CLIPA_REF", "2": "AGND"}, "Diode_SMD:D_SOD-123", "D",
                 {"MPN": "BZT52C5V1-TP", "Manufacturer": "Micro Commercial Components", "Version": v}, dnp=True)
    b.c("1u", "CLIPA_REF", "AGND", v)
    b.r("100", "CLIPA_REF", "CLIPA_LEAD", v)
    b.r("100", "CLIPA_LEAD", "CLIPA_VP", v)
    b.header("mc", "clip, version A", ["CLIPA_VP", None, "CLIPA_SIG", None, "CLIPA_RTN", "AGND"], v)
    b.esd("CLIPA_VP", "CLIPA_SIG", v)
    b.r("100", "CLIPA_RTN", "CLIPA_BACK", v)
    b.r("100", "CLIPA_BACK", "AGND", v)
    b.r("39.2k", "CLIPA_SIG", "CLIPA_MID", v)
    b.r("39.2k", "CLIPA_MID", "PULSE_1", v)
    b.r("316k", "PULSE_1", "AGND", v)
    b.r("100k", "CLIPA_RTN", "CLIP_M", v)
    # The watch on the supply lead that the design proposes to the qualified person.
    w = "clip A watch"
    b.r("130k", "CLIPA_VP", "WATCH_MID", w)
    b.r("130k", "WATCH_MID", "WATCH_IN", w)
    b.r("100k", "WATCH_IN", "AGND", w)
    b.u("TLV3012", {"3": "WATCH_IN", "4": "WATCH_REF", "5": "WATCH_REF", "6": "+3V3", "1": "WATCH_OUT", "2": "AGND"},
        "Package_TO_SOT_SMD:SOT-23-6", "TLV3012AIDBVR", TI, version=w)
    b.c("100n", "+3V3", "AGND", w)
    b.c("100n", "+3V3", "AGND", w)
    b.u("BAV199", {"1": "WATCH_OUT", "3": "CLIP_M", "2": "CLIP_M"}, SOT23, "BAV199LT1G", "onsemi", "D", version=w)
