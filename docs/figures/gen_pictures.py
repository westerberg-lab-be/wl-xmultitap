"""Label the boards' pictures: docs/media/NAME-top.webp and NAME-bottom.webp.

    python3 hardware/gen/board_models.py --out DIR NAME ...      # the pictures without labels, and where the board lies in them
    python3 docs/figures/gen_pictures.py DIR NAME ...

A label names a part by its reference; its place is read from the board file, so it cannot point at the wrong part. Labels stand in one
row above and one below the board, in the parts' order from left to right, so no two lines cross; one that doesn't fit stops the script.
Needs Pillow, rsvg-convert, fontTools and a checkout of wl-style beside this repository.
"""
from __future__ import annotations

import base64
import io
import json
import subprocess
import sys
from pathlib import Path

from lab_svg import INK, MEDIA, QUIET, Svg, text_width
from PIL import Image

HARDWARE = Path(__file__).resolve().parents[2] / "hardware"
W, MARGIN, SIZE, SUB = 1600, 40, 19, 15
TITLES = {"hub": "The hub's main board", "addon": "The add-on board", "panel": "The front panel", "amb": "The ambient sensor's board",
          "air": "The air sensor's board", "standin": "The bench stand-in"}
# Reference -> (name, second line). A point on the panel is (x, y) in mm, from gen_panel.
LABELS = {
    ("hub", "top"): {
        "J701": ("Microphone 1", "XLR"), "J702": ("Microphone 2", "XLR"), "J801": ("Tilt", "BNC"), "J803": ("Joystick", "X and Y, BNC"),
        "J805": ("Photodiodes", "two BNC"), "J901": ("Lever, button", "cable to the panel"), "J1001": ("Light sensor", "cable to the panel"),
        "U401": ("Clock in", "fiber"), "U402": ("Data out", "fiber"), "U504": ("Light events", "two fibers"),
        "U704": ("Microphone amplifiers", "THAT1512"), "U801": ("Input buffers", "OPA2197"), "U301": ("Converter", "8 inputs at once"),
        "J601": ("Add-on board", "ribbon cable"), "U201": ("Processor", "RP2354A"), "J202": ("USB", "firmware only"),
        "U103": ("Power supply", "5 V"), "J101": ("Two packs", "14.4 V each")},
    ("addon", "top"): {
        "J108": ("Pulse clip", "version A, not fitted"), "J109": ("Clip module", "not fitted"), "J106": ("Breath probe", "thermocouple"),
        "J102": ("Lever force", ""), "J103": ("Breath pressure", ""), "J104": ("Chair cells", "1 and 2"), "J105": ("Chair cells", "3 and 4"),
        "J107": ("Trial inputs", ""), "J101": ("To the hub", "ribbon cable"), "U113": ("Probe amplifier", "INA188"), "U110": ("Cell amplifiers", "four INA188"),
        "U117": ("Buffers", "MCP6004"), "U104": ("Converter 1", "ADS8332"), "U105": ("Converter 2", "ADS8332"), "U103": ("Reference", "4.096 V")},
    ("amb", "top"): {
        "J101": ("Cable to the hub", ""), "J102": ("Air sensor", ""), "J103": ("Door switch", ""), "J104": ("Spare switch", ""),
        "J105": ("Spare bus", "I2C"), "U103": ("Light sensor", "OPT4001"), "U101": ("Bus over the cable", "PCA9615")},
    ("air", "top"): {"J101": ("To the ambient board", ""), "U101": ("Air sensor", "HDC3120")},
    ("standin", "top"): {"U102": ("Clock out", "fiber"), "U103": ("Data in", "fiber"), "U105": ("Light events", "two fibers"), "U101": ("Raspberry Pi", "Pico 2")},
}


def places(name: str) -> dict[str, tuple[float, float]]:
    """The middle of each part's pads, mm on the board."""
    sys.path.insert(0, str(HARDWARE / "gen"))
    import board_read
    pads: dict[str, list] = {}
    for p in board_read.read(HARDWARE / name / f"{name}.kicad_pcb").pads:
        pads.setdefault(p.ref, []).append((p.x, p.y))
    return {r: (sum(x for x, _ in v) / len(v), abs(sum(y for _, y in v) / len(v))) for r, v in pads.items()}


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
    if img.height * k > 900:
        k = 900 / img.height
    iw, ih = img.width * k, img.height * k
    ox, oy = (W - iw) / 2, 150
    H = round(oy + ih + 150)
    s = Svg(f"{name}-{side}", W, H, f"{TITLES[name]}, {'from above' if side == 'top' else 'from below'}",
            f"{TITLES[name]} with its main parts named. Drawn from the board file; no board has been built.", ground="#FAF8F3")
    buf = io.BytesIO()
    img.resize((round(iw), round(ih)), Image.LANCZOS).save(buf, "PNG")
    s.add(f'<image x="{ox:.1f}" y="{oy}" width="{iw:.1f}" height="{ih:.1f}" xlink:href="data:image/png;base64,{base64.b64encode(buf.getvalue()).decode()}"/>')
    where, (bw, bh) = places(name), at["mm"]
    rows: dict[str, list[dict]] = {"top": [], "bottom": []}
    for ref, (title, sub) in LABELS.get((name, side), {}).items():
        x, y = where[ref]
        u = x / bw if side == "top" else 1 - x / bw
        px, py = ox + (x0 + u * (x1 - x0) - crop[0]) * k, oy + (y0 + y / bh * (y1 - y0) - crop[1]) * k
        w = max(text_width(title, SIZE, "semi"), text_width(sub, SUB, "sans") if sub else 0)
        rows["top" if y < bh / 2 else "bottom"].append({"px": px, "py": py, "w": w, "title": title, "sub": sub})
    for row, items in rows.items():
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
    Image.open(io.BytesIO(png)).convert("RGB").save(MEDIA / f"{name}-{side}.webp", quality=88)
    print(f"wrote docs/media/{name}-{side}.webp")


if __name__ == "__main__":
    for n in sys.argv[2:]:
        for sd in ("top", "bottom"):
            picture(n, sd, Path(sys.argv[1]))
