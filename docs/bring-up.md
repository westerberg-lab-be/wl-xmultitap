# Bring-up runbook: the hub's first unit

For the person at the bench. You need not have designed the board. This page covers Tasks 18 to 23 of the
[build plan](superpowers/plans/2026-12-19-wl-xmultitap.md). Work from the top. The order finds a fault before it can
damage anything.

**Nothing here has been run.** No board exists yet, and the firmware has never run on a chip.

## Rules

1. **Do the steps in order.** Go on only when a step's reading is good. If it is not, do what the step says, and
   write down what you saw.
2. **Current-limited bench supply first.** No battery touches the hub before stage 1 has passed whole and stage 2
   has a working link.
3. **No animal** is in the booth, and none touches a cable of the hub, until every step here has passed.
4. **Never put a stiff -15 V on a microphone input of unit 1**, and never plug such a source in live. It stands the
   regulator U108 in reverse, 0.54 V against its 0.3 V rating, for 24 µs [sim] (XH-088).
5. **No USB cable to the hub during any noise test or session.** It ties the hub's ground to the computer's. USB does
   not power the hub.
6. Switch the supply off before you connect or solder anything, unless the step says "live".
7. Do not look into a lit fiber.

**How each number is marked.** [sheet] a maker's data sheet, quoted in [parts.md](hardware/parts.md). [calc]
calculated, not measured. [sim] simulated. [target] what the design asks. [measured] read on a bench or a computer.
UNVERIFIED: nobody has checked it against a source. "§" is a section of the
[design](superpowers/specs/2026-12-19-wl-xmultitap-design.md). "XH-" is a line of the [backlog](backlog.md).

### Battery rules

These hold from the first pack on, and in every session after.

| Rule | Why |
|---|---|
| Use only the chosen pack, **SWIT PB-M98S** (14.4 V V-mount, 98 Wh), or another V-mount pack measured at **16.8 V or less off its charger**. Never an NP-F, a 26 V or a 28.8 V pack. | The board's 5 V converter is made for 17 V and breaks at 18 V [sheet]. SWIT's page gives no full voltage: 16.8 V is what four lithium cells give, UNVERIFIED until step 3.0. |
| **Nothing is plugged into a pack while it is in use: neither its D-tap nor its USB socket.** The same holds for the sockets on the plates. | A cable there ties the hub's ground to something else, and the hub must float. The pack's USB converter may also be heard by the microphones (step 4.6). |
| Use only packs whose maker states over-discharge protection. | The hub stops at 11.05 V, and at the worst only at **10.64 V, 2.66 V a cell** [calc]. Some cells' data sheets allow 2.5 V; others ask 2.75 V or 3.0 V [sheet]. The chosen pack's own cut-off isn't published: UNVERIFIED (XH-010). The hub sees only the whole pack, so one weak cell can be lower. |
| **With one pack in, the empty bay must show as empty. If it shows a battery, stop using the hub: a transistor is broken.** Check it at room temperature, on the computer: the pack in bay A alone, then in bay B alone. The hub must run on each. **Before first use, once a month, and always after a short on a battery lead.** | Each pack alone tests the *other* bay's transistor. Shorted through, it puts almost the same voltage as the real pack on the empty bay (sub-slots 6 to 8 show two packs); failed open, the hub doesn't run on its own bay. The hub itself has no display and gives no warning yet. |
| **A new, full pack that reads absent: stop.** A fuse has opened; test the transistors before a new fuse goes in. | With both packs in, a broken transistor lets one pack charge the other through both fuses. |
| **Nothing metal on an open plate.** | Behind a broken transistor its contacts stay live, up to 16.8 V. |
| **Don't put in a pack that has run far below 12 V.** | A full pack beside it would charge it through a broken transistor, and a cell that low is a risk by itself. |
| **A bay reads low with a full pack in it, or a battery lead or the box is warm to the hand: take both packs out, at once,** and don't put them back before the hub has been looked at. | A cracked capacitor on the board can turn into a heater of **up to 17 W on one battery, 35 W on both** [calc], and goes on until the battery is empty or taken out. The capacitors and the 1 A fuses make it unlikely; they can't rule a fire out. |
| **The box is warm: take both packs out, at once.** Don't put them back before the hub has been looked at. | A failed part inside may be heating, up to about 20 W [calc], while the hub still seems to work. |
| **The hub goes dark, though no pack was "critical", and the box is cool: it may come back by itself or stay dark. If dark, take both packs out, then put them in again once.** Dark again: the 5 V converter is probably dead. Take the packs out and **don't try a third time.** | A cut-off (U112) parts the 5 V converter (U103) from the rest within microseconds [calc] when its voltage is too high. If it opened by mistake, it closes again by itself within about 0.1 s [calc]. After an overload it stays open until the packs are out. If the converter has failed, it stays open while a pack is in. It holds the damage down, and it can't promise to save the chips behind it: **U103, U109, U104, U111, U1001, U1002, U112 and D107 are replaced, or the board is, and the ambient board is checked;** until then the hub isn't used. If U112 or its clamp D107 has failed too, up to 16.8 V can stand where 5 V belongs. A pulled data fiber looks the same on the computer: check it after the packs are out. |
| **If the hub goes dark and comes back by itself during a session, note the time: that recording has a gap. Have the hub looked at before the next session.** | Its cut-off may have opened by mistake, with nothing broken. |
| A pack says "low": have a charged pack ready. | "Critical" comes next. How long that takes is not measured yet (XH-162). |
| **Change a pack as soon as it says "critical", while the other does not.** | The pack that stays in must carry the whole load alone. Near empty it falls so far that the hub stops and stays off. So "critical" comes at **13.60 V** already [calc]. |
| **Only one pack in the hub: put the fresh pack in the empty bay before you take the old one out.** | Without any pack the hub stops at once. |
| **Both packs "critical": end or pause the session first.** Then change both, the one with the lower voltage first. | Pulling either may stop the hub. |
| Go by "critical" and "low", **never by "supplying"**. | When both packs read within about 0.6 V, "supplying" can name the wrong one (XH-160). |
| Look again after a change: the pack that stayed in may say "critical" now. | It carries the load alone and reads lower. If it still says so 10 s after the fresh pack is in, change it too. |
| A pack alone in the hub, or 0.60 V or more above the other, is "critical" from 13.20 V. End the session then if there is no fresh pack. | It is surely the one in use. 13.20 V is a placeholder until test P2 (XH-010). |
| **When a hub has stopped, take the pack out.** | A stopped hub still drains its pack: about **179 µA typical, 303 µA at most, 4 to 7 mAh a day** [calc]. Nothing on the board ends it (XH-090). |
| Start on a full pack. | A stopped hub starts at 13.88 V typical, **14.47 V at the worst** [calc]: 3.5 to 3.6 V a cell, so a pack at half charge normally starts it (UNVERIFIED until test P2). Below that it stays dark; a running hub carries on with such a pack. **For the staff: "If the hub stays dark, the battery pack is too low to start it. The hub isn't broken: put a full pack in."** |
| Do not charge a pack that was left in a stopped hub until you have measured it. | A cell taken below its maker's limit and then charged is a safety risk. Under 10.0 V, set the pack aside. (10.0 V is 2.5 V a cell, the lowest limit read; the rule is the builder's call, UNVERIFIED.) |

### Records

Each test script writes its own record. Make the folder once: `mkdir -p docs/measurements/unit-1`. Run every command
from the repository's root. Give each script `--unit 1 --firmware <commit> --instruments "<models>" --out
docs/measurements/unit-1/<date>-<test>.md`; this page leaves those four out. Keep the raw file beside the record.
`python3 tools/<script>.py --help` explains each input file. The last line of a record is PASS, FAIL, REFUSED or
MEASURED. REFUSED means the recording was not good enough to judge: record again.

**Good for steps without a script:** write the reading, the instrument and the date in
`docs/measurements/unit-1/<date>-alive.md`.

### What you need

Bench supply with a current limit, its output floating from earth; a second one for step 1.6. Multimeter that reads
microamperes. Scope, 200 MHz or more, with short ground springs (the bandwidth is the builder's call: the shortest
pulse is 27 ns). An electronic load that sinks up to 20 mA (step 5.12). Signal generator to 100 kHz.
The lab's meter is a **Rigol DM3068**, within a year of its calibration and within 5 °C of its calibration temperature; its case is on the mains.
Two steps want a supply with a fine setting; any lab supply that does this will do: **0 to 5.000 V in steps of 10 mV or finer, a few milliamperes, its output floating, for the Tilt input (5.1); 1 A with the voltage held at 1 V at most, for the bond test (7.3).** Its current limit must be adjustable. Light meter: **Thorlabs PM16-120 with the S120-ST adapter**. SWD debug probe. The stand-in: a Pico 2 on its adapter board. Two 1 mm plastic fibers with
Versatile Link plugs; two 50/125 µm glass fibers with ST plugs. The harness from J901 to the two booth sockets, and two booth plugs: one that carries a lever, one that carries a button. The sockets stay loose on the bench until the front panel is made. The
ambient sensor's board and its cable, the air sensor's board and its lead, and the leads of step 5.14. From stage 3: two battery packs and the fused battery cable (XH-073).

### Where to probe

| Point | Net | Point | Net |
|---|---|---|---|
| TP106 | GND (digital ground) | TP305 | AGND (analog ground) |
| TP101 | VBUS, after the battery diodes | TP303 | +5V_A |
| TP102; TP107 | +5V0; the 5 V converter's own output, before the cut-off U112 | TP304 | +12V_PH, microphone power |
| TP103, TP104 | +14V, -14V | TP306 | ADC_CONVST, the ADC's start pulse, after its 33 Ω |
| TP105 | +3V3 | TP307 to TP311 | ADC_CS, ADC_SCLK, ADC_BUSY, ADC_RESET, ADC_DOUTA |
| TP201 | +1V1, the MCU's core | TP401, TP402 | TICK_RX, LINK_TX |
| TP202 | MCU_RUN (short to TP106 to restart) | TP801, TP802 | PD1_TIA, PD2_TIA |
| TP301, TP302 | +12V_A, -12V_A | TP901, TP1001 | BOOTH_5V (against TP305), AMB_5V |
| TP902 | BUTTON_LEVEL | J601 pin 3 | EXP_SCLK, high while core 0 works (2.10) |
| J601 pin 4 | GND, beside it | | |

J601 is the expansion header, a keyed box. Pin 9 carries +5 V and pin 8 +3.3 V: hook the probe on with the power off. It carries no ±12 V and no ±14 V (step 1.3).

Measure +12, -12, +5V_A and BOOTH_5V against TP305, everything else against TP106. The battery input is J101: pin 1 bay A plus,
pins 2 and 3 minus, pin 4 bay B plus.

---

## Stage 0: before any power

**0.1 Look at the board.**
- *Need:* a magnifier; `hardware/hub/fab/hub-assembly.pdf`.
- *Do:* compare every diode, IC and electrolytic with the drawing. Look hardest at D103, D104 and D105: a reversed one
  shorts a rail. Look for lifted 0402 parts round the MCU, C201 to C218, R201, R213 and R214, and at the solder of the
  eight feed resistors R702, R703, R714, R715 and R727 to R730 (XH-083). C707, C708, C709, C720, C721 and C722 have
  no polarity. R812 and R817 are not fitted.
- *Good:* every part as drawn, no bridge, no lifted end.
- *If not:* photograph it and have it reworked. Do not power it.

**0.2 Check for shorts.**
- *Need:* a multimeter, nothing connected to the hub.
- *Do:* measure from TP106 to TP101, TP102, TP103, TP104, TP105, TP201, TP901 and TP1001, then from TP305 to TP301,
  TP302, TP303 and TP304. Wait until each reading settles: capacitors charge. Then TP106 to TP305, and TP305 to
  the case stud H301.
- *Good:* every rail settles above 100 Ω (the builder's call, UNVERIFIED). TP106 to TP305, and TP305 to H301, read
  under 1 Ω: each pair is joined on purpose at one point (§11; the limit is the builder's call).
- *If not:* a low rail is a short or a reversed part on that rail. Find it cold. Do not try power to "see what gets
  warm".

**0.3 Check the cables you made.**
- **Old booth cables must not be used.** J901 has nine pins since the booth pass (2026-12-23) and its pin-out is new. A cable or
  harness made to the 8-pin one puts wires on the wrong pins: cut its plug off, so that nobody can plug it in.
- *Do:* the two booth cables and the harness, wire by wire, against both tables in parts.md ("The booth connector"). Pin numbers here and below are J901's; the first table gives
  each one's contact in its plug. Button's plug: J901's pins 1 to 3. Lever's: 4 and 6 to 9. With both cables plugged into the harness and the harness off J901: pin 3 to pin 8. Each microphone cable: pin 1 to the plug's shell. The harness (XH-079): pin 5 empty, two
  sleeved bundles, the lever's M12 contacts 5, 7 and 8 joined, 4 empty. The battery lead against J101's pins above (XH-022); **its plug must reach J101 and not J1001**, the ambient cable's 7-pole header of the same family: with force it might go in, and the pack would destroy the bus parts of both boards.
  The ambient cable with both its leads, plug to plug, against the table in parts.md ("PCA9615"): pins 2 to 7 straight through, pin 1 empty at both ends. **The hub's panel connector has sockets, `amb`'s has pins** (parts.md, "The booth connector").
  **Each battery lead is under 1 m, its two wires twisted or side by side** (the case design, §7), and each 1 Ω resistor sits in a sleeve and can't touch a pack.
- *Good:* 3 to 8 open, and pin 1 to shell open. Either join would tie two grounds together a second time
  (parts.md, "Grounding and the case"). Every harness wire goes to its own number.
- *Then the booth's devices, still cold, both cables plugged into the harness, the harness off J901, meter on its housing* [calc, 1 % parts]:

  | Pins | Good | If not |
  |---|---|---|
  | 2 to 3, button up | 732 Ω, steady while you tap the housing | 6.63 kΩ: the switch's normally open contact was wired; the button would read as held down. Near 0: the 732 Ω is bridged. Between the two, or wandering: a bad contact or joint |
  | 2 to 3, button down | 6.63 kΩ | 5.9 kΩ: the 732 Ω is missing or bridged. Open: no resistor across the contact, and every press will read "not measured" |
  | 1 to 3; 4 to 8; 6 to 7 | under 5 Ω each | the join at the switch or the sensor is missing |
  | 2 to each of 4, 6, 7, 8 and 9 | open (over 1 MΩ), also while you bend the cables and squeeze the plugs | **2 to 9 matters most: the hub cannot see that short, and it reads as presses** |
  | the button's shield to 3 | under 5 Ω | join it at its own hub plug |
  | the lever's shield to its M12 plug's shell | under 5 Ω | the shield is cut or not joined |
  | the lever's shield and shell to each of 4, 6, 7, 8 and 9 | open | **a shield on the lever's return would tie a bare shell to it: cut it back at the lever** |
  | one shield to the other; **the button's plug's metal to 3** | open | it ties the two grounds together, for the plug's metal is on the case |

- *And look:* the button's two resistors sit **on the terminals of its normally closed contact**, not further down the cable. The button's three wires and the lever's five are in **two cables, each with its own jacket, shield and plug** (parts.md, "The two booth cables"). Neither plug goes into the other's
  socket: try it. One jacket for all eight: do not use the cable.
- *If not:* rewire it before it meets the hub.

**0.4 The five resistors that must not be 0 ohm, and one diode** (2026-12-28). *Do it with 0.2.*
- *Do:* no power. Measure across each resistor itself, the leads' own ohms taken off (meter's relative key): on the hub **R602 and R603, R927 and R1009**; on `air` R101; and with the diode range D107 on `amb`.
- *Good:* R602, R603 1.0 Ω; R927 3.3 Ω; R1009 2.2 Ω; `air` R101 10 Ω, each within 0.2 Ω [call]. The diode conducts one way only, 0.15 to 0.35 V (UNVERIFIED), its bar where the drawing has it.
- *If not:* a 0 ohm link looks the same and works, until a cable is shorted: then a chip's supply swings 3 to 5 V below ground (parts.md, "A supply lead shorted dead"). Change it.

---

## Stage 1: the rails, on a bench supply (Task 18)

Connect only the bench supply, to J101 pin 1 (+) and pin 2 (-). No signal cable, no USB, no fiber. **The MCU is
blank, and this stage tests the power before any chip is asked to work.**

**1.1 Below the start voltage: the hub must stay off.**
- *Do:* set 10.0 V and a 50 mA limit, output off. Connect. Output on. Wait one minute. Read the current in
  microamperes and the voltage at TP101 and at every rail.
- *Good:* TP101 within 0.1 V of the supply (the diode part holds 20 mV [sheet]). Rails at 0 V. Current about 170 µA,
  at most 290 µA [calc: the diode controller 80, 130 at most; the start divider 81; the bay's divider 8; the
  converter 0.3, 70 at most]. The two bulk capacitors leak a little more, not counted (UNVERIFIED).
- *This is also the drain of a stopped hub (XH-090). Write it down.*
- *If not:* the supply in its limit: switch off, back to 0.2. A rail up at 5.0 V: the lockout parts R107, R108 and R122 are
  wrong. A current of milliamperes: a short after the diodes.

**1.2 Find the start voltage.**
- *Do:* set the limit to 0.5 A. Scope TP102. Raise the supply slowly from 10.0 V. Stop at 16.8 V, a full pack. **Never over 17 V.**
- *Good:* the hub starts once, between **13.05 and 14.47 V**, 13.88 V typical [calc]. Then it draws under 0.12 A at 16.8 V
  (2 W, the design's estimate for a hub at work, unmeasured, §9). It must never pass 0.35 A, the greatest load [sim].
- *If not:* above 0.12 A, switch off and look for the hot part with a thermal camera. If it starts and stops again and
  again, the supply's limit is too low or the rail is overloaded: look at the current on the scope.

**1.2b The highest 5 V, so the cut-off never opens by mistake.** On every assembled board (U112; parts.md, "The 5 V cut-off").
- *Do:* scope TP107 (the 5 V converter's own output) with a ground spring, 0.1 V a division, moved down by 5 V (offset), single shot. First write down the board's **own rest voltage** there, 4.85 to 5.12 V. Switch the supply on ten times at 14.8 V and ten at 16.8 V. Then, with the hub running, let a load go ten times: 33 Ω, 2 W, from TP102 to TP106, pulled off (150 mA), and ten times 4.7 Ω, 10 W, on for under a second (1.1 A; the supply's limit at 1 A for that, then back to 0.5).
- *Write down:* the highest peak of each kind, **as volts over the rest voltage.** *Good:* **at most 0.20 V at the start, at most 0.10 V when 1.1 A lets go.** **Between 0.20 and 0.26 V at the start: ask before rejecting the board;** 0.26 V is the calculation's extreme. Calculated for 1.1 A let go: 0.03 V. The cut-off opens from 5.68 V on [sheet], 0.56 V over the highest rest voltage.
- *If over that:* the cut-off could open in a session for no fault at all, and that recording would have a gap. The board isn't used. Look at C110, C111, C148 and C155 first.

**1.2c Does the cut-off open? On every assembled board, then once a year.** Nothing else shows a cut-off that has stopped working.
- *By eye first:* the two joints of D107, the large diode near TP107, its stripe on TP107's side. Both must be wet and whole: without D107 the cut-off itself can break when it opens.
- *Rest voltage, once:* the meter between the two pads of R129 and R130 that face each other (one net, U112's pin 2) and TP106: **1.01 to 1.07 V,** 1.04 V typical [calc].
- *Do:* the hub on the lab supply at 14.8 V, 0.5 A, no pack, no session. Scope TP102, 1 V a division. A 100 kΩ resistor on two probe leads: one end on TP107, the other for a second on the two pads of R129 and R130 that face each other. They are 0.54 mm apart edge to edge, and 0.76 mm from the nearest other pads (R131, R132). **Use a fine probe and a magnifier, or solder a thin wire on, unplugged.** A slip through the 100 kΩ does no harm. TP107 is R129's other end, so nobody has to touch R129 on both sides.
- *Good:* +5V0 at TP102 **falls away, and comes back by itself** when the resistor is taken off. With it, the pin sees 1.33 to 1.40 V [calc]; the cut-off opens over 1.18 to 1.22 V [sheet]. A slip does no harm at these places: TP107 on the pin itself is 5 V, and it bears 6.5.
- *If +5V0 stays:* the cut-off doesn't protect. The board isn't used. Look at U112's pin 2, R129, R130. *If it doesn't come back:* take the supply off and on once, then measure TP107 and the rest voltage.

**1.3 Read every rail** at 16.8 V.

| Point | Good | Where the limits come from |
|---|---|---|
| TP107 P5V0_OUT, before the cut-off | 4.85 to 5.12 V | [calc], reference and resistor limits |
| TP102 +5V0, after it | at most 0.05 V under TP107 | [calc], U112's 45 mΩ at 1.08 A |
| TP103 +14V | 12.65 to 15.0 V, near 13.95 | below: the +12 V regulators lose headroom; above: the converter's 15 V maximum [sheet] |
| TP104 -14V | -12.76 to -15.0 V, near -13.98 | the same, negative |
| TP301 +12V_A, TP304 +12V_PH | 11.65 to 12.45 V | [calc], from the regulator's reference limits [sheet] and 1 % resistors |
| TP302 -12V_A | -11.8 to -12.6 V | the same |
| TP303 +5V_A | 4.91 to 5.22 V | the same; the ADC takes 4.75 to 5.25 V [sheet] |
| TP105 +3V3 | 3.135 to 3.465 V | the fiber parts' supply limits [sheet] |
| TP201 +1V1 | near 1.1 V | the MCU's own core regulator; its limits were not read (UNVERIFIED) |
| TP901 BOOTH_5V | 4.82 to 5.12 V, no plug in | [calc], as +12V_A; 4.97 V nominal |
| TP1001 AMB_5V | within 0.1 V of TP102, no plug in | a switch with no load; the 0.1 V is the builder's call |

- *And J601, before anything is ever plugged into it:* off, **no pin is shorted (under 10 Ω) to TP103 or TP104 (±14 V, whose tracks pass beside it) or to TP301 or TP302 (±12 V)**. Pin 11 is open (over 1 MΩ) to all four, TP106 and TP305; pins 10 and 12 are each under 1 Ω to
  TP305. On, read every pin against TP305: pin 8 as TP105, pin 9 as TP303, pins 2, 4, 10 and 12 within 0.05 V of zero, pin 11 under 0.1 V, and
  **no pin beyond 5.3 V or below -0.1 V**. An add-on may carry a sensor an animal wears, so ±12 or ±14 V here stops the board. Buzz each new ribbon cable out, pin 1
  to pin 1, before it is used.
- *If not:* switch off. One rail wrong: its regulator and its two feedback resistors (parts.md, "The rails"). All wrong
  that hang on +14V: start at U104.

- *The ±14 V supply has a switch that locks itself off* (U110; parts.md, "The +-14 V converter's switch") when its current stays over about 1.7 A for 5 to 16 ms, or passes about 3 A at all.
  TP103, TP104 and TP301 to TP304 then all read zero while TP102 and TP105 are good. **Only taking the hub's power away resets it: supply off, wait until
  TP102 is under 0.5 V, on again.** If it locks again, look for a short on +14 V or -14 V; don't bridge the switch.
  *For the staff, when a session's hub reports its sensor supply off:* **"Plug in a microphone or the lever and leave it in. If the sensors don't return, take both battery packs out, wait 10 seconds, then put a full one in."** (5 s are enough at the lightest load, calculated: parts.md.) Never short C114, C115 or L102's pad at them: that is the switch's own output (parts.md, D106).
- **The deliberate short below: on unit 1 only,** and only at TP103. The sheets allow neither short, that of +14 V or that of P14_5V (U110's own output). *+14 V:* U110's output goes to about -0.5 V for some 30 µs, where its sheet allows -0.3 V; damage is unlikely (UNVERIFIED).
  *P14_5V:* it goes about 6 V below ground for 0.27 µs and may destroy U110 (calculated; at the worst corner -7.6 V, parts.md, "What a short pulls below ground"). **No step makes that one:** keep clips and probes off C114, C115 and L102's pad.
- *What the hub says then* (once the firmware runs, stage 5, both microphones plugged in): short TP103 to TP106 for a second with a clip, the hub's frames recorded. GPIO16 (R124's end toward the MCU) must go from about 3 V to under 0.2 V and stay there. Every analog channel but the light must read "not measured",
  reason 2 (channels 0 to 6 and the lever), and stay so; count the wrong samples before it: at most 16 ms of them [sheet]. Sub-slots 11 and 12 must read `0x8000` meanwhile. Note how long both microphones' currents (sub-slot 23) take to fall under 1.0 mA: under 0.6 s [calc], or the hub would take them for proof that the supply is back.
  Watch both photodiode fibers too: at most one false edge. In the same short, scope D106's cathode, the side with the bar, on a ground spring: not under -0.6 V, and back over -0.3 V within 40 µs (calculated: -0.5 V, 29 µs). Any later value from joystick, tilt, photodiode or lever stops the board for sessions.
- *If GPIO16 falls but the channels go on well,* the switch has not tripped: its word also falls on harmless reverse current or a sag of +5V0 (parts.md). The hub then marks the channels for 0.6 s with a microphone or a working lever plugged in, 5 s after the line is high again without, and goes on. Note when it happened and what was switched.
- *And its start under load* (XH-151): switch on ten times at 14.8 V, then ten at 16.8 V, scope on TP103 and TP104. (Not lower: a stopped hub may need up to 14.47 V to start, step 1.2, and under that a failed start says nothing about U110.)
  **First of all measure the current into the ±14 V converter at each start:** scope R123's end toward U110 (its ILM pin copies the current: 0.36 V for each ampere on 2 kΩ, within 10 %, parts.md) through a 10:1 probe of 10 pF or less, over the first millisecond and over the boost's start. At most 2.6 A are calculated, against a fast trip near 2.9 A, for which the maker gives a typical value only. Over 2.5 A (0.91 V): R123 becomes 1.8 kΩ (parts.md) before any session.
  Both must come up every time in one rise, -14 V first and +14 V 6 to 14 ms later (it stands near 4 V until then), all within 20 ms. A rail that climbs in steps means the converter's lockout stops it: stop there. Do the
  ten starts again in stage 5 with every microphone and the lever plugged in.
- *What the hub shows without -12V_A* (XH-165; stage 5, last of all, and only on a board that may be reworked): the output of -12V_A's regulator lifted, everything else running. Record a run, nothing plugged in, and again with
  a microphone and with the joystick at -4 V and +4 V. Nothing will be marked. Note where both microphone channels and the joystick stand; that decides whether the firmware can notice it. Put the regulator back and do 1.3 again.

**1.4 Look at the switching spikes.**
- *Need:* the scope at full bandwidth, a ground spring, no long ground lead.
- *Do:* probe U104 pin 23 against its nearest ground (XH-078), then TP104, then TP102. Note the peaks, the ripple, and
  the switching frequency of each converter.
- *Good:* pin 23's peak stays under 17 V, and TP104's no lower than -17 V, U104's limits [sheet]. TP102's ripple is
  only recorded: the three output capacitors keep about 48 µF of the 40 µF asked [calc]. Note any tone
  under 20 kHz: it would reach the microphones (XH-024).
- *If not:* over 17 V, do not go on. The converter's output loop is long; it needs a repair or a new layout.

**1.5 Find the stop voltage, and prove it does not restart.**
- *Do:* lower the supply slowly from 16.8 V until +5V0 drops. Then raise it to 12.5 V and wait one minute.
- *Good:* it stops between **10.64 and 11.51 V**, 11.05 V typical, and stays off at 12.5 V [calc].
- *If not:* a restart below 13.05 V means R122 or U103's PG pin is wrong. On a pack that hub would switch on and off
  by itself. Fix it before any battery.

**1.6 Check the regulators as power comes and goes** (XH-088).
- *Do:* scope TP104 and TP302 together, then TP103 and TP304. Switch the supply on and off at 16.8 V, five times each.
- *Good:* -12V_A never goes more than 0.3 V beyond -14V, and +12V_PH never more than 0.3 V above +14V, the
  regulators' limits [sheet].
- *If not:* record the size and the time. Stop, and have U108 or U106 and its diode (D104, D103) checked.

**1.7 Bay B, and both together** (XH-047).
- *Do:* move the supply to pin 4 and repeat 1.2. Then put the second supply on pin 1: A at 16.8 V, B at 15.2 V, both
  0.5 A. Read both currents. Swap the voltages. Then set both to 16.0 V.
- *Good:* the higher one carries the load, and the lower one's current is its own small drain. The firmware assumes
  exactly this, so write down how the two share at equal voltage.
- *If not:* current into a supply: a diode part or its transistor (U101, Q101 or U102, Q102) is wrong. Off.

**1.8 Leave it on for 30 minutes** at 16.8 V.
- *Do also:* measure the 3.3 V regulator U109's top with a thermal camera or a small probe, and the room beside it; again in stage 5 with everything plugged in. *Expected:* under 95 °C in a closed case at 45 °C; with the later add-on board 106 °C is calculated against its 125.
- *Good:* rails unchanged. No part too hot to touch (the length and the limit are the builder's call, UNVERIFIED).
  Note the warmest part with a thermal camera (XH-089).
- *If not:* switch off and find why before the MCU runs.

---

## Stage 2: the MCU and the link (Task 18)

Still on the bench supply, 16.8 V and 0.5 A.

**2.1 Build the firmware.**
- *Do:* `cargo build --locked --release -p xmultitap-fw -p xmultitap-standin --target thumbv8m.main-none-eabihf`.
- *Good:* two files, `xmultitap-fw` and `xmultitap-standin`, in `target/thumbv8m.main-none-eabihf/release/`.

**2.2 Load the stand-in.**
- *Do:* plug the Pico 2 into its adapter, hold its BOOTSEL button and connect its USB. Load `xmultitap-standin`, for
  example `picotool load -v -x -t elf <file>` (picotool's own help, read 2026-12-23; the repository has not chosen a loading
  tool: XH-045).
- *Good:* a serial port appears. With no hub, `python3 tools/standin.py record --test l1 <port> 2 try.rec`, then
  `python3 tools/standin.py summary try.rec` shows 0 frames and nothing lost.
- *If not:* try the Pico 2 off its adapter. If it works there, the adapter is at fault.

**2.3 Load the hub.**
- *Do:* connect the debug probe to J201: pin 1 SWCLK, pin 2 GND, pin 3 SWDIO. Load `xmultitap-fw` with the probe's own
  tool. (By USB instead: a blank chip should offer itself; else hold SW201 while you short TP202 to TP106 for a moment.
  UNVERIFIED on this chip.)
- *Good:* the tool verifies the image.
- *If not:* check TP105, TP201 and TP202 (3.3 V when running), then the crystal. The probe not finding the chip at
  all: J201's pins, then the MCU's solder.

**2.4 Idle bytes, no fiber connected.**
- *Do:* scope TP402. Set the counter to ignore 10 µs after each trigger, and average for 10 s.
- *Good:* one short burst every 100 µs (§8.6). The rate is **9,999.0 to 10,001.0 Hz**, ±100 ppm, the design's
  clock limit (§7, XH-025). The status light stays dark: on unit 1 it has no use (XH-049).
- *If not:* no bursts: the firmware is not running; look at 2.3. A rate outside: stop before stage 6. The link's timing margin
  assumes this limit, so wl-sync must know.

**2.5 The ADC's cold start.**
- *Do:* scope TP105, TP303 and TP310 on one screen. Switch the supply off for 10 s, then on.
- *Good:* +5V_A is settled before the first reset pulse. The pulse comes at least 100 ms after the firmware starts, and
  +5V_A needs 14 ms [calc]. There are two pulses when both checks pass, ten at the most.
- *If not:* ten pulses: the ADC failed its check. Look at +5V_A, then TP306 to TP311 in turn.

**2.6 The ADC's start pulse at the ADC** (XH-029).
- *Do:* join hub and stand-in with the two plastic fibers: transmitter to receiver, both ways. Scope TP306 with a
  ground spring, then the ADC's pins 9 and 10 themselves. Look at TP308 as well.
- *Good:* CONVST is high for **25 ns or more** [sheet]; it is made 26.7 ns [calc]. One clean edge each way, no second crossing.
- *If not:* under 25 ns, the pulse must be made five cycles long in both PIO programs, a firmware change. Ringing that
  crosses twice: R213 is 33 Ω; try 47 Ω.

**2.7 First frames.**
- *Do:* `python3 tools/standin.py record --test p2 <port> 5 first.rec`, then run `slow.py` (at the end of this page) on it.
- *Good:* "unbroken", and:

  | Sub-slot | Reading |
  |---|---|
  | 0 | high byte `0x13`, the link format 1.3 |
  | 2, 3 | `0xFFFF`: no unit block yet |
  | 6 | bay A in mV, within 3 % of the supply less its lead (the 3 % is parts.md's allowance [calc]). Write the difference down; then the same on bay B in 7. A reading that is too **high** makes "critical" late (XH-163) |
  | 8 | `0x0003`: bay A present and supplying; no USB. Low and critical clear at 16.8 V |
  | 10 | the chip's temperature in 0.1 °C, near the room's or some degrees above (XH-046) |
  | 11, 12 | `0x8333`: threshold 819, the hub's default, as the DAC read it back. `0x8000`: the DAC has not confirmed one (XH-112) |
  | 14, 15 | the ambient sensor's reading; changes when you shade it (XH-046) |
  | 17 | `0x0032`: lockout 5.0 ms |
  | 18 | `0x0100`: the slow bus runs |
  | 22 | steady: no lost tick, no refused command |
  | 23 | 0: no microphone |
  | 29 to 35 | the booth's air and switches (5.16). With no small board: 29 and 30 `0x8000`, 31 and 35 `0xFFFF`, 32 `0x0011`, 33 and 34 `0x001F` |

- *If not:* 0 frames: scope TP401. Ticks there but no frames: the MCU. No ticks: the fiber is swapped or the
  receiver has no light. Bad frames: go to 2.8.

**2.8 Ten minutes without an error.**
- *Do:* `python3 tools/standin.py record --test l1 <port> 600 ten.rec`, then `summary`.
- *Good:* `bad_frames` 0, every `lost` count 0, `complete` true, and close to 30,000,000 `sampled_frames`
  (50,000 a second). Note the supply's current: P2's runtime rests on it. Record it with `--test p2` for 60 s before and after: sub-slot 22 must not move.
- *If not:* `lost` above 0: the stand-in or the USB, not the hub (XH-015, XH-017). Try another USB port. Bad frames:
  clean the fibers, then scope both receivers.
- *Also:* record 60 s with `--test a4`, the largest stream. No `lost` count shows that the stand-in keeps up.

**2.9 Every tick finds its own sample** (XH-043).
- *Do:* with both booth plugs in, record 60 s with `--test a6`, ten times. Run `slow.py` on each.
- *Good:* sub-slots 20 and 21 never show a 4 in any digit for channels 2 to 6, and sub-slot 27 none for channel 8.
  Reason 4 means a tick had no sample.
- *If not:* count how often. The firmware's timing needs work before stage 3.

**2.10 Core 0 finishes in time** (XH-044).
- *Do:* power off, hook the scope on **J601 pin 3**, its ground on pin 4. Power on, link up. The firmware holds this pin high
  while core 0 works on a tick and low while it only waits for the ADC, so each tick shows **two** high times: a short one, then
  a long one. Save the width of every high time, in order, from at least 50,000 frames (100,000 widths), as a CSV with one column
  `high_ns`. Run `python3 tools/frame_budget.py --r 3 high.csv`: it adds the two.
- *And when the frame starts:* TP401 against TP402, from a tick's first falling edge to the start of the frame that answers it, over
  at least 50,000 ticks. Write down the longest. The hub waits about 10.1 µs for the sample [calc], so a frame that seems to start
  sooner than 10 µs after a tick answers the tick before: add 20 µs.
- *Good:* both. PASS: the longest work is under 20,000 ns [target, §8]. And the longest start is **20 µs or less** [target]: about
  10.1 µs for the sample, 9.9 µs for building the frame. PASS alone does not show this, because it leaves the wait out. wl-sync's
  joystick sum rests on it (6.4).
- *Note:* a pulse the scope misses makes the result worse, never better. The few register reads before the pin rises are not in it.
- *Again with the add-on board:* measure the start once more when it is fitted; its frame has more to build. The board takes J601.
- *If not:* do not go on. The firmware must be made faster. No pulses at all: the firmware is not running, or is older than this pin.

**2.11 Commands.**
- *Do:* start a 20 s recording with `--test a4`. From a second terminal send
  `python3 tools/standin.py send <port> PING`, then `... send <port> PD_THRESH 819 2048`. Run `slow.py`.
- *Good:* sub-slot 13 shows opcode 2, then 1, each with result 0, and its count goes up by one each time. Sub-slots 11
  and 12 change to 819 (`0x0333`) and 2048 (`0x0800`), without the default flag. A4 (5.2) checks that the comparator follows.
- *Also* (XH-112): with a multimeter against TP106, U501 pin 6 reads 0.41 V and pin 7 1.02 V, within 60 mV [calc: 0.5 mV a
  code; the part's reference, gain and offset limits]. The two the other way round: the thresholds are swapped. Stop.
- *If not:* the count does not move: the summary's `commands` must show 2. If it shows 0, the second terminal
  did not reach the port (two programs on one port was not tried: UNVERIFIED).

**2.12 A stopped core resets the hub.**
- *Do:* with the link up, first let the watchdog run under the debugger: **clear bits 24, 25 and 26 of the register at
  `0x400D8000`** (the RP2350's WATCHDOG CTRL). They are set at reset, and they stop the watchdog while a debugger holds a
  core. Then halt core 0 only. Scope TP402.
- *Good:* frames stop, idle bytes come instead, and the hub restarts after about 50 ms [target, §7]. Then at least
  150 ms pass before samples are good [calc].
- *If not:* no restart: read the register again before you blame the firmware. Frames that go on after the halt are a
  serious fault: old data sent as new.

**2.13 The unit block** (XH-045).
- *Do:* scope the delay from TP401's falling edge to TP306's rising edge, averaged over 10,000 ticks. Expect about 40 ns
  plus a few ns [calc: 6 cycles of 6.67 ns]. Then:
  `python3 tools/unit_block.py write --unit-id 1 --delay-ns <ns> --out unit-1.bin`. Load those 32 bytes at
  `0x101FF000`, for example with the chip in USB boot mode: `picotool load -v unit-1.bin -t bin -o 0x101FF000` (not tried: UNVERIFIED).
- *Good:* after a restart sub-slots 2 and 3 read 1 and 0, and sub-slot 4 your delay.
- *If not:* `0xFFFF` in 2 and 3: the block is absent or refused. Read the 32 bytes back and compare them.

**2.14 A restart with the clock already running** (XH-113).
- *Do:* with the link up, short TP202 to TP106 for a moment, ten times, a few seconds apart. Scope TP402.
- *Good:* frames come back every time and stay. No restart by itself.
- *If not:* a hub that starts again and again: core 1 sees ticks core 0 has not answered. Pull the clock fiber: if it then stays up,
  that is it.

**2.15 The I²C bus, and a line held low** (XH-111).
- *Do:* scope U501 pins 2 (SCL) and 3 (SDA). Then, live, start `python3 tools/standin.py record --test a4 <port> 30 bus.rec`, and join
  R211's I2C_SDA end to TP106 for 5 s; let go for 5 s; the same with R212's I2C_SCL end. Run `slow.py`. Last, join SDA to TP106
  and restart the hub (TP202).
- *Good:* SCL high at least 0.6 µs and low at least 1.3 µs [sheet]; one transfer under 0.6 ms [target]. While a line is held:
  frames go on unbroken, sub-slot 21's top digit is 2 (channel 7, a fault), 11 and 12 stay `0x8333`. After it: channel 7
  measures again within a second (the second is the builder's call). Restarted on a held line: frames come, and 11 and 12 read
  `0x8000`, never `0x8333`. Let go, and they read `0x8333`.
- *If not:* a restart while a line is held: a transfer has no end. Any other channel lost: stop, and tell the firmware's builder.

**2.16 A converter that stops** (XH-110).
- *Do:* both booth plugs in. With the debugger, on the running hub, clear bit 0 of the register at `0x50300000` (PIO1 CTRL: the state
  machine that reads the ADC). Press and release the button ten times while you record 20 s with `--test a6`.
- *Good:* every channel of the ADC reads "not measured", reason 4, the lever too. **The button follows your hand** and is never
  "not measured". Then, still stopped, record again with the breakout of 5.6 in the button's wires: short pin 2 to 3, and open pin 2. Each reads "not
  measured", never a press. Pull each plug: its own input does.
- *If not:* a button that stays where it was, or a press you did not make: stop. That is a made-up press or a lost one.

---

## Stage 3: the first battery, and P1 (Task 21)

**Only when stage 1 passed whole and stage 2 has a working link.** Read the battery rules again.

**3.0 Measure the first pack before it comes near a hub** (XH-168). *The board's order rests on this figure.*
- *Need:* any good meter, 0.3 % or better. Its data sheet gives its greatest error: so many percent of the reading plus so many digits.
- *Do:* charge it full with its own charger. Take it straight off, connect nothing, wait a minute, and read its voltage at the V-mount contacts. Read which contact is plus. **For each new kind of pack again.**
- *Good:* **the reading plus the meter's greatest error at that reading is 16.9 V or less.** Write down the reading, the meter's type, the pack's number and the charger.

  | A meter good to | Good up to a reading of |
  |---|---|
  | 0.05 % + 1 digit of 10 mV | 16.88 V |
  | 0.3 % + 1 digit | 16.83 V |
  | 0.5 % + 2 digits | 16.79 V: a pack at 16.8 V would just miss |
- *If not:* try a better meter once. Still over: do not use the pack, and say so before any board is ordered or powered from it. The other device that uses this pack measures the same, and its cut-off, its hours at 0.1 A and its ripple: compare.

**3.1 Check the battery cable** (XH-022, XH-073).
- *Need:* the cable of the [case design](superpowers/specs/2026-12-20-hub-case-design.md) §7: in each plus lead, at the
  plate, a **1 A** fuse (Littelfuse 0287001.PXCN) and a **1 Ω** resistor.
- *Do:* with no pack and no hub, measure each plus lead end to end, plus to minus, and bay to bay. Put a pack on each plate
  and read the voltage and its sign at the plug.
- *And look:* **each lead under 1 m, its two wires twisted or side by side; and read the "1" on each fuse.** The meter can't tell a 3 A fuse from a 1 A one: with a resistor at +5 % it gives about 1.08 Ω, inside "good".
- *Good:* 1.07 to 1.25 Ω (1 Ω ± 5 % and the cold fuse's 0.123 Ω, plus wire) [calc]. **Under 1.05 Ω, don't plug the cable in:** the resistor is what holds back a full pack's jolt; without it 85 A are calculated through a transistor that takes 28, and with the fuse bridged too, 23 V at the 5 V converter's 18 (`hardware/gen/hot_plug.py`). No path from plus to minus.
  The pack's plus on J101's pins 1 and 4. The plate's metal joined to neither pole.
- *If not:* correct it. The hub guards against a reversed pack [sheet: the diode part takes -65 V], but do not test that.

**3.2 The first pack goes in.**
- *Do:* use a full pack (16.8 V or less, step 3.0). Scope the voltage across the 1 Ω resistor with a floating or differential probe, and TP101 on a second channel.
  Plug the lead into J101, then slide the pack on.
- *Then:* **20 cold starts on one and the same fuse.** Pack off, wait until TP101 is under 1 V (about a minute [calc]), full pack on again. Measure the lead as in 3.1 before the first and after the last, and note both.
- *Good:* the peak stays under **17 V across the resistor**; 15.5 A is expected at the most [calc], and the transistor takes 28 A
  [sheet]. **TP101 rises once and never passes 17.0 V** [calc]; 18 V is the converter's end [sheet]. The pack's protection does not trip. The hub starts, all 20 times, and the lead's resistance stays within 0.05 Ω [call].
- *Then the transistors, at room temperature:* a pack in bay A alone, then in bay B alone. The hub runs on each, and the empty bay's pin of J101 stays under 2 V (1.2 V is the most a sound transistor's leak gives [calc]); on the computer it shows as empty. ("Battery rules".)
- *If not:* over 28 A, or TP101 over 17.2 V (the first pack, an empty hub), stop. A bay that shows a battery it doesn't have: its transistor is broken; change Q101 and U101, or Q102 and U102, **both of the pair:** the short can put 16.8 V between two pins of the LM74700 that take 15 [sheet], and pull the bay to -61 to -65 V, where the part's limit is -65 [calc]. A pack that trips needs another pack type. The fuse blown: find the short, and change the
  resistor as well. **No short, and a fuse has opened in the cold starts: stop.** Then 2 A would be the next value, and the owner is asked before one goes in.

**3.3 Stop, rest and drain** (XH-010, XH-090).
- *Do:* with the hub off, put a microammeter in the pack's plus lead and the pack in. Use a pack at 12.0 to 13.0 V, too low to
  start the hub. Read the current. **Take the pack out.**
- *Good:* about 195 µA, at most 320 µA [calc: 1.1's sum, with 97 to 105 µA in the divider at this voltage].
- *If not:* more means a leak on VBUS. Never leave a pack in this hub.

**3.4 P1: one hundred hot swaps** (XH-035, XH-047).
- *Do:* full packs in both bays. Connect everything that draws power: the ambient sensor, both booth plugs, both
  microphone test plugs (4.1), light on both photodiodes. Record: `python3 tools/standin.py record --test p1 <port>
  <seconds> p1.rec`. Pull the supplying pack 100 times, each time putting it back. Vary it: slow, fast, and with
  the other pack at 13.2 to 14.4 V. Scope TP101 for some of them. Then `python3 tools/p1_hot_swap.py p1.rec`.
- *Good:* PASS: at least 100 changes of bay, no frame lost, no reset [target, §13]. **TP101 never passes 17.5 V:** with one full pack in, up to 17.1 V is expected when the other goes in [calc]; over 17.5 V stop. TP101 stays above 11.51 V; the
  simulation gives 12.56 V with the other pack at 13.2 V and the greatest load [sim].
- *Also:* with 1.1 V or more between the packs, the bay the hub reports must be the one that carries the current. With less it may be wrong, and the script may
  miss or add a change (XH-160): use packs 1.1 V apart for the count. Look with a clamp meter at equal voltages too, and write down what each carries.
- *If not:* a reset with TP101 above 11.51 V is not the battery path: scope +5V0 and +3V3. Below it: the bulk capacitors
  C105 and C106, or the diode parts. A wrong bay: the firmware's rule needs replacing.

Test P2 takes two to three days. Do it after stage 5 (step 5.10), or beside another task.

---

## Stage 4: the microphones, A1 and A2 (Task 19)

From here the hub runs on its packs, joined to the bench by fiber only. No USB cable, no supply, no scope ground.

**4.1 Make two test plugs** (XH-093).
- *Why:* the hub marks a microphone that draws less than 3.1 mA or more than 7.0 mA "not measured". A bare 150 Ω draws
  nothing, so A1 and A2 would be REFUSED. The scripts say so, with the hub's reason and the current it read.
- *Do:* in each XLR plug: 150 Ω from pin 2 to pin 3, and 4.32 kΩ from pin 2 to pin 1 and from pin 3 to pin 1, metal film,
  the pair matched to 0.1 %. Leave the shell off pin 1.
- *Good:* each plug draws 4.80 mA from the phantom supply [sim, calc]. Its source resistance is 147 Ω in place of
  150 [calc]. No plug has been built.
- *Its own noise:* the 4.32 kΩ resistors carry current, so they make some noise of their own. Under 2 % of it reaches the input
  [sim]. How much they make is in their data sheet, not read here (UNVERIFIED): hence metal film, never carbon or thick film. It
  adds to the hub's noise, so it can fail a good hub but not pass a bad one.

**4.2 The phantom supply** (XH-004).
- *Do:* measure pins 2 and 3 against pin 1, first with nothing plugged in, then with the test plug. Read sub-slot 23.
- *Good:* open 12.05 V; loaded 10.37 V on each pin [sim, and calc for this plug]. The two pins alike within 0.1 %. Sub-slot 23 reads `0x3030`, 48 (4.8 mA) in each
  byte, within 2 (the amplifier's 1 % and the MCU's supply; the limit is the builder's call).
  Whether 680 Ω a leg is what the P12 standard asks is UNVERIFIED.
- *This is the plug's own check.* Do not go on to 4.3 or 4.4 before sub-slot 23 is right.
- *If not:* one pin low: a feed resistor. Both low: the clamp D715 or D716, or the 10 Ω shunt.

**4.3 A2: gain and band** (XH-020). Do it before A1, which uses the gain.
- *Do:* take the 150 Ω out of the plugs. Drive pins 2 and 3 from a balanced generator of about 150 Ω, through one capacitor of
  220 µF, 25 V or more in each leg, plus side to the hub: the pins stand at 10.4 V. Measure `vin_rms` **at the pins**, with
  the DM3068, 0.22 % there. Play 1 kHz at 50 mV rms (1.69 V rms out, 2.39 V peak, against +5.00 and -4.75 V [calc]), then tones from 20 Hz to 20 kHz
  at the same 50 mV, then 30 to 99 kHz (not 50 or 100 kHz: they fold to zero), then 1 kHz at 150 mV rms to clip. Write the tones file.
  **Unplug the meter once during the 1 kHz tone: the hub's reading must not change.** The meter's case is on the mains, so a change means it feeds hum or
  loads the pins. Record with `--test a2`; `python3 tools/a2_mic_band.py --tones tones.json a2.rec`.
- *Good:* PASS: gain ×34 ± 2 % (33.83 [calc]); flat within ±0.5 dB from 20 Hz to 20 kHz; 30 to 100 kHz at least 60 dB down;
  clean clipping at both ends, to code 32767 and to -31129, never "not measured" [target, §13].
- *If not:* a droop or rise near 20 kHz: this ADC's own filter differs from its typical value. The filter taps are then
  made for this hub, as the PI decided. Keep the tones either way: that work needs them.

**4.4 A1: noise. The PI's acceptance test.**
- *Do:* both test plugs in, whole, with the 150 Ω. On packs, lid on if there is one, 60 s:
  `python3 tools/standin.py record --test a1 <port> 60 a1.rec`, then `python3 tools/a1_mic_noise.py --gain <A2's> a1.rec`.
- *Good:* PASS: **2.8 µV rms or less**, input-referred, A-weighted [target, §13]. Expect 2.34 µV typical and 2.78 µV at
  the worst [calc], so there is little room.
- *If not:* **tell the PI**: it trades against the gain he chose. First rule out the bench: other gear off, plugs swapped
  between the inputs. Then the plug: put two 8.66 kΩ metal film in parallel for each 4.32 kΩ, from another maker. The
  same reading clears the plug; a lower one means its resistors were part of it (XH-093). Then look at the
  spectrum for single tones: a tone that moves with the ADC's clock is
  the phantom sense lines' coupling (XH-087); hum at the converters' beat is XH-024; noise that falls when
  the phantom draw is lowered (not under 3.1 mA) is the +12 V feed (XH-069).

**4.5 Does the 3.3 V supply's noise reach the signals?** (XH-166)
- *Why:* U109 is a TLV70233 since 2026-12-27, with more noise than the part it replaces: about 90 µV at 3.3 V [calc, from 48 µV at 1.8 V]. It feeds the ADC's digital side.
  4.4 passes only if the ADC holds enough of that back, and no data sheet says how much it does.
- *Do:* 4.4's set-up. Signal generator through 100 µF (plus toward the hub) and 47 Ω to TP105 (+3V3), its ground on AGND beside the ADC. At 1 kHz, raise it until the scope, AC-coupled at
  TP105, shows a clean tone of about 1 mV rms; stay under 20 mA. Write the volts down, record 60 s, then `tone.py` on both microphone channels. The same at 100 Hz, 5 kHz and 15 kHz, and once with the
  generator off.
- *Good:* the tone in the record is at least **18 dB** under the one at TP105 (under an eighth) at each frequency, on both channels. Then 90 µV adds less than the 11 µV that 2.78 µV × 34 leaves under
  2.8 µV × 34 [calc]. And 4.4 passes.
- *If not:* note the frequencies, and compare 4.4's reading. If 4.4 fails too, U109 is swapped for a **TPS7A2033PDBVR** (same pins, same pads, 7 µV; due at DigiKey on 13 May 2027), and 4.4 and 4.5 are done again. If 4.4
  passes all the same, write both down: the swap is then the PI's choice.

**4.6 Is the pack itself quiet?** (XH-169) The chosen pack holds a USB converter of its own, and its maker gives no noise figure. The board's 5 V converter also ripples 1.7 times as much at 16.8 V as it did at 8.4 V [calc], above hearing, and is in no noise figure of 4.4.
- *Do:* 4.4's set-up, 60 s each: on one full SWIT PB-M98S; on the other bay with a second one; then on the bench supply at 16.8 V and at 13.5 V, its output floating. `a1_mic_noise.py` on each record, and look at each spectrum for single tones up to 20 kHz.
  Scope TP101 on the pack, AC-coupled, for its ripple.
- *Good:* pack and bench supply within 0.05 µV of each other [call], every run at 2.8 µV or less, and no tone on the pack that the bench supply lacks.
- *If not:* a tone or more noise on the pack alone is the pack's converter: try another pack, then a pack without USB, and **tell the PI before more packs are bought.** The same excess on the bench supply at 16.8 V and not at 13.5 V is the board's own converter: note its frequency (XH-024).

---

## Stage 5: the other inputs, and P2 (Tasks 20 and 21)

**5.1 A3: the Tilt input.**
- *Do:* a steady supply of 0 to 5 V, settable to 10 mV, its current limit at 20 mA, on J801, the DM3068 across it on its 20 V range: **the meter is the reference, not the supply's display.** Record `--test a3` while you apply 0.000, 0.125, 0.250, 1.000, 4.000 and
  5.000 V, each within 10 mV and the last not above 5.000 V, then an open input, at least 1 s each. Write the steps file, with the meter's readings as `volts`. `python3 tools/a3_tilt_dc.py --steps
  steps.json a3.rec`. From the first run take the two readings at 0.125 and 4.000 V, in codes (volts × 32768 / 5),
  each corrected to exactly 0.125 and 4.000 V: add 6553.6 × (0.125 or 4.000 minus the meter's reading).
  Write them: `python3 tools/unit_block.py write --base unit-1.bin --tilt <a> <b> --out unit-1.bin`, load it as in
  2.13, and run A3 again.
- *Good:* the second run PASSes: within **2 mV less the meter's own error** at every voltage (1.7 mV at 5 V; 0.004 % of the reading and 0.0005 % of the 20 V range [sheet]), an open input within 5 mV, the three levels told
  apart [target, §13].
- *If not:* the block is refused if a point is more than 0.25 V out: then the input itself is wrong. An open input over 5 mV:
  the 1 MΩ to ground or a leaking protection part.

**5.2 A4: photodiode scale and edges** (XH-032, XH-075, XH-050).
- *Do:* an FDS100 on J804 and J805, one LED on both. Glass fibers from the hub to the stand-in. Scope the LED's drive and
  the stand-in's edge line (Pico pin 6 for PD1, pin 7 for PD2). Record `--test a4` through at least 10,000 LED
  steps. During it send one `PD_THRESH`, and once pull one glass fiber for some seconds. Save the scope's delays
  (column `delay_ns`). `python3 tools/a4_photodiodes.py --delays delays.csv --pulled 0 <from> <to> a4.rec`.
- *Good:* PASS. The delay has no limit; it is recorded. Expect about 0.7 µs from the comparator's input capacitor
  [calc], and 50 to 140 ns from the fiber parts [sheet]. Dark reads 0 V, and the TIA gives 2 V for 11 µA [calc, 180 kΩ].
- *If not:* no edges at all: the threshold (sub-slots 11, 12), then the glass fiber. Edges but no waveform: the ADC side.

**5.3 One edge for a slow ramp, and the hysteresis.**
- *Do:* ramp the light up and down in 1 ms, then very slowly. Count the edges. Read TP801 (then TP802) at each edge.
- *Good:* one rise and one fall per ramp [sim]. The two levels lie about 39 mV apart at TP801 [calc: 24 mV made on the board and
  the chip's own 6 mV, 15 mV here]. Record it per unit. The rise comes near 1.00 V at the default; several per cent off is
  normal for the threshold chip.
- *If not:* more than one edge: a clock line is kicking the comparator. Record the ramp's speed and the count.

**5.4 The photodiode input at 10 kHz** (XH-032).
- *Do:* no photodiode. A generator through 180 kΩ into J804, -1 V DC with a 0.5 V rms sine on it. Record `--test a4` at
  1 kHz, then at 10 kHz, the same drive. Run `tone.py` (end of this page) on channel 5, then the same on J805, channel 6.
- *Good:* 10 kHz against 1 kHz is **+0.10 to +0.36 dB** [calc], or down to -0.11 dB if the ADC's filter is 10 % low.
- *If not:* below -0.11 dB the whole path may miss the PI's 1 dB at the NI. Keep the figure and tell wl-sync.

**5.5 The light in the edge fibers** (XH-026).
- *Need:* an optical power meter for 820 nm, and the fiber, length and coupler as they will be installed.
- *Do:* light the photodiode so the edge line stays lit. Read the power at the fiber's far end. Do both lines.
- *Good:* **-24.0 to -10.0 dBm**, the receiver's window (§5.4). Expect -22.3 to -11.5 dBm [calc].
- *If not:* too low: clean the ends, then the coupler. Too high: the 43 Ω resistor must rise.

**5.6 A6: the lever and the button.**
- *Need:* a breakout between the harness and J901, so that it reaches both inputs: a switch in each of the eight wires, and a lead to short any two. For the lever a 1 kΩ potentiometer from pin 6
  to pin 8, its wiper to pin 9, with pin 7 joined to 6 and pin 4 to 8 at the potentiometer. For the button 732 Ω in series with a **normally closed** switch from pin 2
  to pin 3, 5.9 kΩ across the switch, and pin 1 joined to 3. The firmware must be one for that contact, `BUTTON_N` high = pressed (built after 2026-12-23): an older one takes
  rest for a press, and one from before `BUTTON_FAULT_N` was read takes faults for presses too.
- *First:* hands off, the button reads released; held down, pressed. **The other way round, the contact and the firmware do not match: stop.**
- *Do:* record `--test a6`. Turn the lever from 10 to 90 % and back. Send `LEVER_THRESH 20000 1000` and turn it again.
  Press and release the button; tap it in under 5 ms; bounce it. Hands off, pull the button's plug, put it back; then the lever's. **The other input must stay measured throughout.** `python3 tools/a6_booth_inputs.py a6.rec`.
- *Then the faults, a new record each, 2 s apart, hands off the lever and the button:* pin 6 to 8; pin 9 to 8; pin 9 to 6; pin 2 to 3; pin 2 to 6. Open pin 6, 7, 8, 9,
  2, 3, 4 and 1 in turn. Do the button's ones both pressed and released. Run `python3 tools/a6_booth_inputs.py --fault lever fault.rec`
  for the wires of the lever (4, 6, 7, 8, 9), `--fault button` for those of the button (1, 2, 3, and 2 to 6). Last, pull each plug and push it in
  slowly, a recording each: `--fault button`, `--fault lever`.
- *Good:* PASS [target, §13]. By default "pressed" sets at 2.50 V and clears at 2.25 V. A tap shorter than 5 ms reads as one
  press of 5.0 ms. Each fault reads "not measured" on its own input, and the other input stays measured. The short of pin 6 to 8 takes about 31 mA
  [calc], and +12V_A does not move.
- **The script fails any press, release or threshold crossing in the 10 ms before a "not measured".** This is the
  error the circuit exists to stop. If you did press just before you pulled a plug, run it again with `--on-purpose button:<frame>`, the
  frame it printed. Never do that for a fault recording: your hands were off. Repeat the recording instead.
- *Also:* scope TP902 (BUTTON_LEVEL): about 0.83 V released and 2.48 V pressed [calc]; 0 V shorted, 3.3 V open. With a steady 2 V note how far channel 8 wanders.
- **The lever's reason** (sub-slot 27, last digit, `slow.py`): **1** for pin 4 or 8 open and for the lever's plug out, **2** for its other faults, and for 5 ms after a plug goes in.
  The hub cannot tell a plug that is out from a broken wire 4 or 8.
- *If not:* one fault not flagged: the table names its comparator. A wrong state in any frame is serious: stop.

  | Fault | What must flag it | Fault line |
  |---|---|---|
  | 2 to 3 | U901, the 1/8 threshold (output pin 14) | BUTTON_FAULT_N |
  | 2 to 6; pin 2 or 3 open | U901, the 7/8 threshold (output pin 1) | BUTTON_FAULT_N |
  | 9 to 6 | U903, 93 % (output pin 2) | BOOTH_FAULT_N |
  | 9 to 8; pin 9 open | U903, 7 % (output pin 1) | BOOTH_FAULT_N |
  | 6 to 8; pin 6 or 7 open | U903, supply too low (output pin 14); its position thresholds may trip too | BOOTH_FAULT_N |
  | pin 4 or 8 open | U901's fourth, the lifted ground (output pin 13); for pin 8 others may trip too | BOOTH_FAULT_N |
  | none of these | U903, supply too high (output pin 13): step 5.11 | BOOTH_FAULT_N |

  Five outputs share BOOTH_FAULT_N, so a low line does not say which pulled it. **Pin 4 open reads "not measured" from the presence pin alone**, so for the
  fourth comparator scope BOOTH_FAULT_N itself (U903 pin 13): it must go low.

**5.6b The add-on's plug in the lever's socket.** *Only once an add-on board and its force sensor exist.*
- *Do:* put the force sensor's M12 plug into the lever's socket, record 20 s with `--test a6`, and take it out.
- *Good:* the lever and the button read "not measured" all the time, reason 1 or 2, also changing between them. **Never a position and never a press.** (Three things hold BOOTH_FAULT_N low, each enough: the sense contact open, the position contact open, over 0.41 V on the presence contact [calc]. The plug: supply 3, return 5, 7 and 8, force 1, pressure 2.)
- *If not:* one position or press: stop, and the two plugs get different keys.

**5.6c Before an add-on board is plugged into J601: U107's heat, and the two 1 ohm resistors.** *Only once an add-on board exists; do it with that board still out.* **The add-on isn't used with an animal until the cut-off and the insulation of its sensors are settled.**
- *First:* step 0.4 found **R602 and R603, 1.0 Ω each** (CRCW12061R00FKEAHP). **Without both, or with a 0 ohm link in one, the add-on isn't plugged in:** a shorted ribbon would pull the hub's supplies 3 to 5 V below ground.
- *Do:* the case closed, the hub on its highest pack or 16.8 V, a thermocouple on top of U107 (+5V_A, TPS7A4901) and one in the air beside the hub inside the case. Load J601 pin 9 to pin 10 with 68 Ω, 1 W, outside the case, which makes about 100 mA with the hub's 25; when it is steady, with 45 Ω, 1 W: about 136 mA. Current = the
  voltage across R603 over 1.00 Ω, plus 25 mA.
- *Write down:* the air's temperature, the load in mA, +14 V, the minutes until the top moves by less than 1 °C in 5 minutes, the top's temperature. **Junction = top + 3.7 °C/W × P**, with P = (+14 V − 5.0 V) × load (TI SBVS121E, ψJT), about 1.2 W, so 4 to 5 °C over the top. **Heat resistance = (junction − air) / P.**
- *Good:* 63.4 °C/W or less, TI's figure, which 125 to 129 °C at 45 °C of air were calculated with. 125 °C is the part's absolute maximum: **stop at 115 °C on the top.**
- *If not* (more than 63.4 °C/W): **the add-on's leak of up to 80 mA is no longer accepted, and the add-on isn't used** until that is settled. Tell the owner.
- *After any short on the add-on's ribbon:* before data is trusted, check the converters on **both** boards against a known voltage, the hub's ADC (5.1, 5.6, 5.9) and the add-on's own. Each may be damaged and still convert.

**5.7 The comparator during the lockout** (XH-086). No test in the repository covers this rule.
- *Do:* default settings. From an arbitrary-waveform generator into the lever input: 1.0 V, then 3.0 V for 1 ms, 2.0 V for
  1 ms, 2.4 V for 20 ms, then 1.0 V. Record `--test a6`.
- *Good:* bit 0 sets with the 3.0 V and **clears exactly 5.0 ms later** (§8.8). The comparator saw the 2.0 V although reports
  were locked; 2.4 V alone would clear nothing.
- *If not:* bit 0 stays set until the 1.0 V: the comparator was frozen. A firmware fault, against §8.8.

**5.8 The ADC's passband at 10 kHz** (XH-021). The plan puts this in Task 22, with test L4. The hub's part can be read now;
wl-sync's budget waits on it.
- *Do:* a 2 V DC level with a 1 V rms sine into the lever input. Record `--test a6` at 1 kHz and at 10 kHz, the same drive.
  `tone.py` on channel 8.
- *Good:* 10 kHz is **0.23 to 0.25 dB** below 1 kHz [sim, calc]. wl-sync's photodiode figure assumes 0.25 dB, and stands up
  to 0.46 dB if the filter is 10 % low [calc].
- *If not:* past 0.46 dB below, tell wl-sync: its 1 dB limit loses its margin.

**5.9 The joystick inputs and the ambient sensor.**
- *Do:* 0, 2.5 and 5 V on J802 and J803; read whole frames with `python3 tools/standin.py record <port> 1 all.rec`. Unplug
  the ambient sensor, then plug it in again.
- **The ambient cable at its real length,** 5 m at most, best plugged in with the hub off (live, `amb`'s supply gets 4.8 V at most of the 6 it bears [calc]) (XH-170; it has no twisted pairs; parts.md, "PCA9615"). *Do:* with the final cable, sockets and leads, scope each pair's difference at both PCA9615s; then record whole frames for an hour with the lever, the
  microphones and the radio devices running and the cable lying beside the others. Again with a 3 m cable, for margin.
- *Good:* clean edges, each crossing zero once; not one "not measured" on channel 7, the climate or the door in the hour [call].
- *If not:* load the slow build (`cargo build --release -p xmultitap-fw --features slow-bus --target thumbv8m.main-none-eabihf`, at most 111 kHz) and repeat. If that fails too, make a cable of shielded wire with four twisted pairs, 100 Ω, 26 AWG.
- **No bus pin above `amb`'s own supply.** *Do:* with the same cable, scope each bus pin of `amb`'s PCA9615 (both wires of each pair) against `amb`'s ground, and `amb`'s own 5 V behind its diode on a second channel. *Good:* no pin stands above that supply at any moment. *Why:* NXP's data sheet asks for it, and `amb`'s supply
  may be as low as 3.4 V. In the simulation the pins stay below it, but a chip that drives harder than typical isn't covered. *If not:* the ambient cable isn't used until that is settled.
- *Good for the rest:* channels 3 and 4 follow (no limit in the design; expect some mV). Without its sensor channel 7 reads "not measured",
  reason 1, never 0 lux. Plugged in again under room light, its first measured value is the room's, never 0 lux (XH-114). A whole-frame recording always has a `lost` count: USB is too slow for it.
- *If not:* the I²C lines or the ambient cable (XH-046).

**5.10 P2: a whole discharge, once for each pack type** (XH-010).
- *Need:* a pack whose maker states over-discharge protection, full. 25 GB of free disk [calc]. Someone near at the end.
- *Do:* one pack, alone in bay A, with the session's load. Record until the hub stops, with more seconds than it can last:
  `python3 tools/standin.py record --test p2 <port> 300000 p2.rec`. This is the one run
  that goes past "critical" on purpose. **When it stops, take the pack out at once.** Read its voltage then, and after 1, 10 and
  60 minutes. **Leave the recording running for 10 s or more after the stop, then end it with one Ctrl-C:** it closes with a
  command that proves it outlasted the hub. Without that the script cannot tell a stop from a recording cut short, and refuses
  the run. `python3 tools/p2_discharge.py --bay A --pack "<model>" p2.rec`.
- *Good:* a runtime and a table; no limit is set (45 to 49 h at 2 W on the 98 Wh pack, about 15 h at the greatest load, [calc] from assumed currents). "Critical" showed before the hub
  stopped. The hub stopped once: the script says "STARTED AGAIN" if not.
  **At rest the pack stays under 13.05 V**, the lowest start voltage [calc]: how far
  cells recover is UNVERIFIED, and this reading settles it. The pack is not under its maker's limit.
- *If not:* a pack that recovers past 13.05 V could make a hub start, stop and start again: raise the start voltage before any session.
  A pack that cuts off before the hub does is safe, but set "critical" above it.
- *Then:* the table replaces the placeholders in the firmware, a normal change with its tests. "Critical" keeps its two voltages beside it (design §9).
  Read off the run how long the pack took from 14.00 to 13.60 V: too short to fetch a fresh pack, and "low" must come earlier (XH-162).
  The curve also decides whether one "critical" for every pack is enough (XH-161).

**5.11 The lever's supply, too high and too low.** Nothing has tested the "too high" comparator before this, not even a simulation.
- *Need:* 5.6's breakout and potentiometer; the bench supply, its limit at 20 mA. Never over 5.8 V, and mind the polarity: below 0 V breaks U902.
- *Do:* hub off and bench supply off: open pin 6 with the breakout, and wire the bench supply to the potentiometer's supply end, and so to pin 7, its
  minus on pin 8. Potentiometer at half travel. Hub on first, link up, then the bench supply at 5.0 V. Read TP303 (+5V_A). Raise the supply slowly until channel 8 reads "not measured"; note it. Go back to 5.0 V, then lower it until it does
  so again. Record both with `--test a6`; `python3 tools/a6_booth_inputs.py --fault lever supply.rec`. Bench supply off before the hub.
- *Good:* too high at **1.07 to 1.11 times TP303** (5.45 V at 5.00 V) and too low at **0.87 to 0.91 times** (4.44 V) [calc]. Between the two the lever reads as measured.
  Reason 2 both times. The button never changes.
- *If not:* only "too high" missing: U903's fourth comparator (pins 10, 11, 13) or its divider (R922 to R924). Do not use a lever until it is right: a wrong supply would go unseen.

**5.12 The early warning of a dying lever supply.** A lever supply that dies must be flagged before the sensor's voltage moves (R925, R926, D911).
- *Need:* the electronic load from pin 6 to pin 8, beside the 1 kΩ potentiometer; scope on TP901 (BOOTH_5V, against TP305) and on U903 pin 13 (BOOTH_FAULT_N).
- *Do:* hub running, link up. Raise the load from 0 in 1 mA steps, to 20 mA at most. It lowers BOOTH_VIN, the regulator's input, through its 390 Ω (R914). Note the load and TP901 when the line falls. Then
  switch the load from 0 to 18 mA at once and save the picture.
- *Good:* the line falls with the load at about 9 to 12 mA, 14 to 17 with the potentiometer's 5 [calc], **while TP901 still holds 4.82 V or more**. In the step the line falls first, TP901 after it. Write down
  by how much. (A feed cut dead was simulated only: flagged 6.4 ms after the cut, before the output sags.)
- *If not:* TP901 sags before the line falls: a dying supply would send wrong positions as measured ones. Stop. Check D911, R925 and R926.

**5.13 Water in the button's cable, a bad contact, and pin 2 on pin 9.** These are the known limits, measured on purpose. **Some results are wrong states by design: write them down, do not repair them.**
- *Need:* 5.6's breakout and its normally closed button; resistors of 150 Ω, 1 kΩ, 2.2 kΩ, 3 kΩ and 6.8 kΩ, 1 %.
- *Do:* each row below, a recording each, `--test a6`, the fault 2 s on, 2 s off; first hands off the button, then with it held down throughout. The lever stands at 80 % but where a row says otherwise.
  Run `python3 tools/a6_booth_inputs.py --fault button leak.rec` on each: its "button:" line counts the presses ("sets") and releases ("clears").
- *Good* [calc]:

  | From pin 2 | Button up | Button down |
  |---|---|---|
  | 150 Ω to 3 | not measured | not measured |
  | 1 kΩ to 3 | released | **released: a hidden press**, expected |
  | 3 kΩ to 3 | released | **released: a hidden press**, expected |
  | 6.8 kΩ to 3 | released | pressed |
  | 1 kΩ to 6 | **pressed: false**, expected | not measured |
  | wire 2 opened, 2.2 kΩ across the break | **pressed: false**, expected | pressed |
  | short to 9, lever at 10 % | released | **released: a hidden press**, expected |
  | short to 9, lever at 50 % | **pressed: false**, expected | pressed |
  | short to 9, lever at 80 % | not measured | not measured |

  The script says FAIL wherever the button did not go "not measured". But for the rows that say "not measured", **that FAIL is the expected answer**. A film hides a held button
  from 330 Ω to 3.3 kΩ, 305 Ω to 3.6 kΩ at the worst.
- *If not:* **a film to pin 3 that reads as a press with the button up is not one of the limits: stop.** The contact is the normally open one, or the firmware is old. 150 Ω not flagged, or 6.8 kΩ hiding a
  press: the thresholds are off; check U901's divider (R907 to R910) against TP902.
- *What stays true in every session, and what to do about it:*
  - **Water can hide real presses.** If an animal seems to stop pressing, dry and check the plug and the button before you blame the animal.
  - **A corroded contact (about 2 kΩ or more) reads as a steady press.** A button that stays pressed with nobody there is a bad contact: change it.
  - **Water in a plug cannot join the button's wire to the lever's**: each has its own (parts.md, "Two sockets: what that ends, and what it does not"). The rows for pins 6 and 9 above now stand for both cables damaged, or liquid
    inside the case: still a false press with the lever at 33 to 58 % of its supply.
  - **Cap a booth socket that is not in use.** The button's, open and wet, can read as a press.

**5.14 The door and the spare switch, with a meter.** Needs no firmware: the ambient board, revision B, and its cable from the running hub.
- *Need:* two plugs for J103 and one for J104, their leads each ending in 470 Ω in series and 2.2 kΩ across a contact (parts.md, "The
  booth's switches and air"). First, without the cable: a meter across J103's pins, plug out, reads no short.
- *Do:* the voltage from J103 pin 1 to pin 2 with the contact closed, open, the plug pulled, and the lead's two wires joined. Then J104 the same.
- *Good* [calc]: **1.06 V closed, 2.40 V open, 3.30 V pulled, 0 V joined**, closed and open within 6 %, the supply within 2 %. The light reading (5.9) goes on through all four.
- *If not:* 3.30 V at "open" is a missing 2.2 kΩ (it reads as a cut lead); 0 V when closed, a missing 470 Ω (it reads as a short).

**5.15 The air sensor, with a meter. A gate: its cut test must pass before the board is used.** TI does not specify the outputs of a sensor
without its supply, so only this step shows what that cut reads.
- *Do:* its board on the lead, in still air for 30 minutes beside a hygrometer and thermometer you trust. At J102 read pins 1, 2 and 4 against pin 3.
  Divide 2 and 4 by 1. %RH = -12.5 + 125 × (pin 2 / pin 1); °C = -66.875 + 218.75 × (pin 4 / pin 1). Breathe on the sensor from 10 cm.
  Then pull the plug. **Then cut each wire of a spare lead singly**, joining it again before the next: supply, humidity, ground, temperature. Write
  down pins 1, 2 and 4 for each after a minute.
- *Good:* within 2.5 %RH and 0.3 °C of the instruments, beyond their own error [sheet]. Pin 1 between 3.1 and 3.4 V [calc]. Humidity rises with the
  breath. With the plug out pin 2 of J102 falls to 0 V and pin 4 rises to pin 1, and the light reading does not stop.
  As shares of pin 1 [calc]: **ground cut, pin 4 at 0.69 or more; supply cut, pin 2 under 0.09 or pin 4 outside 0.306 to 0.534** (likely pin 2 near 0.05, not proven); temperature cut, pin 4 at 0.94; humidity cut, pin 2 under 0.03.
  A meter of 10 MΩ lowers these by 0.03 at the most.
- *If not:* **any cut that leaves pin 4 between 0.306 and 0.534 and pin 2 between 0.09 and 0.91 of pin 1 passes for air: stop**, the board needs its pull resistors changed. The supply wire is the likeliest. Two faults still look like air and no band finds them: humidity joined to temperature, and a poor contact in the supply or ground wire; so wiggle each contact and see that nothing moves. Humidity off after soldering: rehydrate it first (parts.md, "Handling the air sensor"). Both off: the board is too near something warm.

**5.16 The new parts on the bus** (XH-121, XH-125).
- *Do:* scope SDA and SCL at R107 and R108 of the ambient board. Each state of 5.14 and 5.15 again, read in the record. Pull the air
  lead, the door's and the whole cable, one at a time.
- *Good:* edges under 300 ns [sheet]; about 0.12 µs [calc]. Low levels at the converters under 0.3 of the supply. The record (`slow.py`, sub-slots 29 to 35;
  design §8.7 gives the bits) names each state: the low byte of 33 (door) and 34 (spare) is `0x01` closed, `0x02` open, `0x03` pulled, `0x04` joined;
  29 and 30 are 0.01 °C and 0.01 %RH and agree with 5.15's meter within 0.3 °C and 0.3 %RH [calc]. The air lead pulled: 29 and 30 `0x8000`, 32 `0x0011` (reason 1).
  With 5.15's spare lead, one wire cut at a time: 32 `0x0088` for the temperature, `0x0022` for the humidity; the ground and the supply must give `0x0088`, `0x0022` or `0x0011`; 29 and 30 `0x8000` each time. The whole cable:
  33 and 34 `0x..1F` as well. A pulled lead is never open, closed or a temperature. The light goes on but for the whole cable.
- *If not:* slow edges: more capacitance than assumed (parts.md, "The bus").

**5.17 A1 again, for the slow bus's noise** (XH-121).
- *Do:* 4.4's set-up, but **each 150 Ω plug at the far end of a real microphone cable**, not at the hub, where it would miss what the cables pick up. The ambient
  board on its cable, with the door's, the spare switch's and the air sensor's leads attached, all beside the microphone cables as they will lie in the booth. Three runs of 60 s, twice round:
  the bus idle; the light sensor alone; everything on.
  Stopped is `python3 tools/standin.py send <port> SLOW_BUS 3 90`, sent just before the recording; the light alone is `... SLOW_BUS 2 90`. It ends by
  itself after the 90 s, or at `... SLOW_BUS 1 0`. Sub-slot 18's high byte must read `0x03` (or `0x02`) in every frame that carries it, `0x01` with everything on: `slow.py` shows it.
  Then the same three for the lever, Tilt and both photodiode inputs, held at a steady level.
- *Good:* each run inside its own test's limit (A1: 2.8 µV). The three agree within the spread between the two rounds. No line in the spectrum at the light's
  about 154 readings a second, the door's 20, or their multiples, that the idle run lacks.
- *If not:* write down which run and which line. Slower door and air readings, or readings moved away from the ADC's samples, are firmware changes.

---

## Stage 6: with wl-sync's rev B board, L1 to L4 (Task 22)

*Need:* that board, with link format 1.3 in its firmware and `golden/link-v1.3/` passing there (XH-124). The fibers and the wall
crossing **as installed** (XH-006).

**6.1 L1: the link's margin, and 8 hours** (XH-008).
- *Do:* scope the eye at both receivers' outputs (the hub's is TP401). Measure from the sampling instant to the nearer edge.
  Then run 8 h: `python3 tools/standin.py record --test l1 <port> 28900 l1.rec`, then
  `python3 tools/l1_link_margin.py --eye-margin-ns <ns> l1.rec`. The script reads the stand-in's
  recording; with the rev B board, use the board's own counters too.
- *Good:* the eye open at the sampling instant with room to spare (wl-sync calculates 3.22 ns at 25 MBd), and **no CRC error in
  8 h** [target, §13].
- *If not:* clean, then shorten the fiber. If it stays marginal, both ends go to 12.5 MBd with the alternate layout. The hub does not
  send that yet (XH-011). There also measure the margin of frames with no idle, and the two clocks' difference.

**6.2 L2: delay and jitter** (XH-012).
- *Do:* scope TP401 to TP306 over at least 10,000 ticks, column `delay_ns`. `python3 tools/l2_sample_delay.py l2.csv`.
  Then measure the gap between the three CONVST pulses of one frame.
- *Good:* jitter **10 ns rms or less** [target, §6]; about 1.9 ns from the clock's steps alone [calc]. Gaps of 6.667 µs each. A
  first gap 6.7 ns short is the known open question.
- *Then:* write the mean delay into the unit block (2.13). It replaces that step's figure. A short first gap: drop one cycle in
  `sample_timer_config`.

**6.3 L3: pull each fiber.**
- *Do:* record the board's nine outputs on the NI. Pull the clock fiber, put it back; then the data fiber.
  `python3 tools/l3_fiber_pull.py --fiber <name> --pulled-at <s> --reconnected-at <s> l3.csv`.
- *Good:* all nine at -4.90 V or lower **within 5 ms**, and back afterwards [target, §13].
- *If not:* a held last value is the worst fault this link can have. Stop, and tell wl-sync.
- *Also:* a tick with a dark stop bit gets no answer from the hub. Agree with wl-sync that its board counts that as a lost tick (XH-048).

**6.4 L4: joystick and lever latency** (XH-021).
- *Do:* a step at J802, then at the lever input, to the board's DAC settled; at least 10,000 steps each, column `latency_us`.
  `python3 tools/l4_joystick_latency.py --input joystick-x l4x.csv`, and `--input lever`.
- *Good:* the 99.9th percentile is **100 µs or less** [target]. Expect about 73 µs [calc]. The hub's filter takes 19.9 µs of it, 22.1 µs if
  its cutoff is 10 % low [calc].
- *And the passband at 10 kHz:* do 5.8 now if you have not, and compare it with the board's own droop.
- *If not:* split it: tick to frame (2.10), then the board. Tell wl-sync.

**6.5 Three checks at the NI** (§13).
- *Do:* repeat A1, A3 and A4's pulled fiber, read at the board's outputs by the NI.
- *Good:* A1's figure recorded; Tilt within **5 mV** at every voltage; a pulled edge fiber raises "edge line dead" [target].
- *If not:* good at the link but bad here: the board, not the hub.

The second hub may be assembled after L1 to L4 pass (§3), when the PI orders it.

---

## Stage 7: the case

Do this when the case arrives; it may run beside stages 4 to 6. **Cut and drill nothing before 7.1 has passed.** The hub must be in its
case before stage 8.

**7.1 Measure the case and the connectors** (XH-084, XH-085, XH-039).
- *Do:* on the case: the front datum, the opening's height and center, the inside height. On real parts: the BNC's body and flat, the
  three round sockets, and their plugs side by side with a BNC between fingers (XH-104).
- *Do, with the button's socket and plug in a printed panel at their drawn height:* the nut's corners end 0.4 mm under the opening's upper edge, and the plug's body is drawn 0.85 mm above it. If the plug touches the case, the button's hole moves down, as far as the gaps to its neighbors allow (case design §6).
- *Do, by hand, before any metal or panel is cut:* push the button's 3-pole M8 plug into the 8-pole M8 socket, and the ambient cable's 8-pole plug into the button's 3-pole socket, turning each gently. **Neither may go in far enough to touch a
  contact** (a meter from pin to contact). Then mount one ambient socket in a scrap of the 2.4 mm panel, with and without a 1.6 mm FR4 ring behind it: Phoenix's drawing is unclear on the thickness.
- *Good:* the panel's rear face 3.5 mm behind the case's outer front; the opening from 13.2 to 45.8 mm above the cover's inside; 59 mm inside; the
  2.4 mm panel fits between the corner blocks (made for 2 mm, UNVERIFIED). [calc, from the maker's drawings; case design §5.]
- *If not:* correct the panel's drawing first (XH-072). If one M8 plug touches in the other's socket, one of the two must change its type. If the ambient socket holds only with the ring, order the ring with the panel.
- *Which way round:* print the panel's outside face at full size and hold it before the case, the board inside with its parts up. **From outside the microphones' holes are on the right, the fiber holes on the left** (case design §6 draws it), with readable labels, and every connector stands behind its hole. If it only fits turned over, the drawing is mirrored: do not order it.
- *Then* the front panel is ordered. It is an order of its own, after the boards' (XH-118).

**7.2 The XLR's tab and the tilted entry** (XH-084).
- *Do:* with a real XLR receptacle, try its PUSH tab in the panel's notch, on a trial piece: 12 mm wide, its top 17.5 mm above the axis. Then put the board
  into the case, lid off, before the panel: lift the rear edge about 3 mm.
- *Good:* the tab (scaled from a drawing: 10.0 mm wide, 16.6 mm high, UNVERIFIED) passes the notch. The board goes in tilted without force; flat, the
  tab is 0.4 mm too high at the worst [calc]. Then the XLRs clear the opening by about 2.1 mm [calc].
- *If not:* fit the upper frame after the board. If that fails too, use the taller case of case design §5.

**7.3 Bond and isolation** (XH-071, XH-059, XH-040, XH-085).
- *Do:* panel on, all screws in. Set a bench supply's current limit to 1 A and its voltage to 1 V at most, and send the 1 A through each joint: panel copper to case body, at each edge, and at
  the two short edges where no screw is, and the shells of the three round sockets (lever, button, ambient sensor) to the panel. Read the voltage right at the joint with the DM3068, on leads of its own. Then take
  H301's screw out, all cables off: AGND (TP305) to the case. Put the screw back.
- *Good:* **10 mV or less** at 1 A everywhere, so 10 mΩ (case design §5). Isolation: open circuit. With the screw back: under 1 Ω. H301's screw has a head of
  6 mm or less and no washer.
- *If not:* a poor bond is paint or a missing gasket. No isolation: a shell that must stay off the case touches the panel (the BNCs or the XLRs; **the three round sockets' belong on it**), the button's shield touches its plug's metal, or a lead was wired to J1001's pin 1. Check the BNCs first.

**7.4 The rear.**
- *Do:* reach the USB port and the light through the rear panel. The board stands 38 mm from it (XH-081).
- *Good:* USB covered. The light not visible from the front, or dark (XH-049).

---

## Stage 8: in the booth (Task 23)

Every step before this has passed. **Still no animal:** the lamps, the noise and the first record are tested in an empty booth.

**8.1 Install.**
- *Do:* choose the place at rig 1 with the box in hand: three ways to stand, and what each needs, in [check-box-place.md](hardware/check-box-place.md) (XH-005). Stand the hub on insulating standoffs, 30 mm or more above the eye box, away from the
  eye box's power entry (case design §4). Run the fibers through the wall (XH-006). Check that the hub's case and
  the booth's earth are **not** joined. Leave the case strap off. Take the USB cable out.
- *Good:* case to booth: open circuit. The link up, no error in 10 minutes (2.8, or the board's counters). No light from the hub to be seen from the
  animal's place with the booth dark.
- *If not:* a path to earth is usually a cable shell. Unplug the cables one at a time.

**8.2 A5: the lamps against the light sensor.**
- *Do:* dark booth. Record `--test a5` with all lamps off for 10 s, then with the 850 nm eye lamp and the 940 nm lamps at
  session strength for 10 s; repeat. `python3 tools/a5_ambient_lamps.py --steps steps.json a5.rec`. (With the rev B board in place,
  the stand-in takes its fibers for this test.)
- *Good:* PASS: the reading changes by one step at most (0.056 lux at 6.5 ms [sheet]), or 1 % if that is more [target, §13].
- *If not:* **tell the PI**: the sensor was chosen on this condition.

**8.3 B1: the microphones' noise in place** (XH-024).
- *Do:* the real microphones. Record `--test b1` with the hub beside them, then with it out of earshot.
  `python3 tools/b1_mic_in_situ.py --gain <A2's> --condition "hub audible" b1.rec`, then `"hub not audible"`. Listen as well.
- *Good:* no limit is set. The two runs should agree, with no whine and no single tones from the converters.
- *If not:* a tone at a converter's beat: the converters must be tied to the frame clock.

**8.4 B2: the case strap, with Tilt connected.**
- *Do:* the neural recording system running into its test load or a probe in saline, no animal. **Tilt connected and on**: the strap would end
  Tilt's floating ground too, through its plug's shell (§11). Record a quiet stretch with the strap open, then closed.
  `python3 tools/b2_ground_strap.py open.csv closed.csv`. Look at Tilt's own reading in both.
- *Good:* the change in dB, recorded. No limit is set.
- *Then:* **the PI decides** whether the strap is fitted. Until then it stays off.

**8.5 B3: a full session's record** (XH-018).
- *Do:* a full-length session without an animal: play the task, move the lever, press the button, pull and replace a plug or two, swap a pack.
  Read sub-slot 10 through it. `python3 tools/b3_session_read.py --reader wl-xpreproc.json ni.csv`.
- *Good:* PASS: wl-xpreproc finds the same "not measured" spans in every channel [target, §13]. The form of its file is not agreed yet (XH-018).
  The hottest chip temperature is recorded. The parts were chosen for 45 °C in the case, an assumption (XH-089).
- *If not:* a span read as a real value must be solved before any data counts.

**8.6 Release.** Every step has a record and passed, or the PI has ruled on it. The battery rules hang at the rig. Only now may an animal be in the
booth with the hub.

---

## When to stop and tell the PI

- A1 over 2.8 µV (4.4), or A5 over its limit (8.2).
- B2's result: he decides the strap (8.4).
- Anything that could make the hub show a wrong value as a good one: 2.12, 5.6, 6.3, 8.5.
- Any change to the board, or a second one to order. Nobody else orders.

## Two small readers

Save each as a file outside the repository, and run it from the repository's root.

`slow.py`: every value each sub-slot of the slow word took. Use: `python3 slow.py first.rec`. §8.7 says what the bits mean.

```python
import sys

sys.path.insert(0, "tools")
import bench

run = bench.load_run(sys.argv[1], slow=True)
print(run.frames, "frames:", "; ".join(run.problems) or "unbroken")
for sub in range(36):
    words = sorted({int(w) for w in run.slow_series(sub)[1]})
    print(f"{sub:2d}", len(words), "values:", " ".join(f"0x{w:04X}" for w in words[:8]))
```

`tone.py`: one tone's level on one channel. Use: `python3 tone.py a6.rec 8 10000`. The gain in dB between two runs is
20 × log10 of their ratio.

```python
import sys

sys.path.insert(0, "tools")
import bench

path, channel, hz = sys.argv[1], int(sys.argv[2]), float(sys.argv[3])
run = bench.load_unbroken(path, 1.0, "one second", channels=(channel,))
volts = run.channels[channel].astype(float) * bench.CODE_V
print(f"channel {channel}: {bench.tone_rms(volts, run.t(), hz):.6f} V rms at {hz:g} Hz")
```

The scripts for P1, P2 and L1 read a recording piece by piece, however long it is. These two hold it in memory, about 120
bytes a frame: keep their recordings under a few minutes.
