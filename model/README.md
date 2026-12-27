# 3D models

| Board | Click to turn it on GitHub | In color, for a glTF viewer, Blender or slides |
|---|---|---|
| Hub | `hub.stl` | `hub.glb` |
| Add-on board | `addon.stl` | `addon.glb` |
| Front panel | `panel.stl` | `panel.glb` |
| Ambient sensor board | `amb.stl` | `amb.glb` |
| Air sensor board | `air.stl` | `air.glb` |
| Bench stand-in | `standin.stl` | `standin.glb` |

These are for looking at, **not for measuring, printing or ordering**. They are made from the board files themselves, so copper, holes, labels and
the parts' places are the real ones:

```bash
python3 hardware/gen/board_models.py --out model --models-only
```

## What is simplified

- **Most parts** have the body KiCad's own library gives them.
- **Parts KiCad has no body for** are plain blocks: the outline of the part's drawing on the board, and a height from the sheet or from the part's
  class. `python3 hardware/gen/board_models.py --list` names each one and where its height comes from.
- **The XLR sockets and the fiber transmitters for the two photodiodes** are such blocks, so their round openings don't show.
- **No maker's own 3D file is in here.**
- Cables, packs, case and screws are left out.
