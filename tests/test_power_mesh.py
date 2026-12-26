"""Check E's solver and its report (hardware/gen/copper_mesh.py, power_mesh.py): shapes whose resistance is known, then the boards."""

import math
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "hardware" / "gen"))

import copper_mesh as cm  # noqa: E402
import fab_read as fr  # noqa: E402

STACK = cm.Stack([35.0, 35.0], [0.0, 1.5], 18.0, 2e-5)
SQUARE = 2e-5 / 0.035  # ohm a square


def _between(mesh, one, two, layers=((0,), (0,))):
    b = np.zeros(mesh.n)
    p, q = mesh.pad(one, list(layers[0])), mesh.pad(two, list(layers[1]))
    np.add.at(b, p, 1 / len(p))
    np.add.at(b, q, -1 / len(q))
    v = mesh.solve(b)
    return v[p].mean() - v[q].mean(), v


@pytest.mark.parametrize("angle", [0, 20, 45, 73])
@pytest.mark.parametrize("width,h", [(0.5, 0.1), (0.25, 0.05), (3.0, 0.1)])
def test_a_track_at_any_angle_has_its_resistance(angle, width, h):
    """The drop between two places far from the ends, over squares = length / width."""
    a = math.radians(angle)
    d = np.array([math.cos(a), math.sin(a)])
    line = fr.Shape(fr.capsule(0, 0, *(20 * d), width), True, "stroke")
    mesh = cm.Mesh([[line]], [], cm.Stack([35.0], [0.0], 18.0, 2e-5), h)
    _, v = _between(mesh, fr.circle(0, 0, width / 2), fr.circle(*(20 * d), width / 2))
    drop = v[mesh.pad(fr.circle(*(5 * d), width / 3), [0])].mean() - v[mesh.pad(fr.circle(*(15 * d), width / 3), [0])].mean()
    assert drop == pytest.approx(SQUARE * 10 / width, rel=0.05)
    k = mesh.sheet(v)[0]
    r, c = mesh.grid.cell(*(10 * d))
    assert k[r - 1:r + 2, c - 1:c + 2].mean() == pytest.approx(1 / width, rel=0.12)


def test_a_ring_between_two_circles():
    """ln(r2 / r1) / 2 pi squares, a shape no straight-line sum gives."""
    disc = fr.Shape(fr.circle(0, 0, 10, 400), True, "flash")
    hole = fr.Hole(0, 0, 2.0, True)
    mesh = cm.Mesh([[disc]], [hole], cm.Stack([35.0], [0.0], 18.0, 2e-5), 0.1)
    b = np.zeros(mesh.n)
    rim = fr.Grid.window(mesh.grid, fr.circle(0, 0, 9.9, 400))
    inner = fr.Grid.window(mesh.grid, fr.circle(0, 0, 9.7, 400))
    edge = np.zeros(mesh.shape[1:], bool)
    edge[rim[0], rim[1]] |= rim[2]
    edge[inner[0], inner[1]] &= ~inner[2]
    k = mesh.node[0][edge]
    np.add.at(b, k, -1 / len(k))
    b[mesh.via_node[0, 0]] += 1
    v = mesh.solve(b)
    assert v[mesh.via_node[0, 0]] - v[k].mean() == pytest.approx(SQUARE * math.log(9.8 / 1.0) / 2 / math.pi, rel=0.03)


def test_vias_carry_the_layer_change_and_do_not_share_equally():
    """Two strips joined by two vias in a row: each barrel's wall, and more in the via that is met first."""
    strips = [[fr.Shape(np.array([[0, 0], [10, 0], [10, 1], [0, 1]], float), True, "region")],
              [fr.Shape(np.array([[8, 0], [20, 0], [20, 1], [8, 1]], float), True, "region")]]
    holes = [fr.Hole(8.5, 0.5, 0.3, True), fr.Hole(9.5, 0.5, 0.3, True)]
    mesh = cm.Mesh(strips, holes, STACK, 0.05)
    _, v = _between(mesh, np.array([[0, 0], [.3, 0], [.3, 1], [0, 1]]), np.array([[19.7, 0], [20, 0], [20, 1], [19.7, 1]]), ((0,), (1,)))
    i = mesh.barrel_currents(v)
    assert i.sum() == pytest.approx(1, rel=1e-3)
    one = 2e-5 * 1.5 / (math.pi * 0.318 * 0.018)
    dv = v[mesh.via_node[0, 0]] - v[mesh.via_node[0, 1]]
    assert dv == pytest.approx(one * i[0], rel=1e-6)
    single = cm.Mesh(strips, holes[:1], STACK, 0.05)
    _, v = _between(single, np.array([[0, 0], [.3, 0], [.3, 1], [0, 1]]), np.array([[19.7, 0], [20, 0], [20, 1], [19.7, 1]]), ((0,), (1,)))
    assert single.barrel_currents(v)[0] == pytest.approx(1, rel=1e-3)


def test_open_copper_is_refused():
    two = [[fr.Shape(fr.rect(2, 1), True, "region"), fr.Shape(fr.rect(2, 1) + np.array([4, 0]), True, "region")]]
    mesh = cm.Mesh(two, [], cm.Stack([35.0], [0.0], 18.0, 2e-5), 0.1)
    with pytest.raises(ValueError, match="no way back"):
        _between(mesh, fr.rect(1, 1), fr.rect(1, 1) + np.array([4, 0]))
