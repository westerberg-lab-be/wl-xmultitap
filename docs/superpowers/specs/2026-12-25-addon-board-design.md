# The add-on board for the booth sensors — design on paper

**Status:** DRAFT, 2026-12-25, revised 2026-12-27: no chair motion (the PI), sockets by the lab's connector rule, the chair cells' switch. The circuit is drawn, reviewed three times and placed (2026-12-27); nothing is ordered or measured. **No board is ordered before the sensors' bench tests are in** (section 9), and the clip's version stays open.

Marks: **DATA SHEET**; **ARITH**, calculated (`python3 tools/addon_board.py` prints it); **[call]**, this draft's choice; **UNVERIFIED**, not read at its source; **‡**, rests on the HCNR201's sheet, which a person must read first (section 7). No figure here is a measurement.

## Summary

- **Two ADS8332 converters** give 16 inputs on J601's one SPI, each converted 6,250 times a second. All are used. A command chooses which go out as channels 9 to 15, each with the identity of its source; four do by default, and three places are free.
- **Only +5V_A and +3V3 are used;** the hub's ±12 V stay off the board. No one shorted sensor cable can pull down a rail of the hub.
- **Power:** 0.70 W. At a 2 W hub, a pack's 49.0 h become 36.3 h (98 Wh, 2026-12-27).
- **The clip near the animal is worked out twice** (section 7): A, from the hub; B, on its own battery behind an optocoupler. A qualified person judges; the owner chooses.
- **The hub's expansion header becomes a keyed one** before the hub is ordered (section 0).
- **Parts:** $107.86 with A, $156.19 with B, without the bare board, passives, rear panel, M12 sockets, cables or sensors.

## 0. What the header gives

From `hardware/gen/sheet_panel.py`, `hardware/spice/gen_benches.py` and the design:

- **EXP_SCLK is not free today.** The firmware uses it as core 0's "busy" test output (XH-044), and holds EXP_CONVST low. The busy output must move first.
- **Pins 2 and 4 are GND; pin 10 (and soon 12) is AGND.** They meet only at the hub's star point, so the add-on must not connect them directly.
- **No spare line**: a converter that needs a "busy" or "data ready" pin does not fit.

**The hub's header changed before the hub is ordered** (on `main` since 2026-12-25, `79cb118`): J601 is a keyed 2 × 6 box header, pin 11 unconnected, pin 12 a second AGND on a track of its own. In the old layout a plug one column off put the add-on's AGND, and with it the clip's ground lead, on −12 V. **This board must never be plugged into an unkeyed J601.**

**On this board:** a 12-wire ribbon (its plugs must have the key, UNVERIFIED for the one listed) to an equal header (BHR-12-VUA). Two low-leakage diodes in opposite directions join AGND and GND. They carry nothing in use; if both AGND pins open, AGND rises at most about 1.25 V.

**OPEN, and it stops use with an animal** (2026-12-28, found by the hub's review; read and calculated, nothing measured): if the hub's 5 V converter fails with its switch shorted, up to 16.8 V can come in on J101's 3.3 V contact. The chair's cells could then get about 15 V. With a cell's insulation broken as well and a second contact between the animal and the hub's ground, about 12 mA could flow through the animal by the clip's ground lead, and 15.5 mA straight to the hub's ground (1 kΩ). The four lines the hub's processor drives (contacts 1, 3, 5 and 7) can bring the same voltage through 330 Ω each, about 200 mA together, so **a cut-off at the 3.3 V contact alone does not close it.** **The add-on is not used with an animal until the PI has decided on a cure and it is in.** The board's reviewer compared them on 2026-12-28 (calculated):

| Cure | For the animal | What defeats it | Cost |
|---|---|---|---|
| **Here: a 36 V regulator (TPS7A4901, already on the hub) in place of the cells' LP5907. Recommended** | the cells stay at 2.4 V whatever comes in, by the ribbon's supply or its lines | its own short from input to output, which input 3 shows in daily use | **tried on 2026-12-28, branch `addon-cells36`:** it fits, no part outside the cells' supply moves, 8 small parts more, $2.79. All wired, KiCad without an error, the board's own checks pass. But tracks of the force, pressure, breath and reference signals ran beneath and are new, so the wiring needs its review again |
| **On the hub: the cut-off behind its 5 V converter. Recommended as the second layer** | keeps the voltage out altogether, and saves the chips of both boards | its transistor shorted, or its threshold wrong, which stays hidden | the hub's layout (wl-xcon) |
| Here: a cut-off at contact 8 alone | not enough: by the lines the cells still reach about 7.8 V, 11.7 V by EXP_MISO | – | one chip and 5 to 6 small parts |
| Here: the same with larger resistors in the lines and a clamp on VBD | also saves this board's chips on a hub without a cut-off | the clamp open, hidden | the above, 5 resistors, a clamp; the link's speed to be measured |
| (to the first cure) | its input is 3.06 V at the worst (calculated) where the sheet asks for 3.0 (SBVS121E p. 5): **to be measured on the first board** | – | – |
| Series resistors in the cells' supply | no: they scale the voltage and don't limit it | – | most of the signal |
| The cells fed from +5V_A | yes | – | no: the hub's regulator would reach 144 °C with the leak accepted below |

No cure here covers lever force and breath pressure if +5V_A itself rises, nor a broken insulation on a healthy supply: only insulation that is tested does.

**OPEN as well: a cut-off does not replace insulation** (2026-12-28, from the hub's reviewer; ARITH, nothing measured). A current through the animal needs a live wire and a second contact with the hub's ground, such as the clip's ground lead or a touched shield. With both, through 1 kΩ:

| Sensor whose insulation is broken | Healthy supply | Current, no other fault |
|---|---|---|
| Chair cell | 2.39 V | about 2 mA (2.4 straight to the hub's ground) |
| Lever force, breath pressure | 5 V | about 5 mA |

- **Resistors can't bound it:** 50 µA at 16.8 V needs about 340 kΩ in the supply, and then the cells give no reading.
- **Proposed, not decided: two separate insulations,** gauge to cell body and cell body to chair, each at least 10 MΩ and each measured by itself: before first use, once wet, monthly, and after each wet cleaning. With one of them broken, 16.8 V then gives 1.7 µA. The cable's shield and the junction box need the same two layers, and the chair's metal is not joined to the hub's ground. Urine and cleaning water are the likeliest way it fails. For lever force and breath pressure the same question is open.
- **What the sheets state** (read by wl-xspectator): the chair cells (Seeed 114990100, aluminum body) 5000 MΩ at 50 V; FX293X (stainless steel housing) 50 MΩ at 250 V DC; SDP816 (plastic body) nothing. Neither of the two says between which parts, or what holds when wet or old, so they are values of new, dry parts and don't replace the two insulations. If SDP816's air tube is wet inside, a film of moisture leads from the steel piece at the face to the sensor; no figure exists for that.
- **The chair's metal: count it as unknown, not as floating.** Neither wl-xspectator's plan nor wl-xtilt knows whether it is joined to the booth, the floor, a strap or the recording's ground. To be measured by the PI before anything is mounted, with no animal in the chair: the resistance from bare chair metal to the booth, the floor, the mains earth and the recording's ground, once connected as in a session and once with the cables off.
- **Tilt is a possible path from the chair to the hub's ground:** its circuit ground, BNC shell and foil are one net, and its cable joins that to the hub's ground. **One failure is enough** (wl-xtilt, 2026-12-28, from its drawings; nothing built): the bare BNC shell touching chair metal, a wet film from it to a chair screw, a screw too long, or loose foil. Its box was never meant as insulation for a body, and nothing would show the fault in use. **So every current here is judged with the chair on the hub's ground.** A barrier in Tilt's line would be a design change, for the PI. **A chair on the hub's ground, by Tilt or by a strap, is the second contact all the time:** with version A, 3.4 mA then flows as soon as the animal touches one bare supply lead of the clip, with nothing broken on this board. A cell's broken insulation, on the other hand, shows then, as the cells' supply is shorted. Grounding the chair on purpose is therefore a trade, for the PI and the qualified person.
- **The limit is the PI's to approve, with a qualified person.** For comparison, IEC 60601-1, third edition (2005-12), Table 3, read by wl-xspectator on 2026-12-28 in a copy a university has online (amendments of 2012 and 2020 not read): **direct current 10 µA in normal use and 50 µA with one fault, for every type of contact,** on the skin as well as near the heart, from a contact to earth and between two contacts of one device; all contacts of one type together, 50 and 100 µA. The reason given is damage to tissue. It is written for people. The currents here are direct ones: 2, 5 and 12 mA are 40, 100 and 240 times the 50 µA, and **clip version A's 2.9 mA between bare leads (section 7) is about 60 times.**

**No chip hangs bare on a wire that leaves the board** (since 2026-12-28). A supply wire shorted to ground lets the capacitors behind it swing below ground through the wire's inductance, and the chips bear −0.3 V. So each supply has a resistor between its last capacitor and the plug, and no capacitor beyond it: 1 Ω in each of the ribbon's two (the hub gets 1 Ω at its end for its own chips, in the change wl-xcon finishes now; **without it the add-on is not plugged in**), 10 Ω for force and pressure, 4.7 Ω for the chair's cells, 120 Ω for the clip's module, and version A's own resistors. **A sensor on the shared 5 V carries no capacitor of its own** (agreed with wl-xspectator, 2026-12-28): with a lead shorted, 100 nF there swings to about −4.9 V at the sensor, which bears −0.3 V (SDP816, its sheet read by wl-xspectator), while this board's switch stays above +0.6 V (ARITH, leads up to 6 µH). Without one the sockets reach −0.24 V, and −0.42 V at twice the inductance assumed. **Whether either sensor contains one, no sheet says.** Force and pressure share one supply, so until test I has measured the capacitance across each, unpowered, only one of the two is plugged in at a time. If test I shows that the sensor needs one, 10 Ω and a Schottky diode go with it, simulated first. Without the resistors the board's 5 V would reach −4.4 V and its 3.3 V −3.0 V; with them both stay at 0 V or more, up to 1 µH and with 40 % of the capacitors' value gone (ARITH, steps of 2 ns; half the step moves the cell cable's figures by less than 1 mV, and 4 nH of track between capacitor and chip by no more; a ribbon of 0.3 m has about 0.1 to 0.5 µH [call], and **longer than 0.3 m it must not be**). The price, from the hub's lowest 4.75 and 3.135 V: 4.69 and 3.08 V in use, 4.53 and 2.97 V while a sensor's cable leaks at its switch's limit. The converters still work then, and that sensor's readings are marked as not measured.

**Current per rail** (mA; the hub's present load is the greatest in `LOADS`):

| Rail | Regulator, rating | Hub now | Room | Add-on, typical / greatest | Cost at the pack |
|---|---|---|---|---|---|
| +3V3 | TLV70233, 300 | 129.5 | 62 | 25.8 / 27.6 | 5.9 mW per mA |
| +5V_A | TPS7A4901, 150 | 25.2 | 117 | 25.1 / 30.3 | 21.9 mW per mA |
| ±12V_A | — | 62.4 and 31.4 | not used | 0 | — |

Room is the lower of the rating and the heat limit (125 °C junction, 45 °C air [call], as the hub's own checks take it), less the hub's load. The cost uses the bench file's converter efficiencies, 0.75 and 0.85 (UNVERIFIED). The boost converter would carry at most 127 mA (ARITH) of about 200 mA (its sheet's front page; its curves were not read closely).

**Since 2026-12-27 the hub's 3.3 V regulator is a TLV70233**, which sheds heat worse (249 °C/W, SLVSAG6D p.4, instead of 187). In use the add-on still fits. **A shorted
chair-cell cable would not** behind a switch that stays on: 212 mA and about 134 °C by the formula, 125 allowed. So the cells' switch is a **TPS22941** (SLVS832D p. 3 to 5, read 2026-12-27): the same limit, 40 to 80 mA, but
it switches off after 5 to 20 ms and tries again after 40 to 160 ms. +3V3 then carries 212 mA for at most 20 ms, under the regulator's 300, and 159 mA on average: about 112 °C (ARITH, to be measured with a cable shorted). Its ON pin is active low, unlike the TPS22943's.
**What the switch does not catch:** a wet or half-shorted cable that draws just under its limit. With a part that limits at 80 mA that is 212 mA on +3V3 without end, about 134 °C at 45 °C air; at the typical 65 mA it is 128 °C. **Accepted [call]:** it needs the highest limit, the hub's greatest load and that one leak together, and the regulator may take it: its sheet permits a junction of 150 °C, recommends 125, and switches off near 165 (SLVSAG6D, 6.1, 6.5 and the text on thermal protection, read 2026-12-27).
A leak to the return wire shows at once, since input 16 then reads far above its healthy 119 mV, and people read **"Unplug the chair cells now"**. **A leak to the cable's shield passes no return resistor.** Since 2026-12-27 it takes input 3 down instead, by 4.7 mV per mA: up to 260 mV at the switch's highest limit, against 50 mV of the regulator's own tolerance. A smaller one shows nowhere. The weight then reads up to about 0.5 % low, 2 N at 490 N: at the far end of 2 m of 0.25 mm² wire, 80 mA take 11 mV off the cells' supply, which input 3 measures at the board (ARITH). **Start-up:** at the lowest limit 14 mA are left to charge capacitors for 5 ms, so all capacitance behind the switch stays under 10 µF (22 µF is the end, ARITH).
The cells stay on +3V3: from +5V_A they would cost 0.38 W more, and a shorted force or pressure cable, with the bridges running, would ask about 152 mA of a regulator rated 150 (ARITH).

**A shorted cable** (greatest current, DATA SHEET or ARITH):

| Socket | Limited by | Shorted | Room |
|---|---|---|---|
| Lever force and breath pressure | one TPS22941 for both, from +5V_A | hard short: as the cells below | 117 |
| Chair cells, both sockets | one TPS22941 before their regulator, from +3V3 | hard short: 80 mA for 20 ms at most, 27 on average; a leak under the limit: up to 80 mA, steady | 62 |
| Clip, version A | its resistors | 7 mA | 117 |
| Probe, trial | no supply on the socket | — | — |

With a force or pressure cable shorted, +5V_A carries at most 136 mA of 150 for 20 ms and 82 mA on average, and its regulator reaches about 91 °C on the average (ARITH). A switch that stayed on, as this one did until 2026-12-27, would hold it at 121 °C, and near 129 at the highest +14 V (the hub's figure). 
**A leak just under that limit** never trips the switch, and here the regulator may not take it: the TPS7A49's sheet gives 125 °C as the absolute maximum, with its own cut-off near 170 (SBVS121E, 6.1 and 8.3.4, read 2026-12-27). So 10 Ω stands behind the switch: from a leak of 37 mA on, whichever way it goes, input 2 leaves its band, at about 103 °C and the highest +14 V (35 mA or less on every other board). People then read **"Unplug the force and pressure sensors now"**, a request to act, not a note.
Until somebody does, a leak of 74 to 80 mA would hold the regulator at 125 to 129 °C, up to 4 above its maximum, in 45 °C air with every load and the switch's limit at their highest [call; accepted from the hub's side by wl-xcon on 2026-12-27, and by the board's reviewer on 2026-12-28: it takes every worst case at once, and with air of about 41 °C or less in the case it stays at 125]. No switch of this family limits lower. **The reviewer's conditions:** the message stays until the leak is gone, and the session does not run on with it; and the hub's regulator is measured on the bench at about 136 mA, since 63.4 °C/W is TI's board and not this one. If the hub is worse, the acceptance lapses. **Two more go with it:** the add-on is not used with firmware that lacks this message; and after such a fault somebody compares the hub's reference reading with its value from bring-up before trusting the data. In use the resistor costs 0.09 V, which input 2 divides out; the lowest supply the SDP816 accepts is still to be read from its sheet (UNVERIFIED). Today's firmware does not know this board yet, so the two may not be used together.
The shared switch costs no accuracy; its price is that one shorted cable makes both sensors not measured.

**Battery** (ARITH, the whole 98 Wh of the pack chosen on 2026-12-27, so a real run is some hours less; with version A): 0.70 W takes a 2 W hub from 49.0 to 36.3 h, and a 1.5 W hub from 65.3 to 44.5 h.

## 1. The converter

**Two TI ADS8332** (SBAS363E): 16 bits, successive approximation, eight inputs each, 0 to 4.096 V from a REF3440 each. They run from +5V_A, with their logic on +3V3. The logic supply must not come up before the analog one (sheet, p. 44), but +3V3 does: so a TPS3839K50 watches +5V_A and a TPS22943 passes +3V3 to the chips only above 4.38 V. The firmware drives no line to them before that.

- **Sampling.** EXP_CONVST's falling edge starts both, so the two chips sample together. The eight inputs of a chip are taken in turn, one a frame: each input every 160 µs, **6,250 times a second**.
- **Reading.** A conversion takes at most 2.0 µs, waking included. The chips are daisy-chained on one chip select: 48 clocks at 12.5 MHz, **3.84 µs**. The read starts 14 µs into the frame and ends at 17.84 µs. Read earlier, the chips would wake sooner and draw 6.6 mA each instead of 2.9. The next input still has about 5 µs to settle.
- **The chain.** One chip select sets both chips to chain mode, and the chain input, pin 9 (EOC/INT/CDI), starts as an output on each. So 1 kΩ joins the first chip's output to the second's pin 9, and 10 kΩ holds the first's at ground. (The sheet's Table 5 says "Pin 10"; in this package that is the clock, and its pin table, p. 4, says 9.) That 1 kΩ with 22 pF also delays the data by some 10 ns: the second chip needs 8 ns of hold and the first may give only 3. The data still settles before the next edge, 80 ns on. Only the first word of a read selects a channel; the next one is "read data".
- **The reference** is the T version of the REF3440, whose pins 1, 3 and 5 are not connected inside; the plain one has ground, enable and sense there (SBAS804G, p. 4). **Each converter has its own.** The converter's sheet requires 10 µF at REF+ (SBAS363E, 9.4.1; its example uses 22), and one REF3440 is stable with 10 µF at most, beside the 0.1 µF that its own sheet asks for (9.2.2.1), so one reference could not serve both. The price is a second chip ($4.32) and up to 0.1 % between the two converters' gains. **That touches chair cells 2 to 4 only:** the second converter reads them, while their 1.0 V zero comes from the first one's reference. Their zero can lie up to 0.4 N off each, 1.2 N in the sum, steady, with a drift of at most 0.005 N/°C a cell: **the firmware never takes a zero by itself,** since the hub may restart with the animal in the chair and would hide its weight. It sends the four raw cells one by one, so that one cell's drift can be seen; the zero is taken in the lab's software (wl-xspectator) after a person confirms "the chair is empty", and stored with its date. Until a valid one exists the weight reads "not measured". Their gain against input 3 can be 0.1 % off, 0.5 N at 490 N. **To be measured at bring-up:** a step of about 1 mA on each reference, looking for ringing. VBD gets 1 µF at each converter, not the sheet's 10, and 2.2 kΩ to ground, so that at power-down it doesn't outlive +5V_A for long: at the very end it stands above +5V_A by 0.4 to 0.8 V for some milliseconds (a simple model). What the converter does then isn't in its sheet; bring-up measures it. **The firmware drives no line to this board before VBD stands, and lets go of them when it falls:** lines held high would feed VBD to about 2.5 V through 330 Ω.
- **Identity.** Each result carries its own channel number (TAG bits); its place in the chain says which chip.
- **The link.** Sixteen channels make a 41-byte frame, 16.4 of 20 µs.

**Repeat, not oversample.** The newest value is repeated at 50 kS/s until the next. Converting one input faster would take the others' time, for nothing gained below 100 Hz.

**The filter.** Each input has a two-pole low-pass near Bessel form (63.4 kΩ 1 %, 4.7 and 3.3 nF C0G 5 %). The firmware then takes a running mean of eight conversions, renewed at every conversion. Content that could fold onto 0 to 100 Hz is down by at least 39 dB before the converter.

**Rates and delays for the sync box (all ARITH until measured):**

| Signal | New values a second | Analog filter's delay at 1, 10, 50 Hz (ms) | Spread from part values | The mean adds | Hand-over adds | One number to undo it |
|---|---|---|---|---|---|---|
| Pulse | 6,250 | 0.418, 0.418, 0.419 | ±0.03 ms | 0.56 ms | 0.04 ms | **1.02 ms ± 0.03** |
| Breath, probe | 6,250 | 0.458, 0.458, 0.459, and 0.05 for its amplifier | ±0.04 ms | 0.56 ms | 0.04 ms | **1.11 ms ± 0.04** |
| Chair force | 6,250 | as pulse, and 0.03 for its amplifier | ±0.03 ms | 0.56 ms | 0.04 ms | **1.05 ms ± 0.03** |
| Breath pressure, lever force | 6,250 | as pulse | ±0.03 ms | 0.56 ms | 0.04 ms | **1.02 ms ± 0.03** |

The amplifiers' share comes from the INA188's typical bandwidth, 1.5 kHz at a gain of 1,000 and in proportion below it; its sheet gives no limits, so ±20 % of it is in the spread [call].

**Where the hand-over ends [call]:** at the tick that begins the carrying frame's period, before that frame's first bit. A value converted at tick n is read 14 to 17.84 µs later, filtered on core 1 during the next frame, and put by core 0 in the frame that answers tick n + 2: two frames, 40 µs, held fixed by the firmware even when the value is ready sooner. **Not in 1.02 or 1.11 ms:** the time from that tick to the frame's first bit (at most 20 µs [target], the runbook's step 2.10) and the frame's 16.4 µs on the wire. This needs EXP_CONVST to fall at the tick itself; the firmware is not written.

- **For the board, one number undoes it:** its delay changes by under 0.001 ms from 1 to 50 Hz. Measuring each unit once removes the spread.
- **State them apart:** 1.02 ms (pulse) and 1.11 ms (breath probe) are the board's. The sync box adds 0.21 ms (its figure), which already holds the 0.16 ms of the straight line it draws between values. Together 1.23 and 1.32 ms.
- On the link a value is 0 to 0.14 ms old, by its place in the eight-frame repeat; the frame counter tells which, so a reader can remove it.
- **With version B of the clip** the pulse has 1.05 ms ± 0.03, 1.26 with the box ‡.
- **For the sensors themselves it does not.** The clip's own delay changes with frequency (the sensors' session). The breath probe's 0.1 s lag, taken as first order, delays 89, 22 and 5 ms at 1, 10 and 50 Hz; the pressure sensor's (under 5 ms) 5.0, 4.8 and 3.2 ms. These add to the table.

**The firmware must** pulse EXP_CONVST each frame, read by DMA or the free PIO2, filter on core 1, and give core 0 seven finished words. Core 0's extra time (seven words, 14 more CRC bytes) must be measured against XH-044's margin.

**Left out:** ADS8588S (18 to 24 mA, needs a busy pin); ADS8688 (13 mA each, dearer); ADS131M08 (needs a clock and a data-ready line); ADS124S08 (4 kS/s for all inputs together).

## 2. More inputs than seven

| Converter input | Source |
|---|---|
| 1 | Lever force |
| 2 | The 5 V of lever force and breath pressure, behind their switch |
| 3 | The chair cells' supply at the sockets, 2.39 V |
| 4 | The level of the breath probe's wires, which tells a bare tip that touches (section 5) |
| 5 | Pulse |
| 6 | Breath, probe |
| 7 | Breath, pressure |
| 8 to 11 | Chair's four force cells |
| 12, 13 | Trial inputs, 0 to 5 V (radar) |
| 14 | Supply currents of force and pressure, in one |
| 15 | Version A: the clip's current. Version B: its battery flag |
| 16 | Supply current of the four chair cells |

Inputs 1 and 5 to 13 have the filter of section 1; 2, 3 and 14 to 16 are monitors with one resistor and capacitor of **1 ms at most**, so that a switch that retries (section 0) shows as pulses and not as a healthy average.

**Force, pressure and the cells follow their supply** (force: FX293X sheet, note 1, read by wl-xspectator 2026-12-27), and the converter's reference does not. So the firmware divides: force and pressure by input 2, the cells by input 3 [call]. A drift of a supply then does not look like a force.
The cells' supply more than 5 % off, or input 2's outside **from 4.70 to 5.35 V** [call], makes its sensors not measured, reason 2. A healthy board's input 2 reads 4.76 to 5.30 V: the hub's regulator at −2.5 %, 1 Ω at each end of the ribbon, the 10 Ω and the divider's 1 % parts (ARITH). A flat 5 % would have called the lowest of them faulty (found by the second review, 2026-12-28). **Input 2 is divided × 0.75,** full at 5.46 V: +5V_A is 5.06 V nominal and up to 5.27 V, and the first drawing's × 0.80 was full at 5.12 (found by the schematic's review).
**The monitors have 100 Ω and 1 µF** (input 2: 0.75 kΩ; input 3: 1 kΩ, as the cells' 2.5 V stands before +5V_A does and would then feed the converter without supply: 1.9 mA at most), since the charge the converter carries over from the input before moves a monitor by up to 1.25 µA times its resistance: 0.1 mV at 100 Ω (ARITH).

**Setting [call]:** the command SOURCES (the next free opcode, 5) maps sources to channels 9 to 15, one 5-bit chunk each: nine chunks in all, 180 µs. The default is lever force, pulse, breath (probe) and the chair cells' sum on channels 9 to 12, and "none" on 13 to 15: the pressure sensor and the trial inputs go there and push nothing out. A channel set to "none" sends `0x8000` with a reason of its own, "no source chosen", numbered with wl-sync in v1.4 (XH-164).
**Still two converters:** fifteen inputs are used, and one chip has eight.

**So that a wrong setting cannot pass one sensor for another:**

1. Each channel sends a **source number** and scale in the reserved slow words 45 to 63. "None" is not 0. A decoder names the channel from this word, never from its place.
2. **At a change** the hub sends `0x8000` on that channel from the change until its new source word has gone out at least once (each word comes every 1.28 ms). The sync box holds "not measured" until it has read that word, and draws no line across the change. If the frame with the word is lost, it waits for the next one [call].
3. The firmware checks TAG and chip against the map in every frame; a mismatch is not measured, reason 4.
4. A plug in the wrong socket reads as not measured, or cannot go in (section 3). **Not so the trial inputs:** they have no check, and their source words say "unchecked".

**The command (agreed with the sync box's session, except where marked [call]):**

- **Only the sync box sends it.** The experiment software gives it the choice when a session opens; it is recorded with the session, and the box refuses a change during one.
- **After a hub restart** the hub is back on its default. The box sends the session's choice again as soon as the link is up. Until the source words match that choice, the box holds the channels at not measured [call].
- **Acknowledgment**, in slow word 13, whose two result bits are all taken: an unknown source, or one source on two channels, gives result 1, "bad check", as SLOW_BUS does for its mode 0 [call]. A hub older than v1.4 gives 2, "unknown opcode". A refusal changes nothing, and the source words show the map in force. A source with no sensor plugged in is accepted and reads not measured, reason 1.

**At the 12.5 MBd fallback** channels 9 to 15 are off. The frame has no room even for their `0x8000`, so slow words 26 to 28 flag them not measured with a new reason, "not carried at this line rate" [call] (its number is settled with wl-sync in v1.4: this draft's 9 is also XH-164's), and the box holds their outputs at not measured.

**The longer frame** (14 bytes more, 5.6 µs) takes the joystick's delay through the box from about 76 to 82 µs, against its target of 100 (the box's figures). All this makes link format v1.4, a minor version.

**Cost:** the second converter, $23.02 and 63 mW, and no switch's noise. Crosstalk inside the converter is 119 dB down at 1 kHz (DATA SHEET); on the board it must be measured. **Left out:** jumpers and a switch chip, because the hub cannot tell how they stand.

## 3. The front ends

| Sensor | Signal | Front end | Noise at the input (ARITH) | Range |
|---|---|---|---|---|
| Lever force, FX293X | 0.5 to 4.5 V for 0 to 111 N (25 lbf) | × 0.80, buffer | 0.3 mN in 100 Hz; link step 4.2 mN | 0 to 5.1 V |
| Pulse clip | 0.3 to about 3 V, resting near 1.6 V | section 7 | 7 or 8 µV in 50 Hz | section 7 |
| Breath pressure, SDP816 | 10 to 90 % of supply | × 0.80, buffer | below the sensor's own 0.5 mV | 0 to 5.1 V |
| Breath probe, IT-18 | about 41 µV/°C | INA188, gain 501, mid-supply | 669 nV in 20 Hz, 16 m°C | ±3.6 mV, about ±88 °C |
| Chair force, four 50 kg cells | 9.7 µV/N each at 2.39 V | INA188 each, gain 251 | 15 mN in 20 Hz, the sum | rated 490 N each; clips near 654 N |
| Trial inputs | 0 to 5 V | × 0.80, buffer | 7 µV in 50 Hz | 0 to 5.1 V |

The noise leaves out supplies, cable pick-up and the sensor. The amplifiers' wire faults were simulated on idealized parts (`tools/addon_input_faults.py`); TI's own model was not used.

- **The chair's cells** each have an amplifier. The firmware adds them and sends one channel at 4 mV/N; its step, 38 mN, is larger than the noise. If one cell is dead the sum is not measured, reason 2, and a slow word names the cell.
- **A cut signal wire can't look like a force.** Each cell's plus wire has 10 MΩ to AGND and its minus wire 10 MΩ to the sockets' supply, at the socket; **nothing else joins the signal wires of two cells**. The amplifier's zero is at 1.0 V. SIMULATED with idealized amplifiers (`tools/addon_input_faults.py`; TI's own model was not used):

  | A cell's wires | Amplifier's output |
  |---|---|
  | healthy, −0.3 mV/V of zero [call] and empty, to +0.3 mV/V and 490 N | 0.80 to 2.29 V |
  | plus, minus or both cut; plus to the return; minus to the supply | 0.25 V or less |
  | minus to the return | 3.0 V or more, 2.95 with the cells' supply 2 % low |
  | plus to the supply | 4.8 V or more |
  | plus to minus | 1.00 V, **"no load": not caught here** (section 4) |

  So a cell below 0.5 or above 2.75 V is not measured [call; 2.9 until 2026-12-28, 50 mV from the last row but two]. The first drawing had the pulls the other way round and the zero at 0.5 V: a cut minus wire then read 2.6 to 3.0 V, a believable 850 N (found by the schematic's review). The pulls move each cell's zero by about 5 N, downward, a constant.
- **Where a cell clips:** the bridges' low common mode ends the amplifier's range near 2.6 V (UNVERIFIED, from the sheet's graphs), 1.6 V above no load. At the earlier gain of 404 that was 406 N, below the cell's rating; at 251 it is 654 N (67 kg). The link's scale ends at 1,188 N for the sum.
- **Drift:** the INA188 drifts at most 0.2 µV/°C, 0.2 N per cell for 10 °C.
- **Protection:** at least 63 kΩ (200 kΩ for the probe, 1 kΩ for the cells) in series, low-leakage clamps (BAV199; none on the probe, section 5) and a transient suppressor at each socket (ESD2CANFD24, as on the hub). With the limited supplies this also covers hot-plugging. The clamps go to +5V_A and AGND [call]. A radar on its own battery, plugged in while the hub is off, can feed at most about 5 mA a wire through them, in the cells' socket (1 kΩ); its own inputs pass under 0.1 mA (ARITH). Shields: under "Sockets".
- **Cable:** up to 2 m [call], shielded; the IT-18 has its own 1.0 m lead, and the cells' 0.35 m leads end in a junction box on the chair.

### Sockets

By the lab's rule of 2026-12-27 (one connector type per job): **sensors on M12, A-coded, 8-pole.** The network types drawn before (X- and D-coded) are gone. Two exceptions:

- **The clip keeps a plug that fits no other socket on the hub** (the PI, 2026-12-27), so it can never reach another sensor's 5 V. Drawn as Hirose HR30, 6-way; the hub's lever leaves that family. The part is not final: version B needs a plastic socket rated for its barrier (section 7), and the HR30's mating plug, HR30-6P-6P(31), showed no stock.
- **The breath probe keeps its miniature type T plug [call]:** it comes on the probe's own lead, and contacts of another metal would add thermocouples of their own.

**All M12 plugs of this kind fit each other, so the contacts make a mix-up harmless and visible:** supply and return lie on the same contacts everywhere, and each sensor's signal on its own. **Changed on 2026-12-28:** the supply is on 3 and the return on 5, 7 and 8, as at the hub's lever (`docs/hardware/parts.md`) and at the kiosk's front socket (wl-xarcade's `sensors.kicad_sch`: 3 its 5 V, 4 an output, 5 an input, 7 and 8 ground; 1, 2 and 6 spare). With the earlier plan, supply 1 and return 4, 6 and 8, a plug in the kiosk's socket or the other way round would have shorted a 5 V supply. **No lead is made to the earlier plan.**

| Contact | Lever force | Breath pressure | Cells (two sockets) | Trial | Hub's lever |
|---|---|---|---|---|---|
| 1 | signal | empty | signal, first cell − | empty | presence |
| 2 | empty | signal | signal, first cell + | signal, radar 1 | supply sense |
| 3 | supply, 5 V | supply, 5 V | supply, 2.4 V | empty | supply, 5 V |
| 4 | empty | empty | signal, second cell − | empty | empty |
| 6 | empty | empty | signal, second cell + | signal, radar 2 | signal |
| 5, 7 and 8 | return | return | return | return | return |

**A plug in the wrong socket** (from the circuit, to be tried on the first unit):

| Plug | In the socket of | What the hub sees |
|---|---|---|
| Force, pressure, lever | another of these three | the signal contact is open, at the supply or at the return, or the lever's sense wire is open: not measured |
| Force, pressure, lever | cells | an open cell wire: that amplifier at its low end, not measured |
| Cells | force | about 2.5 V, **a believable force**, but input 14 rises from 66 to about 550 mV: over its upper limit, not measured |
| Cells | pressure | about 2.5 V, but about 117 mV of input 14 are this plug's, where pressure gives 18 to 26: over the upper limit, not measured |
| Cells | hub's lever | two bridges pull that supply down to about 4 V, and the sense wire shows a cell's 2 V instead of 5: its fault line, not measured |
| Cells, first pair | second pair | the sum is right; a dead cell is named wrongly |
| Trial (radar, own battery) | force | the signal contact is open: not measured |
| Trial | pressure | a voltage in the band, but the 18 to 26 mV on input 14 are missing: **the narrowest check here** † |
| Trial | cells | two of that pair's four wires are open: both amplifiers at their low end, and input 16 lacks 60 mV: not measured |
| Trial | hub's lever | presence open: not measured |
| Any sensor | trial | no supply there. **A trial input has no check of its own** and shows some level |
| Any of these | the kiosk's front | its 5 V on the plug's supply, ground on the return, and its input at ground. Only a cell's wire meets its output, a passive bridge. Nothing is shorted, and the kiosk's own sensor is missing |
| The kiosk's | any of these | supply and ground meet their own; its output is held at the return. The signal contacts of force and pressure stay open, and the cells' first pair too: not measured |

**Input 14's rule for the firmware.** It adds two sensors, so its window depends on which are there [call]; limits are set after test I:

| Force signal in its band | Pressure signal in its band | Input 14 must be | Else |
|---|---|---|---|
| yes | yes | 84 to 92 mV | both not measured |
| yes | no | about 66 mV | force not measured |
| no | yes | 18 to 26 mV | pressure not measured |

The third row also catches two mix-ups at once: the pressure plug in the force socket (its current through 22.1 Ω gives 84 to 122 mV) with the trial plug in the pressure socket.

- **The chair cells need ten wires,** so they take two sockets of two cells each. One pulled plug ends the sum (reason 1 or 2).
- **Parts:** the lab's proposed socket is Phoenix 1419690, a panel part with 0.5 m leads. So the board carries keyed JST XH headers and does not depend on which socket is chosen. Different pole counts, or labels where two are equal, keep the inside plugs apart.
- **Shields of the M12 sockets go to the case, at the hub's end only [call],** as wl-xcon rules for the hub's own two round sockets (its review is still to come; if that falls, this follows). Ready-made cables join the shield to the plug's shell; a lug takes each shell by a short wire to one point of the case. The copper-free ring stays, so that this wire is the only joint.
  At the sensor the shield and shell touch nothing. A shield's current then runs in the case and not in AGND, where the signals are measured. The case is joined to the hub's ground at H301 alone, so a touched shell is at the hub's ground, as section 7's tables already take it. The clip's shield stays as section 7 says, and the probe's goes to AGND through 2 × 100 kΩ (section 5).

## 4. When a sensor is missing or broken

Limits are ARITH from data sheets; the readings marked † must be measured first (section 9).

| Sensor | Caught, and what it reads | Reason | Not caught |
|---|---|---|---|
| Lever force | Signal cut, unplugged, supply cut or shorted: 0 V. Shorted to supply: the supply itself, so the limit is **98 % of input 2** and no fixed voltage: on a low board the short reads 4.76 V, inside a fixed 4.9. **Ground cut:** the output may sit near 4.4 V †, inside the band, but its current on input 14 is gone | 1 or 2 | A drift of the cell itself inside 0.3 V to that limit. **Rest may lie anywhere in the band:** a spring may preload the cell, so that a pull lowers the reading. No limit assumes rest near zero |
| Breath pressure | As lever force; the valid band is 10 to 90 % of the supply | 1 or 2 | Blocked, wet or slipped tube: reads as no breath |
| Pulse | Section 7 | 1 or 2 | Off the ear: mid-level and noise. Only a missing rhythm shows it |
| Chair cells | Signal wire cut: the amplifier below 0.5 V (section 3). Excitation wire cut: input 16 falls by 30 of 119 mV, and the cell that went to zero is the one | 2 | Signal wires shorted together: reads as no load; flagged only as "too light" against the empty chair (reason 8) |
| Chair cells, supply shorted or overloaded | **The amplifiers alone would show "no load".** Shorted: input 3 falls from 2.39 V to near 0. Leaking: input 16 rises above its upper limit. Either one: not measured, and for 200 ms after the last bad reading, longer than the switch's longest pause of 160 ms | 2 | A leak too small to leave input 16's window |
| Breath probe | **Cut or unplugged:** the amplifier goes above **90 % of input 2** (it may stop 0.25 V short of its supply, so a fixed 4.8 V would miss a low board), and input 4 rises from 2.0 to 2.5 V. **A bare tip on an animal joined to the hub's ground:** the amplifier alone would show a still line at mid-scale, but input 4 falls: to 0.3 V or less through 1 MΩ, 0.9 V through 10 MΩ. The firmware judges its mean over 100 ms, whole periods of 50 and 60 Hz, divided by the 5 V of input 2: valid from 0.365 to 0.445 [call], where a sound board lies between 0.38 and 0.42 at the worst (ARITH, without leakage: the band has room for about 10 nA from the suppressor, whose sheet allows 50 at 24 V). While input 2 is itself not valid, from 1.80 to 2.30 V (all SIMULATED on idealized amplifiers, `tools/addon_input_faults.py`) | 1 or 2 | Shorted lead: reads the short's temperature, a flat line. A touch through more than about 100 MΩ, which moves input 4 by 0.2 V; on a board at the edge of its tolerances more than 80, and 50 while input 2 is not valid |

**Input 14** (checked on both sides, section 3) reads the voltage at the force sensor's return. That return goes through 17.4 Ω and then through pressure's 4.7 Ω, so force counts with 22.1 Ω and pressure with 4.7, added by the circuit itself: about 66 mV and 18 to 26 mV before adding. The sizes differ so that the step tells which current is gone. The force sensor stands on this voltage, so the firmware subtracts input 14 from the force signal.

**The lever stays as decided by the owner.** Position keeps the hub's own input and "pressed"; force takes a place here. A swap is not better: a good force cell may rest at 0.30 V and reach 4.9 V, outside that input's window of 7 to 93 %, and would read as not measured.

## 5. The breath probe's amplifier

**Drawn as if the tip were bare.** The maker calls the IT-18 "totally sheathed" and "isolated", without a figure (its page, read by the sensors' session 2026-12-27), and a sheath can be bitten or worn. So the circuit, and not the sheath, limits the current. The plus wire goes to +5V_A through 3 × 10 MΩ, the minus wire to AGND through 2 × 10 MΩ, and each to the amplifier through 2 × 100 kΩ. No clamp to +5V_A stands on these wires: it would be one more part whose failure feeds them.

| From a bare tip into an animal at the hub's ground (ARITH, +5V_A at 5.27 V) | As drawn, 2 × 100 kΩ a wire: µA | With 2 × 200 kΩ a wire: µA |
|---|---|---|
| In use | 0.18 | 0.18 |
| One 10 MΩ resistor shorted (input 4 shows it) | 0.26 | 0.26 |
| +5V_A's regulator failed, 13.95 V | 0.46 | 0.46 |
| Two 10 MΩ resistors bridged by one drop of solder | 0.53 | 0.53 |
| The amplifier failed, one input at its supply | 26 | 13 |
| Both analog ground pins of the hub's header open, the board's ground up by 1.25 V: through a touched shield | 6 | 6 |
| The same with the diodes between the grounds open too, 5.27 V | 26 | 26 |
| The amplifier failed, both inputs; or +5V_A bridged past the first resistor of one wire | 53 | 26 |
| **Hidden first faults:** one resistor shorted in each wire, then the amplifier failed at both inputs (in one wire only: 79 and 40) | 105 | 53 |
| +5V_A's regulator failed, then the amplifier | 140 | 70 |
| All of these together | 279 | 140 |
| **What it costs:** noise in 20 Hz | 16 m°C | 30 m°C |
| Steady offset, at most | 12 °C | 24 °C |

This is the only copy of the table. Changing between the two columns is a change of four resistors on the same pads, and of the 100 pF between the wires to 47 pF, which keeps the delay. **A bridge past both resistors of a wire would show nowhere,** and a failed amplifier could then send about 5 mA. So the amplifier's inputs are kept 3 mm from the wires as well, pads and tracks alike (the same rule; a track planted there is caught by `tests/test_addon_layout.py`).

One shorted 100 kΩ shows nowhere in use: a bench check measures both wires' 200 kΩ, and the shield's.

What is acceptable is for the qualified person to say (section 7). The table leaves out a supply or a driven output on the lead itself, which would send milliamperes: on the same copper layer nothing but ground and the probe's own nets comes within 3 mm of the wires up to the middle of their 200 kΩ (a rule KiCad checks), the +5 V plane is cut out under them, and no supply is in the socket. **No contact of the socket is the hub's ground itself.** The third is for the cable's shield and goes to AGND through 2 × 100 kΩ of its own, since 2026-12-27 (before, a touched shield could carry 1 mA, and 4.2 mA with the diodes between the grounds open). Its price is a weaker shield: about 0.14 V of mains on it for 10 pF to a mains wire (ARITH), common to both wires; test I shows whether that is too much. One drop of solder from the shield's pad to the ground beside it brings the old case back, so the bench check measures its 200 kΩ as well.

**Input 4 reads the wires' level** through an amplifier of its own (MCP6001), taken midway between the INA188's two gain pins, so that hum common to both wires doesn't leak into the reading: 2.02 V in use. A tip that touches pulls it down (section 4).

**The price:** noise of 16 m°C in 20 Hz instead of 2.6, mostly the amplifier's current noise through the resistors, and an offset of up to 12 °C from the amplifier's own input currents, which is steady and leaves the relative reading alone. **Hum is open:** the wires hang on 12 MΩ, and the probe's own 1 m lead may be unshielded. A place for 1 nF from the lead to AGND is on the board, not fitted; if the bench asks for it, it holds 2 nC at 2 V, which goes through whatever the tip touches first.

**INA188IDR** ($5.01, 8,673 in stock), the same part as for the chair's cells. **No cold junction:** a relative temperature is enough (settled), and the channel's scale word says so. **The socket's slow drift stays in range:** the range is ±88 °C between tip and socket, less up to 12 °C of offset, and with breath and socket both between 15 and 40 °C they differ by at most 25 °C. A socket that warms by 10 °C over hours moves the reading by 10 °C, far slower than a breath; the amplifier adds 0.05 °C.

**Left out:** AD8495, AD8497 and INA333 (no stock); INA826 ($6.65, 268 in stock): it saves 0.13 W, but drifts ten times more, is noisier here and costs more.

## 6. Bridges and radar

**Bridges:** 2.5 V from their own low-noise LP5907 on **+3V3**, through 4.7 Ω, so 2.39 V at the sockets: 23.8 mA, 139 mW. **The 4.7 Ω protects the regulator** (the layout's review, 2026-12-27): with nothing there, a supply wire shorted to the cable's shield lets the capacitors swing its output to about −2 V, where its sheet allows −0.3 V (SNVS798, 5.1); now it stays at 0 V or more, and at −0.03 V with twice the inductance assumed (ARITH: 3 µH, 0.05 Ω at the least, 0.7 to 2.2 µF). Input 3 reads behind it, at the sockets, so the weight divides it out. For the same reason the force and pressure sockets have no capacitor of their own behind their 10 Ω: 1 µF there would swing the switch's output to about −0.7 V, −0.3 allowed (SLVS832D, 7.1). At 5 V from +5V_A they would take 49.8 mA and 1,089 mW, and the hub's hours at 2 W would fall to 11.0. The noise, 15 mN, allows it.

**Radar:** its trial runs from a battery and regulator of its own (settled), with its amplifier at the radar; the board gives it two inputs.

## 7. The clip near the animal: two versions

Numbers only, no preference on safety: a qualified person judges it, and the owner chooses. A body is taken as 1 kΩ [call]. Both versions feed the clip 3.1 to 3.3 V, near its stated minimum of 3 V, to keep the voltage on its leads low. **The design forbids mains and any USB cable during a session;** the tables still show what one would do.

### Version A: from the hub, without isolation

- **Supply:** +5V_A, 2 × 150 Ω, a node held at 4.096 V by a shunt reference (LM4040) with two 5.1 V zeners in parallel as a second clamp, 2 × 100 Ω, the clip's supply lead. The clip's ground lead returns through 2 × 100 Ω.
- **Signal:** 2 × 39.2 kΩ at the socket, divided × 0.80, buffered.
- **Why no single bridge gets past the limits:** each limit is two resistors in line; on the same copper layer nothing comes within 3 mm of the leads, nor of the middles of their resistor pairs, but ground and a short list of nets behind resistors of their own, a rule KiCad checks on the board [call]; the +5 V plane ends before the clip's parts. The pulse's first filter node may stand beside the supply lead only, where a bridge shows as a fixed 4.1 V: on the signal lead it would hide, as a pulse 1.25 times too large; the socket's pins are supply, empty, signal, empty, ground, empty. The board's only capacitor here (1 µF) sits before the lead resistors, so its peak is no higher than the steady current.
- **What the hub sees:** input 15 reads the return resistors, 0.4 V at 2 mA. Supply or ground cut, or unplugged: 0 V. Supply shorted: 1.4 V. Signal cut: the level is 0 V. Signal at a rail †.
- **Shield:** to AGND at the socket, by the hub's rule.
- **Proposed, not in the parts list: a watch on the supply lead.** +5V_A lying on this lead shows nowhere for certain. A comparator with its own reference (TLV3012, on +3V3), fed from the lead through 2 × 130 kΩ over 100 kΩ, trips at 4.3 to 4.7 V; a healthy lead stays at or below 4.1 V, the faulty one is at 5.1 V. Through a diode it lifts input 15 to about 2.7 V, and the hub says "unplug the clip"; it cannot cut that lead itself. **About $3.40** with the diode, before its resistors. With the clip unplugged it also finds an open reference. A dead comparator is itself hidden: bench check.

### Version B: its own battery and a linear optocoupler

- **Animal's side:** three AA alkaline cells; at the holder a 100 mA fuse, a 6.2 V zener across the cells and a reverse-polarity FET; a regulator set to 3.3 V that stands 36 V (TPS7A4901); 2 × 24.9 Ω in each of the supply and ground leads. The signal goes through 2 × 39.2 kΩ to a buffer, then to a servo amplifier (one MCP6002 for both).
- **Wrong cells:** three lithium-ion cells of AA size give 12.6 V. The zener is meant to hold the side at 6.5 V or less until the fuse blows. **That is unproven:** the zener's voltage at the fuse's blowing current, and the time this takes, are not known, so up to 12.6 V must be assumed until the fuse is open. The regulator, which stands 36 V, still gives 3.3 V. The clip then reads not measured until the fuse is changed. Other common sizes have such twins too (UNVERIFIED), so the clamp does this, not the holder.
- **The optocoupler:** the servo drives the HCNR201's LED until the first photodiode carries 3 µA plus 12 µA for 3.3 V.
- **Hub's side:** the second photodiode, an MCP6002 with 240 kΩ and 100 pF: 0.72 V for a clip at 0 V, 3.60 V for 3.3 V. Then the same filter as version A. Nothing on the animal's side switches.
- **Accuracy ‡:** gain ±5 % from unit to unit, −65 ppm/°C, nonlinearity at most 0.07 % over temperature (UNVERIFIED). The servo corrects for the LED's aging; aging of the photodiodes' match is UNVERIFIED. None of this moves a pulse in time.
- **Delay ‡:** 0.036 ± 0.003 ms more, from resistors and capacitors, so one number still undoes it.
- **Battery ‡:** about 4.3 mA, 350 h from 1,500 mAh (both UNVERIFIED). Plugging the clip in closes the battery's circuit, so an unplugged clip uses none. Below 3.75 V a second small coupler raises a flag on input 15 ("change the cells"). Below 3.45 V a comparator switches the side off and **latches**, since cells recover without load; only pulling the clip's plug resets it. So a weak battery gives no reading, never a wrong one.
- **Changing cells:** a panel holder in the rear, open to the outside. The cells are not rechargeable and there is **no charging contact**, so nothing can be charged while worn. Unplug the clip before opening the holder.
- **What the hub sees:**

| At the converter | Means |
|---|---|
| 0.9 to 3.5 V | in use |
| About 0.72 V | the optocoupler works, but the clip's signal is 0: a lead cut, or its supply shorted |
| 0 V | battery empty, clip unplugged, or a dead optocoupler |
| Above 3.5 V | signal or ground lead at the supply †, or a worn LED at its limit |

- **Distance ‡:** the HCNR201 keeps 9.6 mm in air and 10 mm along its surface (UNVERIFIED). The board keeps 8 mm [call] with a slot under both couplers; so do the socket, the holder and their wires from the case and from every other socket. **No +5V_A copper comes within 10 mm of the barrier [call]:** only AGND and the second photodiode's node do. The hub-side amplifier's supply and the flag's 100 kΩ pull-up sit beyond that. The clip's socket is plastic, rated 100 V AC. What the use demands is for the qualified person.
- **Shield:** to the animal side's ground only, never to AGND or the case.

### Single faults

**The clip's leads are taken as bare in both tables.** They are insulated by design, so "no fault" means none on the board: any current here already takes one fault, the clip's broken insulation.

Steady mA through 1 kΩ; "hub ground" means a second path from the animal to the hub's ground: the strap, or the electrodes' ground if it is tied to that. **Without such a path the last column is 0.**

| Version A | Volts on the lead | Between the leads | To hub ground |
|---|---|---|---|
| No fault | 4.1 | 2.9 | 3.4 |
| Shunt reference open | 5.1 | 3.0 | 3.4 |
| One feed, lead or return resistor shorted | 4.1 | 3.2 | 3.6 |
| Whole feed bridged | 5.1 | 3.6 | 4.2 |
| Both lead or both return resistors bridged | 4.1 | 3.4 | 3.9 |
| Any other part of the chain open or shorted | ≤ 4.1 | ≤ 2.9 | ≤ 3.4 |
| +5V_A at 13.95 or 12.05 V (its regulator fails, or +12 V touches it) | 4.1; 5.6 if the reference burns open | 2.9; 4.0 | 3.4; 4.7 |
| **+5V_A onto a lead at the socket**, past everything | **5.1** | **4.2** | **5.1** |
| +3V3 onto a lead at the socket | 3.3 | 2.7 | 3.3 |
| Signal amplifier's input at +5V_A, or at 13.95 V | 5.1; 14.0 | 0.06; 0.18 | 0.06; 0.18 |
| AGND lost at J601 (the diodes carry it) | ground lead ≤ 1.25 | 2.9 | 3.4; ground lead 1.0 |
| ±12 V on a lead; wrong seat; wrong plug | not on the board; keyed out; does not fit | — | — |
| Healthy USB supply or charger connected | — | as no fault | its whole leakage, not limited here |
| **That supply's insulation fails:** 230 V on the hub's ground | 230 | — | **230 mA** (325 peak) through a touched shield, which has no resistor; 190 mA (271 peak) through the clip's ground lead |

| Version B | Volts on the lead | Between the leads | To hub ground |
|---|---|---|---|
| No fault | 3.3 | 3.0 | 0 |
| One or both lead resistors shorted | 3.3 | 3.1 | 0 |
| Regulator fails through, new cells | 5.0 | 4.5 | 0 |
| **Battery onto a lead at the socket** | **5.0** | **4.7** | 0 |
| Any resistor, LED or photodiode open | ≤ 3.3 | ≤ 3.0 | 0 |
| Wrong cells (12.6 V) | 3.3 | 3.0 | 0 |
| **Barrier shorted, to +5V_A** | **8.4** to hub ground | 3.0 | **8.0** |
| Barrier shorted, to AGND | 3.3 | 3.0 | 3.1 |
| Barrier shorted, to the hub's amplifier | 3.3 | 3.0 | 0.02 |
| Any fault of the hub's rails, seat or ground | 3.3 | 3.0 | 0 |
| Healthy USB supply or charger connected | 3.3 | 3.0 | under 0.001 ‡ |
| That supply's insulation fails: 230 V, 50 Hz | 230 across the barrier | 3.0 | 0.0015 (1.5 µA) ‡ |

**The 1.5 µA** is 0.09 µA through the two couplers (1.2 pF ‡) and 1.4 µA through 20 pF of stray capacitance [call]: about 5 pF from the battery, holder and copper, 10 pF from the clip's lead beside the other leads, 5 pF from the animal and chair to the hub's other leads. It must be measured in place.

**Peaks:** the clip's own 2.2 µF, on its little board, can give its full supply voltage across 1 kΩ for about 2 ms: 4.1 mA in version A without a fault and 5.6 mA at worst; 3.3 and 5.0 mA in version B. No circuit in the hub can limit that. Other peaks equal the steady values.

**The converter version (MEJ2S0505SC and AMC1311, $20.09) is left out:** it switches at 45 kHz through 4 pF, 5.7 µA for each 5 V of its swing, near electrodes. Its sheet asks for a 10 % load: 53 mA, 1.17 W, leaving about 25 h. Its barrier passes 0.40 µA at 230 V, 50 Hz, before stray. Its figures are UNVERIFIED. It would need no battery of its own.

### Hidden first faults, and what a second one then gives

"Hidden" means that nothing shows it in use. Steady mA; the clip's own capacitor gives the peak of the voltage between the leads as before.

| Hidden first | Then | Volts | Between the leads | To hub ground | How to find the first |
|---|---|---|---|---|---|
| **A: +5V_A onto the clip's supply lead** | +5V_A's regulator fails | **14.0** | **11.6** | **14.0** | Nothing today; the watch proposed under version A. Staff: above 4.2 V on the socket's supply pin, clip unplugged |
| A: reference open | +5V_A's regulator fails | 5.6 | 4.0 | 4.7 | Hub: input 15 rises, if the bench finds the step clear †. Staff: node above 4.2 V on a meter |
| A: one zener open | the same, and the reference burns open | 5.6 | 4.0 | 4.7 | Bench check: 30 mA into a test point, reference lifted by taking out its 0 Ω link |
| A: both zeners open | the same | 14.0 | 8.2 | 9.3 | The same check; this is why there are two |
| A: a lead or return resistor shorted | +5V_A onto a lead, or its regulator fails | 5.6 | 4.6 | 5.1 | Ohmmeter from socket pin to test point |
| A: ground diodes open, or J601's pin 10 or 12 open | the other AGND pin opens | 1.25; to 5.1 on the ground lead if the diodes were open too (a third fault) | 2.9 | 1.0; 4.2 | Ohmmeter on each pin and diode, plug pulled. With both pins gone the supply watcher stops the board |
| **B: barrier shorted to +5V_A** | +5V_A's regulator fails | **17.2** | 3.0 | **16.4** | Below |
| B: barrier shorted to +5V_A | battery onto a lead | 10.0 | 4.7 | 10.0 | Below |
| B: barrier shorted to AGND | battery onto a lead | 5.0 | 4.7 | 5.0 | Below |
| **B: barrier shorted to AGND** | **230 V on the hub's ground** | 230 | 3.0 | **230** by a touched shield; 219 by the ground lead | Below |
| B: regulator failed through | wrong cells | 6.5; up to 12.6 until the fuse is open | 5.9; 11.5 | 0 | Meter at the socket: 3.3 V |
| B: battery onto the clip's supply lead | wrong cells | 6.5; up to 12.6 until the fuse is open | 6.2; 12.0 | 0 | The same |
| B: zener open or fuse bridged | wrong cells | 3.3 | 3.0 | 0 | Bench check of both |

**B's barrier:** at each change of cells, with the clip and hub off, an ohmmeter from the clip socket's ground pin to AGND, and to +5V_A. It finds **hard shorts only**. A weakened barrier needs an insulation tester at a voltage the qualified person sets.

### To choose from

**What these figures are:** calculated, not measured, for a body of 1,000 Ω. First the worst single fault, then a fault that nobody notices plus a second one.

**Rows marked ‡ rest wholly or partly on the HCNR201's data sheet, to be read by a person first:** version B's insulation, its spacing, its servo (accuracy), its battery hours and its delay. The maker's public page: <https://docs.broadcom.com/doc/HCNR200-HCNR201-High-Linearity-Analog-Optocouplers-DS>. Until then those figures are UNVERIFIED.

| | A: from the hub | B: own battery, optocoupler |
|---|---|---|
| **"To hub ground"** in the rows below | 0 unless the animal also touches a second path: the grounding strap, the electrodes' ground if tied to the hub, another sensor's shield, or the breath probe's bare tip | The same, and the barrier must also have failed |
| Worst single fault, on battery ‡ | 5.1 V (5.6 V if a failed regulator also burns the reference open); 4.2 mA between leads, 5.1 mA to hub ground; peak 5.6 mA | Barrier intact: 5.0 V, 4.7 mA between leads, peak 5.0 mA, none to hub ground. Barrier shorted to +5V_A: 8.4 V, 8.0 mA to hub ground |
| Hidden first fault, then a second, on battery ‡ | 14.0 V; 11.6 mA between leads, 14.0 mA to hub ground. With the proposed watch ($3.40) that first fault shows, and the next worst is 5.6 V, 4.6 and 5.1 mA (14.0 V, 8.2 and 9.3 mA only if both zeners and the reference have failed too) | 17.2 V; 16.4 mA to hub ground; 6.2 mA between leads, up to 12.0 until the fuse is open |
| Mains on the hub's ground, to hub ground ‡ | 230,000 µA through a touched shield, the larger; 190,000 µA through the clip's ground lead | 1.5 µA; 230,000 µA through a touched shield if the barrier was already shorted |
| Noise at the clip's output, 50 Hz | 6.8 µV | 8.1 µV |
| Delay at the board; with the box (B ‡) | 1.02 ± 0.03 ms; 1.23 | 1.05 ± 0.03 ms; 1.26 |
| Parts for the clip's circuit | $1.12 | $49.45, of which $28.07 the holder |
| Hub's hours at 2 W | 36.2 | 37.3 |
| Clip's own battery (B ‡) | none | about 350 h, 40 days of 8 h |
| Each day | Check that no USB cable or charger is on the hub | The same check, for the other sensors; look at the battery flag; unplug the clip after use. About once a month: new alkaline cells and the ohmmeter check |
| **Cannot cover** | Mains or any other voltage that reaches the hub's ground, by a path listed here or not | A barrier that shorts or weakens between checks. Faults on the animal's side |

**Neither covers** the current between the clip's own leads if both touch the animal, the clip's peak, its heat, or **the other sensors**: the breath probe near the nostril, the lever and the chair stay joined to the hub. If the probe's bare tip touches the animal, it is itself the second path (section 5 gives its current; its shield and ground are to be checked), also in version B.

## 8. Place, heat and cables

- **Place [call]:** a board of 190 × 50 mm stands on its long edge behind the hub's board, in the 38 mm between it and the rear panel, inside the case's 59 mm of height. Its clip end reaches 22 mm past the hub's left end, so that it stops short of the status light and the USB port (x = 182 and 206 on the hub). The fit, with sockets reaching inward and the status light and USB cover there, must be checked in a drawing.
- **Cables:** seven sockets through the **rear** panel, as the front is full: five M12, the clip's and the probe's. The rear is stock 2 mm aluminum; **it becomes a circuit-board panel like the front (the PI, 2026-12-27)**, with copper-free rings at least 23 mm wide for the M12 sockets, so each shell meets the case only by its own wire (section 3). Five such rings take 115 mm side by side (ARITH). The one bond stays at H301.
- **Order:** clip and probe at one end, away from the USB cover and J601's clocks. Version B adds the battery holder.
- **The clip's two versions on this board [call, 2026-12-27]:** version A's parts have their places and stay empty. Version B, or an amplifier of the clip's own if test A asks for one, goes on a small board of its own, joined by a 5-way header (5 V through 120 Ω, signal, flag, two grounds), which stays empty too. So B's barrier, slot and battery side cross no copper of this board, and section 7's distances are kept there. From the sensors' session, 2026-12-27:
  - **Never both at once:** any part of version A would be a path around B's barrier. It is written on the schematic and on the board. With B fitted, bring-up measures the resistance from every contact of the clip's socket to AGND and to +5V_A, before a clip is plugged in.
  - **The barrier includes the mechanics:** the small board's screws and standoffs, the wires to the clip's socket and the battery holder, and whatever a loosened wire could touch in the case keep section 7's distances too.
  - **The header can't mislead:** it is a shrouded 5-way with one way in. Unplugged, input 5 rests at 0 V, which is outside the clip's band: not measured. The probe's header is of another family with 2.0 mm between its contacts (JST PH), so its plug cannot enter the clip's headers.
- **What a capacitor keeps.** X7R loses value with voltage, 10 % with its tolerance and up to 15 % with temperature. No maker's curve at voltage could be read, so none is assumed (UNVERIFIED); the last column says what may be lost to it.

  | Where | Asked for by the sheet | Fitted | Left before voltage | May lose to voltage |
  |---|---|---|---|---|
  | LP5907 in (3.3 V) and out (2.5 V) | 0.7 µF at the least, 10 at the most on the output, over all conditions (5.6) | 2 × 1 µF, 25 V each side | 1.53 µF | 54 % |
  | REF3440 out and ADS8332 REF+ (4.1 V), each pair | 0.1 to 10 µF, and 10 µF "required" | 10 µF, 50 V, and 2 × 100 nF | 7.8 µF | no least value after losses is given; at the most 11 µF new, before voltage takes its part, as in TI's own circuit (9.2.2.1) |
  | ADS8332, VBD (3.3 V) | 10 µF recommended | 1 µF, 25 V, and 100 nF, each | 0.77 µF | no least value is given; small on purpose (section 1) |
  | TPS22941 and TPS22943 out, before the 10 Ω of SENS_5V, and VBD | 0.1 µF | 1 µF or more, at the switch | 0.77 µF | 87 % |
  | INA188, TPS3839 (5.1 V) | 0.1 µF recommended | 100 nF, 50 V, each, and the rail's 3 × 10 µF | 77 nF and 23 µF | no least value is given |
  | MCP6001, MCP6004 (5.1 V) | 0.01 to 0.1 µF | 100 nF, 50 V, each | 77 nF | 87 % |
  | REF3440 in (5.1 V) | 0.1 µF, with 1 to 10 for steps | 100 nF, 50 V, and the rail's 3 × 10 µF, 50 V | 77 nF and 23 µF | the 0.1 is met by both together |
  | The three switches' inputs | 1 µF "usually sufficient" (9.1.4) | 1 µF, 25 V, and a 10 µF on each rail | 0.77 and 7.7 µF | met by both together |
  | ADS8332, VA (5.1 V) | 10 µF | 10 µF, 50 V, each | 7.7 µF | no least value is given |

- **A cracked capacitor:** those straight on +5V_A and +3V3 have no switch of this board before them, only the hub's regulators. By their limits and heat these feed a soft short with about 1.2 W on +5V_A and 0.5 W on +3V3 (ARITH), without end. So those capacitors stand at least 6 mm off the screws' keep-outs, 5 mm off the edges and 2.5 mm off every header, and **all of them are soft-ended, the lab's standard for new boards** (100 nF KEMET C0603X104K5RACTU, 1 µF Murata GCJ188R71E105KA01D, 10 µF KYOCERA AVX 12105C106K4Z2A; the makers' sheets read by wl-xarcade's and wl-orchestrator's sessions, a second reading still to come). The assembler is told in words that ordinary ones may not be fitted instead.
- **Heat:** 0.70 W in a closed case. The hub's +3V3 regulator reaches about 111 °C at full load (ARITH, 45 °C air), under its 125 °C.

## 9. What the bench tests must answer first

The sensors' plan (tests A to H) covers signals and noise, but no broken wires. **To add**, item 1 first:

1. **Clip, at 3.1 V and 3.3 V**, not only at 5 V: is its light and signal enough? Its current worn, idle and in the dark; current and output with each wire cut, each pair shorted, and unplugged; its highest and lowest healthy output; how long a knock holds it at a limit; how its output falls after power goes.
2. **Force and pressure:** zero and full scale of the force cell, unit by unit, against 0.3 V and 98 % of input 2; for both, the output and current with the **ground wire cut**, and whether input 14's step stays clear over units (wl-xspectator's test I).
3. **Chair cells:** each cell's load from the empty chair, which sets "too light"; the weight of chair and animal; the noise at **2.39 V**, not only at 5 V.
4. **Probe and pressure:** the probe's plug, resistance and swing in front of a nostril; the pressure with a blocked and a wet tube.
5. **The board itself, from its layout's review (2026-12-27):** a chair cell's supply wire shorted to its shield, with a scope on the regulator's output (test point CELL2V), never under −0.3 V; the probe's reading in damp air, since 2 GΩ of flux or moisture at its amplifier's inputs is about 5 °C (ARITH); +5V_A at both converters during a conversion, as their 10 µF stand 9 mm away. **Every wrong plug of section 3's table once**, among them the force plug in the hub's lever socket: the hub says "not measured" (read in the hub's circuit and firmware by wl-xcon, 2026-12-28; never tried).
6. **Hub:** core 0's time with 16 channels (XH-044); rail noise with 25 mA on +3V3 and 25 mA on +5V_A; the real pack hours.

## 10. Parts (DigiKey, one piece, read 2026-12-25)

The two after `MPJ-T-F` are version A's; the last ten are version B's.

| Part | Qty | Each, $ | In stock |
|---|---|---|---|
| `ADS8332IPW` | 2 | 23.02 | 321 |
| `INA188IDR` | 5 | 5.01 | 8,673 |
| `MCP6004-I/ST` | 3 | 0.53 | 2,131 |
| `REF3440TIDBVR` | 2 | 4.32 | 3,862 |
| `TPS22943DCKR` | 1 | 1.41 | 18,255 |
| `TPS3839K50DBZR` | 1 | 0.53 | 1,829 |
| `LP5907MFX-2.5/NOPB` | 1 | 0.89 | 13,955 |
| `BAV199LT1G` | 14 | 0.16 | 422,504 |
| `BHR-12-VUA` | 1 | 0.61 | 4,442 |
| `FCS-12-SG` | 2 | 0.43 | 10,266 |
| `HR30-6R-6S(71)` | 1 | 11.76 | 1,508 |
| `MPJ-T-F` | 1 | 5.71 | 2,970 |
| `LM4040B41IDBZR` | 1 | 0.84 | 29,583 |
| `BZT52C5V1-TP` | 2 | 0.14 | 48,611 |
| `HCNR201-500E` | 1 | 6.59 | 2,439 |
| `MCP6002-I/SN` | 2 | 0.42 | 32,742 |
| `TPS7A4901DGNR` | 1 | 3.68 | 9,458 |
| `1SMA5920BT3G` | 1 | 0.56 | 35,858 |
| `F0603G0R10FNTR` | 1 | 1.08 | 76,594 |
| `TLV3012AIDBVR` | 2 | 3.24 | 15,602 |
| `VO617A-3X007T` | 1 | 0.42 | 8,002 |
| `BSS84-7-F` | 1 | 0.26 | 258,849 |
| `BX0013/1` | 1 | 28.07 | 120 |
| `LR6XWA/BXU` | 3 | 0.49 | 895,891 |

**Common $105.33; A adds $1.12, total $106.45; B adds $49.45, total $154.78.** UNVERIFIED: every figure of the HCNR201, MEJ2S0505SC, suppressor, BAV199, zeners, fuse, VO617A, BSS84, holder and connectors. **The five M12 sockets come on top:** about $126 at $25.18 each (Phoenix 1419690, RSP Supply's page, 2026-12-27; not yet a lab standard). `TPS22941DCKR` (two), `ESD2CANFD24DBZRQ1` (ten), `MCP6001T-I/OT` and `B3B-PH-K` (one each), the JST XH headers and the Phoenix MC 1,5 headers for the clip were not looked up at DigiKey. Version A's one suppressor and the parts of its watch are not in the sums; nor is version B's own small board. Not priced: bare board, passives, rear panel, mating plugs, cables, assembly.

## 11. Open questions

**For the owner**

1. **The clip:** A or B, after a qualified person has read section 7.
2. **Hours:** is about 36 h on a pack, instead of 49, enough?

Settled 2026-12-27: the clip's plug is of its own kind, and the rear panel becomes a circuit board ([decisions.md](../../decisions.md)).

**For the sensors' session:** does the clip give enough signal at 3.1 V? Settled: relative breath temperature, one summed chair force with a dead cell flagged, nothing above 100 Hz, the radar on its own battery.

**A spike above the supply, not settled** (2026-12-28): when a short begins at the plug itself, tracks and a chip's own capacitance can ring for some nanoseconds. With an instant, perfect short and 50 pF in the chip, +5V_A reaches 5.9 V at the most with 12 nH of track; the farthest supply pin is 4.4 mm from its capacitor, about 4 nH (SIMULATED, an upper bound). The chips allow 6 V (TPS22941, SLVS832D p. 3, the tightest), 7 V (ADS8332, SBAS363E p. 6; MCP6001/4, DS20001733L p. 3; TPS3839, its sheet's p. 6) and 40 V (INA188, SBOS632 p. 4), all read 2026-12-28. **The REF3440T's limit is not read:** its sheet was not to be had that day. A probe on +5V_A at U106 and U103 while the ribbon is shorted settles it on the bench.

**A ribbon shorted while the hub runs** pulls no chip below ground, but +5V_A falls in about 25 µs while 10 µF each hold the two references at 4.1 V. They then push about an ampere for some tens of microseconds back through diodes in the converters and references, where the sheet allows VA + 0.3 V (SBAS363E, 8.1; SIMULATED by the reviewer with a generic diode); the cells' regulator and switch see a smaller current the wrong way. **So after a shorted ribbon this board's converters and references are suspect too,** and somebody holds each against a known voltage before its data are used. If the board is ever wired again, a Schottky diode goes from each reference to +5V_A.

**Not checked:** the type T slope and the IT-18's plug are UNVERIFIED; only the chair cells' and the probe's wire faults were simulated, on idealized amplifiers; the battery's capacity and the clip's current at 3 V are assumed.
