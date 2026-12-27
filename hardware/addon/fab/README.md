# wl-xmultitap add-on board, revision A: the files for PCBWay

Written by `python3 hardware/gen/gen_fab.py addon` from the committed board and schematic (`--check` says whether
they are current; `tests/test_fab.py` holds them). **Nothing here has been uploaded, quoted or ordered:
those steps are the lab's.**

**A draft. This board is not to be ordered yet:** first come its review, the bench tests of the
[design](../../../docs/superpowers/specs/2026-12-25-addon-board-design.md), section 9, a qualified person's judgment of the clip's circuit, and the
PI's choice of its version.

| File | What it is |
|---|---|
| `addon-gerber.zip` | the Gerbers (4 copper layers) and drill files, the one file the quote form takes; `gerber/` is the same, unpacked |
| `addon-bom-pcbway.csv` | the turnkey BOM: every fitted part by its maker's part number, with a Substitutes column |
| `addon-cpl-pcbway.csv` | the centroid: the surface-mount parts' places, mm, from the drill origin of the Gerbers |
| `addon-pos.csv` | KiCad's own position file, every placed part, for checking |

## The order: PCBWay, 5 boards, 1 assembled

The lab's standard order. On PCBWay's quote form:

| Setting | Value |
|---|---|
| Quantity | **5 boards** |
| Assembly | **Turnkey, top side, 1 assembled** (ask that 1 of 5 is accepted) |
| Layers, size | 4, 190 x 50 mm |
| Material, finished thickness | FR-4, 1.6 mm |
| Copper | 1 oz outer, 1 oz inner |
| Least track / space | 0.15 mm / 0.15 mm (6 mil) |
| Least hole | 0.3 mm |
| Surface finish | Immersion gold (ENIG) |
| Via process | Tenting vias |
| Special options | **None. Never choose "Via in pad" together with "All vias filled with resin and capped"**: the form makes them exclusive |
| Unique parts; SMD, through-hole | 47 lines; 227 SMD parts (41 lines), 7 through-hole (6 lines) |

**Assembly notes for the order:**

- Every ceramic capacitor of 0.1 uF, 1 uF and 10 uF is a soft-ended type (flexible termination). An ordinary one is **not** a substitute.
- **Wash and dry the assembled board; leave no flux residue**, above all round U113 and R159 to R162: the probe's amplifier works there at 200 kohm.
- The parts of the pulse clip, version A, its watcher, and both clip headers are drawn but **not fitted**, and are on no list.

## Substitutes

`Yes` only where the Description is the whole specification: 1 % thick-film resistors and C0G capacitors. `No` everywhere else. A `No` part that
cannot be had comes back to the lab as a question. The rule and each part's line: `hardware/gen/parts_bought.csv`.
