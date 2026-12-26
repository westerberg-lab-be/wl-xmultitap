"""The hub's STEP export against its case design (hardware/gen/step_case.py): it fits, and its mirror image does not."""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "hardware" / "gen"))

import step_case as sc  # noqa: E402


@pytest.fixture(scope="module")
def found():
    return sc.holes(sc.export(ROOT / "hardware/hub/hub.kicad_pcb"))


@pytest.mark.kicad
def test_the_board_meets_its_case(found):
    assert sc.faults(found) == []


@pytest.mark.kicad
def test_its_mirror_image_does_not(found):
    got = sc.faults(sc.mirror(found))
    assert {n for n in sc.STANDOFFS if any(f.startswith(n + ":") for f in got)} == set(sc.STANDOFFS)
    assert sum(" mm the board has " in f for f in got) == len(sc.SPANS)


@pytest.mark.kicad
def test_a_moved_hole_is_found(found):
    moved = {(x + 0.5, y, r) if (x, y) == sc.STANDOFFS["H2"] else (x, y, r) for x, y, r in found}
    assert sc.faults(moved) == ["H2: no 3.2 mm hole at (219.5, 110.5)"]


def test_the_figures_are_the_designs():
    text = (ROOT / "docs/superpowers/specs/2026-12-20-hub-case-design.md").read_text()
    for want in ("(142.85, 79)", "H1 (5, 104), H2 (219.5, 110.5) and H3 (253.5,", "176.5 to 196.1 mm on the board", "(198.1 to 210.3 and 212.3 to 224.5 mm)",
                 "(226.5 to 240.2 and 242.2 to 255.9 mm)", "146.5 to 174.5", "302 ± 0.5"):
        assert want in text


def test_a_file_that_is_no_board_is_refused():
    with pytest.raises(ValueError):
        sc.holes("#1 = CARTESIAN_POINT('',(0.,0.,0.));\nEND")
