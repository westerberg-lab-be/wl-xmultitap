"""The power diagram names the supply's parts as the committed board has them (docs/figures/gen_diagrams.py)."""
import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def power_parts() -> dict:
    # Read, not imported: the script needs fontTools and the lab's typefaces, which the tests do not.
    tree = ast.parse((ROOT / "docs/figures/gen_diagrams.py").read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and node.targets[0].id == "POWER_PARTS":
            return ast.literal_eval(node.value)
    raise AssertionError("no POWER_PARTS in gen_diagrams.py")


def board_parts() -> dict:
    text = (ROOT / "hardware/hub/hub.kicad_pcb").read_text(encoding="utf-8")
    parts = {}
    for block in re.split(r"\n\t\(footprint ", text)[1:]:
        block = block[: block.index("\n\t)")]  # else the last part would own every net after it
        ref = re.search(r'"Reference" "([^"]+)"', block)[1]
        parts[ref] = (re.search(r'"Value" "([^"]*)"', block)[1], set(re.findall(r'\(net (?:\d+ )?"([^"]*)"\)', block)))
    return parts


def test_the_power_diagram_follows_the_board():
    board = board_parts()
    assert max(len(nets) for _, nets in board.values()) < 90
    drawn = power_parts()
    assert len(drawn) == 12
    for ref, (value, net_in, net_out) in drawn.items():
        assert board[ref][0] == value, ref
        assert net_in != net_out
        assert {net_in, net_out} <= board[ref][1], (ref, net_in, net_out)
    # The lever's regulator hangs on the analog +12 V through R914, as drawn.
    assert board["R914"][1] == {"+12V_A", "BOOTH_VIN"}
