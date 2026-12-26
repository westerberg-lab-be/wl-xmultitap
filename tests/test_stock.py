"""Check A's table (hardware/stock-2026-12.csv) covers the parts lists, and its rule fails what it should (tools/check_stock.py)."""

import datetime
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import check_stock as cs  # noqa: E402

ROW = {"MPN": "X", "DigiKey": "100", "Newark": "0", "Farnell": "not read", "Status": "Active", "Read": "2026-12-26", "Second source": "none"}
NEED = {"X": {"need": 5, "boards": ["hub"], "protected": True}}


def _one(need=None, today=None, **change):
    got, wrong = cs.check([ROW | change], {"X": NEED["X"] | (need or {})}, today)
    return got[0][3], wrong


def test_the_table_covers_every_order_code():
    assert cs.check(cs.load(), cs.needs())[1] == []


@pytest.mark.parametrize("change,want", [
    ({}, "pass"), ({"DigiKey": "10"}, "pass"), ({"DigiKey": "9"}, "FAIL: no source found"), ({"DigiKey": "0", "Farnell": "10"}, "pass"),
    ({"DigiKey": "not read"}, "FAIL: no source found"), ({"Status": "Not For New Designs"}, "FAIL: Not For New Designs")])
def test_the_rule(change, want):
    assert _one(**change)[0] == want


def test_a_part_that_may_be_replaced_is_the_assemblers():
    assert _one(need={"protected": False}, DigiKey="0")[0] == "the assembler chooses"


def test_an_old_figure_fails():
    assert _one(today=datetime.date(2026, 12, 28))[0] == "pass"
    assert _one(today=datetime.date(2026, 12, 29))[0] == "FAIL: read 3 days ago"


def test_a_gap_in_the_table_is_found():
    assert _one(**{"Second source": ""})[1]
    assert cs.check([], NEED)[1] == ["X: no row"]
    assert cs.check([ROW, ROW | {"MPN": "Y"}], NEED)[1] == ["Y: on no parts list"]
