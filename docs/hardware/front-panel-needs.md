# The front panel: what must be known before it is ordered

`hardware/gen/gen_panel.py` draws the panel from the hub's own placement (case design, section 6). It is a draft. The boards don't wait for it.

The three round sockets are chosen: the lever's Phoenix 1419690 (M12, 8 poles), the button's Tensility 54-00296 (M8, 3 poles) and the light
sensor's Phoenix 1424229 (M8, 8 poles). Their shells sit on the case; every other connector's shell stands in a copper-free ring. The order is XH-118.

## To measure or read

| What | On | Drawn as | Why it matters |
|---|---|---|---|
| Nut and washer of the BNC sockets, across the corners | the parts received | copper-free ring Ø20 mm | a nut on the copper would join AGND to the case a second time |
| Nut of the ST sockets, the same | the parts received | ring Ø19 mm | the same |
| The Versatile Link plugs' latches: side and room | a plug in a port | 2.0 mm beyond the nose | the latch must open with the panel on |
| The button's flats: which way they face | the socket's drawing or the part | upright, 7.3 mm apart | the plug's keyway |
| Light sensor's socket: the panel thickness it holds | a scrap of 2.4 mm board | 2.4 mm | its drawing's "≥4" is unclear |
| The XLR's PUSH tab, its frame clearance | the socket in the received case | notch 12 mm wide, 17.5 mm above the axis | scaled from a drawing |
| BNC sockets: how far the face stands behind the board's edge | the parts received | a 0.25 mm shim, ± 0.3 mm | the nut must not bend the board |
| The three round sockets: depth and wires behind the panel, plugs side by side with a BNC | the parts received (XH-104) | the case design's table | they share 49.6 mm |
| Fiber ports: outlines, and the ST nut's wall limit against 2.4 mm | the parts received | the makers' drawings | the ports pass through the panel |
| Case: opening, 59 mm inside, front datum, stock screws, sleeves | the received case (XH-084) | the case maker's drawing | every height hangs on it |

Then print the panel on paper or plastic at full size and try every plug.

## What the panel doesn't do

- **Nothing in the panel stops a BNC socket from turning.** Its hole is round (Ø12.83 mm), without the flat of the maker's cut-out, because no
  drawing read here says which way the flat faces. The socket's solder posts on the hub's board take a cable's twist and pull. If the flat's
  direction is read on a part, the hole can get it.
- **The widest gaps between two screws along the edges are 26.6 mm,** one over each microphone socket's notch at the upper edge, where no screw can
  stand; everywhere else it is 23.8 mm or less. The case design asks for about 24 or 25 [call]. The panel's two ends have 45.5 mm between their
  screws, as the case design says. So the bond's measurement (test 4, XH-085) and a noise test look first **over the two microphone sockets** and
  at the two ends.

## The holes

`python3 hardware/gen/gen_panel.py --table` prints every hole's place. `tests/test_panel.py` holds them against the committed hub board, so a
connector that moves there makes the test fail until the panel is drawn again.
