# What the hub's front panel needs before it can be drawn

Written 2026-12-27. The front panel is a circuit board of its own, ordered after the hub's boards. Its design is in the
[case design](../superpowers/specs/2026-12-20-hub-case-design.md), section 6. The order itself is XH-118.

## Decisions first

| What | Why it blocks the drawing | Who |
|---|---|---|
| **The lever's socket:** M12 A-coded, 8-pole, by the lab's connector rule of 2026-12-27, in place of the Hirose HR30 now in the case design | Another hole, nut and harness. The part (proposed: Phoenix 1419690) is not a lab standard yet | wl-xcon, then the owner |
| **The button's socket:** M8, 3-pole, A-coded, as drawn, or the rule's M12 | The same. (The M8 plug kept for cameras is the 6-pole one) | wl-xcon, then the owner |
| **Where a shielded plug's shell meets the case:** a lug and a short wire to one point | A place for the lug and its screw | wl-xcon's ruling, its review still to come |

**The two booth sockets may no longer fit where they are drawn.** Their centers stand 17.0 mm apart, 13 mm across and 11 mm up.
An M12's copper-free ring is at least 23 mm wide, and the M8's nut 11.5 mm over its corners: 11.5 + 5.8 = 17.3 mm (ARITH).
The room behind the panel is 28 mm wide and 13 mm deep, and an M12 panel socket's depth has not been read. If they do not fit,
one of them moves. On the hub's board only the room (`BOOTH_ROOM`) would change, no connector: both sockets hang on a harness.

## To measure on received parts

| Part | What | Entry |
|---|---|---|
| The case, Takachi AUPE66-36-16 | the front datum (3.5 mm), the opening (302 × 32.6 mm) and its center, the 59 mm inside, the eight screw places | XH-084 |
| RJ45, Amphenol RJHSE5380 | the face and its springs: the maker's drawing could not be fetched | XH-039 |
| BNC, Amphenol RF 31-5431, five | the face's place behind the board's edge, ± 0.3 mm, for the 0.25 mm shim; nuts and washers in hand | XH-118 |
| XLR, Neutrik NC3FAAH2, two | the PUSH tab, scaled from a drawing until now; whether the board goes in past the frame | XH-084 |
| Fiber ports: AFBR-2624Z, AFBR-1624Z, HFBR-1414TZ, HFBR ST receiver | the outlines, and the ST nut's wall limit against 2.4 mm | XH-084 |
| Lever's and button's sockets with their plugs | holes, nuts, depth; both plugs tried by hand beside a BNC | XH-104 |

## What does not wait

1. **The panel's generator (XH-072).** Every hole but the booth's two comes from the hub board's own connector places and
   `hardware/gen/case_fit.py`; the measured values go in as named numbers. It only reads the hub's files.
2. **Its checks:** each ring's distance to its shell, the edge lands' continuity, the PUSH tabs' notches, the labels.
3. **A printed panel** from that generator, to try on the case and the connectors before the real one is made.

These start after the add-on board is routed.
