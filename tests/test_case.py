"""The hub in its case (case design sections 5 and 6): what stands on the front passes the opening.

Hardware review 4's B-1: the design's text had put the XLR's axis 3.6 mm above the board, its pins'
length, and chosen 25 mm standoffs, on which its body stood 5.9 mm into the case's frame.
"""

import re
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "hardware" / "gen"))

import case_fit  # noqa: E402

DESIGN = REPO / "docs/superpowers/specs/2026-12-20-hub-case-design.md"
BOARD_FILE = REPO / "hardware/hub/hub.kicad_pcb"

# What each maker's drawing dimensions, above the board's top face (its body's seat), entered here apart
# from case_fit's own figures: (axis from the seat, body top from the seat), read 2026-12-23.
DRAWN = {
    "NC3FAAH2": (12.5, 12.5 + 12.5),  # ST-NC3FAAH2: 12.5 below the axis and 12.5 above; the pins 3.6 more
    "31-5431": (8.18, 15.6),  # rev L: 8.18 seat to axis, 15.6 the body's height
    "AFBR-2624Z": (4.2, 7.6),
    "AFBR-1624Z": (4.2, 7.6),
    "HFBR-1414TZ": (5.1, 10.2),
}
OPENING = (59 / 2 - 32.3 / 2, 59 / 2 + 32.3 / 2)  # AUPE66-36-16 sheets 2 and 5: 59 inside, 32.6 +-0.3


def test_every_front_connector_has_its_height():
    """test_layout.PANEL's connectors, which it holds to the board's front edge."""
    from test_layout import PANEL, _mpn
    assert {_mpn(ref) for ref in PANEL["hub"]} == set(case_fit.FRONT) == set(DRAWN)


@pytest.mark.parametrize("mpn", sorted(DRAWN))
def test_front_connector_passes_the_case_opening(mpn):
    """Its body, from its drawing's figures on the chosen standoffs, is inside the opening."""
    axis, top = DRAWN[mpn]
    seat = case_fit.STANDOFF + 1.55
    assert seat >= OPENING[0], f"the board's top at {seat} mm is under the opening's edge at {OPENING[0]:.2f}"
    assert seat + top <= OPENING[1] - case_fit.CLEAR, f"{mpn}: top at {seat + top:.2f}, the edge at {OPENING[1]:.2f}"
    assert case_fit.spans()[mpn] == pytest.approx((seat, seat + axis, seat + top))


def test_the_drawing_is_the_front_seen_from_outside():
    """The board lies parts up, its connectors at y = 0: whoever stands before the case has x = 0 on the right. In the picture the
    microphones stand right of the fibers, in both of its parts, and every place in its row is the finished board's own."""
    import re

    from test_layout import board
    svg = case_fit.draw()
    assert "Front of the case, seen from outside" in svg and 'transform="scale(-1' not in svg
    at = {ref: float(cx) for ref, cx in re.findall(r'<circle id="(\w+)" cx="([\d.]+)"', svg)}
    assert at["J701"] > at["J805"] > at["LEVER"] > at["BUTTON"] > at["LIGHT"] > at["U401"] > at["U504"]
    places = {**{ref: x for ref, (x, _) in case_fit.ALONG.items()}, **{s.label: s.x for s in case_fit.SOCKETS}}
    assert sorted(at, key=at.get) == sorted(places, key=places.get, reverse=True)
    word = {w: float(x) for x, w in re.findall(r'<text x="([\d.]+)"[^>]*>(BNC|LEVER|BUTTON|LIGHT|fiber)</text>', svg)}
    assert word["BNC"] > word["LEVER"] > word["BUTTON"] > word["LIGHT"] > word["fiber"]
    fps = board("hub")["fps"]
    for ref, (x, _) in case_fit.ALONG.items():
        pads = [p["x"] for p in fps[ref]["pads"]]
        assert min(pads) < x < max(pads), ref
    # The connectors really are at y = 0, KiCad's y growing toward the rear.
    assert max(p["y"] for ref in case_fit.ALONG for p in fps[ref]["pads"]) < 20


def test_the_xlrs_screw_holes_are_the_right_two_corners():
    """Neutrik ST-NC3FAAH2 index B: from the front upper left and lower right. In the maker's own views the lower hole stands on the
    side of contact G and pin 1; the finished board says which side that is, and the picture must agree."""
    import re

    from test_layout import board
    fps = board("hub")["fps"]
    screws = [(float(x), float(y)) for x, y in re.findall(r'<circle class="screw" cx="([\d.]+)" cy="([\d.]+)"', case_fit.draw())]
    centers = {r: float(x) for r, x in re.findall(r'<circle id="(J70\d)" cx="([\d.]+)"', case_fit.draw())}
    assert len(screws) == 4
    for n, ref in enumerate(("J701", "J702")):
        pads = {p["num"]: p["x"] for p in fps[ref]["pads"]}
        axis = case_fit.ALONG[ref][0]
        assert axis == pytest.approx((pads["1"] + pads["2"]) / 2, abs=0.02) == pytest.approx(pads["G"] + 8.25, abs=0.1)
        low = min(case_fit.XLR_SCREWS, key=lambda s: s[1])
        assert (low[0] < 0) == (pads["G"] < axis) == (pads["1"] < axis)
        upper, lower = sorted(screws[2 * n:2 * n + 2], key=lambda s: s[1])
        assert upper[0] < centers[ref] < lower[0]


def test_the_three_round_sockets_stand_in_their_room():
    """(The PI, 2026-12-27) Lever, button and light sensor in the front panel: nuts, a tool and the plugs clear of each
    other, of the opening, the board and J1001's plug; the design's table and drawing are this file's own; a socket moved 1.5 mm is found."""
    from dataclasses import replace
    assert case_fit.socket_faults() == []
    text = DESIGN.read_text(encoding="utf-8")
    for row in case_fit.socket_table():
        assert row in text, row
    assert case_fit.DRAWING.read_text(encoding="utf-8") == case_fit.draw()
    lever, button, light = case_fit.SOCKETS
    for moved, words in (((replace(lever, x=lever.x + 1.5), button, light), "LEVER and BUTTON"),
                         ((lever, button, replace(light, x=light.x + 1.5)), "outside the room"),
                         ((lever, replace(button, axis=41.0), light), "upper edge"),
                         ((lever, button, replace(light, axis=34.0)), "J1001's plug"),
                         ((replace(lever, behind=14.0), button, light), "behind the panel")):
        assert any(words in f for f in case_fit.socket_faults(moved)), words


def test_nothing_faults_and_25_mm_does():
    assert case_fit.faults() == []
    assert [f.split(":")[0] for f in case_fit.faults(25.0)] == ["NC3FAAH2"]


def test_the_panel_goes_on_over_the_xlr_tab():
    """(Hardware review 5, I-3) The tab, 16.64 mm above the axis and 10 mm wide, passes the notch, which
    leaves panel above it; the Ø22 hole alone does not pass it; the design states the notch."""
    assert case_fit.notch_faults() == []
    assert case_fit.TAB_TOP > case_fit.XLR_HOLE / 2
    text = " ".join(DESIGN.read_text(encoding="utf-8").split())
    assert f"notch {case_fit.NOTCH_WIDTH:g} mm wide, its top {case_fit.NOTCH_TOP:g} mm above the axis" in text
    assert f"{case_fit.tab_over_opening():.1f} mm too high" in text


def test_the_board_is_as_thick_as_its_stackup():
    """1.504 mm drawn (copper and laminate), 1.55 finished as gen_pcb.HUB_STACKUP's source orders it, +-10 %."""
    text = BOARD_FILE.read_text()
    assert float(re.search(r"\(general\s+\(thickness ([\d.]+)\)", text).group(1)) == pytest.approx(case_fit.BOARD, rel=0.1)


def test_the_design_says_what_case_fit_says():
    """Section 6's table of heights is case_fit's, and no other standoff length is left in the text."""
    text = DESIGN.read_text()
    for row in case_fit.table():
        assert row in text, row
    assert set(re.findall(r"([\d.]+) mm standoffs", text)) == {f"{case_fit.STANDOFF:g}"}
