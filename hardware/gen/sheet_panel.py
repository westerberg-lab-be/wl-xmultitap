"""Sheet "panel": the expansion header and the rear status LED (design section 10).

The expansion header carries a conversion start of its own (EXP_CONVST, GPIO25: a pin of its own since
the booth pass, XH-061, so nothing on the header loads the ADC's), an SPI bus (SPI1 on GPIO12-15) and power, so
a later front-end board can add channels 9-15 without a new main board. The status LED is the hub's
only light (none on a face the animal or the sensors can see); its own switch takes it out of
circuit.

The header is a keyed box header, and it carries no +-12 V (2026-12-25): on the plain 2 x 6 pins it was, a plug one
column off put an add-on's ground on -12 V, and an add-on may carry a sensor an animal wears. Pin 11 is open and pin
12 a second contact to the analog ground, by a track of its own.

Pins 8 and 9 carry the hub's +3V3 and +5V_A through 1 ohm each (2026-12-28), behind every capacitor of the rail. A ribbon shorted dead
would else drain those capacitors through its own inductance and pull the rail, and with it the converter's and the regulators' pins, 3 to
4.5 V below ground, where they bear 0.3 (calculated; docs/hardware/parts.md, "A supply lead shorted dead").
"""

from __future__ import annotations

from hub_common import Sheet

TITLE = "panel"
FILE = "panel.kicad_sch"

LEAD_R = "1"
R1206 = "Resistor_SMD:R_1206_3216Metric"
HEADER = {"1": "EXP_CONVST", "2": "GND", "3": "EXP_SCLK", "4": "GND", "5": "EXP_MOSI", "6": "EXP_MISO",
          "7": "EXP_CS", "8": "EXP_3V3", "9": "EXP_5V_A", "10": "AGND", "11": None, "12": "AGND"}


def build(s: Sheet) -> None:
    s.part("Connector_Generic", "Conn_02x06_Odd_Even", "expansion", dict(HEADER),
           "Connector_IDC:IDC-Header_2x06_P2.54mm_Vertical", "J", {"MPN": "BHR-12-VUA"})
    s.r("1k", "STATUS_LED", "STATUS_LED_A")
    s.part("Device", "LED", "APT1608EC", {"2": "STATUS_LED_A", "1": "STATUS_LED_K"},
           "LED_SMD:LED_0603_1608Metric", "D", {"Function": "rear status", "MPN": "APT1608EC"})
    s.part("Switch", "SW_SPST", "status LED on/off", {"1": "STATUS_LED_K", "2": "GND"},
           "Button_Switch_SMD:SW_DIP_SPSTx01_Slide_Copal_CHS-01B_W7.62mm_P1.27mm", "SW",
           {"MPN": "CHS-01TB"})  # review 3, BL-1: Nidec's CHS-01TB, one slide, gull wing (CHS catalog, read 2026-12-21)
    # last, so no reference moves; at their pins (gen_pcb)
    for rail, out in (("+3V3", "EXP_3V3"), ("+5V_A", "EXP_5V_A")):
        s.r(LEAD_R, rail, out, R1206, {"Tolerance": "1%"})
    s.note("Rear status LED: on the rear face only; its switch opens its return, so off is dark whatever the firmware does.")
