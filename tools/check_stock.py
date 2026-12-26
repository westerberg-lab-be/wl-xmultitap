#!/usr/bin/env python3
"""Check A of the lab's board protocol: is every order code of the boards' parts lists in stock, in life, with a second source?

    python3 tools/check_stock.py                        # the verdicts from hardware/stock-2026-12.csv
    python3 tools/check_stock.py --today 2027-01-08     # and a fail for every figure older than two days

Asks no shop anything: a person or a session reads the shops and fills in the table; this holds the table to the parts lists
and to the rule. The rule: the exact code in stock at an authorized shop for twice what one board takes, and "Active". A
figure that was not read is written "not read", and counts as none. A part whose list says substitutes are allowed is the
assembler's to choose. The lab's ruling of 2026-12-26: another authorized shop is as good as DigiKey, another part is not.
"""

from __future__ import annotations

import argparse
import csv
import datetime
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TABLE = ROOT / "hardware" / "stock-2026-12.csv"
BOARDS = ("hub", "amb", "air")
SPARE = 2  # times what one board takes [call]
OLD = 2  # days


def needs(root: Path = ROOT) -> dict[str, dict]:
    """Order code -> how many one set of boards takes, on which, and whether another part may stand in."""
    out: dict[str, dict] = {}
    for board in BOARDS:
        with (root / f"hardware/{board}/fab/{board}-bom-pcbway.csv").open(encoding="utf-8") as f:
            for r in csv.DictReader(f):
                n = out.setdefault(r["MPN"], {"need": 0, "boards": [], "protected": False})
                n["need"] += int(r["Qty"])
                n["boards"].append(board)
                n["protected"] |= r["Substitutes"] != "Yes"
    return out


def number(text: str) -> int:
    return int(text) if text.isdigit() else 0


def verdict(row: dict, need: dict) -> str:
    want = need["need"] * SPARE
    for shop in ("DigiKey", "Newark", "Farnell"):
        if number(row[shop]) >= want:
            return "pass" if row["Status"] == "Active" else f"FAIL: {row['Status']}"
    return "FAIL: no source found" if need["protected"] else "the assembler chooses"


def check(rows: list[dict], want: dict[str, dict], today: datetime.date | None = None) -> tuple[list[tuple], list[str]]:
    """(each code's verdict, what is wrong with the table itself)."""
    have = {r["MPN"]: r for r in rows}
    wrong = [f"{m}: no row" for m in want if m not in have] + [f"{m}: on no parts list" for m in have if m not in want]
    if len(have) != len(rows):
        wrong.append("a code twice")
    out = []
    for m, n in want.items():
        if m not in have:
            continue
        r = have[m]
        if not r["Second source"]:
            wrong.append(f"{m}: neither a second source nor \"none\"")
        v = verdict(r, n)
        age = (today - datetime.date.fromisoformat(r["Read"])).days if today else 0
        if v == "pass" and age > OLD:
            v = f"FAIL: read {age} days ago"
        out.append((m, n, r, v))
    return out, wrong


def load(path: Path = TABLE) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--today", type=datetime.date.fromisoformat)
    ap.add_argument("--all", action="store_true", help="the passes too")
    a = ap.parse_args(argv)
    got, wrong = check(load(), needs(), a.today)
    for m, n, r, v in got:
        if v != "pass" or a.all:
            print(f"{'+'.join(n['boards']):8} {m:22} needs {n['need']:3}  DigiKey {r['DigiKey']}, Newark {r['Newark']}, Farnell {r['Farnell']}; {r['Status']}; {v}")
    for w in wrong:
        print("table:", w)
    bad = [m for m, _, _, v in got if v.startswith("FAIL")]
    print(f"{len(got)} codes: {sum(v == 'pass' for *_, v in got)} pass, {len(bad)} fail, {sum(v.startswith('the') for *_, v in got)} the assembler chooses")
    return int(bool(bad or wrong))


if __name__ == "__main__":
    sys.exit(main())
