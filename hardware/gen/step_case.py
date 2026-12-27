"""Gate 7's case check (the lab's board protocol): the hub as KiCad exports it to STEP meets the case design, its mirror image does not.

    python3 hardware/gen/step_case.py

Reads the STEP file's own cylinders as text, with no CAD library: the four standoff holes must be where the bottom cover is
drilled, and each front connector's holes, all of them and nobody else's, inside the width the front panel gives it. Every
connector must pass the panel's opening. The figures are the case design's (docs/superpowers/specs/2026-12-20-hub-case-design.md,
sections 5 and 6); `tests/test_step_case.py` holds them to its text. Mirroring turns the board's left and right.
"""

from __future__ import annotations

import re
import subprocess
import sys
import tempfile
from pathlib import Path

HARDWARE = Path(__file__).resolve().parents[1]
WIDTH = 258.0
OPENING = 301.5  # the panel's usable width at its least, centered on the board
STANDOFFS = {"H301": (142.85, 79.0), "H1": (5.0, 104.0), "H2": (219.5, 110.5), "H3": (253.5, 83.5)}  # from the front edge
HOLE = 1.6  # radius, M3's clearance
# the panel's place for each connector that the design fixes in mm, and its holes: {radius: how many}
SPANS = {
    "J1001 (JST XH, behind the panel)": (176.0, 196.9, {0.475: 7}),
    "U401 or U402 (Versatile Link)": (198.1, 210.3, {0.6: 6}),
    "U401 or U402 (Versatile Link), second": (212.3, 224.5, {0.6: 6}),
    "U503 or U504 (ST)": (226.5, 240.2, {0.55: 8}),
    "U503 or U504 (ST), second": (242.2, 255.9, {0.55: 8}),
}
# the booth's sockets hang on the panel in this room (the ambient one beside it, before J1001): no connector's hole in it
BOOTH = (146.5, 174.5, 13.0)
XLR, BNC = (0.6, 0.8), (1.005, 0.445)  # hole radii


def export(board: Path) -> str:
    with tempfile.TemporaryDirectory() as t:
        out = Path(t) / "b.step"
        subprocess.run(["kicad-cli", "pcb", "export", "step", "--force", "--board-only", "-o", str(out), str(board)], check=True, capture_output=True)
        return out.read_text()


def holes(step: str) -> set[tuple[float, float, float]]:
    """(x, depth from the front edge, radius) of every upright cylinder."""
    ent = {m.group(1): m.group(2).replace("\n", "") for m in re.finditer(r"#(\d+) = (.*?);\s*\n(?=#|END)", step, re.S)}
    nums = lambda s: [float(v) for v in re.findall(r"-?\d+\.\d*(?:E[-+]?\d+)?", s)]  # noqa: E731
    out = set()
    for v in ent.values():
        if v.startswith("CYLINDRICAL_SURFACE"):
            axis = ent[re.search(r"#(\d+)", v).group(1)]
            at, way = re.findall(r"#(\d+)", axis)[:2]
            x, y, _ = nums(ent[at])
            if abs(abs(nums(ent[way])[2]) - 1) < 1e-6:
                out.add((round(x, 3), round(-y, 3), round(float(re.search(r",([^,]+)\)$", v).group(1)), 4)))
    if not out:
        raise ValueError("no holes: not the STEP file of a board")
    return out


def mirror(found: set) -> set:
    return {(round(WIDTH - x, 3), y, r) for x, y, r in found}


def faults(found: set) -> list[str]:
    out = []
    big = {(x, y) for x, y, r in found if abs(r - HOLE) < 1e-6}
    for name, (x, y) in STANDOFFS.items():
        if not any(abs(x - a) < 0.1 and abs(y - b) < 0.1 for a, b in big):
            out.append(f"{name}: no 3.2 mm hole at ({x}, {y})")
    if len(big) != len(STANDOFFS):
        out.append(f"{len(big)} holes of 3.2 mm, the cover has {len(STANDOFFS)}")
    front = {(x, y, r) for x, y, r in found if y < 20 and r > 0.4}
    for name, (lo, hi, want) in SPANS.items():
        got: dict[float, int] = {}
        for x, _, r in front:
            if lo <= x <= hi:
                got[r] = got.get(r, 0) + 1
        if got != want:
            out.append(f"{name}: between {lo} and {hi} mm the board has {got}, the connector {want}")
    if any(BOOTH[0] <= x <= BOOTH[1] and y < BOOTH[2] for x, y, _ in front):
        out.append("a connector's hole in the booth sockets' room")
    left = sorted((x, r) for x, _, r in front if x < BOOTH[0])
    bnc = [r for x, r in left if r in BNC]
    xlr = [r for x, r in left if r in XLR]
    if len(bnc) != 20 or len(xlr) != 12 or max((x for x, r in left if r in XLR), default=999) > min((x for x, r in left if r in BNC), default=0):
        out.append("left of the booth's room: not two XLRs, then five BNCs")
    if any(abs(x - WIDTH / 2) > OPENING / 2 for x, _, _ in found):
        out.append("a hole outside the panel's opening")
    return out


def main() -> int:
    found = holes(export(HARDWARE / "hub" / "hub.kicad_pcb"))
    here, turned = faults(found), faults(mirror(found))
    print(f"hub in its case: {'ok' if not here else 'FAIL'}")
    print("\n".join("    " + f for f in here))
    print(f"its mirror image: {len(turned)} faults" + ("" if turned else ", FAIL: it would pass too"))
    print("\n".join("    " + f for f in turned))
    return int(bool(here) or not turned)


if __name__ == "__main__":
    sys.exit(main())
