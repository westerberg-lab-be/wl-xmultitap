# What wl-xmultitap needs of wl-xcon

wl-xcon's console sets the hub's photodiode and lever thresholds, shows the hub's state, and writes the hub's
identity into the session record. It reads the hub only through wl-sync's board and CM5; the link
format is the design's §8, its one source. Nothing here changes wl-xcon: it records what we need, for
wl-xcon's own planning. Written 2026-12-19, at the build plan's Task 1; the lever (format v1.2) added
at Task 5b, the same day.

## The work (design §14)

1. **A console setting for the PD1 and PD2 thresholds, in volts,** sent at session open and whenever
   the hub reports its default (sub-slots 11–12, bit 15 set). Threshold code t is t × 5.000 V / 4096
   at the TIA output, the waveform channel's code shifted right by 3 (§8.5). The hub's default is
   t = 819, 1.00 V; it keeps no received threshold across a restart.
2. **A console setting for the lever's threshold and hysteresis, in channel 8's ADC codes** (0 to
   32767, design §5.6), sent as `LEVER_THRESH` (§8.5) at session open and whenever the hub reports
   its default (sub-slot 24, bit 15 set). The hub's defaults are 16384 (mid-span) and 1638 (5 % of
   the span), unmeasured until a real lever's travel is. The lever is pressed when channel 8 is at or
   above the threshold and released at or below threshold − hysteresis. **Warn, do not refuse,**
   when the hysteresis is 0 (the comparator can chatter at the threshold, held off only by the
   lockout) or larger than the threshold (the clearing level is below 0 V, which only a negative
   reading reaches); the hub accepts every pair. The board, not wl-xcon, compares the read-back
   (sub-slots 24–25) and resends, as for the photodiodes.
3. **The console items of §12** (below).
4. **The session record** holds the hub's unit ID, firmware version, delays (tick-to-sample, sub-slot
   4; mic FIR group delay, sub-slot 5), the thresholds in force (the photodiodes' and the lever's)
   and the booth inputs' lockout (sub-slot 17, 0.1 ms).
5. **Online, any hub channel at or below −4.90 V is "not measured".** A not-measured joystick must
   never read as full deflection, a not-measured lever position never as full deflection or rest,
   a not-measured photodiode or Tilt channel not as dark or dead, and a button at its not-measured
   level not as released.
6. Dead photodiode edge fibers are caught by the session-start flash check (wl-xcon's XC-644).

7. **The booth's climate and door (format v1.3, 2026-12-25), from sub-slots 18 and 29–35** (§8.7): temperature, humidity, the door and one spare
   switch. Show "cut", "shorted", "not known" and "not measured" as themselves, never as open or closed; a count (31, 35) that has not moved for three periods (3 s for 31; in 35 door 150 ms, spare 300 ms) is a
   stale value. Reason 7 is the slow bus quieted for the noise test, reason 8 a temperature no booth has (a cut wire). While sub-slot 18 says
   the bus is quieted, say so: the door is not watched then. Whether a session shows, records or warns on any of them is wl-xcon's.

## What the console shows (design §12)

- **Per pack:** charge estimate and voltage, which bay supplies, low and critical warnings. **"Supplying" can name the wrong pack when both read within about 0.3 V (XH-160): never let it say which pack to pull.** That is "critical"'s job. Low: "have a charged pack ready". One pack critical: "change this pack". The only pack critical: "put a fresh pack in the empty bay, then take this one out". Both: "end or pause the session, then change both, the lower one first", since pulling either may stop the hub.
- **Link:** up or down; CRC errors and lost ticks since session start; format and firmware version;
  unit ID.
- **PD thresholds in force,** in volts, marked "hub default" until wl-xcon's setting is acked.
- **The lever's threshold and hysteresis in force,** in codes, marked "hub default" the same way
  (sub-slot 24, bit 15), and the booth inputs' lockout (sub-slot 17).
- Per channel, "not measured" with its reason (§11: 1 sensor absent, 2 sensor fault, 3 stale
  reading, 4 ADC fault, 5 self-check, 6 phantom fault; **the lever's 1 and 2 need words of their own**, below); each mic's phantom current; USB power present
  (sub-slot 8, bit 8) and temperature warnings. All are warnings, not refusals.

## The sensor supply off (XH-150, 2026-12-26)

The hub's ±14 V supply has a switch that turns off after a short circuit. The joystick, the tilt, the lever, both microphones and the photodiodes then give
nothing. **The photodiode edges stop too:** their amplifiers hang on that supply, and there may be one false edge as it falls. The button, the light and the link go on.
Format v1.3 has no word of its own for it (v1.4: XH-164).

- **How to tell:** reason 2 on **all** of channels 0 to 6 (sub-slot 20 = `0x2222`, sub-slot 21's low three digits = `222`), in two slow-word cycles running
  (2.6 ms). Nothing else gives those channels reason 2. A single cycle is a glitch: no message.
- **Show this, at once and until it ends:** "The hub reports that its sensor supply is off, most likely after a short circuit. Plug in a microphone or the lever and leave it in. If the sensors return, the hub works, but have it checked. If not, unplug the joystick, lever and microphones. Take both battery packs out, wait 10 seconds, then put a full one in. Plug the sensors back in one at a time, a microphone or the lever first. If the sensors don't return with a microphone or the lever plugged in either, stop using the hub."
- **Why a microphone or the lever comes first:** the hub's own fault line can be stuck. Only a sensor that draws current from the supply shows the hub that the supply works; it needs 0.6 s,
  and the marking comes back when that sensor is pulled out.
- **The 10 seconds matter:** the switch lets go only when the hub's 5 V has fallen under about 1.4 V. Restarting the hub's processor does not end it.
- **While it lasts, one message:** not one more for each channel. A lever that is unplugged keeps reason 1.
- **No photodiode edge counts while it lasts,** nor in the 20 ms before. Sub-slots 11 and 12 read `0x8000`, v1.3's word for "the threshold is not in force, the edges are not to be
  trusted"; it is the nearest one, not an exact one. **Don't read it as "threshold 0, default",** which is what its bits say: the threshold is unknown, and no check of waveform against edges may use it.
  Reason 2 on the analog channels means that the edges are unknown too. No threshold needs to be sent for it: the hub keeps the one it has, and one sent again does no harm.
- **The record:** the 20 ms before the first such frame can hold wrong values that were sent as measured (design §11). Mark them.
- **It may end by itself:** 0.6 s after a microphone or the lever shows that the supply works, or after 5 s if neither is plugged in. Then show, as a warning: "The hub reported its sensor supply
  off for a moment. It works again. If this comes back, have the hub checked." The hub has no word for the cause: a sagging battery supply, its own fault line, or two microphones pulled out at once. Keep in the record that it was there.
- **Reason 3 on all these channels in the hub's first 0.6 s** is "not measured yet", no fault. After a sign in that time it can last up to about 5 s.

- **−14 V lost alone is not noticed (XH-165).** The hub's own −14 V converter can fail with +14 V good; no reason is sent then. The joystick then likely reads near 0 V for every negative position, a believable center,
  and both microphones are clipped or stuck. A joystick that never goes negative, or a microphone channel with only one sign, is a reason to stop and have the hub checked.

## The lever's two reasons (channel 8; changed 2026-12-23)

The codes, the format and the rule are as before: `0x8000` is never a position, bit 8 is set with it. What changed is which reason comes, and
what the hub can honestly say. Before, an unplugged lever always came as 2; the hub now sends 1. **For wl-xcon to change:**

1. **Reason 1 on channel 8** is worded: "No lever seen: unplugged, or its presence or return wire is broken". Not plain "absent" or "unplugged": the
   hub cannot tell the three apart.
2. **Reason 2 on channel 8** is worded: "Lever plugged in, but its cable, supply or sensor is faulty". It no longer covers a lever that is not there.
3. **On a rig with no lever**, reason 1 is the resting state: one quiet line, not a new warning each time. Reason 2 is always worth a warning.
4. **For 5 ms (one lockout) after a plug is pushed in** the reason may read 2 before the lever is measured. Do not record that alone as a fault.
5. The button has no reason: bit 9 says "not measured" for a plug that is out and for a broken or shorted wire alike. Word it so.

**The button (the PI's choice, 2026-12-23): nothing changes on the wire.** Its contact now opens when pressed, inside the hub; bit 1 set is still "pressed" and bit 9 still "not measured".
For the console's help text only: a button that stays pressed with nobody there is likely a bad contact, and presses that stop coming may be water in the plug. The hub can flag neither.

wl-xcon held no text for these reasons on 2026-12-23 (searched there: none found).

## Values with a meaning of their own

- **Unit ID `0xFFFF_FFFF`** (sub-slots 2–3) is shown as **"unit not set up"**: the hub has no valid
  unit block, so its Tilt input is uncorrected and its tick-to-sample delay unknown.
- **Charge `0xFF`** (sub-slot 9, per bay) is shown as **unknown**: there is no measured discharge
  table yet (test P2), or the bay is empty.
- **Tick-to-sample delay `0xFFFF`** (sub-slot 4) is "not yet measured" and is recorded as such, never
  as a delay.

## The threshold read-back (agreed with wl-sync, 2026-12-19)

The board, not wl-xcon, compares the thresholds in force (sub-slots 11–12, bit 15 included) and the
ack count (sub-slot 13) with the PD_THRESH it last sent, and resends (design §8.7). wl-xcon sends its
setting at session open and on the default flag and shows what the hub reports; it runs no second
compare-and-resend loop, so the two layers never resend against each other. A threshold that stays
different from the setting is shown as such.
