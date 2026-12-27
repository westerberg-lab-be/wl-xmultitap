"""Generate the add-on board's schematic, design rules and own symbols (hardware/addon/); addon_pcb.py lays it out. The hub's generator (gen_hub.py) is not touched.

    python3 hardware/gen/gen_addon.py           # write (says which files changed)
    python3 hardware/gen/gen_addon.py --check   # change nothing; exit 1 if a file is not current
"""

from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import addon_lib  # noqa: E402
import addon_pcb  # noqa: E402
import board_rules  # noqa: E402
import hub_common  # noqa: E402
import hub_lib  # noqa: E402
import kicad_sch as ks  # noqa: E402
import sheet_addon  # noqa: E402

HARDWARE = HERE.parent
SYM_LIB_TABLE = "(sym_lib_table\n\t(version 7)\n" + "".join(
    f'\t(lib (name "{n}") (type "KiCad") (uri "${{KIPRJMOD}}/../lib/{n}.kicad_sym") (options "") (descr "{d}"))\n'
    for n, d in ((hub_lib.LIB, "the hub's symbols, hardware/gen/hub_lib.py"), (addon_lib.LIB, "this board's own, hardware/gen/addon_lib.py"))) + ")\n"
FP_LIB_TABLE = ('(fp_lib_table\n\t(version 7)\n\t(lib (name "wl-xmultitap") (type "KiCad") (uri "${KIPRJMOD}/../lib/wl-xmultitap.pretty") '
                '(options "") (descr "the hub\'s footprints, hardware/gen/hub_lib.py"))\n)\n')


def build() -> dict[Path, str]:
    lib = {HARDWARE / "lib" / f"{addon_lib.LIB}.kicad_sym": addon_lib.library_text()}
    with tempfile.TemporaryDirectory() as tmp:
        was = ks.LOCAL_SYMDIR
        hub_lib.write(Path(tmp))
        (Path(tmp) / f"{addon_lib.LIB}.kicad_sym").write_text(addon_lib.library_text())
        ks.LOCAL_SYMDIR = Path(tmp)
        try:
            hub_common.setup()
            hub_common.restart("wl-xmultitap/addon")
            s = hub_common.Sheet("addon", 1)
            sheet_addon.build(s)
            sch = s.render("A0")
        finally:
            ks.LOCAL_SYMDIR = was
    d = HARDWARE / "addon"
    return {**lib, d / "addon.kicad_sch": sch, d / "sym-lib-table": SYM_LIB_TABLE, d / "fp-lib-table": FP_LIB_TABLE,
            d / "addon.kicad_pro": board_rules.project_json("addon"), d / "addon.kicad_dru": addon_pcb.rules()}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--check", action="store_true", help="change nothing; exit 1 if a file is not current")
    args = ap.parse_args(argv)
    files = build()
    stale = [p for p, text in files.items() if not p.exists() or p.read_text() != text]
    for p in stale:
        print(("not current: " if args.check else "wrote ") + str(p.relative_to(HARDWARE.parent)))
        if not args.check:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(files[p])
    if not stale:
        print(f"{len(files)} files current")
    return 1 if (args.check and stale) else 0


if __name__ == "__main__":
    sys.exit(main())
