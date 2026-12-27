# How it works

An overview for someone who will use, build or change the hub. The [design](superpowers/specs/2026-12-19-wl-xmultitap-design.md) is the
full account and wins wherever the two differ. All figures are calculated, simulated or from data sheets. None has been measured.

## One instant for everything

wl-sync sends the hub a tick over fiber, 50,000 times a second. The start of each tick makes the hub's converter sample all eight of its
inputs at once. Hardware does this, with no program in between, so the moment doesn't depend on what the processor is doing. The hub never
decides for itself when to sample.

For each tick the hub sends back one frame of 27 bytes: nine channels, a slowly changing word with its state, the lever and button, and a
checksum. That takes 10.8 µs of the 20 µs between ticks. The format is in the
[design, §8](superpowers/specs/2026-12-19-wl-xmultitap-design.md#8-the-link-format-v13-v12-agreed-with-wl-sync-2026-12-19).

## The nine channels

| Channel | Input | Plug | What the hub does with it |
|---|---|---|---|
| 0, 1 | Microphones | XLR | Supplies them with 12 V, amplifies 34 times, sends up to 20 kHz |
| 2 | Tilt, the chair's motion | BNC | Buffers it. An unplugged cable reads 0 V, which means dead |
| 3, 4 | Joystick X and Y | BNC | Buffers it |
| 5, 6 | Photodiodes | BNC | Turns their current into a voltage |
| 7 | Ambient light | M8, 8 poles | Reads a digital sensor on the ambient board, about 100 times a second |
| 8 | Lever position | M12, 8 poles | Supplies the sensor with 5 V and watches its cable |

The button, on an M8 plug, travels beside them as one bit with its own "not measured" bit. The ambient board also reads the booth's
temperature, humidity and door.

**Photodiode events take a faster way out.** A comparator watches each photodiode directly and lights a fiber of its own when light
appears, so the event doesn't wait for a frame.

## Power

![How the hub is powered](media/diagram-power.svg)

An ideal diode is a transistor that conducts one way with almost no loss. With one behind each pack, either pack runs the hub, and
neither can charge the other. Estimated use is 1.5 to 2 W, which one 98 Wh pack covers for 45 to 49 hours.

## Quiet ground

- **The hub floats.** It has batteries and optical fibers, and no wire leads out of the booth.
- **Analog and digital ground meet at one point** on the board. Nothing else may join them, in a cable or in the case.
- **The front panel is a circuit board,** so that the plugs' shells don't touch the metal case.

## When something fails

A failure is meant to read as "not measured", never as a believable wrong value. The hub marks a missing or faulty sensor itself. If the
hub or its fiber dies, wl-sync drives every channel to −5 V in hardware within 5 ms. The few cases that this doesn't catch are named in
the [user guide](user-guide.md#what-the-hub-cannot-tell-you) and in the design, §5.6 and §11.

## The boards

| Board | What it is |
|---|---|
| [`hub`](../hardware/hub) | The hub itself, six layers, 258 × 115 mm |
| [`amb`](../hardware/amb) | Light sensor, door and spare switch, 34 × 50 mm, at the animal's head height |
| [`air`](../hardware/air) | Temperature and humidity, 12 × 26 mm, on a short lead from the ambient board |
| [`addon`](../hardware/addon) | More sensors: lever force, pulse, breath and the chair's load. Four layers, 190 × 50 mm, on a ribbon cable to the hub |
| [`panel`](../hardware/panel) | The case's front, a circuit board without parts, so that the plugs' shells stay off the case |
| [`standin`](../hardware/standin) | Takes wl-sync's place on the bench. It carries a Raspberry Pi Pico 2 |

### What they look like

Drawn from the board files; none of these boards has been built. The hub's picture follows once its last changes are in.

![The add-on board from above, with its plugs and main chips named](media/addon-top.webp)
![The ambient sensor's board from above, with its plugs and the light sensor named](media/amb-top.webp)
![The air sensor's board from above, with its plug and sensor named](media/air-top.webp)
![The bench stand-in from above, with its fiber parts and the Raspberry Pi Pico 2 named](media/standin-top.webp)
![The front panel's first drawing, with the names printed below its holes](media/panel-top.webp)

From below: [add-on](media/addon-bottom.webp), [ambient sensor](media/amb-bottom.webp), [air sensor](media/air-bottom.webp),
[stand-in](media/standin-bottom.webp), [panel](media/panel-bottom.webp).

## The add-on board

It adds the sensors that touch the animal or carry its weight, and nothing on it can drive one: it has no reward, fluid or stimulation.

| Sensor | Plug | How it is read |
|---|---|---|
| Lever force | M12, 8 poles | A ready-made force sensor's voltage, divided by its own supply so that a drifting supply doesn't look like a force |
| Breath, by pressure | M12, 8 poles | The same way |
| Breath, by temperature | Miniature type T | A thermocouple at the nostril, amplified 501 times |
| Pulse | One of its own, not chosen yet | An optical clip |
| The chair's load | Two M12, 8 poles | Four cells with an amplifier each; the firmware adds them up |
| Two spare inputs | M12, 8 poles | 0 to 5 V, for trials. **Nothing checks what is plugged in** |

- **Two converters read 16 inputs, 6,250 times a second each.** The hub starts both at the same instant, in step with its own.
- **Seven of the sixteen results can travel** in channels 9 to 15. A command chooses which, and each says which source it carries.
- **Resistors limit the current in the leads near the animal.** The breath probe is treated as if its tip were bare: about 0.2 µA in use, and at most
  279 µA if every fault in its list came at once. The pulse clip runs on 3 V beside the skin, and there a single fault could pass 5 to 8 mA,
  depending on which of its two versions is chosen. **Mains power on the hub could pass far more, so no charger, supply or USB cable may be connected
  during a session.** All figures are calculated. A qualified person has to judge the clip's circuit, and nobody has yet. The tables are in the
  [design, sections 5 and 7](superpowers/specs/2026-12-25-addon-board-design.md#5-the-breath-probes-amplifier).
- **A shorted sensor cable switches itself off** and is tried again many times a second. The other sensors go on.

**No sensor for heart or breath goes on an animal before the PI has approved the circuit as built.**
