"""The add-on board's own symbols (hardware/lib/wl-xmultitap-addon.kicad_sym): parts that neither KiCad's library nor
hub_lib.py has. Each pin table was read from the maker's data sheet on 2026-12-27; the source is in each part.

A file of its own, so that the hub's library, and with it the hub's boards, do not change.
"""

from __future__ import annotations

from hub_lib import IN, NC, OC, OUT, PAS, PI, PO, TRI, Part, _n, symbol_text

LIB = "wl-xmultitap-addon"

# The chain input is pin 9 of this package. The sheet's Table 5 calls it "Pin 10", which here is SCLK; the package drawing
# and the pin table (pp. 4-5) both say 9.
ADS8332 = Part(
    "ADS8332", "U", "Package_SO:TSSOP-24_4.4x7.8mm_P0.65mm",
    "16-bit 500 kS/s SAR ADC, eight inputs, daisy chain, TSSOP-24", "TI SBAS363E pp.4-5",
    left=(_n("24", "IN0", PAS), _n("1", "IN1", PAS), _n("2", "IN2", PAS), _n("3", "IN3", PAS), _n("4", "IN4", PAS),
          _n("5", "IN5", PAS), _n("6", "IN6", PAS), _n("7", "IN7", PAS), _n("23", "COM", PAS), None,
          _n("22", "MUXOUT", PAS), _n("21", "ADCIN", PAS), None, _n("18", "REF+", PAS), _n("19", "REF-", PAS)),
    right=(_n("17", "VA", PI), _n("16", "VBD", PI), None, _n("8", "RESET", IN), _n("15", "CONVST", IN), _n("11", "FS/CS", IN),
           _n("10", "SCLK", IN), _n("12", "SDI", IN), _n("13", "SDO", TRI), _n("9", "EOC/INT/CDI", PAS), None,
           _n("20", "AGND", PI), _n("14", "DGND", PI)),
)
INA188 = Part(
    "INA188", "U", "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm", "Zero-drift instrumentation amplifier, SOIC-8", "TI SBOS632 p.3",
    left=(_n("3", "VIN+", IN), _n("2", "VIN-", IN), _n("1", "RG", PAS), _n("8", "RG", PAS)),
    right=(_n("7", "V+", PI), _n("6", "VOUT", OUT), _n("5", "REF", IN), _n("4", "V-", PI)),
)
# The T version: pins 1, 3 and 5 are not connected inside. The plain REF3440 has ground, enable and sense there.
REF3440T = Part(
    "REF3440T", "U", "Package_TO_SOT_SMD:SOT-23-6", "4.096 V reference, 0.05 %, SOT-23-6 (T version)", "TI SBAS804G p.4, Figure 5-2",
    left=(_n("4", "IN", PI), _n("3", "NC", NC), _n("1", "NC", NC)),
    right=(_n("6", "VOUT", PO), _n("5", "NC", NC), _n("2", "GND", PI)),
)


def _switch(name: str, desc: str, on: str) -> Part:
    return Part(name, "U", "Package_TO_SOT_SMD:SOT-353_SC-70-5", desc, "TI SLVS832D pp.3-4",
                left=(_n("5", "VIN", PI), _n("4", on, IN), _n("2", "GND", PI)), right=(_n("1", "VOUT", PO), _n("3", "OC", OC)))


TPS22943 = _switch("TPS22943", "Load switch, 40 to 80 mA limit, constant current, ON active high, SC-70-5", "ON")
TPS22941 = _switch("TPS22941", "Load switch, 40 to 80 mA limit, off after 10 ms and retries, ON active low, SC-70-5", "ON_N")
MCP6004 = Part(
    "MCP6004", "U", "Package_SO:TSSOP-14_4.4x5mm_P0.65mm", "Four 1 MHz rail-to-rail op-amps, TSSOP-14",
    "Microchip DS20001733L Table 3-1",
    left=(_n("3", "INA+", IN), _n("2", "INA-", IN), _n("5", "INB+", IN), _n("6", "INB-", IN), _n("10", "INC+", IN), _n("9", "INC-", IN),
          _n("12", "IND+", IN), _n("13", "IND-", IN)),
    right=(_n("1", "OUTA", OUT), _n("4", "VDD", PI), _n("7", "OUTB", OUT), None, _n("8", "OUTC", OUT), _n("11", "VSS", PI),
           _n("14", "OUTD", OUT)),
)
MCP6001 = Part(
    "MCP6001", "U", "Package_TO_SOT_SMD:SOT-23-5", "One 1 MHz rail-to-rail op-amp, SOT-23-5 (the plain version, not R or U)",
    "Microchip DS20001733L Table 3-1",
    left=(_n("3", "IN+", IN), _n("4", "IN-", IN)), right=(_n("5", "VDD", PI), _n("1", "OUT", OUT), _n("2", "VSS", PI)),
)
# Two diodes in series: 1 anode, 3 the joint, 2 cathode (the sheet's first page and case 318 style 11).
BAV199 = Part(
    "BAV199", "D", "Package_TO_SOT_SMD:SOT-23", "Two low-leakage diodes in series, 70 V, SOT-23", "onsemi BAV199LT1/D p.1, style 11",
    left=(_n("3", "JOINT", PAS),), right=(_n("2", "K", PAS), _n("1", "A", PAS)),
)
LM4040 = Part(
    "LM4040", "U", "Package_TO_SOT_SMD:SOT-23", "4.096 V shunt reference, 0.2 %, SOT-23 (DBZ)", "TI SLOS456Q p.3, Figure 5-1",
    left=(_n("1", "K", PAS),), right=(_n("2", "A", PAS), _n("3", "NC_or_A", PAS)),
)
TLV3012 = Part(
    "TLV3012", "U", "Package_TO_SOT_SMD:SOT-23-6", "Comparator with 1.242 V reference, push-pull, SOT-23-6", "TI SBOS300C p.3, Table 5-1",
    left=(_n("3", "IN+", IN), _n("4", "IN-", IN), _n("5", "REF", OUT)), right=(_n("6", "V+", PI), _n("1", "OUT", OUT), _n("2", "V-", PI)),
)

PARTS = (ADS8332, INA188, REF3440T, TPS22943, TPS22941, MCP6004, MCP6001, BAV199, LM4040, TLV3012)


def library_text() -> str:
    body = "\n".join(symbol_text(p) for p in PARTS)
    return f'(kicad_symbol_lib\n\t(version 20251024)\n\t(generator "wl-xmultitap-gen")\n\t(generator_version "10.0")\n{body}\n)\n'
