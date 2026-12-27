# Check 1: does the network socket fit our board?

**Settled on 2026-12-27: yes, by sources other than the maker's drawing.** Nobody has to look anything up. The socket is Amphenol's RJHSE5380, on the hub (J1001)
and on the light sensor's board (J101). A wrong hole pattern would mean a socket that can't be put into the finished board.

**What is not known:** the maker's own drawing is still unread. Its website refuses automated reading, and no copy of it was used. So the first socket received is
laid on a bare board before any board is powered ([parts.md](parts.md), "The land patterns").

![The holes of the network socket seen from above, with the six distances A to F and the row that starts further left](img/network-socket.svg)

Millimeters, seen from above with the two posts toward the cable's side:

| | Distance | Ours | KiCad's library | SamacSys's library | Great Scott Gadgets, 2016 | agg-kicad, the 4-socket version |
|---|---|---|---|---|---|---|
| **A** | one pin to the next, across the two rows | 1.02 | 1.016 | 1.02 | 1.016 | 1.016 |
| **B** | between the two rows of pins | 1.78 | 1.78 | 1.78 | 1.778 | 1.778 |
| **C** | between the two posts | 12.70 | 12.70 | 12.70 | 12.70 | not comparable |
| **D** | posts to the nearer row | 2.54 | 2.54 | 2.54 | 2.54 | 2.54 |
| **E** | between the two shield holes | 16.26 | 16.26 | 16.26 | leaves them out | not comparable |
| **F** | shield holes to that row | 0.89 | 0.89 | 0.89 | leaves them out | 0.889 |
| **Row that starts further left** | | nearer the posts | nearer the posts | nearer the posts | nearer the posts | nearer the posts |
| Holes: pins, posts, shield | | 0.89, 3.25, 1.57 | the same | the same | 0.9, 3.2 | 0.9, 3.25, 1.57 |

KiCad's solid model of the family (RJHSE538X), measured in the file itself, has its pins, posts and shield tabs at the same places to 0.02 mm, with the same row further left.

**How independent are they?**
- **KiCad's and SamacSys's are the two that give all six distances and the row.** SamacSys is a commercial library; its part was read from a public project
  (`d0n13/automation`; a second project carries SamacSys's license beside its copy). The two differ in pad sizes, rounding, origin and turn, so neither is a copy of the other. Both were presumably
  drawn from the maker's drawing (KiCad's names it): two readings of one drawing, not two measured sockets.
- **KiCad's model and KiCad's footprint may share an origin;** they count as one. Our land *is* KiCad's footprint.
- **The other two** were drawn by hand by other people, in inches, in another turn. They agree in all they show. A third (`ivanlehet`, 2 and 4 sockets) does too, and older KiCad libraries repeat KiCad's figures, so they don't count.
- **A built board:** London Hackspace's reader board (`londonhackspace/acnode-cl`, `hardware/acnode-reader-direct`, 2022) uses this KiCad footprint, and its photograph shows a shielded socket seated flat in it. Which
  maker's socket they bought isn't stated.
- Not used: Amphenol's site; distributors' copies of its drawing. SnapMagic's page refused (403).

All read on 2026-12-27.
