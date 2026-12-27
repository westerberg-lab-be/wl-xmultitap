"""Draw the hub's diagrams into docs/media/.

    python3 docs/figures/gen_diagrams.py

Needs fontTools and a checkout of wl-style beside this repository (WL_STYLE overrides the path). A label that does not fit, runs
off the page or overlaps another stops the script. tests/test_diagrams.py holds POWER_PARTS to the committed board.
"""
from __future__ import annotations

from lab_svg import HAIR, INK, MAGENTA, MEDIA, QUIET, Svg

# The supply's parts as the power diagram names them: reference -> (value on the board, net in, net out).
POWER_PARTS = {
    "U101": ("LM74700-Q1", "BAY_A", "VBUS"), "U102": ("LM74700-Q1", "BAY_B", "VBUS"),
    "U103": ("TPS62913", "VBUS", "+5V0"), "U109": ("TLV70233", "+5V0", "+3V3"),
    "U110": ("TPS259474L", "+5V0", "P14_5V"), "U104": ("TPS65131", "P14_5V", "+14V"),
    "U105": ("TPS7A4901", "+14V", "+12V_A"), "U108": ("TPS7A3001", "-14V", "-12V_A"),
    "U107": ("TPS7A4901", "+14V", "+5V_A"), "U106": ("TPS7A4901", "+14V", "+12V_PH"),
    "U902": ("TPS7A4901", "BOOTH_VIN", "BOOTH_5V"), "U1001": ("TPS2553", "+5V0", "AMB_5V"),
}


def value(ref: str) -> str:
    return POWER_PARTS[ref][0].removesuffix("-Q1")


def system() -> Svg:
    s = Svg("diagram-system", 1280, 740, "What connects to the hub",
            "Inside the booth, seven sensors, a lever and a button connect to wl-xmultitap by cable. The hub runs on two battery "
            "packs. Four optical fibers cross the booth wall to wl-sync: a clock and commands in, the data out, and one light-on "
            "edge for each photodiode. wl-sync turns the samples back into voltages, which the recording system records.")
    s.rect(24, 58, 742, 610, stroke=HAIR, dash="6 6", r=12)
    s.text(44, 42, "In the shielded booth, on battery power", 19, "ital", QUIET)
    left = [("2 microphones", "XLR"), ("Tilt, the chair\u2019s motion", "BNC"), ("Joystick, X and Y", "2 \u00d7 BNC"),
            ("2 photodiodes", "2 \u00d7 BNC"), ("Lever", "M12 round"), ("Button", "M8 round"),
            ("Ambient board: light,", "M8 round")]
    y, h, gap = 76, 56, 11
    for i, (name, plug) in enumerate(left):
        yy = y + i * (h + gap)
        if name.startswith("Ambient"):
            s.block(44, yy, 262, h, "Ambient board", ["light, air, door"], size=18, sub=15)
        else:
            s.block(44, yy, 262, h, name, size=18)
        s.arrow([(306, yy + h / 2), (482, yy + h / 2)])
        s.text(394, yy + h / 2 - 9, plug, 15, "sans", QUIET, "middle")
    s.block(482, 76, 262, 458, "wl-xmultitap", ["samples every input", "at the same instant,", "50,000 times a second"], dark=True,
            size=27, sub=18)
    s.block(482, 576, 120, 76, "Pack A", ["V-mount"], size=18, sub=15)
    s.block(624, 576, 120, 76, "Pack B", ["V-mount"], size=18, sub=15)
    s.arrow([(542, 576), (542, 534)])
    s.arrow([(684, 576), (684, 534)])
    s.block(1010, 76, 246, 324, "wl-sync", ["sets the clock,", "turns the samples", "back into voltages"], size=25, sub=18)
    rows = [("clock and commands", True), ("data", False), ("photodiode 1: light on", False), ("photodiode 2: light on", False)]
    for i, (label, inward) in enumerate(rows):
        yy = 118 + i * 78
        ends = [(1010, yy), (744, yy)] if inward else [(744, yy), (1010, yy)]
        s.arrow(ends, MAGENTA, 3, 12)
        s.text(888, yy - 13, label, 16, "sans", INK, "middle")
    s.text(888, 432, "4 optical fibers,", 17, "ital", QUIET, "middle")
    s.text(888, 455, "no copper through the wall", 17, "ital", QUIET, "middle")
    s.arrow([(1133, 400), (1133, 456)])
    s.block(1010, 456, 246, 90, "Recording", ["one clock for everything"], size=20, sub=16)
    s.text(640, 712, "wl-xmultitap is this repository. The add-on board for more booth sensors plugs onto the hub and is still "
           "being laid out.", 17, "ital", QUIET, "middle")
    return s


def power() -> Svg:
    s = Svg("diagram-power", 1280, 660, "How the hub is powered",
            "Two battery packs each feed an ideal diode, so that either can run the hub and neither can charge the other. A switching "
            "converter makes 5 volts. From it come 3.3 volts for the logic, the ambient board's supply through a current-limited "
            "switch, and, through an electronic fuse, plus and minus 14 volts. Five low-noise regulators then make the quiet "
            "supplies for the analog parts, the microphones and the lever.")
    s.block(24, 60, 150, 84, "Pack A", ["14.4 V V-mount"], dark=True, size=20, sub=15)
    s.block(24, 216, 150, 84, "Pack B", ["14.4 V V-mount"], dark=True, size=20, sub=15)
    for y, ref in ((60, "U101"), (216, "U102")):
        s.arrow([(174, y + 42), (208, y + 42)])
        s.block(208, y, 170, 84, "Ideal diode", [f"{ref}, {value(ref)}"], size=19, sub=15)
        s.path(f"M378 {y + 42} H404 V180", INK, 2.2)
    s.arrow([(404, 180), (440, 180)])
    s.block(440, 126, 176, 108, "5 V converter", [f"U103, {value('U103')}", "stops at 11.05 V"], size=19, sub=15, accent=MAGENTA)
    s.path("M616 180 H650 V84 M650 180 V276", INK, 2.2)
    s.arrow([(650, 84), (690, 84)])
    s.arrow([(650, 180), (690, 180)])
    s.arrow([(650, 276), (690, 276)])
    s.block(690, 46, 200, 76, "3.3 V regulator", [f"U109, {value('U109')}"], size=18, sub=15)
    s.block(690, 142, 200, 76, "Current limit", [f"U1001, {value('U1001')}"], size=18, sub=15)
    s.block(690, 238, 200, 76, "Electronic fuse", [f"U110, {value('U110')}"], size=18, sub=15)
    for y, rows in ((84, ["Processor and logic"]), (180, ["Ambient board, 5 V"])):
        s.arrow([(890, y), (930, y)])
        s.text(942, y + 6, rows[0], 18, "semi", INK)
    s.arrow([(890, 276), (930, 276)])
    s.block(930, 238, 226, 76, "\u00b114 V converter", [f"U104, {value('U104')}"], size=18, sub=15)
    s.path("M1043 314 V356 M137 356 H1043", INK, 2.2)
    w, gap = 226, 25.5
    lever = 24 + 4 * (w + gap)
    rails = [("U108", "\u221212 V", "analog inputs"), ("U107", "+5 V", "analog converter"), ("U106", "+12 V", "microphones"),
             ("U105", "+12 V", "analog inputs")]
    for i, (ref, volts, use) in enumerate(rails):
        x = 24 + i * (w + gap)
        s.arrow([(x + w / 2, 356), (x + w / 2, 396)])
        s.block(x, 396, w, 104, volts, [f"{ref}, {value(ref)}", use], size=21, sub=15.5)
    # The lever's regulator hangs on the +12 V of the analog inputs, through 390 ohm (R914), not on +14 V.
    s.arrow([(lever - gap, 448), (lever, 448)])
    s.block(lever, 396, w, 104, "+5 V", [f"U902, {value('U902')}", "lever\u2019s sensor"], size=21, sub=15.5)
    s.text(24, 550, "Either pack runs the hub, and one can be changed while the other carries on.", 19, "semi", INK)
    s.text(24, 582, "The fuse opens if a short pulls the \u00b114 V down, and stays open until the hub\u2019s power is taken away. The analog",
           17, "ital", QUIET)
    s.text(24, 606, "channels then read \u201cnot measured\u201d, while the light reading and the link go on.", 17, "ital", QUIET)
    s.text(24, 636, "Calculated and simulated only. Nothing has been measured on a real board.", 17, "ital", QUIET)
    return s


def main() -> None:
    MEDIA.mkdir(parents=True, exist_ok=True)
    for diagram in (system(), power()):
        diagram.save()


if __name__ == "__main__":
    main()
