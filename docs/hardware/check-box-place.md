# Check 2: where can the hub's box stand?

**Since 2026-12-27 the order no longer waits for this.** The box can stand in three quite different ways; which one is chosen when the first unit is there. Nobody
has measured the booth yet, so **one risk is left: if none of the three fits, room must be made in the booth.** The box can't be smaller: 36 × 16 × 7 cm, fixed by the circuit board.

| | **1. Flat, low on the frame** (as designed) | **2. Upright against a post or side of the frame** | **3. Flat on a shelf or stand of its own** |
|---|---|---|---|
| How | On its bottom, over the later eye-camera box | Its bottom screwed to the post, sockets facing **down**; or turned, 36 high, sockets facing sideways | On its bottom, anywhere in the booth, also near the floor |
| Free space, in cm | **36 wide, 31 deep, 18 high** | **36 wide, 31 high, 18 out from the post;** turned: 31 wide, 36 high, 18 out | **36 wide, 31 deep, 18 high** |
| What the 31 and 18 are | 5 behind, 16 box, 10 plugs; 3 gap, 7 box, 8 batteries | the same, turned | the same |
| Only here | Needs the room of the second box below it later | Must be **screwed**, not leaned. The batteries slide sideways, so their plates are fitted with the stop at the lower end | Not where the floor is washed or water stands; the box is not sealed |
| Changes to the design | none | none to the box: the same four holes and standoffs | the eye-camera box stands apart |

![The space the box needs, from the front and from the side, in centimeters](img/box-place.svg)

**Not possible:** sockets facing **up** (juice and water would run into them); outside the booth (its cables would cross the wall in copper).
The box's position makes no difference to its electronics: it has no fan and no vents, and gives off 2 to 6 W.

**Every place must also keep these.** The figures marked † are the builder's judgment, not a calculation.

| | Limit | From |
|---|---|---|
| Light-spot cables from the screen (PD1, PD2) | up to about **6 m**; shorter is quieter | simulated with 1 nF, about 6 m of cable (`hardware/spice/gen_benches.py`) |
| Lever and button cables | up to about **5 m** | 500 pF at most to the shield ([parts.md](parts.md), "The booth's inputs") |
| Ambient sensor's M8 cable | keep under **3 m** †, never over **5 m** | its bus calculated to 3 m; plugged in live to 5 m, `amb` gets 4.8 V at most of 6 ([parts.md](parts.md), "A supply lead shorted dead") |
| Fibers, from the hub to the sync box | **5 m** in all, the part outside the booth included | the light budget (design §3) |
| Microphone, tilt and joystick cables | **3 m** † | not calculated; test B1 listens in place |
| Hum | **30 cm** † from power supplies, motors and the speakers' receiver; not beside the eye-camera box's power entry | aluminum does not stop low-frequency magnetic fields; only distance does. Test B1 measures it |
| The animal | out of its sight and reach, cables too | design §10 |
| Batteries | both reachable by hand without moving the box, about once in two days | design §9, §10 |
| Case | touches no metal of the booth: the insulating standoffs, 3 cm | case design §4 |

Inside one booth, 2 to 3 m from the sensors to the wall (design §3), every place keeps the cable lengths. **No new part is needed:** the standoffs and a bracket were planned for
place 1 too; places 2 and 3 use the same standoffs. A shelf, if none is there, is ordinary lab furniture.

**When the first unit is there** (bring-up step 8.1): hold the closed box in place 1, then 2, then 3; take the first that has the free space above, with a hand able to reach both batteries. Plugs and cables may
need less than the 10 and 5 cm allowed here, which are estimates.
