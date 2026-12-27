#!/usr/bin/env python3
"""Check E's second opinion on heat: a board's copper and laminate solved in three dimensions.

    python3 hardware/gen/board_heat.py hub

The IPC-2221 formula in power_mesh.py takes each track as if it lay alone in air. Here every layer is a sheet of 0.2 mm cells
that conduct by how much copper of ANY net they hold; the laminate conducts between the layers and along them, the plated holes
across; both faces lose heat to the air of the case. Heat goes in where it arises: under the hot parts' pads, and in the copper
by the mesh of power_mesh.py. Steady: a short of 50 s is taken as if it lasted for ever, so its figure is an upper one. A short
of a second or less is stepped through time (`burst`), the copper's resistance following its temperature.

What it takes on trust: CONVECTION for both faces and nothing else to carry heat away (no cable, no screw, no case wall); the
copper's resistance at 85 degC; its least thickness. No limit in power_limits.toml is judged by it.
"""

from __future__ import annotations

import argparse
import copy
import math
import sys

import numpy as np
from scipy import sparse

import copper_mesh as cm
import fab_read as fr
import power_mesh as pm

CU = 390.0  # W/(m K)
CELL = 0.2  # mm
CU_HEAT = 3.45e-3  # J/(mm3 K), copper
FR4_HEAT = 1.7e-3  # J/(mm3 K), laminate: about 1.9 g/cm3 and 0.9 J/(g K), general figures, UNVERIFIED for PCBWay's


class Plate(cm.Mesh):
    """The whole board as a heat network; its solver is the copper mesh's."""

    def __init__(self, cu: pm.Copper, h: float = CELL, convection: float = pm.CONVECTION):
        g = cu.grid
        k = round(h / g.res)
        ny, nx = g.ny // k, g.nx // k
        self.h, self.nl = h, len(cu.layers)
        self.alpha, self.hot_c = (cu.limits["copper"][x] for x in ("alpha", "hot_c"))
        self.grid = fr.Grid(g.x0, g.y0, g.x0 + nx * h, g.y0 + ny * h, h)
        self.grid.nx, self.grid.ny = nx, ny
        xs = [v for o in cu.board.outline for v in (o[0], o[2])]
        ys = [v for o in cu.board.outline for v in (o[1], o[3])]
        cx, cy = g.x0 + (np.arange(nx) + .5) * h, g.y0 + (np.arange(ny) + .5) * h
        inside = np.outer((cy > min(ys)) & (cy < max(ys)), (cx > min(xs)) & (cx < max(xs)))
        self.used = np.repeat(inside[None], self.nl, axis=0)
        self.shape = self.used.shape
        self.n = int(self.used.sum())
        self.node = np.full(self.shape, -1, np.int64)
        self.node[self.used] = np.arange(self.n)
        z = cu.stack.z
        a, b, c = [], [], []

        def join(lo, hi, w):
            m = (lo >= 0) & (hi >= 0)
            a.append(lo[m])
            b.append(hi[m])
            c.append(np.broadcast_to(w, lo.shape)[m])

        gap = [z[i + 1] - z[i] for i in range(self.nl - 1)]
        for i, piece in enumerate(cu.pieces):
            f = (piece[:ny * k, :nx * k] > 0).reshape(ny, k, nx, k).mean(axis=(1, 3))
            glass = (sum(gap[max(0, i - 1):i + 1])) / 2 * pm.FR4 * 1e-3
            s = f * cu.stack.um[i] * 1e-3 * CU * 1e-3 + glass  # W/K a square
            join(self.node[i][:, :-1], self.node[i][:, 1:], 2 * s[:, :-1] * s[:, 1:] / (s[:, :-1] + s[:, 1:]))
            join(self.node[i][:-1], self.node[i][1:], 2 * s[:-1] * s[1:] / (s[:-1] + s[1:]))
            if i < self.nl - 1:
                join(self.node[i], self.node[i + 1], np.array(pm.FR4 * 1e-3 * h * h / gap[i]))
        t = cu.stack.barrel_um * 1e-3
        for o in cu.holes:
            r, q = self.grid.cell(o.x, o.y)
            for i in range(self.nl - 1):
                join(self.node[i, r:r + 1, q], self.node[i + 1, r:r + 1, q], np.array(CU * 1e-3 * math.pi * (o.d + t) * t / gap[i]))
        a, b, c = np.concatenate(a), np.concatenate(b), np.concatenate(c)
        off = sparse.coo_matrix((np.concatenate([-c, -c]), (np.concatenate([a, b]), np.concatenate([b, a]))), (self.n,) * 2).tocsr()
        loss = np.zeros(self.n)
        for i in (0, self.nl - 1):
            loss[self.node[i][inside]] += convection * 1e-6 * h * h
        self.loss = loss
        hold = np.zeros(self.n)  # J/K of each cell: its copper and its half of the laminate next to it
        for i, piece in enumerate(cu.pieces):
            f = (piece[:ny * k, :nx * k] > 0).reshape(ny, k, nx, k).mean(axis=(1, 3))[inside]
            hold[self.node[i][inside]] = h * h * (f * cu.stack.um[i] * 1e-3 * CU_HEAT + sum(gap[max(0, i - 1):i + 1]) / 2 * FR4_HEAT)
        self.hold = hold
        self.lap = (off + sparse.diags(loss - np.asarray(off.sum(axis=1)).ravel())).tocsr()
        self._levels = None

    def burst(self, q: np.ndarray, seconds: float, start_c: float, steps: int = 16) -> np.ndarray:
        """The rise after `seconds` of the heat `q`, given for copper at pm's hot temperature; the board at `start_c` before.
        Backward steps, so never unstable, and a little low in the first of them."""
        dt = seconds / steps
        later = copy.copy(self)
        later.lap = (self.lap + sparse.diags(self.hold / dt)).tocsr()
        later._levels = None
        t = np.zeros(self.n)
        at = 1 + self.alpha * (self.hot_c - 20)
        for _ in range(steps):
            now = q * (1 + self.alpha * (start_c + t - 20)) / at
            t = later.relax(now + self.hold / dt * t, tol=1e-6)
        return t

    def under(self, poly: np.ndarray, layer: int) -> np.ndarray:
        w = self.grid.window(poly)
        k = self.node[layer][w[0], w[1]][w[2]]
        return k[k >= 0]


def joule(plate: Plate, mesh: cm.Mesh, v: np.ndarray, inject: np.ndarray) -> np.ndarray:
    """W into each cell of the plate from a current solved on `mesh`; they add up to what the pins lose between them."""
    q = np.zeros(plate.n)
    sheet = mesh.sheet(v)
    for i in range(mesh.nl):
        r, c = np.nonzero(mesh.used[i])
        w = sheet[i][r, c].astype(float) ** 2 * mesh.stack.rho / (mesh.stack.um[i] * 1e-3) * mesh.h ** 2
        x, y = mesh.grid.x0 + (c + .5) * mesh.h, mesh.grid.y0 + (r + .5) * mesh.h
        k = plate.node[i][((y - plate.grid.y0) / plate.h).astype(int), ((x - plate.grid.x0) / plate.h).astype(int)]
        np.add.at(q, k[k >= 0], w[k >= 0])
    barrels = 0.0
    hot = np.zeros(plate.n)
    for n, i, j, g in mesh.barrels:
        w = (v[mesh.via_node[n, i]] - v[mesh.via_node[n, j]]) ** 2 * g
        r, c = plate.grid.cell(mesh.holes[n].x, mesh.holes[n].y)
        for layer in (i, j):
            hot[plate.node[layer, r, c]] += w / 2
        barrels += w
    return q * ((inject @ v - barrels) / q.sum()) + hot


def flow(cu: pm.Copper, source: list[str], sinks: list[tuple[list[str], float]]) -> tuple[cm.Mesh, np.ndarray, np.ndarray]:
    mesh = cu.mesh(source[0])
    b = np.zeros(mesh.n)
    for pins, amps in sinks:
        cu.put(mesh, b, pins, -amps)
    cu.put(mesh, b, source, sum(a for _, a in sinks))
    return mesh, mesh.solve(b), b


def report(cu: pm.Copper, plate: Plate, t: np.ndarray, q: np.ndarray, what: str, air: float) -> float:
    i, r, c = (int(x[0]) for x in np.nonzero(plate.node == int(np.argmax(t))))
    print(f"    {what:58} {q.sum():6.2f} W  hottest {air + t.max():6.1f} degC at {cu.board.copper[i]} "
          f"({plate.grid.x0 + (c + .5) * plate.h:.1f}, {plate.grid.y0 + (r + .5) * plate.h:.1f})", flush=True)
    return float(t.max())


def chip(cu: pm.Copper, plate: Plate, base: np.ndarray, h: dict) -> tuple[float, dict[str, float]]:
    """The junction of one hot part, its heat leaving by the pads that can carry it: each pad joined to the junction by its share
    of the sheet's junction-to-board resistance, by area. `base` holds all the other heat."""
    pads = [(p, plate.under(p.poly, cu.board.copper.index(p.layers[0]))) for p in cu.board.parts[h["ref"]].pads if p.poly is not None]
    pads = [(p, k) for p, k in pads if len(k)]
    n = len(pads)
    rise = np.zeros((n, n))
    for j, (_, k) in enumerate(pads):
        q = np.zeros(plate.n)
        q[k] = 1 / len(k)
        t = plate.relax(q)
        rise[:, j] = [t[i].mean() for _, i in pads]
    size = np.array([len(k) for _, k in pads], float)
    ohm = h["jb"] * size.sum() / size  # each pad's own way to the junction
    own = np.array([base[k].mean() for _, k in pads])
    # tj - q ohm = own + rise q, for every pad; and the heats add up to the part's
    a = np.block([[rise + np.diag(ohm), -np.ones((n, 1))], [np.ones((1, n)), np.zeros((1, 1))]])
    x = np.linalg.solve(a, np.append(-own, h["mw"] / 1000))
    return float(x[-1]), {f"{p.pin} {p.net}": float(w) for (p, _), w in zip(pads, x)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("board")
    ap.add_argument("--convection", type=float, default=pm.CONVECTION)
    ap.add_argument("--cell", type=float, default=CELL)
    ap.add_argument("--skip", nargs="*", default=[], metavar="RAIL", help="leave out the shorts of these rails")
    a = ap.parse_args(argv)
    cu = pm.Copper(a.board)
    spec, air = cu.limits[a.board], cu.limits["limits"]["air_c"]
    plate = Plate(cu, a.cell, a.convection)
    parts = np.zeros(plate.n)
    for h in cu.limits["hot"][a.board]:
        k = np.concatenate([plate.under(p.poly, cu.board.copper.index(p.layers[0])) for p in cu.board.parts[h["ref"]].pads if p.poly is not None])
        parts[k] += h["mw"] / 1000 / len(k)
    print(f"{a.board}: {plate.n} cells of {a.cell} mm, {a.convection:g} W/m2K on both faces, air {air:g} degC")
    base = plate.relax(parts)
    assert abs(plate.loss @ base - parts.sum()) <= 1e-3 * parts.sum(), "the heat that goes in must come out"
    report(cu, plate, base, parts, "the hot parts alone", air)
    for h in cu.limits["hot"][a.board]:
        k = np.concatenate([plate.under(p.poly, cu.board.copper.index(p.layers[0])) for p in cu.board.parts[h["ref"]].pads if p.poly is not None])
        b = air + base[k].mean()
        print(f"      {h['ref']:6} {h['mw']:4} mW: board under it {b:.0f}, the part {b + h['mw'] / 1000 * h['jb']:.0f} of {h['max_c']} degC")
    hot = cu.limits["hot"][a.board]
    for h in [h for h in hot if "cases" in h] or sorted(hot, key=lambda h: h["mw"])[-1:]:  # the parts with cases to compare, or the hottest
        k = np.concatenate([plate.under(p.poly, cu.board.copper.index(p.layers[0])) for p in cu.board.parts[h["ref"]].pads if p.poly is not None])
        q = parts.copy()
        q[k] -= h["mw"] / 1000 / len(k)
        rest = plate.relax(q)
        for what, mw in h.get("cases", {f"{h['mw']} mW": h["mw"]}).items():
            tj, share = chip(cu, plate, rest, h | {"mw": mw})
            one = np.zeros(plate.n)
            for p in cu.board.parts[h["ref"]].pads:
                if p.poly is not None and f"{p.pin} {p.net}" in share:
                    on = plate.under(p.poly, cu.board.copper.index(p.layers[0]))
                    one[on] += share[f"{p.pin} {p.net}"] / len(on)
            print(f"      {h['ref']} at {what}, {mw} mW, its heat leaving by the pads that can carry it: {air + tj:.0f} degC inside; the board's hottest place "
                  f"{air + (rest + plate.relax(one)).max():.0f}", flush=True)
    print("  each rail's own copper, alone: its rise over the board, at the loads of power_limits.toml")
    for name, r in spec["rail"].items():
        most = max(sum(x["ma"] for x in r["loads"]), 0) / 1000
        if most < 0.4:
            continue
        mesh, v, b = flow(cu, r["source"], [(x["pins"], x["ma"] / 1000) for x in r["loads"]])
        q = joule(plate, mesh, v, b)
        report(cu, plate, plate.relax(q), q, f"{name}, {most:.2f} A", 0.0)
    print("  shorts, for ever: their own rise over the board, and with the parts' heat under them")
    for name, pin, amps in spec.get("short_cases", []):
        if name in a.skip:
            continue
        mesh, v, b = flow(cu, spec["rail"][name]["source"], [([pin], amps)])
        q = joule(plate, mesh, v, b)
        t = plate.relax(q)
        report(cu, plate, t, q, f"{name} at {pin}, {amps:g} A, its own rise", 0.0)
        report(cu, plate, base + t, q, f"{name} at {pin}, {amps:g} A, with the parts", air)
    if spec.get("bursts"):
        start = cu.limits["limits"]["air_c"] + cu.limits["limits"]["rise_c"]
        print(f"  short bursts, from a board at {start:g} degC all over: the hottest copper at their end")
    for name, pin, amps, seconds in spec.get("bursts", []):
        if name in a.skip:
            continue
        mesh, v, b = flow(cu, spec["rail"][name]["source"], [([pin], amps)])
        q = joule(plate, mesh, v, b)
        report(cu, plate, plate.burst(q, seconds, start), q, f"{name} at {pin}, {amps:g} A for {seconds:g} s", start)
    for h in spec.get("short_parts", []):
        q = np.zeros(plate.n)
        k = np.concatenate([plate.under(p.poly, cu.board.copper.index(p.layers[0])) for p in cu.board.parts[h["ref"]].pads if p.poly is not None])
        q[k] = h["mw"] / 1000 / len(k)
        t = air + plate.relax(q)[k].mean()
        print(f"    {h['ref']} carrying a short, {h['mw'] / 1000:g} W, nothing else on: board under it {t:.0f}, the part {t + h['mw'] / 1000 * h['jb']:.0f} of {h['max_c']} degC", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
