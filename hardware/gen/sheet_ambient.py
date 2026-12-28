"""Sheet "ambient": the hub's end of the ambient light sensor's cable (design section 5.5), the sensor's
own board (hardware/amb/, `build_board`) and the air sensor's (hardware/air/, `build_air`).

    hub: I2C0 (I2C_SDA, I2C_SCL; 4.7 kOhm pull-ups on sheet "mcu") -> PCA9615 -> JST XH header -> round socket, cable
    amb: JST XH header -> PCA9615 -> I2C (3.3 kOhm pull-ups) -> OPT4001 (ADDR to GND: address 1000100, 0x44)
                                                    -> TLA2024 at 0x48: the door, alone
                                                    -> TLA2024 at 0x49: the air sensor (3 inputs), the spare switch
                                                    -> two links, not fitted -> the spare bus connector
    air: HDC3120 on a short lead: humidity and temperature as shares of its supply, no bus

The cable is a shielded M8 cable with 8 poles between two round sockets, each on a lead into its board's 7-pin header (CABLE; the
PI, 2026-12-27: no RJ45 but for networks). Its pairs are not twisted: docs/bring-up.md, 5.9, tests it. Each end of each pair is terminated as NXP's PCA9615 data sheet
(Rev. 2, p.9) gives for VDD(B) = 5 V and Cat 5: 600 ohm (604, E96) from VDD(B) to D+, 120 ohm across,
600 ohm from D- to ground, 100 ohm in parallel. VDD(B) is 5 V at both ends: the hub's +5V0 through its
own TPS2553 (130 mA, FAULT on GPIO22), so a shorted cable cannot pull +5V0 down. The sensor board makes
its 3.3 V with an LP5907 (SNVS798Q), whose 10 uF at most the hub's +3V3 is over.

The cable's ground is the hub's GND, which meets AGND only at the star point (design section 11); the
shield joins the case at the hub's panel socket and is left open at the sensor, so it carries no ground current. The header's pin 1
is CASE at the hub and stays unwired in the lead.
"""

from __future__ import annotations

from hub_common import SOFT, Sheet
from sheet_power import test_point
from sheet_booth import current_limited_switch

TITLE = "ambient"
FILE = "ambient.kicad_sch"

C0603 = "Capacitor_SMD:C_0603_1608Metric"
R1206 = "Resistor_SMD:R_1206_3216Metric"
C0805 = "Capacitor_SMD:C_0805_2012Metric"

# Header pin -> signal, the same at both ends; parts.md's table in "PCA9615" holds it. Each pair has two pins side by
# side, the ground lies between the pairs, and the 5 V and the shield are at the two ends.
CABLE = {"1": "SH", "2": "DSCLP", "3": "DSCLM", "4": "GND", "5": "DSDAP", "6": "DSDAM", "7": "5V"}
R_BIAS = "604"  # NXP's 600 ohm, E96
R_TERM = "120"


def dic_end(s: Sheet, side: str, vdd_a: str, vdd_b: str, sda: str, scl: str, shield: str | None, plug: str) -> None:
    """One end of the differential I2C link: PCA9615, both pairs' terminations, ESD, and the header, whose 5 V pin is on `plug`."""
    d = {k: f"{side}_{k}" for k in ("DSCLP", "DSCLM", "DSDAP", "DSDAM")}
    d.update({"5V": plug, "GND": "GND", "SH": shield})
    s.part("Connector_Generic", "Conn_01x07", "ambient cable", {pin: d[sig] for pin, sig in CABLE.items()},
           "Connector_JST:JST_XH_B7B-XH-A_1x07_P2.50mm_Vertical", "J",
           {"MPN": "B7B-XH-A", "Function": "ambient light cable", "Note": "a lead to the round socket; never the battery's plug"})
    s.part("Interface", "PCA9615DP", "PCA9615", {"1": vdd_a, "2": sda, "3": vdd_a, "4": scl, "5": "GND",
                                                  "6": d["DSCLM"], "7": d["DSCLP"], "8": d["DSDAP"],
                                                  "9": d["DSDAM"], "10": vdd_b},
           "Package_SO:TSSOP-10_3x3mm_P0.5mm", "U", {"MPN": "PCA9615DPZ"})
    s.c("100n", vdd_a, "GND", C0603)
    s.c("100n", vdd_b, "GND", C0603)
    for p, m in (("DSCLP", "DSCLM"), ("DSDAP", "DSDAM")):
        s.r(R_BIAS, vdd_b, d[p], props={"Tolerance": "1%"})
        s.r(R_TERM, d[p], d[m], props={"Tolerance": "1%"})
        s.r(R_BIAS, d[m], "GND", props={"Tolerance": "1%"})
    s.part("wl-xmultitap", "ESD2CANFD24", "ESD2CANFD24", {"1": d["DSCLP"], "2": d["DSCLM"], "3": "GND"},
           "Package_TO_SOT_SMD:SOT-23", "D", {"MPN": "ESD2CANFD24DBZRQ1"})
    s.part("wl-xmultitap", "ESD2CANFD24", "ESD2CANFD24", {"1": d["DSDAP"], "2": d["DSDAM"], "3": "GND"},
           "Package_TO_SOT_SMD:SOT-23", "D", {"MPN": "ESD2CANFD24DBZRQ1"})


def build(s: Sheet) -> None:
    current_limited_switch(s, "AMB_5V", "AMB_FAULT_N")
    s.part("wl-xmultitap", "ESD2CANFD24", "ESD2CANFD24", {"1": "AMB_5V_OUT", "2": None, "3": "GND"},
           "Package_TO_SOT_SMD:SOT-23", "D", {"MPN": "ESD2CANFD24DBZRQ1"})
    s.newline()
    dic_end(s, "AMB", "+3V3", "AMB_5V", "I2C_SDA", "I2C_SCL", "CASE", "AMB_5V_OUT")
    s.note("Ambient light sensor's cable: by a lead to a round M8 socket in the panel, pin 1 unwired; the sensor board is hardware/amb/.",
           "AMB_FAULT_N low = the cable's 5 V is limiting (a short): ambient light not measured, reason 2.")
    test_point(s, "AMB_5V")  # Task 15e, review M-7: a bring-up test point, last so no reference moves
    # Hardware review 4 (m-3), last so no reference moves: the PCA9615's cable-side supply (pin 10) its
    # own 100 nF, dic_end()'s standing at the load switch since Task 15g.
    s.c("100n", "AMB_5V", "GND", C0603)
    # 2026-12-28, last so no reference moves (parts.md, "A supply lead shorted dead"): the 5 V leaves through 2.2 ohm, and 22 uF stand on
    # the switch's side. Without them a cable shorted dead pulls U1001 and U1002 to -4.9 V of the 0.3 and 0.5 they bear.
    s.r("2.2", "AMB_5V", "AMB_5V_OUT", R1206, {"Tolerance": "1%"})
    s.c("22u 10V", "AMB_5V", "GND", "Capacitor_SMD:C_1210_3225Metric", SOFT["22u 10V", "1210"])


# The door's and the spare switch's circuit, at both ends of the lead (parts.md, "The booth's switches and air"):
# on the board a pull-up, then a filter into the converter; at the switch SERIES in one wire and ACROSS over the
# contact, so closed, open, cut and shorted are four different voltages. The last two are not on any board.
SWITCH_PULLUP, SWITCH_FILTER, SWITCH_SERIES, SWITCH_ACROSS = "1k", "10k", "470", "2.2k"
# In the air sensor's supply: a shorted lead draws 15 mA, not the cable's limit; and before the converter's inputs, low
# enough that their 6 MOhm (SBAS846 p.5) takes 0.02 % (10 kOhm would take 0.17 %, 0.2 C).
AIR_SUPPLY, AIR_FILTER = "220", "1k"
# With one wire of its lead cut, one output must read as no air does: humidity pulled down, temperature up to the sensor's
# supply, three times harder: a sensor without its ground cannot draw the temperature down into its band, and one without
# its supply gets 10 uA through its output (parts.md's table).
AIR_PULLDOWN, AIR_PULLUP = "1M", "330k"
# In the spare bus's supply: 0.09 W for as long as its lead is shorted, of the 0603's 0.1 (68 ohm took 0.16).
BUS_SUPPLY, BUS_PULLUP = "120", "3.3k"
GH4 = "Connector_JST:JST_GH_SM04B-GHS-TB_1x04-1MP_P1.25mm_Horizontal"


def _lead(s: Sheet, pins: int, value: str, nets: dict, footprint: str, mpn: str, note: str) -> None:
    """A side-entry connector for one lead, its two solder tabs on no net."""
    s.part("Connector_Generic_MountingPin", f"Conn_01x{pins:02d}_MountingPin", value, {**nets, "MP": None}, footprint, "J",
           {"MPN": mpn, "Function": value, "Note": note})


def _clamp(s: Sheet, one: str, two: str | None) -> None:
    s.part("wl-xmultitap", "ESD2CANFD24", "ESD2CANFD24", {"1": one, "2": two, "3": "GND"},
           "Package_TO_SOT_SMD:SOT-23", "D", {"MPN": "ESD2CANFD24DBZRQ1"})


def _converter(s: Sheet, addr: str, inputs: tuple[str, str, str, str]) -> None:
    """A TLA2024: ADDR to GND is 0x48, to its supply 0x49 (SBAS846 Table 2); unused inputs to GND (p.3)."""
    s.part("wl-xmultitap", "TLA2024", "TLA2024",
           {"1": addr, "2": None, "3": "GND", **{str(4 + i): n for i, n in enumerate(inputs)}, "8": "+3V3",
            "9": "SENS_SDA", "10": "SENS_SCL"}, "wl-xmultitap:RUG0010A", "U", {"MPN": "TLA2024IRUGR"})
    s.c("220n", "+3V3", "GND", C0603)  # "at least a 0.1-uF" (SBAS846, p.24): 100 nF keeps 0.077


def _filtered(s: Sheet, r: str, net: str) -> None:
    s.r(r, net, f"{net}_F")
    s.c("100n", f"{net}_F", "GND", C0603)


def build_board(s: Sheet) -> None:
    """hardware/amb/amb.kicad_sch: the sensor's own board, at the animal's head height."""
    dic_end(s, "SENS", "+3V3", "SENS_5V", "SENS_SDA", "SENS_SCL", None, "SENS_5V_IN")
    s.flag("SENS_5V")  # supplied over the cable, through D107
    s.flag("GND")
    s.newline()
    s.part("Regulator_Linear", "LP5907MFX-3.3", "LP5907",
           {"1": "SENS_5V", "2": "GND", "3": "SENS_5V", "4": None, "5": "+3V3"},
           "Package_TO_SOT_SMD:SOT-23-5", "U", {"MPN": "LP5907MFX-3.3/NOPB"})
    # 0.7 uF at least, 10 at most, over all conditions (SNVS798, p.6): a 1 uF keeps 0.6 at 5 V (docs/hardware/parts.md)
    s.c("2.2u", "SENS_5V", "GND")
    s.c("2.2u", "+3V3", "GND")
    s.part("wl-xmultitap", "OPT4001", "OPT4001", {"1": "+3V3", "2": "GND", "3": None, "4": "GND", "5": "SENS_SCL",
                                              "6": None, "7": "SENS_INT", "8": "SENS_SDA"},
           "wl-xmultitap:DTS0008A", "U", {"MPN": "OPT4001DTSR"})
    s.c("100n", "+3V3", "GND", C0603)
    # SBOS993A Table 6-2 asks 10 kOhm on each of SCL, SDA and INT; the two bus lines, with more parts on them, have 3.3.
    s.r(BUS_PULLUP, "+3V3", "SENS_SCL")
    s.r(BUS_PULLUP, "+3V3", "SENS_SDA")
    s.r("10k", "+3V3", "SENS_INT")
    # Everything below came with revision B, after the first board's parts so no reference of theirs moved.
    s.newline()
    _converter(s, "GND", ("DOOR_F", "GND", "GND", "GND"))
    _converter(s, "+3V3", ("AIR_T_F", "AIR_RH_F", "AIR_VDD_F", "SPARE_F"))
    s.newline()
    # The air sensor: neighbors on the lead are always an output beside the supply or ground, so any two pins joined
    # read as 0 or 1, never as air.
    _lead(s, 4, "air sensor", {"1": "AIR_VDD", "2": "AIR_RH", "3": "GND", "4": "AIR_T"}, GH4, "SM04B-GHS-TB",
          "to hardware/air/, pin for pin")
    s.r(AIR_SUPPLY, "+3V3", "AIR_VDD")
    for net in ("AIR_T", "AIR_RH", "AIR_VDD"):
        _filtered(s, AIR_FILTER, net)
    s.r(AIR_PULLUP, "AIR_T", "AIR_VDD")
    s.r(AIR_PULLDOWN, "AIR_RH", "GND")
    _clamp(s, "AIR_RH", "AIR_T")
    _clamp(s, "AIR_VDD", None)
    s.newline()
    # Two connectors that do not mate with each other's plug: the spare switch's has a third pin, unused.
    _lead(s, 2, "door switch", {"1": "DOOR", "2": "GND"},
          "Connector_JST:JST_GH_SM02B-GHS-TB_1x02-1MP_P1.25mm_Horizontal", "SM02B-GHS-TB", "the switch end: parts.md")
    _lead(s, 3, "spare switch", {"1": "SPARE", "2": "GND", "3": None},
          "Connector_JST:JST_GH_SM03B-GHS-TB_1x03-1MP_P1.25mm_Horizontal", "SM03B-GHS-TB", "the switch end: parts.md")
    for net in ("DOOR", "SPARE"):
        s.r(SWITCH_PULLUP, "+3V3", net)
        _filtered(s, SWITCH_FILTER, net)
        _clamp(s, net, None)
    s.newline()
    # The spare bus connector (the common four-pin order: GND, 3.3 V, SDA, SCL). Its links are not fitted: until a part
    # uses it, a wet or shorted lead cannot stop the light sensor. Fit 0 ohm, not more: the PCA9615 takes a line as low
    # only below 0.4 V (Rev. 2 p.17).
    _lead(s, 4, "spare bus", {"1": "GND", "2": "BUS_3V3", "3": "BUS_SDA", "4": "BUS_SCL"},
          "Connector_JST:JST_SH_SM04B-SRSS-TB_1x04-1MP_P1.00mm_Horizontal", "SM04B-SRSS-TB", "10 cm of lead at the most")
    s.r(BUS_SUPPLY, "+3V3", "BUS_3V3")
    s.c("100n", "BUS_3V3", "GND", C0603)
    s.r("DNP", "SENS_SDA", "BUS_SDA", dnp=True)
    s.r("DNP", "SENS_SCL", "BUS_SCL", dnp=True)
    s.part("Power_Protection", "USBLC6-2SC6", "USBLC6-2SC6",
           {"1": "BUS_SDA", "6": "BUS_SDA", "3": "BUS_SCL", "4": "BUS_SCL", "5": "+3V3", "2": "GND"},
           "Package_TO_SOT_SMD:SOT-23-6", "U", {"MPN": "USBLC6-2SC6"})
    # 2026-12-28, last so no reference moves: the cable's 5 V enters through a Schottky. A cable shorted dead then can't pull C102, C103 and
    # what they feed below ground, and the regulator's output can't stand over its input (LP5907: 0.3 V at most).
    s.part("Device", "D_Schottky", "MBR0520L", {"1": "SENS_5V", "2": "SENS_5V_IN"}, "Diode_SMD:D_SOD-123", "D", {"MPN": "MBR0520LT1G"})
    s.note("wl-xmultitap ambient board: OPT4001 at the animal's head height, facing as the animal faces, with the door, a spare",
           "switch and the air sensor's lead (design section 5.5). Cable to the hub: docs/hardware/parts.md.",
           "No light source on this board. Generated by hardware/gen/gen_hub.py.")


def build_air(s: Sheet) -> None:
    """hardware/air/air.kicad_sch: the humidity and temperature sensor, alone in the air it reads."""
    _lead(s, 4, "air sensor", {"1": "AIR_VDD", "2": "AIR_RH", "3": "GND", "4": "AIR_T"}, GH4, "SM04B-GHS-TB",
          "to hardware/amb/, pin for pin")
    s.flag("HDC_VDD")  # supplied over the lead, through R101
    s.flag("GND")
    # RESET_EN to the supply (it may float, SNAS758A p.5); HEAT_EN to ground, so the sensor never heats itself.
    s.part("wl-xmultitap", "HDC3120", "HDC3120",
           {"1": "AIR_RH", "2": "GND", "3": "GND", "4": "AIR_T", "5": "HDC_VDD", "6": "HDC_VDD", "7": "GND", "8": "GND",
            "9": "GND"}, "wl-xmultitap:DEF0008A", "U", {"MPN": "HDC3120DEFR"})
    # The lead shorted dead can't pull the sensor below ground (2026-12-28; parts.md): 10 ohm, and 1 uF where TI names 100 nF or more
    s.c("1u", "HDC_VDD", "GND", C0603, SOFT["1u", "0603"])
    s.r("10", "AIR_VDD", "HDC_VDD")
    s.note("wl-xmultitap air sensor: HDC3120 on a lead from the ambient board, in the animal's air and out of its reach.",
           "Never wash or coat this board. Generated by hardware/gen/gen_hub.py.")
