"""Gate 7's read-back (hardware/gen/read_back.py): the committed fab files say what the boards say, and each planted fault is found.

The reader is this repository's own (hardware/gen/fab_read.py), not KiCad's; its shapes are held here to figures done by hand."""

import re
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "hardware" / "gen"))

import board_read as br  # noqa: E402
import export_fab  # noqa: E402
import fab_read as fr  # noqa: E402
import read_back as rb  # noqa: E402

BOARDS = ("hub", "amb", "air")


def _files(name):
    return rb.unzip((ROOT / f"hardware/{name}/fab/{name}-gerber.zip").read_bytes())


@pytest.fixture(scope="module")
def want():
    return {b: rb.netlist(b) for b in BOARDS}


HEAD = "%FSLAX46Y46*%\n%MOMM*%\n%LPD*%\n"


def test_gerber_shapes_by_hand():
    text = HEAD + "%AMBox*21,1,$1,$2,0,0,$3*%\n%ADD10C,1.0*%\n%ADD11R,2.0X1.0*%\n%ADD12Box,2X1X90*%\nD11*\nX0Y0D03*\nD12*\nX5000000Y0D03*\n" \
        "D10*\nX10000000Y0D02*\nX14000000Y0D01*\nG36*\nX0Y5000000D02*\nG01*\nX4000000D01*\nY9000000D01*\nX0D01*\nY5000000D01*\nG37*\nM02*\n"
    got = fr.gerber(text).shapes
    g = fr.Grid(-2, -2, 16, 10, 0.02)
    area = [g.raster([s]).sum() * g.res ** 2 for s in got]
    assert area == pytest.approx([2, 2, 4 + np.pi / 4, 16], rel=0.01)
    tall = g.raster([got[1]])
    assert tall.any(axis=1).sum() == 100 and tall.any(axis=0).sum() == 50  # turned by 90 degrees


def test_gerber_arc_and_clear():
    ring = HEAD + "%ADD10C,2.0*%\nG36*\nX2000000Y0D02*\nG75*\nG03*\nX2000000Y0I-2000000J0D01*\nG37*\n%LPC*%\nD10*\nX0Y0D03*\nM02*\n"
    g = fr.Grid(-3, -3, 3, 3, 0.01)
    assert g.raster(fr.gerber(ring).shapes).sum() * 1e-4 == pytest.approx(3 * np.pi, rel=0.01)


@pytest.mark.parametrize("bad", ["%SRX2Y2I1J1*%\n", "G74*\n", "%ADD10P,1X5*%\n", "%IPNEG*%\n"])
def test_an_unknown_command_stops_the_reader(bad):
    with pytest.raises(ValueError):
        fr.gerber(HEAD + bad)


@pytest.mark.kicad
@pytest.mark.parametrize("name", BOARDS)
def test_the_files_are_the_board(name, want):
    got = rb.check(name, want=want[name])
    assert set(got) == {"layers", "copper", "drills", "outline", "nets", "placement"}
    assert not any(got.values()), got


@pytest.mark.kicad
def test_a_missing_inner_layer_is_found(want):
    files = _files("hub")
    del files["hub-In2_Cu.g2"]
    got = rb.check("hub", files, want=want["hub"])
    assert got["layers"] == ["layer L3 (In2.Cu): 0 files"] and got["copper"]


@pytest.mark.kicad
def test_two_layers_changed_over_are_found(want):
    files = _files("hub")
    files["hub-In2_Cu.g2"], files["hub-In3_Cu.g3"] = files["hub-In3_Cu.g3"], files["hub-In2_Cu.g2"]
    assert len(rb.check("hub", files, want=want["hub"])["layers"]) == 2
    # and with their headers changed as well, so only the copper can tell
    files = _files("hub")
    a, b = files["hub-In2_Cu.g2"], files["hub-In3_Cu.g3"]
    files["hub-In2_Cu.g2"], files["hub-In3_Cu.g3"] = b.replace("Copper,L4", "Copper,L3"), a.replace("Copper,L3", "Copper,L4")
    got = rb.check("hub", files, want=want["hub"])
    assert not got["layers"] and len(got["copper"]) == 2  # through holes join both ways, so the nets cannot tell


@pytest.mark.kicad
@pytest.mark.parametrize("name", BOARDS)
def test_a_shifted_drill_file_is_found(name, want):
    files = _files(name)
    drl = f"{name}-PTH.drl"
    files[drl] = re.sub(r"X(-?[\d.]+)Y", lambda m: f"X{float(m.group(1)) + 0.3:.3f}Y", files[drl])
    got = rb.check(name, files, want=want[name])
    assert any("no hole in the files" in f for f in got["drills"]) and any("not inside its pad" in f for f in got["drills"])


@pytest.mark.kicad
@pytest.mark.parametrize("name,ref", [("hub", "U201"), ("hub", "D101"), ("hub", "D105"), ("hub", "R506"), ("hub", "J901"),
                                      ("hub", "U108"), ("hub", "C105"), ("amb", "U102"), ("amb", "J102"), ("air", "U101"), ("air", "C101")])
def test_a_part_turned_by_180_degrees_is_found(name, ref, want):
    pos = rb.rows(ROOT / f"hardware/{name}/fab/{name}-pos.csv")
    row = next(r for r in pos if r["Ref"] == ref)
    row["Rot"] = str((float(row["Rot"]) + 180) % 360)
    got = rb.check(name, pos=pos, want=want[name])["placement"]
    assert any(f.startswith(f"{ref}.") for f in got), got
    assert all(ref in f for f in got)


@pytest.mark.kicad
def test_a_part_on_the_wrong_side_or_left_out_is_found(want):
    pos = rb.rows(ROOT / "hardware/air/fab/air-pos.csv")
    turned = [dict(r, Side="bottom") if r["Ref"] == "U101" else r for r in pos]
    assert any(f.startswith("U101") for f in rb.check("air", pos=turned, want=want["air"])["placement"])
    assert "U101: bought, and not in the position file" in rb.check("air", pos=[r for r in pos if r["Ref"] != "U101"], want=want["air"])["placement"]


def _flashes(text):
    """(pin, x, y) of the round pads on tests/fixtures/two_sides' board, read without fab_read: pins 1, 2, 3 are 1.0, 0.8, 0.6 mm wide."""
    pin = {n: {1.0: "1", 0.8: "2", 0.6: "3"}[float(d)] for n, d in re.findall(r"%ADD(\d+)C,([\d.]+)", text) if float(d) > 0.5}
    out, now = [], None
    for line in text.splitlines():
        if m := re.fullmatch(r"D(\d\d+)\*", line):
            now = m[1]
        elif m := re.fullmatch(r"X(-?\d+)Y(-?\d+)D03\*", line):
            out.append((pin[now], int(m[1]) / 1e6, int(m[2]) / 1e6))
    return out


@pytest.mark.kicad
def test_a_part_on_either_side_is_set_down_where_kicad_puts_its_pads(tmp_path):
    """KiCad is the answer: its own API flipped the parts (two_sides/make.py), its exporters, called as gen_fab calls them, wrote both files."""
    path = tmp_path / "sides.kicad_pcb"
    path.write_bytes((ROOT / "tests/fixtures/two_sides/sides.kicad_pcb").read_bytes())
    pos = export_fab.positions(path, tmp_path / "pos.csv")
    export_fab.kicad_cli("pcb", "export", "gerbers", "--output", f"{tmp_path}/", "--layers", "F.Cu,B.Cu", "--subtract-soldermask", "--no-x2",
                         "--no-netlist", str(path))
    pads = {side: _flashes(next(tmp_path.glob(f"*{word}*")).read_text()) for side, word in (("top", "F_Cu"), ("bottom", "B_Cu"))}
    assert [len(v) for v in pads.values()] == [15, 15]
    assert {(r["Side"], float(r["Rot"]) % 360) for r in pos} == {(s, a) for s in pads for a in (0, 30, 90, 180, 270)}
    board = br.read(path)
    for r in pos:
        for p, x, y in rb.set_down(board.parts[r["Ref"]], float(r["PosX"]), float(r["PosY"]), float(r["Rot"])):
            assert any(q == p.pin and np.hypot(x - u, y - v) < 0.002 for q, u, v in pads[r["Side"]]), (r["Ref"], p.pin, x, y)
        # the rule in words, for the order form: as drawn, mirrored top to bottom if below, then turned counterclockwise seen from above
        a, down = np.radians(float(r["Rot"])), -1 if r["Side"] == "bottom" else 1
        x, y = -1.5, down * 1.0  # pin 1 as drawn
        spot = float(r["PosX"]) + x * np.cos(a) - y * np.sin(a), float(r["PosY"]) + x * np.sin(a) + y * np.cos(a)
        assert any(q == "1" and np.hypot(spot[0] - u, spot[1] - v) < 0.002 for q, u, v in pads[r["Side"]]), r["Ref"]


@pytest.mark.kicad
def test_a_cut_track_and_a_bridge_are_found(want):
    """In the files alone: the netlist's connection opens, and two nets touch."""
    files = _files("air")
    name = "air-F_Cu.gtl"
    cut = files[name].replace("M02*", "%LPC*%\n%ADD99R,12X0.3*%\nD99*\nX6000000Y-14000000D03*\nM02*")
    assert any(f.startswith("open: AIR_") for f in rb.check("air", files | {name: cut}, want=want["air"])["nets"])
    bridge = files[name].replace("M02*", "%ADD99R,6X0.3*%\nD99*\nX6000000Y-14000000D03*\nM02*")
    assert any(f.startswith("shorted: ") for f in rb.check("air", files | {name: bridge}, want=want["air"])["nets"])


def test_the_board_reader_stops_at_what_it_does_not_know(tmp_path):
    text = (ROOT / "hardware/air/air.kicad_pcb").read_text()
    f = tmp_path / "x.kicad_pcb"
    f.write_text(text.replace("smd roundrect", "smd trapezoid", 1))
    with pytest.raises(ValueError, match="trapezoid"):
        br.read(f)
