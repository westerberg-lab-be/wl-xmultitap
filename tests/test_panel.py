"""The hub's front panel (XH-072): its holes against the committed hub board, its copper by KiCad's own check, and planted faults."""

import json
import math
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "hardware/gen"))
import case_fit  # noqa: E402
import gen_panel as gp  # noqa: E402
import kicad_pcb as kp  # noqa: E402

HOLES = {h.ref: h for h in gp.holes()}
BOARD = (ROOT / "hardware/hub/hub.kicad_pcb").read_text()
PADS = kp.read_placed_pads(BOARD)


def drc(tmp_path, text):
    (tmp_path / "panel.kicad_pcb").write_text(text)
    (tmp_path / "panel.kicad_pro").write_text(gp.project())
    subprocess.run(["kicad-cli", "pcb", "drc", "--refill-zones", "--format", "json", "-o", str(tmp_path / "d.json"), str(tmp_path / "panel.kicad_pcb")],
                   check=True, capture_output=True)
    d = json.loads((tmp_path / "d.json").read_text())
    return {v["type"] for v in d["violations"]}, len(d["unconnected_items"])


def test_the_committed_files_are_the_generators():
    assert gp.main(["--check"]) == 0


def test_every_hole_lies_over_its_part_on_the_committed_board_seen_from_outside():
    """From the board file, not from the placement code. The board is centered behind the panel; x runs the other way."""
    def panel(board_x):
        return gp.W / 2 + 129.0 - board_x
    for ref, pins in {"J701": "12", "J702": "12", "U503": "14", "U504": "14"}.items():
        assert HOLES[ref].x == pytest.approx(panel((PADS[ref, pins[0]][0] + PADS[ref, pins[1]][0]) / 2), abs=0.01)
    for ref in ("J801", "J802", "J803", "J804", "J805"):
        assert HOLES[ref].x == pytest.approx(panel(PADS[ref, "1"][0]), abs=0.01)
    for ref in ("U401", "U402"):  # pins 1 to 4, 2.54 mm apart, in the middle of the nose
        assert HOLES[ref].x == pytest.approx(panel((PADS[ref, "1"][0] + PADS[ref, "4"][0]) / 2), abs=0.01)
    for s in case_fit.SOCKETS:
        assert HOLES[s.label].x == pytest.approx(panel(s.x), abs=0.01)
    # Seen from outside the microphones are on the right, and height grows upward.
    assert HOLES["J701"].x > HOLES["J702"].x > HOLES["J801"].x > HOLES["LEVER"].x > HOLES["U401"].x > HOLES["U504"].x
    assert HOLES["BUTTON"].y < HOLES["LEVER"].y


def test_the_xlrs_screws_stand_as_the_maker_draws_them():
    """Neutrik ST-NC3FAAH2 index B: upper left and lower right from the front, 19.8 mm apart both ways. And its pin 1 is on the right there."""
    for ref in ("J701", "J702"):
        h = HOLES[ref]
        assert [(round(x - h.x, 2), round(y - h.y, 2), d) for x, y, d in h.small] == [(-9.9, -9.9, 3.2), (9.9, 9.9, 3.2)]
        assert gp.X(PADS[ref, "1"][0]) > gp.X(PADS[ref, "2"][0])
        ys = [y for _, y in h.poly]
        assert h.y - min(ys) == pytest.approx(case_fit.NOTCH_TOP) and max(ys) - h.y == pytest.approx(11.0, abs=0.01)
        assert max(x for x, _ in h.poly) - h.x == pytest.approx(11.0, abs=0.02)


def _outline(h):
    return h.poly or gp._circle(h.x, h.y, h.circle)


def test_every_shell_but_the_three_round_sockets_stands_in_a_ring_without_copper():
    for ref, h in HOLES.items():
        if h.bare:
            assert not h.keep and h.bare > (h.circle or 8.1) + 3
        elif h.poly or h.circle:
            assert min(gp._gap(h.keep, x, y) for x, y in _outline(h)) == 0.0
            assert all(min(math.dist(p, q) for q in _outline(h)) >= 1.49 for p in h.keep), ref
    assert {r for r, h in HOLES.items() if h.bare} == {"LEVER", "BUTTON", "LIGHT"}


def test_the_board_is_strong_enough_and_the_lands_are_whole():
    cut = [h for h in HOLES.values() if h.poly or h.circle]
    for i, a in enumerate(cut):
        for b in cut[i + 1:]:
            assert min(gp._gap(_outline(b), x, y) for x, y in _outline(a)) >= gp.WEB, (a.ref, b.ref)
    rings = [h for h in cut if h.keep]
    for x, y in gp.screws():
        assert min(gp._gap(h.keep, x, y) for h in rings) >= gp.LAND / 2 - 1e-6, (x, y)
    for row in (gp.screws()[:13], gp.screws()[13:]):
        xs = [x for x, _ in row]
        assert xs[-1] - xs[0] == pytest.approx(gp.SCREW_X) and max(b - a for a, b in zip(xs, xs[1:])) <= 26.7


def test_kicad_finds_nothing_and_the_case_is_one_conductor(tmp_path):
    assert drc(tmp_path, gp.build()) == (set(), 0)


@pytest.mark.parametrize("fault", ["cut", "hole", "ring"])
def test_a_planted_fault_is_found(tmp_path, fault):
    text = gp.build()
    end = text.rstrip()[:-1]
    if fault == "cut":  # a slot without copper across the whole panel: two conductors
        zone = ('\t(zone (net 0) (net_name "") (layers "F.Cu" "B.Cu") (uuid "00000000-0000-4000-8000-000000000001") (hatch edge 0.5) (connect_pads (clearance 0)) '
                '(min_thickness 0.25) (keepout (tracks not_allowed) (vias not_allowed) (pads allowed) (copperpour not_allowed) (footprints allowed)) '
                '(fill (thermal_gap 0.5) (thermal_bridge_width 0.5)) (polygon (pts (xy 23 0) (xy 25 0) (xy 25 53) (xy 23 53))))\n)\n')
        assert drc(tmp_path, end + zone)[1] > 0
    elif fault == "hole":  # a cut-out through a screw's land
        x, y = gp.screws()[3]
        circle = (f'\t(gr_circle (center {x + 4} {y}) (end {x + 6} {y}) (stroke (width 0.05) (type solid)) (fill no) (layer "Edge.Cuts") '
                  '(uuid "00000000-0000-4000-8000-000000000002"))\n)\n')
        assert "copper_edge_clearance" in drc(tmp_path, end + circle)[0]
    else:  # a track of the case's net inside a BNC's ring
        h = HOLES["J803"]
        track = (f'\t(segment (start {h.x + 7.5} {h.y - 1}) (end {h.x + 7.5} {h.y + 1}) (width 0.3) (layer "B.Cu") (net 1) '
                 '(uuid "00000000-0000-4000-8000-000000000003"))\n)\n')
        assert "items_not_allowed" in drc(tmp_path, end + track)[0]


def test_the_labels_do_not_touch():
    row = sorted(HOLES.values(), key=lambda h: h.x)
    width = {h.ref: len(h.label) * gp.LABEL * 0.95 for h in row}
    assert all(b.x - a.x > (width[a.ref] + width[b.ref]) / 2 for a, b in zip(row, row[1:]))
    assert all(gp.LABEL_Y - gp.LABEL / 2 > max(y for _, y in _outline(h)) for h in row if h.poly or h.circle)
    assert len(re.findall(r'\(gr_text "', gp.build())) == len(row) + 2


def test_the_paper_print_has_every_hole_whole_on_one_a4_sheet():
    cut = gp.seam(gp.holes())
    for h in gp.holes():
        xs = [h.x - h.circle / 2, h.x + h.circle / 2] if h.circle else [x for x, _ in h.poly] or [h.x]
        assert max(xs) < cut - 1 or min(xs) > cut + 1, h.ref
    assert cut + 15 < 297 - 20 and gp.W - cut + 15 < 297 - 20  # each half on its sheet, with a printer's margins
    for wide, page in zip((420, 297, 297), gp.sheets()):
        assert f'width="{wide}mm"' in page and f'viewBox="0 0 {wide} ' in page  # one unit is one millimeter
        assert all(f'cx="{h.x:.4f}" cy="{h.y:.4f}" r="{h.circle / 2:.4f}"' in page for h in gp.holes() if h.circle)
