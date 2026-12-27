# Decisions

What the PI decided for wl-xmultitap, with the date and how it was asked. Quoted words are his choices in
the question dialog, as the design quotes them. A later decision overrides an earlier one. The design
(`docs/superpowers/specs/2026-12-19-wl-xmultitap-design.md`) holds the reasoning; its marks **[call]** are
engineering choices, not his, and are not listed here.

| Date | Decision | Asked as |
|---|---|---|
| 2026-12-14 | Every crossing of the booth wall except the Intan and Neuropixels cables is fiber, the microphones included (design §1) | A ruling, relayed by wl-xcon |
| 2026-12-14 | The photodiodes are amplified in the hub; each waveform travels in the stream, and each photodiode's "light on" edge on its own ST fiber, not through the stream (§5.4) | A ruling, relayed by wl-xcon |
| 2026-12-14 | Ambient light is read by a digital lux sensor, not a BNC input: calibrated lux from starlight to daylight, the 850 nm and 940 nm lamps not read as light, at the animal's head height facing as the animal faces, at least 40 readings/s and 100/s preferred (§5.5) | A ruling, relayed by wl-xcon |
| 2026-12-19 | Eight channels, all at the full frame rate and sampled at one instant per frame: mic 1, mic 2, Shook, joystick X, joystick Y, photodiode 1 and 2 waveforms, ambient light. Four fibers: clock and commands in, data out, PD1 edge, PD2 edge (§2) | In the brainstorm |
| 2026-12-19 | Not in the hub: the Juicer (its three lines stay separate fibers), the speakers (their own mains receiver), the eye box, the cameras. The hub carries no stimulus and no reward (§2) | In the brainstorm |
| 2026-12-19 | The microphones are balanced XLR into the hub, with 12 V phantom power in the hub; so the microphones bought must be the Earthworks M23 G2, the only M23 its maker specifies at 12 V (§5.1) | "12 V phantom in hub" |
| 2026-12-19 | A fixed microphone gain of ×34, so ±5 V clips near 114 dB SPL (§5.1) | "x34, clip ~114 dB" |
| 2026-12-19 | Two NP-F battery bays (V-mount since 2026-12-27, below), either running the hub, a pack swappable mid-session with no gap; the console shows each pack's charge and warns when low (§9) | "Two bays, hot swap" |
| 2026-12-19 | The hub link moves from 5 MBd ST to the 50 MBd Versatile Link pair (Broadcom AFBR-1624Z and AFBR-2624Z) if wl-sync's board can take it; wl-sync made the swap (§4) | "Ask Sync, swap if it fits" |
| 2026-12-19 | The hub link runs at 25 MBd rather than the 12.5 MBd wl-sync proposed, for headroom for later sensor channels in the same frame (§4) | "Hub link at 25 MBd" |
| 2026-12-19 | Ambient light is measured in the hub (§5.5) | "ambient light in hub is fine" |
| 2026-12-19 | The ambient sensor is TI's OPT4001, with no separate infrared channel, provided its data sheet shows negligible response at 850 nm and 940 nm (§5.5) | "OPT4001 if IR-blind" |
| 2026-12-19 | The OPT4001 data sheet's infrared figure suffices; no figure is asked of TI. Test A5 still checks the first unit with the lamps on (§5.5) | "is good enough" |
| 2026-12-19 | Ambient steps of 0.056 lux at 100 readings/s are acceptable (§5.5) | "Fine" |
| 2026-12-19 | Two monkey inputs, a lever and a button, as time-stamped digital inputs; they enter at the hub and travel in its frame, with a distinct not-measured state (§5.6, §8.8). The link format that carries them, v1.2, is the hub owner's ruling agreed with wl-sync, not the PI's. (This row first also named the NIs' A_MISC2 and A_MISC3 lines as their route, from a message of wl-sync's that was wrong: those are sound line-out taps. The route is wl-sync's, recorded in §8.8.) | "Yes, lever and button" (the lever line of wl-xcon's S6 §9) |
| 2026-12-19 | The lever is a position sensor with a pressed bit: the hub samples its position as a ninth channel, channel 8, and derives the pressed bit from it with a threshold and a hysteresis set from wl-xcon's console; the button stays a plain switch (§5.6, §8.5, §8.8). The sensor (potentiometer or Hall) is not chosen | "Position + pressed bit", relayed by wl-sync |
| 2026-12-19 | This repository is public: code and firmware Apache-2.0, board CERN-OHL-P (§3) | "wl-xhub, public" |
| 2026-12-19 | The mics stay on the ADS8588S's ±5 V range; the mic FIR equalizes the ADC's own low-pass per hub, from that hub's bench measurement (test A2), keeping 0–20 kHz flat. A separate audio ADC and the ±10 V range were declined (§6, XH-020) | In the question dialog, relayed with Task 13's brief |
| 2026-12-19 | ngspice may be a test-time dependency, though its binary carries LGPL parts and one GPLv2+ file: a tool the tests run, never linked or shipped (`docs/dependencies.md`) | "Approve", relayed with Task 15's brief |
| 2026-12-19 | The hub's power is routed as copper fills, the analog supply its own island and In1.Cu solid ground; a router routes the signals only, Freerouting tried alongside KiCadRoutingTools, one run at a time. No trained person checks it: scripted layout checks as tests, the kicad-happy EMC check, an independent hardware review and the bench noise tests do. LTspice, where installed, cross-checks the key analog simulations; ngspice stays the tests' simulator. Supersedes a "by hand" answer the same day, a wrong click (XH-037) | A ruling, relayed by the build's controller |
| 2026-12-19 | The hub is a six-layer board, PCBWay's standard 1.6 mm build, every signal layer beside a ground plane (F.Cu / In1.Cu ground / In2.Cu / In3.Cu supply fills / In4.Cu ground / B.Cu); six layers cost more than four, by how much UNVERIFIED (design §11, Task 15c) | "Go straight to 6 layers", relayed with Task 15c's brief |
| 2026-12-23 | The animal's button has a normally closed contact: a press opens it, so that water in the cable cannot look like a press. What remains: water can hide real presses, and a corroded contact reads as a steady press (§5.6, [button-contact.md](asks/button-contact.md)) | "Button that opens (Recommended)" |
| 2026-12-23 | The lever and the button each get their own socket on the hub's front panel, so either unplugs alone and water in a plug cannot join their wires. The board does not change; the two connector pairs are the builder's call (§5.6, [parts.md](hardware/parts.md), "The booth connector") | "Two sockets (Recommended)" |
| 2026-12-23 | The hub's boards are ordered first; the front panel is an order of its own, once its connectors and the real case have been measured ([case design §6](superpowers/specs/2026-12-20-hub-case-design.md)) | "Boards first (Recommended)" |
| 2026-12-23 | The project is renamed from wl-xhub to wl-xmultitap everywhere its name is stored, before any board is ordered. Rows above keep the names of their day; the Shook, the chair's movement sensor (wl-shook then), is now Tilt (wl-xtilt) | "Yes, rename it (Recommended)" |
| 2026-12-23 | `CLAUDE.md` takes the new names of this project and of wl-xtilt, with no change to any rule | "Yes, names only (Recommended)" |

## Approval
The design was approved on 2026-12-19: "Approve, write the plan". That covers creating this public
repository and writing the build plan. It orders nothing: boards follow the lab standard (PCBWay, 5
boards with 1 assembled), and the PI chooses when and buys.

## The build plan, 2026-12-19
The PI approved the build plan on 2026-12-19: "Approve, with adapter", including the bench stand-in, a
Raspberry Pi Pico 2 on an adapter board of ours, so the hub talks over fiber on the bench as in the booth
(a third PCBWay order, 5 boards with 1 assembled).

## Copyright, 2026-12-19
The copyright line names the PI, like the sibling repositories: "My name, like siblings".

## The hub's case, 2026-12-21
No stock tube extrusion takes the board's 258 mm front edge (hardware review 3's IM-1). Asked whether to
re-lay the board for a tube, with its connectors on two panels, or to keep it: "Keep board, wider case". The board stays
258 × 115 mm with one front panel, in a stock case of extruded side profiles and flat covers; the eye box
uses the same kind ([case design §5](superpowers/specs/2026-12-20-hub-case-design.md)).

## Names stored with the rename, 2026-12-23
Engineering choices under the PI's yes, not his own words:
- **The unit block's magic is `XMTP`** (it was `XHUB`): four letters of the new name, since the field is 4 bytes. No
  unit exists, so none has the old one; the layout version stays 1 and the firmware refuses the old magic.
- **The link format did not change.** No byte of a frame, tick or command holds the project's name, so wl-sync has
  nothing to follow and the golden cases are the same bytes. Channel 2 is Tilt in the design's §8; its number,
  place and scale are as before.
- **The uuid seeds in `hardware/gen/` keep `wl-xhub`,** because a new seed would change every uuid in the board files and ask
  for a re-route (`hub_common.py`).
- **Backlog IDs stay `XH-NNN`,** as commits and other repositories cite them.

## Booth climate and door, 2026-12-25
The PI chose, for the small board beside the ambient light sensor: **temperature, humidity, the door, one spare connector on the
slow bus and one spare switch input; no light color, CO2 or pressure.** The hub's board stays as it is.
Engineering choices under that, not the PI's own words ([parts.md](hardware/parts.md), "The booth's switches and air"):
- **A third board for the air sensor**, not a break-off part: two plain rectangles, each PCBWay's ordinary order.
- **An analog air sensor (HDC3120)** on the lead, so a wet or shorted lead cannot stop the light sensor's bus.
- **The door's converter is a TLA2024**, as the air's is: a TLA2021 cannot tell an open door from a cut lead at these voltages.
Still the PI's: the door switch, the air sensor's cover and place, the order.

## The expansion header, 2026-12-25
A review finding, answered before the order; not the PI's own words ([parts.md](hardware/parts.md), "The expansion header, J601"):
- **J601 is a keyed box header and has no ±12 V.** On plain pins, a plug one column off put an add-on's ground, and any sensor an animal
  wears on it, on -12 V. Nothing planned uses ±12 V there. An add-on that needs it makes its own.
- **Pin 12 is a second analog ground,** by its own track, so one broken contact does not lift an add-on's ground.
- Nothing else on the board moved: it was reviewed and routed, so the change was carried in, not routed again.

## The first order's terms, 2026-12-25
Asked whether the order of the hub, `amb` and `air` may be prepared on these terms, the PI answered: "Yes, on these terms (Recommended)".
**It is not the order: he sees the price first, before anything is paid.**
- **The hub as drawn,** knowing that noise tests on the first real board might ask for a second version.
- **Another BNC socket from the same maker,** Amphenol RF 31-5431, in stock and its drawing read ([parts.md](hardware/parts.md), "The BNC sockets").
- **PCBWay may buy missing parts from other authorized sellers,** but may not swap a protected part without asking.
- **All three boards together,** plus four spare humidity sensors.
He was also told that two checks remain for someone in the lab: the network socket's drawing and the box's place.
Not asked yet, and to come with the price: the thin noise and delay margins, and no start on a battery under about 7.1 V
([order-2026-12.md](hardware/order-2026-12.md)).

## The parts out of stock, and the two checks, 2026-12-27
Asked about replacement parts, the PI answered: "Yes, all eight (Recommended)". **It is not the order: he sees PCBWay's price first.**
- **Eight part numbers are replaced,** by nine: the 3.3 V regulator became a TLV70233 on the hub and an LP5907 on `amb` ([order-2026-12.md](hardware/order-2026-12.md)).
- He was told that the hub's new regulator gives a rougher supply, that the microphones don't run on it, that the first board measures whether its noise reaches the recorded signals, and that the
  part is swapped if so; and that the new spark protection takes a smaller surge.
- **Not part of it:** the three parts that wait for a delivery.

Asked for someone to compare the network socket with its drawing and to measure the box's place, he answered: "find a way to do it yourself please." Both are
answered from other sources and by leaving the place open: the socket's from two libraries drawn apart (no longer needed: the socket went the same day, below), the place's in [check-box-place.md](hardware/check-box-place.md).

**The batteries, the same day.** Asked about the hub's packs, the PI chose **"V-mount, adapt the board (Recommended)"**: V-mount camera packs, 14.4 V, in place of NP-F, and only packs of 16.8 V at most when full.
Then, for all three devices of the lab that run on packs, the pack **SWIT PB-M98S** (98 Wh), on SWIT S-7000S plates. A power socket on the pack is allowed: he tells people to plug nothing in while it is in use.
The board's order rests on the first pack's measured full voltage (XH-168).

**The outside connectors, the same day.** The lab's rule: an RJ45 only for networks; other wires on round screwed sockets, M12 or M8. Asked about the hub's light sensor and lever, the PI chose **"Change both"**. The light sensor's cable goes from an RJ45
to a JST XH header on both boards and a round M8 socket in the panel; the lever's panel socket becomes an M12 with 8 poles, without a change of the board. The coordinator ruled that the lever's and the light sensor's shields end on the case, at the hub's end only, and that all three round sockets' shells, the button's too, sit on it.
This closes XH-031 (the RJ45 whose drawing nobody could read) and XH-119.

**The battery and a cracked capacitor, the same day.** The question: "The sensor hub has the same battery hazard as the juice pump: a small capacitor across the battery can crack and get hot, and nothing switches it off, even when the hub is off. As drawn, that could be up to
45 W with one battery and 90 W with both (calculated, not measured). Two changes need no new wiring on the board: capacitors made to withstand bending, and a 1 A fuse instead of 3 A in each battery cable. A crack is then much less likely, but if one happens, up to 17 W (one battery) or 35 W (both)
could still go on until the battery is empty or taken out, so a fire can't be fully ruled out. For the pump you accepted a similar remaining risk today. Is this enough for the hub?" The owner answered: **"Yes, with these two changes (Recommended)"**.
- **The risk that stays, accepted with it:** up to 17 W on one battery, 35 W on both, until it is empty or taken out; a fire can't be ruled out. Calculated, not measured.
- **Done:** fourteen soft-ended capacitors and a 1 A fuse in each lead ([parts.md](hardware/parts.md), "Capacitors that may not crack"; the case design, §7). The larger bodies of C107 and C108 did move a little copper round them.
- **If the fuse has to become 2 A** after bring-up 3.2's cold starts (32 W and 64 W), he is asked again.
