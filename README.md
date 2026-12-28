# wl-xmultitap

**A battery-powered box inside the shielded recording booth that samples every booth sensor at the same instant and sends the
samples out over optical fiber.**

> [!IMPORTANT]
> **Designed, not built.** Nothing has been ordered, no board exists, and the firmware has never run on a chip. Every figure here is
> calculated, simulated or taken from a data sheet. **None has been measured on a real unit.**

![What connects to the hub](docs/media/diagram-system.svg)

## Why it exists

- **No copper crosses the booth wall.** A wire through the wall would carry interference into the shielded booth. A fiber doesn't.
- **One clock for the whole recording.** The hub never decides when to sample. wl-sync, the lab's sync box, tells it 50,000 times a
  second, and turns the samples back into voltages for the recording system.
- **A failed sensor says so.** It is meant to read as "not measured", never as a believable wrong value.

## At a glance

| Property | Value |
|---|---|
| **Channels** | 2 microphones, chair motion (Tilt), joystick X and Y, 2 photodiodes, ambient light, lever position |
| **Also** | A button, an event fiber for each photodiode, and the booth's temperature, humidity and door |
| **Sampling** | Eight analog inputs at one instant, 16 bits, 50,000 times a second |
| **Link** | 4 fibers: clock and commands in, data out at 25 Mbit/s, 2 photodiode events |
| **Power** | Two 14.4 V V-mount packs, changed one at a time while the hub runs |
| **Running time** | 45 to 49 hours on one 98 Wh pack, estimated |
| **Main board** | 258 × 115 mm, six layers |
| **Case** | Takachi AUPE66-36-16, aluminum, with a circuit-board front panel |

## How complete each board is

| | [`hub`](hardware/hub) | [`amb`](hardware/amb) | [`air`](hardware/air) | [`standin`](hardware/standin) | [`addon`](hardware/addon) | [`panel`](hardware/panel) |
|---|---|---|---|---|---|---|
| Circuit drawn | yes | yes | yes | yes | yes | no parts on it |
| Laid out and wired | yes | yes | yes | yes | yes | first drawing |
| Files for the board maker | being revised | being revised | being revised | yes | draft | no |
| Independent review of the layout | open | open | open | open | done twice, nothing serious open | no |
| Built and tested | no | no | no | no | no | no |

"Being revised" means that parts are still changing before the order: capacitors with soft ends, a plug for the light sensor and the
size of some fuses. The add-on carries the sensors for force, pulse, breath and the chair's load; bench tests come before its order, and
its firmware isn't finished. **It may not be used with an animal yet:** the design's section 0 says why. The panel waits for [measurements on received parts](docs/hardware/front-panel-needs.md). The [order page](docs/hardware/order-2026-12.md) lists what is open.

## Documentation

| If you want to… | Read |
|---|---|
| run a session, or read the data | [User guide](docs/user-guide.md) |
| understand the circuit and the link | [How it works](docs/how-it-works.md) |
| order, assemble and start one | [Building one](docs/building.md) |
| test the first unit on the bench | [Bring-up runbook](docs/bring-up.md) |
| decode the link | [Design, §8](docs/superpowers/specs/2026-12-19-wl-xmultitap-design.md#8-the-link-format-v13-v12-agreed-with-wl-sync-2026-12-19), its one source |
| know every part and why it was chosen | [Parts](docs/hardware/parts.md) |
| see where the work stands | [Checkpoint](docs/CHECKPOINT.md) and [backlog](docs/backlog.md) |

## Repository layout

| Path | Contents |
|---|---|
| `hardware/` | The KiCad boards, the Python that generates them, simulations and the files for the board maker |
| `firmware/` | The hub's firmware for an RP2354A, in Rust, and the bench stand-in's |
| `model/` | 3D models of the boards, for looking at |
| `golden/` | Example frames that both ends of the link must agree on |
| `tools/` | One script per bench test, and the link's reference decoder |
| `docs/` | Guides, designs, decisions and measurements |
| `tests/` | Checks that the boards, firmware, parts list and documents agree |

## About

wl-xmultitap is made by the Westerberg Lab. Code, firmware and documents are under the [Apache License 2.0](LICENSE), and the board files
under [CERN-OHL-P-2.0](LICENSE-HARDWARE); [LICENSES.md](LICENSES.md) says which applies where. It was called `wl-xhub` until
23 December 2026, so older documents use that name.
