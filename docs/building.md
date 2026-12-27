# Building one

**Nothing has been ordered or built yet.** This page gives the order of the steps and links to the document that governs each one.

> [!WARNING]
> Only the lab's PI orders boards or contacts a maker. The files here are prepared for that, not cleared for it:
> [the order's own page](hardware/order-2026-12.md) says what is still open.

1. **Order the boards.** Five of each, one of them assembled, from the files in each board's `fab/` folder.
   See [the order](hardware/order-2026-12.md) and [the parts, with their data sheets](hardware/parts.md).
2. **Get what the board maker doesn't supply:** battery plates and packs, the fused battery cable, plugs, fibers and the sensors. The
   list for the first unit is in the runbook under [What you need](bring-up.md#what-you-need). **Keep the cables short:** each battery
   lead under 1 m, the ambient board's cable at most 5 m, the add-on board's ribbon at most 0.3 m. A longer one that gets shorted can harm the chips.
3. **Look before you power.** [Stage 0](bring-up.md#stage-0-before-any-power) finds a wrong part or a short circuit with no power applied.
4. **First power from a bench supply with a current limit,** never from a battery.
   See [stage 1](bring-up.md#stage-1-the-rails-on-a-bench-supply-task-18). It starts with the ±14 V supply's start through its electronic
   fuse, where the calculated margin is small.
5. **Load the firmware and test the link** with the stand-in board: [stage 2](bring-up.md#stage-2-the-mcu-and-the-link-task-18).
6. **First battery,** only after stages 1 and 2 have passed: [stage 3](bring-up.md#stage-3-the-first-battery-and-p1-task-21).
7. **Microphones and the other inputs:** stages 4 and 5. **Link with wl-sync:** stage 6.
8. **Put it in its case.** The case is a Takachi AUPE66-36-16 with a circuit-board front panel, described in the
   [case design](superpowers/specs/2026-12-20-hub-case-design.md). The front panel has a first drawing and is an order of its own,
   after its parts and the case are [measured](hardware/front-panel-needs.md).
9. **The add-on board** comes after the hub works alone. Join its ribbon with both packs off. Bench tests with its sensors come before its order: see its
   [design, section 9](superpowers/specs/2026-12-25-addon-board-design.md).
10. **Test it in the booth,** with no animal there: [stage 8](bring-up.md#stage-8-in-the-booth-task-23).

No animal is in the booth with the hub until every stage has passed.

## Making the pictures and 3D models

    python3 docs/figures/gen_diagrams.py
    python3 hardware/gen/board_models.py --out model hub amb air standin addon panel

The second command needs KiCad 10 and build123d, and keeps many processor cores busy. `--list` prints which parts are drawn as plain
blocks because KiCad has no 3D body for them.
