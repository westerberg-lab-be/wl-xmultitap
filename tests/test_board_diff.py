"""hardware/gen/board_diff.py finds each kind of change planted in a copy of the air sensor's board, and nothing in the same board."""

import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "hardware" / "gen"))

import board_diff as bd  # noqa: E402

AIR = ROOT / "hardware/air/air.kicad_pcb"


def _diff(tmp_path, change):
    text = AIR.read_text()
    new = change(text)
    assert new != text
    (tmp_path / "new.kicad_pcb").write_text(new)
    return bd.diff(AIR, tmp_path / "new.kicad_pcb")


def _first(kind, old, new):
    """`old` -> `new` inside the first `kind` item."""
    def change(text):
        i = re.search(rf"\n\t\({kind}\s", text).start()
        return text[:i] + re.sub(old, new, text[i:], count=1)
    return change


def test_the_same_board_and_new_identifiers_are_no_difference(tmp_path):
    assert bd.diff(AIR, AIR) == []
    assert _diff(tmp_path, lambda t: re.sub(r'\(uuid "[^"]{8}', '(uuid "00000000', t)) == []


@pytest.mark.parametrize("change,word", [
    (_first("segment", r"\(width [\d.]+\)", "(width 1.111)"), "net "),
    (_first("via", r"\(size [\d.]+\)", "(size 1.111)"), "net "),
    (_first("zone", r"\(xy (\S+) (\S+)\)", r"(xy \1 -9)"), "zones of "),
    (lambda t: re.sub(r'(\n\t\(footprint "[^"]+"\n(?:\t\t\((?!at).*\n)*\t\t\(at )\S+', r"\g<1>7.77", t, count=1), "part "),
    (_first("gr_rect", r"\(start \S+", "(start 7.77"), "other, new"),
])
def test_a_planted_change_is_found(tmp_path, change, word):
    got = _diff(tmp_path, change)
    assert any(g.startswith(word) for g in got), got


def test_a_changed_fill_is_found_by_its_place(tmp_path):
    """The saved fill alone, its outline as it was."""
    def cut(text):
        i = text.index("(filled_polygon")
        j = text.index("(xy", i)
        return text[:j] + "(xy 3 3) (xy 3 6) (xy 6 6) (xy 6 3) " + text[j:]
    got = _diff(tmp_path, cut)
    assert got and all(g.startswith("copper ") for g in got), got
