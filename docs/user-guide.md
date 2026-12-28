# User guide

For the person running a session with the hub. **No hub exists yet.** This page says how it is designed to behave, and nothing here
has been tried on a real unit. Before the first use, a unit must pass the whole [bring-up runbook](bring-up.md).

![What connects to the hub](media/diagram-system.svg)

## Before a session

1. **Put a full pack in each bay.** Only the packs named in the [battery rules](bring-up.md#battery-rules) may be used. A hub that is
   off needs a pack above 13.9 V to start, 14.5 V at the worst (calculated).
2. **Plug nothing into a pack while it is in the hub,** neither its D-tap nor its USB socket. A cable there ties the hub's ground to
   something else, and the hub must float.
3. **Take out any USB cable.** The hub's USB socket is for loading firmware, never for a session.
4. **Check the plugs:** microphones, Tilt, joystick, photodiodes, lever, button, ambient board, and the four fibers. Cap the button's
   socket if no button is used: a wet open socket can read as a press.
5. **Make the screen flash** and see that both photodiode events arrive. A pulled event fiber looks like "no light" and gives no
   warning of its own.

## Changing a pack during a session

| The console says | What to do |
|---|---|
| Low | Have a charged pack ready |
| One pack critical | Change that pack now. The other one carries the hub |
| Both packs critical | End or pause the session first. Then change both, the one with the lower voltage first |
| Only one pack in, and it must go | Put the fresh pack in the empty bay **before** taking the old one out |

Go by "low" and "critical", never by "supplying": when both packs read nearly the same, the hub can name the wrong one. Look again
after a change, since the pack that stayed in may now read critical.

**If the box is warm, take both packs out at once and don't put them back,** even if the hub still seems to work. A failed part inside may be
heating, with up to about 20 W (calculated), and nothing in the hub is sure to end that. The hub goes to repair.

**If the hub suddenly goes dark, take both packs out at once.** If the box is cool and the packs were charged, put them back once. If the hub
goes dark again, it goes to repair.

**If the hub has stopped, take the packs out.** A stopped hub still drains them slowly, and nothing on the board ends that.

**Have the empty bay checked once a month,** and after any short on a battery cable.

**Plug the ambient board's cable in or out only with the hub off.**

## Reading the data

wl-sync turns each channel back into a voltage. **A reading of −4.90 V or below means "not measured".** It is never a real value.
The hub sends a reason with it:

| Reason | Meaning | First thing to check |
|---|---|---|
| 1 | Sensor absent | Its plug. For the lever, also a broken presence or return wire |
| 2 | Sensor fault | Its cable. On all analog channels at once: the ±14 V supply has shut down after a short circuit |
| 3 | Stale reading | The ambient board's cable |
| 4 | Converter fault | The hub itself |
| 5 | Self-check | The hub itself |
| 6 | Microphone supply fault | The microphone, its cable and its plug |
| 7 | Paused by command | Nothing. The booth's slow readings come back by themselves |
| 8 | Value not believable | The air sensor's lead |

What sets each one is in the [design, §11](superpowers/specs/2026-12-19-wl-xmultitap-design.md#11-grounding-and-failure-behavior).

**If all nine channels read −5 V together,** the hub is off or a fiber is out. If the ±14 V supply has shut down, find the short
circuit first. Then take away all power, both packs, and put them back.

## What the hub cannot tell you

- **Tilt unplugged reads 0 V,** not "not measured". Zero means dead in Tilt's own rules: a live sensor never reads below 0.125 V.
- **A water film on the button's contact can hide a press,** and a corroded contact can look like a steady one.
- **A photodiode's event fiber that is out gives missing events,** never wrong ones.

## With the add-on board

Its sensors need link format v1.4 and matching firmware, and neither is finished.

**Don't use it with an animal yet.** Two things are open, and both must be settled first:

- A failed part in the hub could put the battery's voltage on the chair's force sensors. A cut-off against that is being worked out.
- If a sensor's insulation is broken, a current could reach the animal even with everything else healthy. How the sensors are insulated and
  tested isn't decided yet.

- **"Unplug the force and pressure sensors now"** and **"Unplug the chair cells now"** ask you to act. A cable is damaged and heats a part inside
  the hub. **Pull those plugs at once, and don't go on with the session while the message stands.** Tell whoever looks after the hub before its
  data are used again.
- **Plug in the force sensor or the pressure sensor, not both,** until the bench test has shown that they can share a supply. A damaged cable on one
  could otherwise harm the other.
- **The chair's weight needs a zero** taken with the chair empty. The console asks a person to confirm that it is empty. The hub never takes a
  zero by itself, since it can't tell an empty chair from a seated animal after a restart.
- **Take both packs off the hub before you plug in or pull the board's ribbon cable.** Joined live, the board's empty capacitors can drop the hub's
  3.3 V far enough to restart its processor.
- **If the ribbon was ever shorted or damaged,** don't trust the hub's data until somebody has checked every analog input of both boards against a known voltage. The
  short can harm the converters on both boards, and they may go on giving numbers that look normal.
- **A slightly damaged chair cable can hide:** a small leak from it to the cable's shield makes the weight read a little low, 0.5 % at most, and gives no
  warning. A larger one also lowers the measured supply of the chair's cells.
- **The two spare inputs believe anything.** Check yourself what is plugged in there.
