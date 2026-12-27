"""Check E of the lab's board protocol: voltage drop and heat, on the copper of the fabrication files.

    python3 hardware/gen/power_mesh.py hub amb air

Reads the uploaded zip with `fab_read`, takes each supply net's copper and its return from it, puts on the loads of
hardware/power_limits.toml and solves them with `copper_mesh`. For every rail: the voltage at each load's pins, the return's
rise included; every neck and via warmer than the file's `neck_report_c`; every pad of a fused rail shorted, against the
fuse's opening times; then each hot part's temperature. Exit code 1 when a declared limit is passed.

How warm copper gets: a place that carries K amperes per mm on a net of I amperes is taken for an endless track I / K wide,
by IPC-2221's fit (0.048 outside, 0.024 inside, UNVERIFIED against the standard itself). Copper near it is cooler, so this is
an upper bound. In a fault it is the least of that and Onderdonk's figure with no heat lost.
"""

from __future__ import annotations

import argparse
import math
import sys
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from scipy import ndimage, sparse
from scipy.sparse import linalg

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import board_read as br  # noqa: E402
import copper_mesh as cm  # noqa: E402
import fab_read as fr  # noqa: E402
import read_back as rb  # noqa: E402

LIMITS = HERE.parent / "power_limits.toml"
MIL2 = 0.0254 ** 2  # mm2 in a square mil
CONVECTION = 8.0  # W/(m2 K) from each face, still air and radiation together [call]
FR4 = 0.3  # W/(m K)


@dataclass
class Result:
    lines: list[str] = field(default_factory=list)
    faults: list[str] = field(default_factory=list)
    drops: list[dict] = field(default_factory=list)
    necks: list[dict] = field(default_factory=list)
    shorts: list[dict] = field(default_factory=list)
    parts: list[dict] = field(default_factory=list)


def ipc_rise(amps: float, mm2: float, inner: bool) -> float:
    """IPC-2221: I = k dT^0.44 A^0.725."""
    if amps <= 0:
        return 0.0
    return (amps / ((0.024 if inner else 0.048) * (mm2 / MIL2) ** 0.725)) ** (1 / 0.44)


def onderdonk_rise(amps: float, mm2: float, seconds: float, start: float) -> float:
    """Copper that loses no heat: 33 t (I / A)^2 = log10(dT / (234 + T) + 1), A in circular mils."""
    e = 33 * seconds * (amps / (mm2 / MIL2 * 4 / math.pi)) ** 2
    return math.inf if e > 3 else (234 + start) * (10 ** e - 1)


class Copper:
    """A board's copper by net, from its fabrication files."""

    def __init__(self, name: str, files: dict[str, str] | None = None, limits: dict | None = None):
        hw = HERE.parent
        self.name = name
        self.limits = limits or tomllib.loads(LIMITS.read_text())
        self.board = br.read(hw / name / f"{name}.kicad_pcb")
        files = files or rb.unzip((hw / name / "fab" / f"{name}-gerber.zip").read_bytes())
        gerbers = rb._gerbers(files)
        order = rb._copper(gerbers)
        self.layers = [gerbers[order[i]].shapes for i in sorted(order)]
        self.holes = [h for n, t in files.items() if n.endswith(".drl") for h in fr.drill(t) if h.plated]
        c, n = self.limits["copper"], len(self.layers)
        um = [c["outer_um"] if i in (0, n - 1) else c["inner_um"] for i in range(n)]
        # the middle of each layer, from parts.md's stack-up
        z = {6: [0.0, 0.1545, 0.6195, 0.8295, 1.2945, 1.449], 4: [0.0, 0.235, 1.335, 1.57], 2: [0.0, 1.565]}[n]
        rho = c["rho_20"] * (1 + c["alpha"] * (c["hot_c"] - 20))
        self.stack = cm.Stack(um, z, c["barrel_um"], rho)
        self.grid = rb.grid(self.board)
        imgs = [self.grid.raster(s) for s in self.layers]
        labels, root = rb.connect(imgs, self.holes, self.grid)
        self.pieces = [root[lab] for lab in labels]
        self.piece_of = [[self._piece(i, s) for s in layer] for i, layer in enumerate(self.layers)]
        self.pads = {}
        for p in self.board.pads:
            if p.pin and p.poly is not None:
                self.pads.setdefault(f"{p.ref}.{p.pin}", []).append(p)

    def _piece(self, i: int, s: fr.Shape) -> int:
        w = self.grid.window(s.poly)
        if w is None or not w[2].any():
            return 0
        k = self.pieces[i][w[0], w[1]][w[2]]
        k = k[k > 0]
        return int(k[0]) if len(k) else 0

    def net_of(self, pin: str) -> str | None:
        return self.pads[pin][0].net

    def piece_at(self, pin: str) -> int:
        p = self.pads[pin][0]
        return int(self.pieces[self.board.copper.index(p.layers[0])][self.grid.cell(p.x, p.y)])

    def mesh(self, pin: str, h: float | None = None) -> cm.Mesh:
        """The whole piece of copper `pin` sits on."""
        want = self.piece_at(pin)
        shapes = [[s for s, k in zip(layer, ks) if k == want or not s.dark] for layer, ks in zip(self.layers, self.piece_of)]
        holes = [o for o in self.holes if any(int(p[self.grid.cell(o.x + o.d / 2 + 0.05, o.y)]) == want for p in self.pieces)]
        if h is None:
            pts = np.vstack([s.poly for layer in shapes for s in layer])
            h = 0.05 if np.prod(np.ptp(pts, axis=0)) < 1500 else 0.1
        return cm.Mesh(shapes, holes, self.stack, h)

    def nodes(self, mesh: cm.Mesh, pin: str) -> list[np.ndarray]:
        out = []
        for p in self.pads[pin]:
            on = [self.board.copper.index(c) for c in p.layers]
            out.append(mesh.pad(p.poly, on, (p.x, p.y) if p.drill and p.plated else None))
        return out

    def put(self, mesh: cm.Mesh, b: np.ndarray, pins: list[str], amps: float) -> None:
        sets = [k for pin in pins for k in self.nodes(mesh, pin)]
        area = np.array([len(k) for k in sets], float)
        for k, a in zip(sets, area / area.sum()):
            np.add.at(b, k, amps * a / len(k))

    def volts(self, mesh: cm.Mesh, v: np.ndarray, pin: str) -> list[float]:
        return [float(v[k].mean()) for k in self.nodes(mesh, pin)]


def necks(cu: Copper, mesh: cm.Mesh, v: np.ndarray, amps: float, what: str, floor: float) -> tuple[list[dict], float]:
    """Places warmer than `floor` above the board, one for each spot; and the warmest of all."""
    out, top = [], 0.0
    sheet = mesh.sheet(v)
    n = mesh.nl
    in_hole = np.zeros(mesh.shape, bool)
    for hole in mesh.holes:
        w = mesh.grid.window(fr.circle(hole.x, hole.y, hole.d / 2 + mesh.h))
        if w:
            in_hole[:, w[0], w[1]] |= w[2]
    for i in range(n):
        k = np.where(mesh.used[i], sheet[i], 0)
        even = ndimage.uniform_filter(k, 3) / np.maximum(ndimage.uniform_filter(mesh.used[i].astype(np.float32), 3), 1e-6)
        k = np.where(mesh.used[i] & ~in_hole[i], even, 0)
        thick = mesh.stack.um[i] * 1e-3
        inner = 0 < i < n - 1
        ka = amps * 1.0
        peak = float(k.max())
        if peak <= 0:
            continue
        rise = lambda kk: ipc_rise(ka, ka / kk * thick, inner)  # noqa: E731
        top = max(top, rise(peak))
        # the sheet current at which the rise is `floor`
        lo, hi = 1e-6, max(peak, 1e-5)
        if rise(hi) <= floor:
            continue
        for _ in range(60):
            mid = (lo + hi) / 2
            lo, hi = (lo, mid) if rise(mid) > floor else (mid, hi)
        lab, m = ndimage.label(ndimage.binary_dilation(k > hi, iterations=max(1, round(0.5 / mesh.h))))
        for j in range(1, m + 1):
            r, c = np.unravel_index(np.argmax(np.where(lab == j, k, 0)), k.shape) if m < 40 else ndimage.maximum_position(k, lab, j)
            kk = float(k[r, c])
            out.append({"net": what, "layer": cu.board.copper[i], "x": mesh.grid.x0 + (c + .5) * mesh.h, "y": mesh.grid.y0 + (r + .5) * mesh.h,
                        "a_mm": kk, "width": amps / kk, "rise": rise(kk), "amps": amps, "second": laminate_rise(cu, i, kk, amps / kk)})
    for hole, i in zip(mesh.holes, mesh.barrel_currents(v)):
        t = mesh.stack.barrel_um * 1e-3
        r = ipc_rise(float(i), math.pi * (hole.d + t) * t, True)
        top = max(top, r)
        if r > floor:
            out.append({"net": what, "layer": "hole", "x": hole.x, "y": hole.y, "a_mm": 0.0, "width": hole.d, "rise": r, "amps": float(i)})
    return out, top


def laminate_rise(cu: Copper, layer: int, sheet: float, width: float) -> float:
    """A second estimate, for information: a track's own heat through the laminate to the nearest layer (taken as a plane), degC.

    No limit is judged by it. Heat along the track, to the air and to the far plane is left out; the plane's own rise too."""
    z = cu.stack.z
    gap = min(abs(z[layer] - z[j]) for j in range(len(z)) if j != layer)
    ohm = cu.stack.rho / (cu.stack.um[layer] * 1e-3)
    return sheet ** 2 * ohm * width * gap / (FR4 * 1e-3 * (width + 2 * gap))


def returned(rails: dict, takes: set, name: str) -> float:
    """The current, mA, that comes back to the source of `name`."""
    total = 0.0
    for x in rails[name]["loads"]:
        if x["gnd"]:
            total += x["ma"]
        elif x.get("from") and x["from"] not in takes:
            total += returned(rails, takes, x["from"])
    return total


def ground(cu: Copper, spec: dict, one: int = 0) -> tuple[cm.Mesh, np.ndarray, float]:
    """The return's mesh and voltages, and its greatest current; `one` picks the pin of a take that uses one alone."""
    rails, takes = spec["rail"], spec["return"]["take"]
    mesh = cu.mesh(takes[0]["pins"][0])
    b = np.zeros(mesh.n)
    for r in rails.values():
        for x in r["loads"]:
            if x["gnd"]:
                cu.put(mesh, b, x["gnd"], x["ma"] / 1000)
    names, most = {t["rail"] for t in takes}, 0.0
    for t in takes:
        back = returned(rails, names, t["rail"]) / 1000
        most = max(most, back)
        cu.put(mesh, b, [t["pins"][one]] if t.get("one") else t["pins"], -back)
    return mesh, mesh.solve(b), most


def drops(cu: Copper, spec: dict, res: Result, gnd: list[tuple]) -> None:
    lim = cu.limits["limits"]
    for name, r in spec["rail"].items():
        mesh = cu.mesh(r["source"][0])
        b, total = np.zeros(mesh.n), 0.0
        for x in r["loads"]:
            cu.put(mesh, b, x["pins"], -x["ma"] / 1000)
            total += x["ma"] / 1000
        cu.put(mesh, b, r["source"], total)
        v = mesh.solve(b)
        most = max(abs(total), max(abs(x["ma"]) for x in r["loads"]) / 1000)
        spots, top = necks(cu, mesh, v, most, name, lim["neck_report_c"])
        res.necks += spots
        if top > lim["rise_c"]:
            res.faults.append(f"{name}: copper {top:.0f} degC over the board, limit {lim['rise_c']:g}")
        src = np.mean([u for p in r["source"] for u in cu.volts(mesh, v, p)])
        ref = return_pin(cu, spec, name)
        if gnd and ref is None and any(x["gnd"] for x in r["loads"]):
            res.faults.append(f"{name}: no return pin found for its source, so its loads' way back is not counted")
        for x in r["loads"]:
            fall = max(((src - u) * (1 if total > 0 else -1), p) for p in x["pins"] for u in cu.volts(mesh, v, p))
            rise = 0.0
            if x["gnd"] and ref:
                rise = max(abs(max(cu.volts(gm, gv, p), key=abs) - np.mean(cu.volts(gm, gv, ref))) for gm, gv, _ in gnd for p in x["gnd"])
            loss = (fall[0] + rise) * 1000
            row = {"rail": name, "pin": fall[1], "ma": x["ma"], "fall": fall[0] * 1000, "rise": rise * 1000, "why": x["why"].split(":")[0]}
            if x.get("need") and r.get("v"):
                at = abs(r["v"]) - loss / 1000
                row |= {"at": at, "need": abs(x["need"]), "margin": (at - abs(x["need"])) * 1000}
            else:
                row |= {"margin": lim["analog_drop_mv"] - loss}
            res.drops.append(row)
            if row["margin"] < 0:
                res.faults.append(f"{name} at {fall[1]}: {-row['margin']:.1f} mV past its limit")
        res.lines.append(f"{name}: {total * 1000:.0f} mA, warmest copper {top:.1f} degC over the board, {len(spots)} places listed")


def return_pin(cu: Copper, spec: dict, name: str) -> str | None:
    """The pin that rail `name` is measured against: its source's own ground, or, behind a resistor, that of the rail that feeds it."""
    nets, rails, seen = spec.get("return", {}).get("nets", ["GND", "AGND"]), spec["rail"], set()
    while name and name not in seen:
        seen.add(name)
        if ref := regulator_ground(cu, rails[name]["source"][0], nets):
            return ref
        name = next((n for n, r in rails.items() if any(x.get("from") == name for x in r["loads"])), None)
    return None


def regulator_ground(cu: Copper, source: str, nets: list[str]) -> str | None:
    """A pin of the source's own part on the return (`nets`: a board with two grounds has a pin of each at its plug)."""
    ref = source.split(".")[0]
    return next((k for k, v in cu.pads.items() if k.split(".")[0] == ref and v[0].net in nets), None)


def fault_rise(k: float, amps: float, thick: float, inner: bool, seconds: float, start: float) -> float:
    """`k`: the sheet current for 1 A, per mm; so 1 / k is the width the current has."""
    area = thick / k
    return min(ipc_rise(amps, area, inner), onderdonk_rise(amps, area, seconds, start))


def shorts(cu: Copper, spec: dict, res: Result, only: set[str] | None = None) -> None:
    """Each pad of a rail shorted: the current a fuse or a regulator lets through, for as long as it does."""
    lim, fuse = cu.limits["limits"], cu.limits["fuse"]
    start = lim["air_c"] + lim["rise_c"]
    for name, r in spec["rail"].items():
        if r.get("fused"):
            cases = [(p / 100 * fuse["rating_a"], t) for p, t in fuse["rows"]] + [(fuse["dead_short_a"], fuse["rows"][-1][1])]
        elif r.get("limit_ma"):
            cases = [(r["limit_ma"] / 1000, math.inf)]
        else:
            continue
        mesh = cu.mesh(r["source"][0])
        piece = cu.piece_at(r["source"][0])
        for pin in sorted(cu.pads):
            if only and pin not in only:
                continue
            if pin in r["source"] or cu.net_of(pin) != cu.net_of(r["source"][0]) or cu.piece_at(pin) != piece:
                continue
            b = np.zeros(mesh.n)
            cu.put(mesh, b, r["source"], 1.0)
            cu.put(mesh, b, [pin], -1.0)
            v = mesh.solve(b)
            sheet, n = mesh.sheet(v), mesh.nl
            tight = []
            for i in range(n):
                k = np.where(mesh.used[i], sheet[i], 0)
                k = np.where(mesh.used[i], ndimage.uniform_filter(k, 3) / np.maximum(ndimage.uniform_filter(mesh.used[i].astype(np.float32), 3), 1e-6), 0)
                for p in (*cu.pads[pin], *[q for s in r["source"] for q in cu.pads[s]]):  # solder and the lead thicken a pad
                    w = mesh.grid.window(p.poly)
                    k[w[0], w[1]][w[2]] = 0
                at = np.unravel_index(np.argmax(k), k.shape)
                if k[at] > 0:
                    tight.append((float(k[at]), mesh.stack.um[i] * 1e-3, 0 < i < n - 1, cu.board.copper[i],
                                  mesh.grid.x0 + (at[1] + .5) * mesh.h, mesh.grid.y0 + (at[0] + .5) * mesh.h))
            t = mesh.stack.barrel_um * 1e-3
            for hole, i in zip(mesh.holes, mesh.barrel_currents(v)):
                if i > 0.02:
                    tight.append((float(i) / (math.pi * (hole.d + t)), t, True, "hole", hole.x, hole.y))
            worst = None
            for amps, sec in cases:
                for k, thick, inner, layer, x, y in tight:
                    rise = fault_rise(k, amps, thick, inner, sec, start)
                    top = lim["fault_short_c"] if sec <= 5 else lim["fault_long_c"]
                    over = (start + rise) / top
                    if worst is None or over > worst["over"]:
                        worst = {"rail": name, "pin": pin, "amps": amps, "s": sec, "temp": start + rise, "top": top, "over": over,
                                 "layer": layer, "x": x, "y": y, "width": 1 / k,
                                 "second": start + laminate_rise(cu, cu.board.copper.index(layer), amps * k, 1 / k) if layer != "hole" else None}
            res.shorts.append(worst)
            if worst["over"] > 1:
                res.faults.append(f"{name} shorted at {pin}: copper to {worst['temp']:.0f} degC at {worst['amps']:g} A for {worst['s']:g} s, limit {worst['top']:g}")


def heat(cu: Copper, res: Result, step: float = 1.0) -> None:
    """The board as a plate cooled from both faces, a hot part's heat under its own pads; and the maker's figure for still air."""
    hot = cu.limits["hot"][cu.name]
    if not hot:
        return
    lim = cu.limits["limits"]
    g = cu.grid
    k = round(step / g.res)
    ny, nx = g.ny // k, g.nx // k
    sheet = np.zeros((ny, nx))
    for piece, um in zip(cu.pieces, cu.stack.um):
        part = (piece[:ny * k, :nx * k] > 0).reshape(ny, k, nx, k).mean(axis=(1, 3))
        sheet += part * um * 1e-6 * 390
    xs = [v for o in cu.board.outline for v in (o[0], o[2])]
    ys = [v for o in cu.board.outline for v in (o[1], o[3])]
    cx, cy = g.x0 + (np.arange(nx) + .5) * step, g.y0 + (np.arange(ny) + .5) * step
    inside = np.outer((cy > min(ys)) & (cy < max(ys)), (cx > min(xs)) & (cx < max(xs)))
    sheet = np.where(inside, sheet + FR4 * 1.55e-3, 0)
    ids = np.arange(nx * ny).reshape(ny, nx)
    gx = 2 * sheet[:, :-1] * sheet[:, 1:] / np.maximum(sheet[:, :-1] + sheet[:, 1:], 1e-12)
    gy = 2 * sheet[:-1] * sheet[1:] / np.maximum(sheet[:-1] + sheet[1:], 1e-12)
    a = np.concatenate([ids[:, :-1].ravel(), ids[:-1].ravel()])
    b = np.concatenate([ids[:, 1:].ravel(), ids[1:].ravel()])
    c = np.concatenate([gx.ravel(), gy.ravel()])
    off = sparse.coo_matrix((np.concatenate([-c, -c]), (np.concatenate([a, b]), np.concatenate([b, a]))), (nx * ny,) * 2).tocsr()
    loss = np.where(inside, 2 * CONVECTION * (step * 1e-3) ** 2, 1.0).ravel()
    lu = linalg.splu((off + sparse.diags(loss - np.asarray(off.sum(axis=1)).ravel())).tocsc())
    under, own = {}, {}
    plate = fr.Grid(g.x0, g.y0, g.x0 + nx * step, g.y0 + ny * step, step)
    for h in hot:
        pts = np.vstack([p.poly for p in cu.board.parts[h["ref"]].pads if p.poly is not None])
        r0, c0 = plate.cell(*pts.min(axis=0))
        r1, c1 = plate.cell(*pts.max(axis=0))
        under[h["ref"]] = ids[r0:r1 + 1, c0:c1 + 1].ravel()
        q = np.zeros(nx * ny)
        q[under[h["ref"]]] = h["mw"] / 1000 / len(under[h["ref"]])
        own[h["ref"]] = lu.solve(q)
    all_ = sum(own.values())
    if all_.max() + lim["air_c"] > lim["board_c"]:
        res.faults.append(f"the board reaches {all_.max() + lim['air_c']:.0f} degC, limit {lim['board_c']:g}")
    res.lines.append(f"heat: {sum(h['mw'] for h in hot) / 1000:.2f} W, the board at most {all_.max():.1f} degC over the air")
    for h in hot:
        ref, w = h["ref"], h["mw"] / 1000
        board = lim["air_c"] + float(all_[under[ref]].mean())
        others = float((all_ - own[ref])[under[ref]].mean())
        row = {"ref": ref, "mw": h["mw"], "board": board, "model": board + w * h["jb"], "still": lim["air_c"] + others + w * h["ja"], "max": h["max_c"]}
        res.parts.append(row)
        if row["model"] > h["max_c"]:
            res.faults.append(f"{ref}: {row['model']:.0f} degC on this board's copper, limit {h['max_c']:g}")
        elif row["still"] > h["max_c"]:
            res.faults.append(f"{ref}: {row['still']:.0f} degC by the maker's still-air figure, limit {h['max_c']:g} ({row['model']:.0f} by the board's own copper)")


def lockout(limits: dict, watts: float, copper_ohm: float) -> tuple[float, float]:
    """The least pack that still carries `watts` at the converter's lockout, and the "critical" warning's margin over it, V."""
    p = limits["pack"]
    need = p["lockout_v"] + watts / p["lockout_v"] * (p["loop_ohm"] + copper_ohm)
    return need, p["critical_v"] - need


def path_ohm(cu: Copper, one: str, two: str, seen: str | None = None) -> float:
    """Ohms of copper from pin `one` to `two`; with `seen`, as far as the current's way there is shared."""
    mesh = cu.mesh(one)
    b = np.zeros(mesh.n)
    cu.put(mesh, b, [one], 1.0)
    cu.put(mesh, b, [two], -1.0)
    v = mesh.solve(b)
    return float(np.mean(cu.volts(mesh, v, one)) - np.mean(cu.volts(mesh, v, seen or two)))


def pack(cu: Copper, spec: dict, res: Result, gnd: list[tuple]) -> None:
    """Does "critical" show before the converter stops, with this board's copper in the pack's way?"""
    p = spec["pack"]
    gm, gv, amps = gnd[0]
    back = abs(np.mean(cu.volts(gm, gv, p["sense_gnd"])) - np.mean(cu.volts(gm, gv, p["return"]))) / amps
    for bay, (one, two, on) in p["bays"].items():
        ohm = path_ohm(cu, one, two) + path_ohm(cu, on, p["load"], p["sense"]) + back
        for what, w in p["watts"].items():
            need, margin = lockout(cu.limits, w, ohm)
            res.lines.append(f"pack in {bay}, {what}, {w:g} W: {ohm * 1000:.0f} mohm of copper ({back * 1000:.1f} of it the return); it stops at a pack of {need:.2f} V, \"critical\" {margin * 1000:+.0f} mV before")
            if margin < 0:
                res.faults.append(f"pack in {bay}, {what}: the hub may stop {-margin * 1000:.0f} mV before \"critical\" shows")


def check(name: str, files: dict[str, str] | None = None, limits: dict | None = None, faults: bool = True) -> Result:
    cu, res = Copper(name, files, limits), Result()
    spec = cu.limits[name]
    lim = cu.limits["limits"]
    count = max([len(t["pins"]) for t in spec["return"]["take"] if t.get("one")], default=1)
    gnd = [ground(cu, spec, i) for i in range(count)]
    for i, (gm, gv, most) in enumerate(gnd):
        spots, top = necks(cu, gm, gv, most, "return", lim["neck_report_c"])
        res.necks += spots
        res.lines.append(f"return{f' by pin {i + 1}' if count > 1 else ''}: {most * 1000:.0f} mA, warmest copper {top:.1f} degC over the board")
        if top > lim["rise_c"]:
            res.faults.append(f"return: copper {top:.0f} degC over the board")
    drops(cu, spec, res, gnd)
    if faults:
        shorts(cu, spec, res)
    if "pack" in spec:
        pack(cu, spec, res, gnd)
    heat(cu, res)
    return res


def show(name: str, res: Result) -> None:
    for x in res.lines:
        print(f"{name}: {x}")
    print(f"{name}: at each load, mV lost in copper (supply + return), and the margin")
    for d in sorted(res.drops, key=lambda d: d["margin"]):
        at = f"{d['at']:.3f} V, needs {d['need']:g}" if "at" in d else "50 mV allowed"
        print(f"    {d['rail']:9} {d['pin']:9} {d['ma']:7.1f} mA  {d['fall']:6.2f} + {d['rise']:5.2f}  {at:24} margin {d['margin']:7.1f} mV  {d['why']}")
    print(f"{name}: necks and holes, warmest first")
    for n in sorted(res.necks, key=lambda n: -n["rise"]):
        print(f"    {n['net']:9} {n['layer']:6} ({n['x']:7.2f}, {n['y']:7.2f})  {n['amps']:.3f} A, as {n['width']:.2f} mm: {n['rise']:.1f} degC" + (f"; through the laminate {n['second']:.1f}" if "second" in n else ""))
    print(f"{name}: shorts, worst first")
    for s in sorted(res.shorts, key=lambda s: -s["over"]):
        print(f"    {s['rail']:9} {s['pin']:9} {s['amps']:5.2f} A {s['s']:6g} s  {s['temp']:7.0f} of {s['top']:g} degC at {s['layer']} ({s['x']:.2f}, {s['y']:.2f}), as {s['width']:.2f} mm" + (f"; through the laminate {s['second']:.0f}" if s["second"] is not None else ""))
    for p in res.parts:
        print(f"    {p['ref']:6} {p['mw']:4} mW  board {p['board']:.0f}, part {p['model']:.0f}; by still air {p['still']:.0f}; limit {p['max']:g} degC")
    for f in res.faults:
        print(f"{name}: FAIL {f}")
    print(f"{name}: {'FAIL' if res.faults else 'pass'}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("board", nargs="+")
    a = ap.parse_args(argv)
    bad = False
    for name in a.board:
        res = check(name)
        show(name, res)
        bad |= bool(res.faults)
    return int(bad)


if __name__ == "__main__":
    sys.exit(main())
