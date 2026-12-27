# What the hub's front panel needs before it can be drawn

Written 2026-12-27. The front panel is a circuit board of its own, ordered after the hub's boards. Its design is in the
[case design](../superpowers/specs/2026-12-20-hub-case-design.md), section 6. The order itself is XH-118.

## Settled with wl-xcon, 2026-12-27

- **The lever's socket:** M12 A-coded, 8-pole, Phoenix 1419690 (proposed as the lab's standard, not yet confirmed). Draw with it.
- **The button's socket** keeps its M8, 3-pole, A-coded.
- **The light sensor gets an M8 socket too** (Phoenix 1424229), and its network socket (RJ45) leaves the panel. wl-xcon counts about 51 mm
  free there for all three round sockets; in a row they need about 46 mm and their gaps. The hub board's next revision keeps that room free of tall parts.

## Still to settle

| What | Why it matters to the drawing | Who |
|---|---|---|
| **The copper-free rings:** wl-xcon rules that the shells of the lever's and the light sensor's sockets sit on the case, and the button's may touch it, so these three need no ring. The BNCs and XLRs keep theirs | With no 23 mm ring the nuts decide the spacing: 20.8 mm (M12) and 11.5 mm (M8) over the corners | wl-xcon's reviewer |
| **The three sockets' places** | They follow from the ring ruling and the light sensor's nut, which has not been read | this repository, after the ruling |
| **The depth behind the panel:** 2 mm and a seal for the 1419690, by wl-xcon's reading of the 2016 sheet, and the wires' bend on top; none read for the 1424229 | Parts behind it on the hub's board | a data sheet or a sample |

## To measure on received parts

| Part | What | Entry |
|---|---|---|
| The case, Takachi AUPE66-36-16 | the front datum (3.5 mm), the opening (302 × 32.6 mm) and its center, the 59 mm inside, the eight screw places | XH-084 |
| BNC, Amphenol RF 31-5431, five | the face's place behind the board's edge, ± 0.3 mm, for the 0.25 mm shim; nuts and washers in hand | XH-118 |
| XLR, Neutrik NC3FAAH2, two | the PUSH tab, scaled from a drawing until now; whether the board goes in past the frame | XH-084 |
| Fiber ports: AFBR-2624Z, AFBR-1624Z, HFBR-1414TZ, HFBR ST receiver | the outlines, and the ST nut's wall limit against 2.4 mm | XH-084 |
| The lever's, button's and light sensor's sockets with their plugs | holes, nuts, depth; the plugs tried by hand beside a BNC | XH-104 |

## What does not wait

1. **The panel's generator (XH-072).** Every hole but the three round sockets' comes from the hub board's own connector places and
   `hardware/gen/case_fit.py`; the measured values go in as named numbers. It only reads the hub's files.
2. **Its checks:** each ring's distance to its shell, the edge lands' continuity, the PUSH tabs' notches, the labels.
3. **A printed panel** from that generator, to try on the case and the connectors before the real one is made.

These start after the add-on board is routed.
