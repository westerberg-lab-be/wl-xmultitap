#!/usr/bin/env python3
"""What moved between two versions of a .kicad_pcb, net by net: for a change that says it left the rest alone.

    python3 hardware/gen/board_diff.py OLD.kicad_pcb NEW.kicad_pcb

Parts by designator (place, angle, side, footprint, each pad's net and land, every other line of the footprint), tracks and vias by net,
zone outlines and settings, each layer's copper by area and place, and everything else in the file item by item. Identifiers (uuid) and
the order of the file don't count. Exits 1 if there is any difference.
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from scipy import ndimage

import board_read as br
import read_back as rb

TRACKS = ("segment", "via", "arc")


def bare(x):
    """An item without its identifiers, as something that can be counted."""
    return tuple(bare(i) if isinstance(i, list) else i for i in x if not (isinstance(i, list) and i and i[0] in ("uuid", "tstamp", "path", "filled_polygon")))


def _net(x):
    n = br.kid(x, "net")
    return n[-1] if n else ""


def _length(s) -> float:
    (a, b), (c, d) = ([float(v) for v in next(i for i in s if i[0] == t)[1:3]] for t in ("start", "end"))
    return float(np.hypot(c - a, d - b))


def parts(tree) -> dict:
    out = {}
    for fp in br.kids(tree, "footprint"):
        ref = next(p[2] for p in br.kids(fp, "property") if p[1] == "Reference")
        while ref in out:
            ref += "'"
        out[ref] = {"footprint": fp[1], "place": tuple(br.kid(fp, "at")[1:]) + (br.kid(fp, "layer")[1],),
                    "pads' nets": tuple(sorted((p[1], _net(p)) for p in br.kids(fp, "pad"))),
                    "lands": Counter(tuple(i for i in bare(p) if not (isinstance(i, tuple) and i and i[0] in ("net", "pinfunction", "pintype"))) for p in br.kids(fp, "pad")),
                    "fields": tuple(sorted((p[1], p[2]) for p in br.kids(fp, "property"))),
                    "the rest": Counter(bare(i) for i in fp[2:] if isinstance(i, list) and i[0] not in ("pad", "at", "layer", "property", "uuid", "path"))}
    return out


def diff(old: Path, new: Path) -> list[str]:
    a, b = (br.sexpr(p.read_text()) for p in (old, new))
    out = []
    pa, pb = parts(a), parts(b)
    out += [f"part {r}: gone ({pa[r]['footprint']})" for r in sorted(set(pa) - set(pb))]
    out += [f"part {r}: new, {pb[r]['footprint']} at {' '.join(pb[r]['place'])}" for r in sorted(set(pb) - set(pa))]
    for r in sorted(set(pa) & set(pb)):
        for k in pa[r]:
            if pa[r][k] != pb[r][k]:
                if k in ("footprint", "place"):
                    out.append(f"part {r}: {k} {pa[r][k]} -> {pb[r][k]}")
                elif k in ("pads' nets", "fields"):
                    out.append(f"part {r}: {k} {sorted(set(pa[r][k]) - set(pb[r][k]))} -> {sorted(set(pb[r][k]) - set(pa[r][k]))}")
                else:
                    out.append(f"part {r}: {k} differ")
    ta, tb = ({t: defaultdict(Counter) for t in TRACKS} for _ in "ab")
    for tree, t in ((a, ta), (b, tb)):
        for kind in TRACKS:
            for s in br.kids(tree, kind):
                t[kind][_net(s)][bare(s)] += 1
    for n in sorted({n for t in (ta, tb) for k in TRACKS for n in t[k]}):
        words = []
        for kind in TRACKS:
            gone, came = ta[kind][n] - tb[kind][n], tb[kind][n] - ta[kind][n]
            for word, c in (("gone", gone), ("new", came)):
                if c:
                    size = f", {sum(_length(s) * k for s, k in c.items()):.1f} mm" if kind == "segment" else ""
                    words.append(f"{c.total()} {kind}s {word}{size}")
        if words:
            out.append(f"net {n}: " + "; ".join(words))
    for n in sorted({_net(z) for t in (a, b) for z in br.kids(t, "zone")}):
        za, zb = (Counter(bare(z) for z in br.kids(t, "zone") if _net(z) == n) for t in (a, b))
        if za != zb:
            out.append(f"zones of {n or 'no net'}: {(za - zb).total()} outlines gone, {(zb - za).total()} new")
    skip = {*TRACKS, "footprint", "zone", "net"}
    ra, rb_ = (Counter(bare(i) for i in t[1:] if isinstance(i, list) and i[0] not in skip) for t in (a, b))
    for word, c in (("gone", ra - rb_), ("new", rb_ - ra)):
        out += [f"other, {word}: {str(i)[:200]}" for i in c]
    out += copper(br.read(old), br.read(new))
    return out


def copper(a: br.Board, b: br.Board) -> list[str]:
    """Where each layer's copper differs, zone fills included: area gained and lost, and the box round each place."""
    if a.copper != b.copper:
        return [f"layers {a.copper} -> {b.copper}"]
    g, out = rb.grid(a), []
    for layer in a.copper:
        was, now = g.raster(a.shapes[layer]), g.raster(b.shapes[layer])
        d = ndimage.binary_opening(was ^ now)
        if not d.any():
            continue
        lab, _ = ndimage.label(ndimage.binary_dilation(d, iterations=20))
        boxes = [f"({g.x0 + s[1].start * g.res:.0f}..{g.x0 + s[1].stop * g.res:.0f}, {-(g.y0 + s[0].stop * g.res):.0f}..{-(g.y0 + s[0].start * g.res):.0f})"
                 for s in ndimage.find_objects(lab)]
        out.append(f"copper {layer}: +{(d & now).sum() * g.res ** 2:.1f} -{(d & was).sum() * g.res ** 2:.1f} mm2, in x, y of the board: {' '.join(boxes)}")
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("old", type=Path)
    ap.add_argument("new", type=Path)
    a = ap.parse_args(argv)
    got = diff(a.old, a.new)
    print("\n".join(got) or "no difference")
    return int(bool(got))


if __name__ == "__main__":
    sys.exit(main())
