"""3D models and pictures of the boards, made from the committed board files, which this script never writes.

    python3 hardware/gen/board_models.py --out DIR [hub amb air standin addon panel ...]   # NAME.glb, NAME.stl, NAME-top.png, NAME-bottom.png
    python3 hardware/gen/board_models.py --list [NAME ...]                     # parts drawn here, and marks without a body

KiCad's own library gives most bodies. A part it has none for gets a plain body: the outline of its footprint's fabrication
drawing, as high as BODIES says and where that comes from. These are for looking at, not for measuring. No maker's own 3D file is
used or needed. The files are kept small enough for GitHub's viewer: shapes of one color are joined, the round copper of tracks, vias and
pads is drawn with fewer corners, and the STL holds the board and its parts without the copper. A part with neither a body nor an entry here stops the script, so that nothing goes missing unseen.

It needs the packages of pyproject.toml's `models` extra: pip install ".[models]"
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HARDWARE = Path(__file__).resolve().parents[1]
NEEDS = ("build123d", "trimesh", "fast_simplification", "PIL", "numpy")  # asked for before the long export, not after it
BOARDS = ("hub", "amb", "air", "standin", "addon", "panel")
# KiCad's own bodies: its variable where that is set (another computer), else the Mac's KiCad.
SHARED = Path(os.environ.get("KICAD10_3DMODEL_DIR", "/Applications/KiCad/KiCad.app/Contents/SharedSupport/3dmodels"))

# Footprint -> (height in mm, color, where the height comes from). UNVERIFIED: taken from the part's name or class.
BODIES = {
    "C_0402_1005Metric_RPiWide": (0.55, "#A58A6A", "an ordinary 0402, UNVERIFIED"),
    "C_Wurth_WCAP-ASNP_6.3x5.5": (5.5, "#B9BEC6", "the footprint's own description, from the data sheet"),
    "DDF0008A": (1.1, "#16202E", "the footprint's own description, from the data sheet"),
    "D_PowerFLAT_5x6": (1.0, "#16202E", "the footprint's own description, from the data sheet"),
    "HFBR_ST": (10.2, "#6F809A", "case_fit.py, Broadcom AV02-0176EN p.10; the barrel is drawn as a block"),
    "HVSSOP-8-1EP_3x3mm_P0.65mm_EP1.57x1.89mm_TIVias": (1.1, "#16202E", "the package class, UNVERIFIED"),
    "Jack_XLR_Neutrik_NC3FAAH2_Horizontal": (25.0, "#16202E", "case_fit.py, Neutrik ST-NC3FAAH2 index B; drawn as a block"),
    "L_Abracon_AOTA-B201610": (1.0, "#55606F", "the part's name, 2.0 x 1.6 x 1.0, UNVERIFIED"),
    "L_Bourns_SRP3212A": (1.2, "#55606F", "the part's name, UNVERIFIED"),
    "L_TDK_B82462G4": (3.0, "#55606F", "the footprint's own description, from the data sheet"),
    "QFN-60-1EP_7x7mm_P0.4mm_EP3.4x3.4mm_RP2350Vias": (0.9, "#16202E", "the package class, UNVERIFIED"),
    "RPW0010A": (1.0, "#16202E", "the footprint's own description, from the data sheet"),
    "Texas_RPU0010A_VQFN-HR-10_2x2mm_P0.5mm": (1.0, "#16202E", "the package class, UNVERIFIED"),
    "VQFN-24-1EP_4x4mm_P0.5mm_EP2.45x2.45mm_PasteOffVias": (1.0, "#16202E", "the package class, UNVERIFIED"),
    "DTS0008A": (0.6, "#16202E", "the package class, UNVERIFIED"),
    "RUG0010A": (0.4, "#16202E", "the package class, UNVERIFIED"),
    "DEF0008A": (0.8, "#16202E", "the package class, UNVERIFIED"),
}
# KiCad's own body under another name than the footprint asks for.
RENAMED = {"RJ45_Amphenol_RJHSE5380": "Connector_RJ.3dshapes/RJ45_Amphenol_RJHSE538X.step"}
FACES = 300_000  # triangles in a colored model: about 7 MB
# Marks in the copper, not parts.
MARKS = re.compile(r"^(Fiducial|MountingHole|NetTie|TestPoint|[HM]$)")  # H and M: the panel's screw holes


def blocks(text: str) -> list[tuple[int, int]]:
    """Where each footprint's block begins and ends in the board's text."""
    at = [m.start() + 1 for m in re.finditer(r"\n\t\(footprint ", text)]
    return [(a, text.index("\n\t)", a) + 3) for a in at]


def has_body(block: str) -> bool:
    return any((SHARED / re.sub(r"^\$\{[^}]+\}/", "", m)).with_suffix(".step").exists() for m in re.findall(r'\(model "([^"]+)"', block))


def outline(block: str) -> tuple[float, float, float, float]:
    """The box round the footprint's fabrication drawing, or failing that its courtyard, in its own frame."""
    for layer in ("F.Fab", "F.CrtYd"):
        xs, ys = [], []
        for m in re.finditer(r"\n\t\t\(fp_(?:line|rect|poly|circle|arc)\n.*?\n\t\t\)", block, re.S):
            if f'(layer "{layer}")' not in m[0]:
                continue
            for x, y in re.findall(r"\((?:start|end|mid|xy) (-?[\d.]+) (-?[\d.]+)\)", m[0]):
                xs.append(float(x))
                ys.append(float(y))
        if xs:
            return min(xs), min(ys), max(xs), max(ys)
    raise ValueError("a footprint without an outline")


def dressed(text: str, work: Path) -> tuple[str, dict[str, list[str]], dict[str, list[str]]]:
    """The board's text with a body for every part; the parts drawn here by footprint, and the marks without one."""
    drawn: dict[str, list[str]] = {}
    marks: dict[str, list[str]] = {}
    for a, b in reversed(blocks(text)):
        block = text[a:b]
        name = re.match(r'\t\(footprint "([^"]+)"', block)[1].split(":")[-1]
        ref = re.search(r'"Reference" "([^"]+)"', block)[1]
        if MARKS.match(name):
            marks.setdefault(name, []).append(ref)
            continue
        if has_body(block):
            continue
        if name in RENAMED:
            path = SHARED / RENAMED[name]
            assert path.exists(), path
            text = text[:a] + re.sub(r'\(model "[^"]+"', f'(model "{path}"', block) + text[b:]
            continue
        if name not in BODIES:
            raise SystemExit(f"{ref}: no 3D body for {name}; add it to BODIES with its height's source")
        drawn.setdefault(name, []).append(ref)
        block = re.sub(r'\n\t\t\(model ".*?\n\t\t\)', "", block, flags=re.S)
        model = f'\n\t\t(model "{body(name, block, work)}"\n\t\t\t(offset (xyz 0 0 0))\n\t\t\t(scale (xyz 1 1 1))\n\t\t\t(rotate (xyz 0 0 0))\n\t\t)'
        text = text[:a] + block[:-3] + model + "\n\t)" + text[b:]
    return text, drawn, marks


def body(name: str, block: str, work: Path) -> Path:
    from build123d import Align, Box, Color, Pos, export_step

    path = work / f"{name}.step"
    if not path.exists():
        x0, y0, x1, y1 = outline(block)
        h, color, _ = BODIES[name]
        solid = Pos((x0 + x1) / 2, -(y0 + y1) / 2, 0) * Box(x1 - x0, y1 - y0, h, align=(Align.CENTER, Align.CENTER, Align.MIN))
        solid.color = Color(color)
        export_step(solid, str(path))
    return path


def kicad(*args: str) -> None:
    run = subprocess.run(["kicad-cli", *args], capture_output=True, text=True)
    if run.returncode or "File not found" in run.stdout + run.stderr:
        raise SystemExit(f"kicad-cli {' '.join(args[:3])}: {(run.stdout + run.stderr)[-800:]}")


def frame(text: str, side: str, size: list[str], work: Path) -> dict:
    """Where the bare board lies in a picture of this size and zoom (pixels), and its size in mm: for the labels."""
    from PIL import Image

    bare = work / "bare.kicad_pcb"
    bare.write_text(re.sub(r'\n\t\t\(model ".*?\n\t\t\)', "", text, flags=re.S), encoding="utf-8")
    kicad("pcb", "render", "--side", side, *size, "--quality", "basic", "--background", "transparent", "-o", str(work / "bare.png"), str(bare))
    box = Image.open(work / "bare.png").convert("RGBA").getchannel("A").point(lambda v: 255 * (v > 128)).getbbox()
    edge = [(float(x), float(y)) for m in re.finditer(r"\n\t\(gr_(?:line|rect|poly)\b.*?\n?\t?\)(?=\n\t\(|\n\))", text, re.S) if "Edge.Cuts" in m[0]
            for x, y in re.findall(r"\((?:start|end|xy) (-?[\d.]+) (-?[\d.]+)\)", m[0])]
    return {"board": box, "mm": [max(v) - min(v) for v in zip(*edge)]}


def slim(glb: Path, stl: Path, name: str) -> None:
    """Joins the shapes of one color in `glb`, thins the copper until the file has at most FACES triangles, and writes the board's body and
    its parts as `stl`, in mm with the parts upward."""
    import fast_simplification
    import numpy as np
    import trimesh

    scene = trimesh.load(glb)
    groups: dict[tuple, list] = {}
    for node in scene.graph.nodes_geometry:
        place, g = scene.graph[node]
        mesh = scene.geometry[g]
        kind = g.split("_")[1] if g.startswith(f"{name}_") else "part"
        color = tuple(int(c) for c in mesh.visual.material.main_color)
        groups.setdefault((kind in ("copper", "via", "pad"), kind in ("PCB", "part"), color), []).append((trimesh.transform_points(mesh.vertices, place), mesh.faces))
    joined = {}
    for key, shapes in groups.items():
        steps = np.cumsum([0, *(len(v) for v, _ in shapes[:-1])])
        mesh = trimesh.Trimesh(np.vstack([v for v, _ in shapes]), np.vstack([f + n for (_, f), n in zip(shapes, steps)]), process=False)
        mesh.merge_vertices(merge_norm=True, merge_tex=True)
        joined[key] = mesh
    copper = sum(len(m.faces) for (c, _, _), m in joined.items() if c)
    spare = max(FACES - sum(len(m.faces) for (c, _, _), m in joined.items() if not c), FACES // 4)
    small = trimesh.Scene()
    for i, (key, mesh) in enumerate(joined.items()):
        if key[0] and copper > spare:
            mesh = trimesh.Trimesh(*fast_simplification.simplify(mesh.vertices.astype("f4"), mesh.faces, 1 - spare / copper), process=False)
        r, g, b, alpha = key[2]
        mesh.visual = trimesh.visual.TextureVisuals(material=trimesh.visual.material.PBRMaterial(
            baseColorFactor=key[2], metallicFactor=0.0, roughnessFactor=0.6, doubleSided=True, alphaMode="BLEND" if alpha < 255 else "OPAQUE"))
        small.add_geometry(mesh, geom_name=f"{name}-{i}")
    small.export(glb)
    solid = trimesh.util.concatenate([trimesh.Trimesh(m.vertices, m.faces, process=False) for (_, keep, _), m in joined.items() if keep])
    solid.vertices = np.column_stack([solid.vertices[:, 0], -solid.vertices[:, 2], solid.vertices[:, 1]]) * 1000  # from y up and meters
    solid.export(stl)


def make(name: str, out: Path, quality: str = "high", pictures: bool = True) -> None:
    source = HARDWARE / name / f"{name}.kicad_pcb"
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        text, _, _ = dressed(source.read_text(encoding="utf-8"), work)
        pcb = work / f"{name}.kicad_pcb"
        pcb.write_text(text, encoding="utf-8")
        shared = ["-f", "--subst-models", "--user-origin", "0x0mm"]
        kicad("pcb", "export", "glb", *shared, "--include-tracks", "--include-pads", "--include-soldermask", "--include-silkscreen",
              "-o", str(out / f"{name}.glb"), str(pcb))
        slim(out / f"{name}.glb", out / f"{name}.stl", name)
        for side in ("top", "bottom") if pictures else ():
            size = ["-w", "2400", "--height", "1400", "--zoom", "0.82"]
            x0, y0, x1, y1 = frame(text, side, size, work)["board"]
            size[-1] = f"{0.82 * min(2200 / (x1 - x0), 1200 / (y1 - y0)):.3f}"  # the board fills the picture, whatever its shape
            kicad("pcb", "render", "--side", side, *size, "--quality", quality, "--background", "transparent", "-o", str(out / f"{name}-{side}.png"), str(pcb))
            (out / f"{name}-{side}.json").write_text(json.dumps(frame(text, side, size, work)))


def listing(name: str) -> str:
    with tempfile.TemporaryDirectory() as tmp:
        _, drawn, marks = dressed((HARDWARE / name / f"{name}.kicad_pcb").read_text(encoding="utf-8"), Path(tmp))
    rows = [f"{name}: {sum(map(len, drawn.values()))} parts drawn as plain bodies"]
    rows += [f"  {', '.join(sorted(refs))}: {fp}, {BODIES[fp][0]} mm high ({BODIES[fp][2]})" for fp, refs in sorted(drawn.items())]
    rows.append("  no body, as they are marks in the copper: " + ", ".join(f"{len(r)} x {fp}" for fp, r in sorted(marks.items())))
    return "\n".join(rows)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("boards", nargs="*", default=list(BOARDS))
    ap.add_argument("--out", type=Path)
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--draft", action="store_true", help="quick pictures, while a board still changes")
    ap.add_argument("--models-only", action="store_true", help="no pictures")
    a = ap.parse_args(argv)
    if a.list:
        print("\n".join(listing(n) for n in a.boards))
        return 0
    if a.out is None:
        ap.error("--out or --list")
    if missing := [n for n in NEEDS if importlib.util.find_spec(n) is None]:
        ap.error(f"this Python lacks {', '.join(missing)}: pip install \".[models]\"")
    a.out.mkdir(parents=True, exist_ok=True)
    for name in a.boards:
        make(name, a.out, "basic" if a.draft else "high", not a.models_only)
        print(f"wrote {name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
