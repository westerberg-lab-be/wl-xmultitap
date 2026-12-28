"""The hub's 5 V cut-off, U112, and the clamp before it: its values by the sheets' sums, and the model of the moment it opens."""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "hardware" / "gen"))
import board_read as br  # noqa: E402
import cutoff as c  # noqa: E402

HUB = Path(__file__).resolve().parents[1] / "hardware" / "hub" / "hub.kicad_pcb"
ONE = dict(l=2.2e-6, floor=0.3, raw=1.0, near=1.0, vov=5.6, ilim=4.4, ohm=0.066, ron=0.0282, load=1.08, v5=5.0, i0=0.0)


def test_nothing_but_the_converters_own_parts_stands_before_the_cut_off():
    parts = br.read(HUB).parts
    on = {r for r, p in parts.items() if any(x.net == "P5V0_OUT" for x in p.pads)}
    assert on == {"L101", "U103", "R105", "C110", "C111", "C148", "C155", "C156", "D107", "R129", "R131", "TP107", "U112"}
    nets = {x.pin: x.net for x in parts["U112"].pads}
    assert (nets["5"], nets["6"]) == ("P5V0_OUT", "+5V0")


def test_the_thresholds_leave_the_supply_room():
    """OVLO 1.183 to 1.223 V rising (SLVSFC9C p.9), 37.4k over 10.2k, 0.1 % each: over the converter's highest at rest and at a load let go."""
    ends = [v * (1 + 37.4 * (1 + s * 1e-3) / (10.2 * (1 - s * 1e-3))) for v, s in ((1.183, -1), (1.223, 1))]
    assert np.allclose(ends, c.CORNERS["vov"], atol=0.02)
    both = 4 * 22e-6 * 0.625 * 0.765 + 2 * c.CNEAR * 0.765
    assert c.release(1.5e-6, 5.1, both) < ends[0] - 0.15
    assert abs(c.release(0.7e-6, 2.7, 45e-6, 3.3, 2.2e-6, 0.3) - 3.3 - 0.08) < 0.01  # TI's own picture, SLVSFP4B figure 8-16


def test_the_peak_and_the_clamp():
    p = c.corners((2.01,), **ONE)
    r = c.run(p, 1.2e-6, 0.5e-6)
    assert r["open"].all() and r["u109"][0] < 6 and r["left"][0] < 1e-3 and r["raw"][0] < 28 * 0.9
    was = c.TVS
    try:
        c.TVS = (99.0, 1.0)  # the diode away: the coil's energy goes into the capacitors, over what U112's IN bears
        assert c.run(c.corners((2.01,), **(ONE | dict(l=2.64e-6, raw=0.765))), 2.4e-6, 1.0e-6)["raw"][0] > 28
    finally:
        c.TVS = was


def test_a_cut_off_that_never_opens_is_seen():
    r = c.run(c.corners((99.0,), **(ONE | dict(vov=99.0))), 1.2e-6, 0.5e-6)
    assert not r["open"].any() and r["u109"][0] > 8
