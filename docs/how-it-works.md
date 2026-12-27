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
| 7 | Ambient light | RJ45 | Reads a digital sensor on the ambient board, about 100 times a second |
| 8 | Lever position | HR30 | Supplies the sensor with 5 V and watches its cable |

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
| [`standin`](../hardware/standin) | Takes wl-sync's place on the bench. It carries a Raspberry Pi Pico 2 |
