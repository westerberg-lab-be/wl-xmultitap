"""Label the boards' pictures: docs/media/NAME-top.webp and NAME-bottom.webp.

    python3 hardware/gen/board_models.py --out DIR NAME ...      # the pictures without labels, and where the board lies in them
    python3 docs/figures/gen_pictures.py DIR NAME ...

A label names a part by its reference; its place is read from the board file, so it cannot point at the wrong part. Labels stand in one
row above and one below the board, in the parts' order from left to right, or beside the boards in BESIDE, each at its part's height,
so no two lines cross; one that doesn't fit stops the script, and so do two lines that would run into each other.
Needs Pillow, rsvg-convert, fontTools and a checkout of wl-style beside this repository.
"""
from __future__ import annotations

import base64
import io
import json
import math
import re
import subprocess
import sys
from pathlib import Path

from lab_svg import INK, MEDIA, QUIET, Svg, text_width
from PIL import Image

HARDWARE = Path(__file__).resolve().parents[2] / "hardware"
W, MARGIN, SIZE, SUB = 1600, 40, 19, 15
TITLES = {"hub": "The hub's main board", "addon": "The add-on board", "panel": "The front panel", "amb": "The ambient sensor's board",
          "air": "The air sensor's board", "standin": "The bench stand-in"}
# Reference -> (name, second line). The panel has none: its names are printed on it.
LABELS = {
    ("hub", "top"): {
        "J701": ("Microphone 1", "XLR"), "J702": ("Microphone 2", "XLR"), "J801": ("Tilt", "BNC"), "J803": ("Joystick", "X and Y, BNC"),
        "J805": ("Photodiodes", "two BNC"), "J901": ("Lever, button", "cable to the panel"), "J1001": ("Light sensor", "cable to the panel"),
        "U401": ("Clock in", "fiber"), "U402": ("Data out", "fiber"), "U504": ("Light events", "two fibers"),
        "U704": ("Microphone amplifiers", "THAT1512"), "U301": ("Converter", "8 inputs at once"),
        "J601": ("Add-on board", "ribbon cable"), "U201": ("Processor", "RP2354A"), "J202": ("USB", "firmware only"),
        "U103": ("Power supply", "5 V"), "J101": ("Two packs", "14.4 V each")},
    ("addon", "top"): {
        "J108": ("Pulse clip", "version A, not fitted"), "J109": ("Clip module", "not fitted"), "J106": ("Breath probe", "thermocouple"),
        "J102": ("Lever force", ""), "J103": ("Breath pressure", ""), "J104": ("Chair cells", "1 and 2"), "J105": ("Chair cells", "3 and 4"),
        "J107": ("Trial inputs", ""), "J101": ("To the hub", "ribbon cable"), "U113": ("Probe amplifier", "INA188"), "U110": ("Cell amplifiers", "four INA188"),
        "U104": ("Converter 1", "ADS8332"), "U105": ("Converter 2", "ADS8332")},
    ("amb", "top"): {
        "J101": ("Cable to the hub", ""), "J102": ("Air sensor", ""), "J103": ("Door switch", ""), "J104": ("Spare switch", ""),
        "J105": ("Spare bus", "I2C"), "U103": ("Light sensor", "OPT4001")},
    ("air", "top"): {"J101": ("To the ambient board", ""), "U101": ("Air sensor", "HDC3120")},
    ("standin", "top"): {"U102": ("Clock out", "fiber"), "U103": ("Data in", "fiber"), "U105": ("Light events", "two fibers"), "U101": ("Raspberry Pi", "Pico 2")},
}

BESIDE = ("amb", "air")  # small boards with their plugs above each other


def places(name: str) -> dict[str, tuple[float, float]]:
    """The middle of each part's pads, mm from the board's top left corner."""
    text = (HARDWARE / name / f"{name}.kicad_pcb").read_text(encoding="utf-8")
    out = {}
    for block in re.findall(r"\n\t\(footprint .*?\n\t\)", text, re.S):
        ref = re.search(r'"Reference" "([^"]*)"', block)[1]
        x, y, turn = (float(v or 0) for v in re.search(r"\n\t\t\(at (\S+) ([^\s)]+)(?: ([^\s)]+))?\)", block).groups())
        pads = [(float(a), float(b)) for a, b in re.findall(r"\n\t\t\(pad .*?\n\t\t\t\(at (\S+) ([^\s)]+)", block, re.S)]
        if pads:
            u, v = (sum(c) / len(pads) for c in zip(*pads))
            c, z = math.cos(math.radians(turn)), math.sin(math.radians(turn))
            out[ref] = (x + u * c + v * z, y - u * z + v * c)
    return out


def spread(items: list[dict], what: str) -> None:
    """Moves a row's labels apart, keeping their order, each as near its part as the others let it."""
    gap = 22
    need = sum(i["w"] for i in items) + gap * (len(items) - 1)
    if need > W - 2 * MARGIN:
        raise SystemExit(f"{what}: the labels need {need:.0f} of {W - 2 * MARGIN}")
    left = MARGIN
    for i in items:
        i["lx"] = max(left, i["px"] - i["w"] / 2)
        left = i["lx"] + i["w"] + gap
    right = W - MARGIN
    for i in reversed(items):
        i["lx"] = min(i["lx"], right - i["w"])
        right = i["lx"] - gap


def picture(name: str, side: str, folder: Path) -> None:
    img = Image.open(folder / f"{name}-{side}.png").convert("RGBA")
    at = json.loads((folder / f"{name}-{side}.json").read_text())
    x0, y0, x1, y1 = at["board"]  # the board's outline in the picture, pixels
    crop = img.getbbox()
    img = img.crop(crop)
    k = (W - 2 * MARGIN) / img.width
    if img.height * k > 640:
        k = 640 / img.height
    iw, ih = img.width * k, img.height * k
    labeled = bool(LABELS.get((name, side)))
    ox, oy = (W - iw) / 2, 150 if labeled and name not in BESIDE else MARGIN
    H = round(ih + 2 * oy)
    s = Svg(f"{name}-{side}", W, H, f"{TITLES[name]}, {'from above' if side == 'top' else 'from below'}",
            f"{TITLES[name]} with its main parts named. Drawn from the board file; no board has been built.", ground="#FAF8F3")
    buf = io.BytesIO()
    img.resize((round(iw), round(ih)), Image.LANCZOS).save(buf, "PNG")
    s.add(f'<image x="{ox:.1f}" y="{oy}" width="{iw:.1f}" height="{ih:.1f}" xlink:href="data:image/png;base64,{base64.b64encode(buf.getvalue()).decode()}"/>')
    where, (bw, bh) = places(name) if labeled else {}, at["mm"]
    tall = name in BESIDE
    rows: dict[str, list[dict]] = {"top": [], "bottom": []}
    for ref, (title, sub) in LABELS.get((name, side), {}).items():
        x, y = where[ref]
        u = x / bw if side == "top" else 1 - x / bw
        px, py = ox + (x0 + u * (x1 - x0) - crop[0]) * k, oy + (y0 + y / bh * (y1 - y0) - crop[1]) * k
        w = max(text_width(title, SIZE, "semi"), text_width(sub, SUB, "sans") if sub else 0)
        rows["top" if (px < W / 2 - 1 if tall else y < bh / 2) else "bottom"].append({"px": px, "py": py, "w": w, "title": title, "sub": sub})
    for row, items in rows.items():
        along = sorted(i["py" if tall else "px"] for i in items)
        if any(b - a < (44 if tall else 8) for a, b in zip(along, along[1:])):
            raise SystemExit(f"{name}-{side}, {row}: two lines would run into each other")
        if tall:  # here "top" is the left side and "bottom" the right
            for i in items:
                left = row == "top"
                edge = ox - 40 if left else ox + iw + 40
                for color, width in (("#FAF8F3", 5), (INK, 1.6)):
                    s.path(f"M{edge:.1f} {i['py']:.1f} L{i['px']:.1f} {i['py']:.1f}", stroke=color, sw=width)
                s.circle(i["px"], i["py"], 5, INK, "#FAF8F3", 2)
                at_x, side_ = edge + (-10 if left else 10), "end" if left else "start"
                s.text(at_x, i["py"] + (0 if i["sub"] else 6), i["title"], SIZE, "semi", INK, side_)
                if i["sub"]:
                    s.text(at_x, i["py"] + 20, i["sub"], SUB, "sans", QUIET, side_)
            continue
        items.sort(key=lambda i: i["px"])
        spread(items, f"{name}-{side}, {row}")
        base = 48 if row == "top" else oy + ih + 84
        for i in items:
            mid = i["lx"] + i["w"] / 2
            s.text(mid, base, i["title"], SIZE, "semi", INK, "middle")
            if i["sub"]:
                s.text(mid, base + 21, i["sub"], SUB, "sans", QUIET, "middle")
            y_from, y_bend = (base + 32, oy - 14) if row == "top" else (base - 24, oy + ih + 14)
            for color, width in (("#FAF8F3", 5), (INK, 1.6)):
                s.path(f"M{mid:.1f} {y_from:.1f} L{i['px']:.1f} {y_bend:.1f} L{i['px']:.1f} {i['py']:.1f}", stroke=color, sw=width)
            s.circle(i["px"], i["py"], 5, INK, "#FAF8F3", 2)
    tmp = folder / f"{name}-{side}-labels.svg"
    tmp.write_text(s.render())
    png = subprocess.run(["rsvg-convert", "-w", str(W), str(tmp)], capture_output=True, check=True).stdout
    drawn = Image.open(io.BytesIO(png)).convert("RGBA")
    Image.alpha_composite(Image.new("RGBA", drawn.size, "#FAF8F3"), drawn).convert("RGB").save(MEDIA / f"{name}-{side}.webp", quality=88)
    print(f"wrote docs/media/{name}-{side}.webp")


if __name__ == "__main__":
    for n in sys.argv[2:]:
        for sd in ("top", "bottom"):
            picture(n, sd, Path(sys.argv[1]))
