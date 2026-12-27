//! Both cores' loops (`core0`, `core1`) against a simulated chip: the DMA's rings filled in time from a
//! board's ticks and the ADC's conversions, the frame channel, the watchdog, and the I²C bus wire by wire
//! with an MCP4728, an OPT4001 and two TLA2024 on it. Each core has its own clock; the one that is behind runs next.
//! Times are the simulation's: it proves logic, not speed.

mod sim;

use sim::{Converter, FRAME_NS, Sent, Sim, World, fault_line, gpio};
use xmultitap_core::hub::Hub;
use xmultitap_core::supply::{PROVEN_TICKS, START_NS};
use xmultitap_core::unit::UnitBlock;
use xmultitap_fw::bus::Lines;
use xmultitap_fw::busy::Busy;
use xmultitap_fw::climate::pause_ns;
use xmultitap_fw::core0::Core0;
use xmultitap_fw::core1::Core1;
use xmultitap_fw::mailbox::Cross;
use xmultitap_fw::{FW, bus, dac, pins};
use xmultitap_link::command::Command;
use xmultitap_link::consts::{IDLE, NOT_MEASURED};
use xmultitap_link::digital::{BUTTON, BUTTON_NM, LEVER_NM};
use xmultitap_pio::FRAMING_ERROR;

const MS: u64 = 1_000_000;

/// The channels that are not the ambient sensor's.
const OTHERS: [usize; 8] = [0, 1, 2, 3, 4, 5, 6, 8];

// --- core 0 -----------------------------------------------------------------------------------------

#[test]
fn each_tick_gets_its_own_frame_from_the_buffer_just_built() {
    let mut s = Sim::new(World::new(2_000));
    s.run(40 * MS);
    let frames = s.frames();
    assert!(frames.len() >= 1_990, "{}", frames.len());
    for w in frames.windows(2) {
        assert_eq!(w[1].tick, w[0].tick + 1);
        assert_eq!(w[1].data.counter, (w[0].data.counter + 1) & 63);
        assert_ne!(w[1].at, w[0].at, "a frame is built in the buffer that is not going out");
    }
    for f in &frames {
        assert_eq!(f.data.frame_lo, (f.tick & 3) as u8);
        assert_eq!(f.data.channels[3], s.world.joystick(f.tick), "tick {}: its own conversion", f.tick);
    }
}

#[test]
fn the_busy_pin_is_high_twice_a_tick_the_wait_left_out() {
    let mut w = World::new(200);
    w.bad_stop = 100..103;
    let mut s = Sim::new(w);
    s.run(3 * MS);
    let edges = s.busy.borrow().clone();
    assert!(!edges[0].1, "low from the start");
    let highs: Vec<_> = edges[1..].chunks(2).filter(|e| e.len() == 2).collect();
    for e in &highs {
        assert!(e[0].1 && !e[1].1);
    }
    // Ticks 0 to 148 have been taken, and each gives two, a refused one and a dark stop bit included.
    let of = |k: usize| highs.iter().filter(|e| (e[0].0 / FRAME_NS) as usize == k + 1).count();
    assert!((0..140).all(|k| of(k) == 2), "{:?}", (0..140).map(of).collect::<Vec<_>>());
    // The gap between the two is the wait for the record, near 10 µs.
    let gap = highs[121][0].0 - highs[120][1].0;
    assert!((5_000..12_500).contains(&gap), "{gap} ns");
}

#[test]
fn a_dark_stop_bit_gets_no_frame_and_never_a_restart() {
    // Fifty ticks in a row with the link up: more than `Watch` allows a core 0 that has stopped, and
    // two in every three after that.
    let mut w = World::new(6_000);
    w.bad_stop = 2_000..2_050;
    w.bad_stop_every = Some((3_000..5_000, 3));
    w.send(500, Command::PdThresh { pd1: 1000, pd2: 2000 });
    let mut s = Sim::new(w);
    s.run(120 * MS);
    let bad: Vec<u64> = (0..6_000).filter(|&k| s.world.word(k) & FRAMING_ERROR != 0).collect();
    assert!(bad.len() > 1_300);
    assert!(s.frames().iter().all(|f| !bad.contains(&f.tick)), "a byte that is not trusted is not answered");
    assert!(s.frames().iter().any(|f| f.tick > 5_900));
    s.never_near_a_restart();
    assert_eq!(s.last_slow(11, 118 * MS), 1000, "the threshold is kept");
}

#[test]
fn a_stopped_adc_costs_its_channels_and_not_the_button() {
    // The converter stops at tick 1000 with the button down (then up, then down), and at tick 1000 with
    // it up (then down). Each frame's button is the pin's, never the last record's.
    for (first, name) in [(true, "down"), (false, "up")] {
        let mut w = World::new(4_000);
        w.adc_stops_at = Some(1_000);
        w.gpio = Box::new(move |t| gpio((t / FRAME_NS < 2_000) == first, [true; 2], true, true));
        let mut s = Sim::new(w);
        s.run(80 * MS);
        let after: Vec<_> = s.frames().into_iter().filter(|f| f.tick > 1_001).collect();
        assert!(after.len() > 2_900, "{name}");
        for f in &after {
            for ch in OTHERS {
                assert_eq!(f.data.channels[ch], NOT_MEASURED, "stopped with it {name}: tick {}, channel {ch}", f.tick);
            }
            assert_ne!(f.data.channels[7], NOT_MEASURED);
            assert_eq!(f.data.digital & (LEVER_NM | BUTTON_NM), LEVER_NM, "tick {}", f.tick);
            // The last tick's read, once this tick's has found no fault: a change shows two ticks late at most.
            let want = (f.tick < 1_999) == first;
            if !(1_998..=2_000).contains(&f.tick) {
                assert_eq!(f.data.digital & BUTTON != 0, want, "stopped with it {name}: tick {}", f.tick);
            }
        }
        assert_eq!(s.last_slow(20, 79 * MS), 0x4444, "reason 4");
    }
}

#[test]
fn a_failed_start_up_check_costs_the_adc_channels_and_not_the_button() {
    let mut w = World::new(1_500);
    w.adc_stops_at = Some(0);
    w.gpio = Box::new(|t| gpio(t > 20 * MS, [true; 2], true, true));
    let mut s = Sim::with_adc(w, false);
    s.run(29 * MS);
    let f = *s.frames().last().unwrap();
    assert!(OTHERS.iter().all(|&ch| f.data.channels[ch] == NOT_MEASURED));
    assert_eq!(f.data.digital, LEVER_NM | BUTTON);
    assert_eq!((s.last_slow(20, 28 * MS), s.last_slow(27, 28 * MS)), (0x5555, 0x0005), "reason 5");
}

// --- the ±14 V supply's switch (XH-150) -------------------------------------------------------------

/// The tick at which these tests' events begin, and its time.
const T0: u64 = 1_000;
const LATE: u64 = World::tick_ns(T0);
/// By this tick a hub has measured everything once: the light comes last, at tick 676, and at 727 on the slow bus (simulated).
const SETTLED: u64 = if cfg!(feature = "slow-bus") { T0 - 270 } else { T0 - 300 };

/// A hub that started `START_NS` before its first tick, until `ms` after `LATE`.
fn run_late(change: impl FnOnce(&mut World), ms: u64) -> Sim {
    let mut w = World::new(T0 + ms * 50 + 100);
    w.epoch = START_NS;
    w.gpio = Box::new(|_| at_rest());
    change(&mut w);
    let mut s = Sim::new(w);
    s.run(LATE + ms * MS);
    s
}

/// The booth at rest, both plugs in, the button held.
fn at_rest() -> u32 {
    gpio(true, [true; 2], true, true)
}

/// Every analog channel that hangs on ±14 V not measured, the light and the button as they are.
fn supply_channels_are_lost(f: &Sent) {
    for ch in OTHERS {
        assert_eq!(f.data.channels[ch], NOT_MEASURED, "tick {}, channel {ch}", f.tick);
    }
    assert_ne!(f.data.channels[7], NOT_MEASURED, "the light doesn't hang on it");
    assert_eq!(f.data.digital, LEVER_NM | BUTTON, "tick {}: the lever's bit goes with it, the button stays", f.tick);
}

/// Every channel measured.
fn all_is_measured(f: &Sent) {
    assert!(f.data.channels.iter().take(9).all(|&c| c != NOT_MEASURED), "tick {}: {:?}", f.tick, f.data.channels);
    assert_eq!(f.data.digital, BUTTON, "tick {}", f.tick);
}

/// Sub-slots 20, 21 and 27 as last sent by `until`: channel k's reason in nibble k mod 4.
fn reasons(s: &Sim, until: u64) -> [u16; 3] {
    [20, 21, 27].map(|sub| s.last_slow(sub, until))
}

/// The supply off: reason 2 on channels 0 to 6 and the lever, none on the light.
const SUPPLY_OFF: [u16; 3] = [0x2222, 0x0222, 0x0002];

/// How long a finding lasts on a good supply with a mic or a lever that works, ms.
const PROOF_MS: u64 = PROVEN_TICKS as u64 * FRAME_NS / MS;

/// Nothing plugged in for the booth's sensors: no mic, no lever; the button is.
fn bare() -> u32 {
    gpio(true, [false, true], false, true)
}

/// Channels 2 to 6 of tick f measured, or none of them.
fn others_measured(f: &Sent) -> bool {
    let nm = f.data.channels[2..7].iter().filter(|&&c| c == NOT_MEASURED).count();
    assert!(nm == 0 || nm == 5, "tick {}", f.tick);
    nm == 0
}

/// When channels 2 to 6 were not measured, ms from `LATE`: from the first such tick to the last.
fn lost_ms(s: &Sim) -> Option<(f64, f64)> {
    let lost: Vec<_> = s.frames().into_iter().filter(|f| f.tick > SETTLED && !others_measured(f)).map(|f| f.tick).collect();
    let (first, last) = (*lost.first()?, *lost.last()?);
    assert_eq!(lost.len() as u64, last - first + 1, "in one piece");
    Some(((first as f64 - T0 as f64) / 50.0, (last as f64 - T0 as f64) / 50.0))
}

#[test]
fn a_tripped_supply_marks_every_analog_channel_from_its_first_sign_on() {
    // The supply dies, FAULT falls 16 ms later (the switch's longest) at each of a tick's three conversions, and the ADC
    // goes on converting: zeros that nothing but the line shows to be wrong. The line rises again 5 ms on; the mics'
    // currents, which the capacitors feed for 120 ms, end one long after the other.
    for phase in 0..3 {
        let dead = LATE + 500;
        let first_low = T0 + 800;
        let low = World::tick_ns(first_low) + phase * FRAME_NS / 3 - 500;
        let s = run_late(
            |w| {
                w.supply_dead_from = dead;
                w.gpio = Box::new(move |t| fault_line(at_rest(), (low..low + 5 * MS).contains(&t)));
                w.mics = Box::new(move |t| [100, 120].map(|ms| Some(if t < dead + ms * MS { 596 } else { 0 })));
            },
            PROOF_MS + 200,
        );
        let frames: Vec<_> = s.frames().into_iter().filter(|f| f.tick > SETTLED).collect();
        assert!(frames.last().unwrap().tick > T0 + (PROOF_MS + 190) * 50);
        for f in &frames {
            // A tick's own three records hold the conversions before, at and after it.
            let first = if phase < 2 { first_low } else { first_low + 1 };
            if f.tick < first { all_is_measured(f) } else { supply_channels_are_lost(f) }
        }
        assert_eq!(reasons(&s, u64::MAX), SUPPLY_OFF);
        s.never_near_a_restart();
        // The unmarked wrong samples the design states: those between the collapse and the line.
        let wrong = frames.iter().filter(|f| f.data.channels[3] == 0 && f.tick >= T0).count() as u64;
        assert!((790..=801).contains(&wrong), "{wrong} frames");
    }
}

#[test]
fn a_line_stuck_low_on_a_good_supply_costs_one_proof_and_no_more() {
    // From the hub's first moments and from the middle of a session; the proof a mic too weak to be measured, one too
    // strong, and the lever alone.
    let half = |_| 16_384i16;
    let kinds: [([u16; 2], u32); 3] = [([125, 0], bare()), ([0, 931], bare()), ([0, 0], at_rest())];
    for (codes, booth) in kinds {
        for from in [0, LATE] {
            let s = run_late(
                |w| {
                    w.mics = Box::new(move |_| codes.map(Some));
                    w.lever = Box::new(half);
                    w.gpio = Box::new(move |t| fault_line(booth, t >= from));
                },
                PROOF_MS + 60,
            );
            let last = lost_ms(&s).unwrap().1;
            let want = from.saturating_sub(LATE) as f64 / 1e6 + PROOF_MS as f64 - if from == 0 { 20.0 } else { 0.0 };
            assert!((last - want).abs() < 1.5, "mics {codes:?}, low from {from}: {last} ms");
        }
    }
}

#[test]
fn a_line_that_falls_while_the_channels_go_on_well_marks_them_for_one_proof() {
    // The switch's word falls without a trip too, on reverse current or a sag of +5V0 (its sheet's Table 7-5), and comes back by itself.
    // Whether for 1 ms or for 300: everything that hangs on ±14 V is marked from the fall on, for the proof's time and no more.
    for low in [1, 300] {
        let s = run_late(
            |w| {
                w.lever = Box::new(|_| 10_000);
                w.gpio = Box::new(move |t| fault_line(at_rest(), (LATE..LATE + low * MS).contains(&t)));
            },
            PROOF_MS + 60,
        );
        let (first, last) = lost_ms(&s).unwrap();
        assert!(first.abs() < 0.1 && (last - PROOF_MS as f64).abs() < 0.5, "low for {low} ms: {first} to {last} ms");
        for f in s.frames().iter().filter(|f| f.tick > SETTLED) {
            let ms = (f.tick as f64 - T0 as f64) / 50.0;
            if ms < first || ms > last + 6.0 {
                all_is_measured(f)
            } else if ms <= last {
                supply_channels_are_lost(f)
            } // Then the mics' filters fill again, and the lever waits its lockout of 5 ms.
        }
        s.never_near_a_restart();
    }
}

#[test]
fn half_a_supply_is_no_proof() {
    // +14 V gone and FAULT low for a moment only: the mics' and the lever's supplies and +5V_A all come from it. The lever's
    // comparators, without their supply, let its line go high; the ADC, if it converts at all, gives 0. Were -14 V alone gone, the mics
    // and the lever would go on: this proof can't see that, and no trip leaves it so (the switch stands before both).
    let s = run_late(
        |w| {
            w.supply_dead_from = LATE;
            w.lever = Box::new(|_| 16_384);
            w.mics = Box::new(|t| [Some(if t < LATE + 120 * MS { 596 } else { 0 }); 2]);
            w.gpio = Box::new(|t| fault_line(at_rest(), (LATE..LATE + MS / 2).contains(&t)));
        },
        2 * PROOF_MS,
    );
    s.frames().iter().filter(|f| f.tick > T0 + 1).for_each(supply_channels_are_lost);
}

#[test]
fn a_lever_and_a_mic_that_end_together_come_before_the_line() {
    // As +12V_A sags the lever's line falls; the mic's current has just ended. FAULT follows at 16 ms.
    let s = run_late(
        |w| {
            w.lever = Box::new(|_| 16_384);
            w.mics = Box::new(|t| [Some(if t < LATE + 3 * MS { 596 } else { 0 }), Some(0)]);
            w.gpio = Box::new(|t| fault_line(gpio(true, [true; 2], t < LATE + 6 * MS, true), t > LATE + 16 * MS));
        },
        40,
    );
    let (first, last) = lost_ms(&s).unwrap();
    assert!((first - 6.0).abs() < 0.1 && last > 39.0, "{first} to {last} ms");
}

#[test]
fn both_mics_pulled_at_once_cost_the_rest_a_moment() {
    // A false alarm, ended by the lever's proof (without a lever by time: `hub_fw`).
    let s = run_late(
        |w| {
            w.lever = Box::new(|_| 16_384);
            w.mics = Box::new(|t| [0, 5].map(|at| Some(if t > LATE + at * MS { 0 } else { 596 })));
        },
        PROOF_MS + 60,
    );
    let (first, last) = lost_ms(&s).unwrap();
    assert!((5.0..7.5).contains(&first) && (last - first - PROOF_MS as f64).abs() < 0.5, "{first} to {last} ms");
}

#[test]
fn a_lever_and_a_mic_pulled_at_once_cost_the_rest_nothing() {
    // The lever's presence pin opens with its line: a pulled plug, not a lost supply.
    let s = run_late(
        |w| {
            w.lever = Box::new(|_| 16_384);
            w.gpio = Box::new(|t| if t < LATE { at_rest() } else { bare() });
            w.mics = Box::new(|t| [Some(if t < LATE { 596 } else { 0 }), Some(596)]);
        },
        40,
    );
    assert_eq!(lost_ms(&s), None);
}

#[test]
fn the_edges_are_not_vouched_for_while_the_supply_is_off() {
    // Sub-slots 11 and 12 say so as they do for a silent threshold DAC, and the threshold itself is kept.
    let s = run_late(
        |w| {
            w.send(100, Command::PdThresh { pd1: 1000, pd2: 2000 });
            w.gpio = Box::new(|t| fault_line(at_rest(), t > LATE && t < LATE + 20 * MS));
        },
        PROOF_MS + 60,
    );
    let at = |t| [11, 12].map(|sub| s.last_slow(sub, t));
    assert_eq!(at(LATE), [1000, 2000]);
    assert_eq!(at(LATE + 4 * MS), [0x8000; 2]);
    assert_eq!(at(LATE + PROOF_MS * MS), [0x8000; 2]);
    assert_eq!(at(u64::MAX), [1000, 2000]);
}

#[test]
fn a_glitch_on_the_fault_line_costs_its_own_tick_and_no_more() {
    for (conversions, void) in [(1, vec![T0]), (2, vec![T0, T0 + 1])] {
        // Tick T0's record k + 1, and tick T0 + 1's k - 1 after it.
        let at = LATE + FRAME_NS / 3;
        let glitch = at - 500..at + (conversions - 1) * FRAME_NS / 3 + 500;
        let s = run_late(|w| w.gpio = Box::new(move |t| fault_line(at_rest(), glitch.contains(&t))), 8);
        for f in s.frames().iter().filter(|f| f.tick >= T0 - 100) {
            if void.contains(&f.tick) { supply_channels_are_lost(f) } else { all_is_measured(f) }
        }
    }
}

#[test]
fn a_trip_that_silences_the_adc_too_is_still_called_the_supply() {
    let s = run_late(
        |w| {
            w.adc_stops_at = Some(T0);
            w.gpio = Box::new(|t| fault_line(at_rest(), t > LATE + 5 * MS));
        },
        20,
    );
    assert_eq!(reasons(&s, LATE + 5 * MS), [0x4444, 0x0444, 0x0004], "no record and no line yet: an ADC fault");
    assert_eq!(reasons(&s, u64::MAX), SUPPLY_OFF);
    s.frames().iter().filter(|f| f.tick > T0 + 2).for_each(supply_channels_are_lost);
}

#[test]
fn a_supply_off_at_the_start_is_not_measured_yet_and_then_a_fault() {
    let mut w = World::new(1_500);
    w.epoch = START_NS - 15 * MS;
    w.adc_stops_at = Some(0);
    w.mics = Box::new(|_| [Some(0); 2]);
    w.gpio = Box::new(|_| fault_line(at_rest(), true));
    let mut s = Sim::with_adc(w, false);
    s.run(29 * MS);
    let [r20, r21, _] = reasons(&s, 14 * MS);
    assert_eq!((r20, r21 & 0xFFF), (0x3333, 0x333), "stale: not yet, neither a trip nor a broken ADC");
    assert_eq!(reasons(&s, u64::MAX), SUPPLY_OFF);
    s.frames().iter().for_each(|f| assert!(OTHERS.iter().all(|&ch| f.data.channels[ch] == NOT_MEASURED)));
}

#[test]
fn an_unplugged_lever_stays_absent_through_a_trip() {
    let s = run_late(|w| w.gpio = Box::new(|t| fault_line(gpio(true, [false, true], false, true), t > LATE)), 20);
    assert_eq!(reasons(&s, u64::MAX), [0x2222, 0x0222, 0x0001]);
}

#[test]
fn both_phantom_currents_gone_mark_every_analog_channel_without_the_line() {
    // The line broken and so high, the ADC converting zeros. Core 1 reads the currents every millisecond.
    let (dead, back) = (LATE + 300_000, LATE + 60 * MS);
    let s = run_late(
        |w| {
            w.supply_dead_from = dead;
            w.mics = Box::new(move |t| if (dead..back).contains(&t) { [Some(0); 2] } else { [Some(596); 2] });
        },
        PROOF_MS + 80,
    );
    let frames = s.frames();
    let first = frames.iter().find(|f| f.data.channels[3] == NOT_MEASURED && f.tick > T0).expect("it is seen");
    let first = World::tick_ns(first.tick);
    assert!((dead..dead + 2 * MS).contains(&first), "{} ns after the collapse", first as i64 - dead as i64);
    for f in &frames {
        match World::tick_ns(f.tick) {
            t if (first..back + (PROOF_MS - 1) * MS).contains(&t) => supply_channels_are_lost(f),
            t if t > back + (PROOF_MS + 10) * MS => all_is_measured(f),
            _ => {}
        }
    }
    assert_eq!(reasons(&s, back), SUPPLY_OFF);
}

#[test]
fn unplugged_mics_cost_the_other_channels_nothing() {
    type Mics = fn(u64) -> [Option<u16>; 2];
    let cases: [(&str, Mics); 4] = [
        ("never any", |_| [Some(0); 2]),
        ("one alone", |t| [Some(596), Some(if t > LATE { 0 } else { 596 })]),
        ("one after the other", |t| [0, 20].map(|at| Some(if t > LATE + at * MS { 0 } else { 596 }))),
        ("not read", |t| if t > LATE { [None; 2] } else { [Some(596); 2] }),
    ];
    for (name, mics) in cases {
        let s = run_late(|w| w.mics = Box::new(mics), 40);
        for f in s.frames().iter().filter(|f| f.tick > SETTLED) {
            for ch in [2, 3, 4, 5, 6, 7, 8] {
                assert_ne!(f.data.channels[ch], NOT_MEASURED, "{name}: tick {}, channel {ch}", f.tick);
            }
        }
    }
}

/// The booth's two fault lines and the not-measured bit each may set: the lever's, then the button's.
const LINES: [(usize, u16); 2] = [(0, LEVER_NM), (1, BUTTON_NM)];

/// Both plugs in, the button closed or not, and the fault line of input `line` low while `fault`.
fn booth_with(line: usize, fault: bool, pressed: bool) -> u32 {
    gpio(pressed, [true; 2], !(fault && line == 0), !(fault && line == 1))
}

#[test]
fn a_fault_in_any_one_of_the_three_records_voids_its_own_input_alone() {
    // The line low for 1 µs round one conversion: tick 1000's k - 1, k or k + 1. Each voids tick 1000, not
    // tick 999, for a whole lockout; the other input never notices.
    for (line, own) in LINES {
        for (of, conversion) in [("k - 1", 3 * 1_000 - 1), ("k", 3 * 1_000), ("k + 1", 3 * 1_000 + 1)] {
            let at = World::tick_ns(conversion / 3) + conversion % 3 * FRAME_NS / 3;
            let mut w = World::new(1_400);
            w.gpio = Box::new(move |t| booth_with(line, t.abs_diff(at) <= 500, true));
            let mut s = Sim::new(w);
            s.run(27 * MS);
            let frames: Vec<_> = s.frames().into_iter().filter(|f| f.tick >= 900).collect();
            assert!(frames.len() > 400);
            for f in frames {
                let what = format!("input {line}, record {of}, tick {}", f.tick);
                let bad = (1_000..1_250).contains(&f.tick);
                assert_eq!(f.data.digital & (LEVER_NM | BUTTON_NM), if bad { own } else { 0 }, "{what}");
                assert_eq!(f.data.channels[8] == NOT_MEASURED, bad && line == 0, "{what}");
                assert_eq!(f.data.digital & BUTTON != 0, !(bad && line == 1), "{what}");
            }
        }
    }
}

#[test]
fn both_inputs_start_not_measured_and_the_lever_absent() {
    // Everything good and the button held from the start: a whole lockout, reason 1 (§8.8), whatever the first
    // tick's missing records.
    let mut w = World::new(500);
    w.gpio = Box::new(|_| booth_with(0, false, true));
    let mut s = Sim::new(w);
    s.run(9 * MS);
    let measured = s.frames().iter().position(|f| f.data.digital & BUTTON_NM == 0).unwrap();
    assert!((245..=252).contains(&measured), "{measured}");
    assert!(s.frames()[..measured].iter().all(|f| f.data.digital & BUTTON == 0));
    assert_eq!(s.last_slow(27, 4 * MS) & 0xF, 1, "the lever's reason, absent");
}

#[test]
fn an_unplugged_lever_is_absent_and_a_faulty_cable_a_fault() {
    // With no lever plugged in the board holds the lever's fault line low as well (U901's fourth comparator sees
    // the open presence pin), so both pins say so at once. The reason is 1; with the plug in and the line low, 2.
    for (present, reason) in [(false, 1), (true, 2)] {
        let mut w = World::new(1_400);
        w.gpio = Box::new(move |t| {
            if t < World::tick_ns(700) { booth_with(0, false, true) } else { gpio(true, [present, true], false, true) }
        });
        let mut s = Sim::new(w);
        s.run(27 * MS);
        let frames = s.frames();
        for f in frames.iter().filter(|f| f.tick >= 700) {
            assert_eq!(f.data.digital, LEVER_NM | BUTTON, "tick {}: never measured, and the button stays", f.tick);
            assert_eq!(f.data.channels[8], NOT_MEASURED);
        }
        assert!(frames.iter().any(|f| f.tick == 698 && f.data.digital & LEVER_NM == 0));
        assert_eq!(s.last_slow(27, 26 * MS) & 0xF, reason, "plug in: {present}");
    }
}

#[test]
fn a_broken_button_wire_is_never_a_press_whenever_it_comes() {
    // The level wrong first and the fault line low 6 µs later, at every half microsecond of a frame, with the
    // converter running; and 9.9 µs later with it stopped, when the booth is read from the live pins.
    for (stops, lag) in [(None, 6_000), (Some(500), 9_900)] {
        for phase in (0..FRAME_NS).step_by(500) {
            let at = World::tick_ns(1_000) + phase;
            let mut w = World::new(1_100);
            w.adc_stops_at = stops;
            w.gpio = Box::new(move |t| booth_with(1, t >= at + lag, t >= at));
            let mut s = Sim::new(w);
            s.run(21 * MS);
            let what = format!("converter stops {stops:?}, {phase} ns into the frame");
            assert!(s.frames().iter().all(|f| f.data.digital & BUTTON == 0), "{what}: a press");
            let last = *s.frames().last().unwrap();
            assert_eq!(last.data.digital & BUTTON_NM, BUTTON_NM, "{what}");
            assert!(s.frames().iter().any(|f| f.tick == 999 && f.data.digital & BUTTON_NM == 0), "{what}");
        }
    }
}

#[test]
fn a_button_plug_pulled_and_a_record_that_never_comes_are_never_a_press() {
    // The plug out: its wire goes high at once, its presence pin and fault line up to 6 µs later. With the converter
    // running, and stopped 500 ticks before, so that its records are missing and the pins are read live.
    for (stops, lag) in [(None, 6_000), (Some(500), 9_900)] {
        for phase in (0..FRAME_NS).step_by(500) {
            let at = World::tick_ns(1_000) + phase;
            let mut w = World::new(1_100);
            w.adc_stops_at = stops;
            w.gpio = Box::new(move |t| gpio(t >= at, [true, t < at + lag], true, t < at + lag));
            let mut s = Sim::new(w);
            s.run(21 * MS);
            let what = format!("converter stops {stops:?}, {phase} ns into the frame");
            assert!(s.frames().iter().all(|f| f.data.digital & BUTTON == 0), "{what}: a press");
            assert_eq!(s.frames().last().unwrap().data.digital & BUTTON_NM, BUTTON_NM, "{what}");
            assert!(s.frames().iter().any(|f| f.tick == 999 && f.data.digital & BUTTON_NM == 0), "{what}");
        }
    }
}

#[test]
fn a_fault_that_ends_is_never_a_press_either() {
    // The other way round: the fault line lets go while the level is still wrong for 6 µs.
    for phase in (0..FRAME_NS).step_by(500) {
        let at = World::tick_ns(1_000) + phase;
        let mut w = World::new(1_400);
        w.gpio = Box::new(move |t| booth_with(1, (at - 200_000..at).contains(&t), (at - 200_000..at + 6_000).contains(&t)));
        let mut s = Sim::new(w);
        s.run(27 * MS);
        // The start of the fault has no lag here, so only its end could be read as a press.
        assert!(s.frames().iter().all(|f| f.data.digital & BUTTON == 0), "{phase} ns into the frame");
    }
}

#[test]
fn ticks_out_of_step_are_no_reason_to_restart() {
    // 1,000 in a row, each refused by the link's rules and none framed.
    let mut w = World::new(4_000);
    w.out_of_step = 2_000..3_000;
    w.send(500, Command::PdThresh { pd1: 1000, pd2: 2000 });
    let mut s = Sim::new(w);
    s.run(80 * MS);
    assert!(!s.frames().iter().any(|f| (2_000..3_000).contains(&f.tick)));
    assert!(s.frames().iter().filter(|f| f.tick >= 3_001).count() > 990);
    s.never_near_a_restart();
    assert_eq!(s.last_slow(12, 79 * MS), 2000, "the threshold is kept");
}

// --- core 1's guard ---------------------------------------------------------------------------------

#[test]
fn ticks_from_before_the_watch_began_never_stall_it() {
    // The tick clock already running, and core 1 (and core 0) late by anything up to three rings.
    for late in [0, 1, 7, 8, 9, 40, 63, 64, 65, 100, 192] {
        let mut s = Sim::new(World::new(1_000));
        s.start_both_at(World::tick_ns(late) + 5_000);
        s.run(18 * MS);
        s.never_near_a_restart();
        assert!(s.frames().len() > 600, "late by {late} ticks");
    }
}

#[test]
fn a_core_0_that_stops_is_still_caught() {
    let mut s = Sim::new(World::new(3_000));
    s.run(20 * MS);
    s.never_near_a_restart();
    s.core0_runs = false;
    s.run(25 * MS);
    let last_fed = *s.fed.borrow().last().unwrap();
    assert!(last_fed < 20 * MS + 10 * FRAME_NS, "fed until {last_fed}");
    assert!(s.chip1.idles.len() >= 45, "idle bytes in its place: {}", s.chip1.idles.len());
}

#[test]
fn a_frame_channel_that_never_comes_free_is_caught() {
    let mut s = Sim::new(World::new(3_000));
    s.chip0.channel_jams_at = 20 * MS;
    s.run(30 * MS);
    assert!(*s.fed.borrow().last().unwrap() < 21 * MS, "a frame built and not sent is no answer");
}

// --- the thresholds ---------------------------------------------------------------------------------

#[test]
fn each_threshold_reaches_its_own_comparator_and_is_reported_after() {
    let mut w = World::new(4_000);
    w.send(1_000, Command::PdThresh { pd1: 1000, pd2: 2000 });
    let mut s = Sim::new(w);
    // The defaults first: at the DAC, and reported as the hub's.
    s.run(18 * MS);
    assert_eq!(s.dac_codes(), [819, 819]);
    assert_eq!((s.last_slow(11, 15 * MS), s.last_slow(12, 15 * MS)), (0x8333, 0x8333));
    s.run(60 * MS);
    assert_eq!(s.dac_codes(), [1000, 2000]);
    assert_eq!((s.last_slow(11, 50 * MS), s.last_slow(12, 50 * MS)), (1000, 2000));
    // No frame ever says a value the DAC did not hold by then.
    let set = |ch: usize, code: u16| s.chip1.parts.dac.set_at.iter().find(|x| x.1 == ch && x.2 == code).unwrap().0;
    for f in s.frames() {
        if let ch @ (11 | 12) = f.data.counter as usize {
            let (code, default) = (f.data.slow & 0xFFF, f.data.slow & 0x8000 != 0);
            assert!([(0, true), (819, true), ([1000, 2000][ch - 11], false)].contains(&(code, default)));
            if code != 0 {
                assert!(set(ch - 11, code) < f.t, "sub-slot {ch} says {code} before the DAC has it");
            }
        }
    }
}

#[test]
fn a_dac_that_does_not_answer_is_never_reported_in_force() {
    let mut w = World::new(10_000);
    w.send(500, Command::PdThresh { pd1: 1000, pd2: 2000 });
    let mut s = Sim::new(w);
    s.chip1.parts.dac.absent = true;
    s.run(100 * MS);
    let words: Vec<u16> = s.frames().iter().filter(|f| matches!(f.data.counter, 11 | 12)).map(|f| f.data.slow).collect();
    assert!(words.len() > 100 && words.iter().all(|&w| w == 0x8000), "{words:x?}");
    // Tried again, at its pace; nothing else is touched.
    let tries = s.chip1.parts.dac.addressed as u64;
    assert!((5..=100 * MS / dac::RETRY_NS + 1).contains(&tries), "{tries} tries");
    s.never_near_a_restart();
    assert!(s.frames().iter().filter(|f| f.tick > 1_500).all(|f| !f.data.channels[..9].contains(&NOT_MEASURED)));
    // It answers at last.
    s.chip1.parts.dac.absent = false;
    s.run(150 * MS);
    assert_eq!(s.dac_codes(), [1000, 2000]);
    assert_eq!((s.last_slow(11, 140 * MS), s.last_slow(12, 140 * MS)), (1000, 2000));
}

#[test]
fn a_dac_that_acknowledges_and_holds_something_else_is_not_in_force() {
    // Channel B's register has a bit that does not take: every write is acknowledged.
    let mut w = World::new(3_000);
    w.send(500, Command::PdThresh { pd1: 1000, pd2: 2001 });
    let mut s = Sim::new(w);
    s.chip1.parts.dac.dead_bits = [0, 1];
    s.run(50 * MS);
    assert_eq!(s.dac_codes(), [1000, 2000]);
    assert_eq!((s.last_slow(11, 40 * MS), s.last_slow(12, 40 * MS)), (1000, 0x8000));
    // One that takes the write and cannot be read back: neither is known.
    let mut s = Sim::new(World::new(3_000));
    s.chip1.parts.dac.unreadable = true;
    s.run(50 * MS);
    assert_eq!(s.dac_codes(), [819, 819]);
    assert_eq!((s.last_slow(11, 40 * MS), s.last_slow(12, 40 * MS)), (0x8000, 0x8000));
}

#[test]
fn a_dac_that_loses_a_confirmed_setting_is_found_out_and_set_again() {
    let mut s = Sim::new(World::new(30_000));
    s.run(50 * MS);
    let writes = s.chip1.parts.dac.addressed;
    s.run(290 * MS);
    assert_eq!(s.chip1.parts.dac.addressed, writes, "checked, and not written again");
    s.chip1.parts.dac.power_cycle();
    s.run(450 * MS);
    assert_eq!((s.dac_codes(), s.last_slow(11, 450 * MS)), ([819, 819], 0x8333));
    let lost = s.frames().iter().filter(|f| f.t > 290 * MS && f.data.counter == 11 && f.data.slow == 0x8000).count();
    assert!(lost >= 1, "said so meanwhile");
}

// --- the bus ----------------------------------------------------------------------------------------

/// While the bus is held: every channel but 7 measured in every frame, 7 not, and the watchdog fed.
fn only_channel_7_is_lost(s: &Sim, from: u64, to: u64, what: &str) {
    let held: Vec<_> = s.frames().into_iter().filter(|f| (from..to).contains(&f.t)).collect();
    assert!(held.len() as u64 > (to - from) / FRAME_NS - 5, "{what}: frames lost");
    for f in &held {
        assert_eq!(f.data.channels[7], NOT_MEASURED, "{what}: tick {}", f.tick);
        assert!(OTHERS.iter().all(|&ch| f.data.channels[ch] != NOT_MEASURED), "{what}: tick {}", f.tick);
        assert_eq!(f.data.digital & (LEVER_NM | BUTTON_NM), 0, "{what}");
    }
    assert_eq!(s.last_slow(21, to) >> 12, 2, "{what}: channel 7's reason, a fault");
    s.never_near_a_restart();
}

#[test]
fn a_line_held_low_costs_channel_7_alone() {
    for (sda, scl) in [(true, false), (false, true), (true, true)] {
        let what = format!("SDA held {sda}, SCL held {scl}");
        let mut s = Sim::new(World::new(15_000));
        s.run(100 * MS);
        assert_ne!(s.frames().last().unwrap().data.channels[7], NOT_MEASURED);
        s.chip1.held = (sda, scl);
        s.run(200 * MS);
        only_channel_7_is_lost(&s, 110 * MS, 200 * MS, &what);
        assert_eq!(s.last_slow(11, 200 * MS), 0x8333, "{what}: the DAC still holds its threshold");
        s.chip1.held = (false, false);
        s.run(250 * MS);
        assert!(s.frames().iter().filter(|f| f.t > 220 * MS).all(|f| f.data.channels[7] != NOT_MEASURED), "{what}");
        let longest = s.longest_pass;
        assert!(longest <= bus::LIMIT_NS + 20_000, "{what}: a pass of {longest} ns");
    }
}

#[test]
fn a_line_held_low_from_power_up_costs_channel_7_and_the_thresholds() {
    let mut s = Sim::new(World::new(10_000));
    s.chip1.held = (false, true);
    s.run(100 * MS);
    only_channel_7_is_lost(&s, 20 * MS, 100 * MS, "from power-up");
    assert_eq!(s.last_slow(11, 100 * MS), 0x8000, "never set, and never said to be");
    s.chip1.held = (false, false);
    s.run(150 * MS);
    assert_eq!((s.dac_codes(), s.last_slow(11, 150 * MS)), ([819, 819], 0x8333));
}

#[test]
fn a_part_left_in_the_middle_of_a_byte_is_freed() {
    // The hub restarted while the sensor sent a byte of zeros, 1 to 8 bits of it still to go.
    for left in 1..=8 {
        let mut s = Sim::new(World::new(2_500));
        s.chip1.leave_light_sending(left);
        assert!(!s.chip1.sda_high() && s.chip1.scl_high(), "held by the sensor");
        // Freed by the first transfer, not by a retry: the DAC holds its thresholds within 2 ms.
        s.run(2 * MS);
        assert_eq!(s.dac_codes(), [819, 819], "{left} bits left");
        s.run(40 * MS);
        assert_eq!(s.dac_codes(), [819, 819], "{left} bits left");
        assert_ne!(s.frames().last().unwrap().data.channels[7], NOT_MEASURED, "{left} bits left");
    }
}

#[test]
fn a_transfer_cut_short_anywhere_is_put_right_within_two_tries() {
    // SCL held from each microsecond of a read of the sensor, all zeros: the transfer ends as stuck,
    // within its limit. With the line free again the next brings the whole result, or the one after it: cut in
    // its own address's last bit, the sensor takes the freeing clocks for a read and starts to send.
    let chip = || Sim::new(World::new(0)).chip1;
    let (read, dark) = ([0u8], |c: &mut sim::Chip1| c.parts.light.lit = (0, 0));
    let (mut b, mut c) = (bus::Bus::new(), chip());
    b.write_read(&mut c, 0x44, &read, &mut [0; 4]).unwrap();
    let whole = c.now_ns();
    assert!((200_000..bus::LIMIT_NS).contains(&whole), "{whole} ns, simulated");
    let mut twice = 0;
    for from in (0..whole).step_by(1_000) {
        let (mut b, mut c) = (bus::Bus::new(), chip());
        dark(&mut c);
        c.scl_held_from = from;
        let got = b.write_read(&mut c, 0x44, &read, &mut [0; 4]);
        assert!(c.now_ns() <= bus::LIMIT_NS + 5_000, "held from {from} ns");
        if from < whole - 10_000 {
            assert_eq!(got, Err(bus::BusError::Stuck), "held from {from} ns");
        }
        c.scl_held_from = u64::MAX;
        let mut r = [0xFF; 4];
        if b.write_read(&mut c, 0x44, &read, &mut r).is_err() {
            twice += 1;
            b.write_read(&mut c, 0x44, &read, &mut r).expect("the second try");
        }
        assert_eq!(r, [0; 4], "held from {from} ns");
    }
    // Tried from each microsecond of one bit, so three times as many where a bit is three times as long.
    assert!((1..=if cfg!(feature = "slow-bus") { 24 } else { 8 }).contains(&twice), "{twice} needed a second try");
}

#[test]
fn a_refused_transfer_ends_with_a_stop() {
    let mut c = Sim::new(World::new(0)).chip1;
    c.parts.dac.absent = true;
    let mut b = bus::Bus::new();
    assert_eq!(b.write(&mut c, 0x60, &[0x40]), Err(bus::BusError::NoAck));
    assert_eq!(c.stops, 2, "one frees the bus, one ends the transfer");
}

// --- the ambient sensor ------------------------------------------------------------------------------

#[test]
fn registers_still_at_zero_are_not_darkness() {
    // The sensor's first conversion takes 40 ms here: until it ends its registers hold their reset value.
    let mut s = Sim::new(World::new(10_000));
    s.chip1.parts.light.first_after = 40 * MS;
    s.run(190 * MS);
    let first = s.frames().iter().position(|f| f.data.channels[7] != NOT_MEASURED).expect("it reads at last");
    assert!(s.frames()[first].t > 40 * MS, "measured at {} ns", s.frames()[first].t);
    assert!(s.frames()[first..].iter().all(|f| f.data.channels[7] > 0), "never 0 lux: the light is on");
}

#[test]
fn real_darkness_is_measured_throughout() {
    let mut s = Sim::new(World::new(20_000));
    s.chip1.parts.light.lit = (0, 0);
    s.run(390 * MS);
    // Three turns of the counter: the result that is all zeros comes round and costs nothing.
    assert!(s.frames().iter().filter(|f| f.t > 40 * MS).all(|f| f.data.channels[7] == 0));
}

#[test]
fn a_sensor_that_lost_its_power_is_woken_and_never_reads_dark() {
    let mut s = Sim::new(World::new(15_000));
    s.run(100 * MS);
    s.chip1.parts.light.power_cycle();
    s.run(290 * MS);
    assert!(s.frames().iter().filter(|f| f.t > 40 * MS).all(|f| f.data.channels[7] != 0), "a false 0 lux");
    assert!(s.frames().iter().any(|f| f.t > 100 * MS && f.data.channels[7] == NOT_MEASURED), "it goes stale");
    assert_ne!(s.frames().last().unwrap().data.channels[7], NOT_MEASURED, "it reads again");
}

#[test]
fn an_unplugged_sensor_is_absent_and_a_tripped_supply_a_fault() {
    let mut s = Sim::new(World::new(12_000));
    s.chip1.parts.light.absent = true;
    s.run(50 * MS);
    only_channel_7_is_not_measured(&s, 1);
    s.chip1.parts.light.absent = false;
    s.run(100 * MS);
    assert_ne!(s.frames().last().unwrap().data.channels[7], NOT_MEASURED);
    s.chip1.ambient_fault = true;
    s.run(150 * MS);
    only_channel_7_is_not_measured(&s, 2);
}

fn only_channel_7_is_not_measured(s: &Sim, reason: u16) {
    assert_eq!(s.frames().last().unwrap().data.channels[7], NOT_MEASURED);
    assert_eq!(s.last_slow(21, u64::MAX) >> 12, reason);
}

// --- the booth's air, door and spare switch ----------------------------------------------------------

/// Sub-slots 18 and 29-35 as last sent.
fn climate(s: &Sim) -> [u16; 8] {
    [18, 29, 30, 31, 32, 33, 34, 35].map(|sub| s.last_slow(sub, u64::MAX))
}

/// Each switch's state and reason, and the air's reasons.
fn states(s: &Sim) -> (u16, u16, u16) {
    let c = climate(s);
    (c[5] & 0xFF, c[6] & 0xFF, c[4])
}

const NM: u16 = 0x8000;
const TEMP: u16 = 2211;
const RH: u16 = 4483;

fn climate_sim(ms: u64) -> Sim {
    Sim::new(World::new(ms * 50 + 100))
}

#[test]
fn the_booths_air_and_switches_are_read() {
    let mut s = climate_sim(1_400);
    s.run(8 * MS);
    assert_eq!(climate(&s), [0x0100, NM, NM, 0xFFFF, 0x0011, 0x001F, 0x001F, 0xFFFF], "nothing yet: absent");
    s.run(400 * MS);
    let c = climate(&s);
    assert_eq!(c[..7], [0x0100, TEMP, RH, 0x0001, 0, 0x0001, 0x0002]);
    // 20 and 10 readings a second, the first after their first conversions.
    let (door, spare) = (c[7] & 0xFF, c[7] >> 8);
    assert!((6..=8).contains(&door) && (3..=4).contains(&spare), "{door} {spare}");
    s.run(1_350 * MS);
    let c = climate(&s);
    assert_eq!(c[..5], [0x0100, TEMP, RH, 0x0002, 0], "one air reading a second");
    assert_eq!(s.chip1.parts.air.too_early + s.chip1.parts.door.too_early, 0, "a conversion 10 % slow is waited for");
    s.never_near_a_restart();
}

#[test]
fn an_opened_door_shows_within_three_periods_and_is_counted() {
    let mut s = climate_sim(900);
    s.run(300 * MS);
    s.chip1.parts.door.inputs[0] = 1200;
    s.chip1.parts.air.inputs[3] = 528;
    s.run(455 * MS);
    assert_eq!(climate(&s)[5], 0x0102, "open, once");
    s.run(610 * MS);
    assert_eq!(climate(&s)[6], 0x0001, "the spare switch closed: no opening");
    for (code, state) in [(1650, 3), (0, 4), (900, 5)] {
        s.chip1.parts.door.inputs[0] = code;
        let now = s.chip1.now_ns();
        s.run(now + 160 * MS);
        assert_eq!(climate(&s)[5], 0x0100 | state, "{code}");
        if state == 4 {
            break;
        }
    }
}

#[test]
fn the_light_sensors_turns_are_the_same_with_and_without_the_converters() {
    let turns = |absent: bool, zeros: bool| {
        let mut s = climate_sim(1_300);
        (s.chip1.parts.door.absent, s.chip1.parts.air.absent) = (absent, absent);
        if zeros {
            // Every result needs its second look, the most transfers there are.
            (s.chip1.parts.door.inputs, s.chip1.parts.air.inputs) = ([0; 4], [0; 4]);
        }
        s.run(1_250 * MS);
        let light = s.chip1.parts.light.read_at.clone();
        // Every turn of a converter begins long enough before the light's next for the longest transfer.
        for &t in s.chip1.parts.door.addressed_at.iter().chain(&s.chip1.parts.air.addressed_at) {
            if let Some(next) = light.iter().find(|&&r| r > t) {
                assert!(next - t > bus::LIMIT_NS, "{} ns before it", next - t);
            }
        }
        // A turn waits for a check of the thresholds under way, 0.28 ms, as it always did, and nothing else.
        let longest = light.windows(2).map(|w| w[1] - w[0]).max().unwrap();
        assert!(longest <= 6_500_000 + 300_000, "{longest}");
        assert!(s.longest_pass <= bus::LIMIT_NS + 20_000);
        let lost = s.frames().iter().filter(|f| f.data.channels[7] == NOT_MEASURED).count();
        (light.len(), lost, s.chip1.parts.door.addressed_at.len() + s.chip1.parts.air.addressed_at.len())
    };
    let (n, lost, _) = turns(true, false);
    assert!(n > 185, "{n}");
    for zeros in [false, true] {
        let (with, nm, transfers) = turns(false, zeros);
        assert_eq!((with, nm), (n, lost));
        println!("{transfers} transfers to the converters in 1.25 s, zeros: {zeros}");
        assert!(transfers > 50);
    }
}

#[test]
fn a_missing_board_an_old_one_and_half_a_one_are_absent_and_cost_nothing_else() {
    // (light, 0x48, 0x49 there) -> (door, spare, air).
    let gone = 0x1F;
    for (there, want) in [
        ((false, false, false), (gone, gone, 0x11)),
        ((true, false, false), (gone, gone, 0x11)), // revision A
        ((true, false, true), (gone, 2, 0)),
        ((true, true, false), (1, gone, 0x11)),
    ] {
        let mut s = climate_sim(500);
        s.chip1.parts.light.absent = !there.0;
        s.chip1.parts.door.absent = !there.1;
        s.chip1.parts.air.absent = !there.2;
        s.run(450 * MS);
        assert_eq!(states(&s), want, "{there:?}");
        let c = climate(&s);
        assert_eq!(c[1] == NM && c[2] == NM, !there.2);
        let last = *s.frames().last().unwrap();
        assert_eq!(last.data.channels[7] == NOT_MEASURED, !there.0, "{there:?}");
        assert!(OTHERS.iter().all(|&ch| last.data.channels[ch] != NOT_MEASURED));
        assert_eq!(s.last_slow(11, u64::MAX), 0x8333);
        s.never_near_a_restart();
        assert!(s.longest_pass <= bus::LIMIT_NS + 20_000);
    }
}

#[test]
fn a_board_pulled_out_is_absent_at_once_and_comes_back() {
    let mut s = climate_sim(1_800);
    s.run(400 * MS);
    (s.chip1.parts.door.absent, s.chip1.parts.air.absent) = (true, true);
    s.run(520 * MS);
    let c = climate(&s);
    assert_eq!((states(&s), c[1], c[2]), ((0x1F, 0x1F, 0x11), NM, NM));
    // It lost its power, and another door's state meanwhile.
    (s.chip1.parts.door.absent, s.chip1.parts.air.absent) = (false, false);
    s.chip1.parts.door.power_cycle();
    s.chip1.parts.air.power_cycle();
    s.chip1.parts.door.inputs[0] = 1200;
    s.run(1_750 * MS);
    assert_eq!((states(&s), climate(&s)[1], climate(&s)[5] >> 8), ((2, 2, 0), TEMP, 1));
}

#[test]
fn the_air_sensors_faults_are_told_apart_and_leave_the_spare_switch() {
    for (codes, reason) in [
        ([1523, 40, 1620], 1),   // its plug out
        ([659, 40, 1620], 2),    // its humidity wire cut
        ([659, 73, 1620], 2),    // its supply wire cut: the temperature looks sound
        ([1523, 743, 1620], 8),  // its temperature wire cut
        ([659, 743, 0], 2),      // its supply shorted
        ([659, 743, 1720], 2),   // or no such supply
        ([1132, 1000, 1640], 8), // its ground wire cut
    ] {
        let mut s = climate_sim(450);
        s.chip1.parts.air.inputs[..3].copy_from_slice(&codes);
        s.run(420 * MS);
        let c = climate(&s);
        assert_eq!(c[1..5], [NM, NM, 0xFFFF, reason << 4 | reason], "{codes:?}");
        assert_eq!(c[6], 0x0002, "{codes:?}");
    }
}

#[test]
fn a_converter_that_lost_its_power_never_reads_as_a_shorted_lead() {
    // Its registers at zero until it is set again, at every tenth of its period.
    for at in 0..10 {
        let mut s = climate_sim(700);
        s.run((350 + 10 * at) * MS);
        s.chip1.parts.door.power_cycle();
        s.chip1.parts.air.power_cycle();
        s.run(690 * MS);
        for f in s.frames().iter().filter(|f| f.t > 300 * MS && matches!(f.data.counter, 33 | 34)) {
            let want = if f.data.counter == 33 { 1 } else { 2 };
            assert_eq!(f.data.slow, want, "cut {at} at {} ns", f.t);
        }
        assert_eq!(climate(&s)[4], 0);
    }
    // And a lead that is shorted is.
    let mut s = climate_sim(450);
    s.chip1.parts.door.inputs[0] = 0;
    s.chip1.parts.air.inputs[3] = 0;
    s.run(420 * MS);
    assert_eq!(states(&s), (4, 4, 0));
}

#[test]
fn a_converter_that_jams_the_bus_costs_its_own_values_and_not_the_light() {
    for which in [0, 1] {
        let mut s = climate_sim(1_500);
        [&mut s.chip1.parts.door, &mut s.chip1.parts.air][which].jams_ns = 3 * MS;
        s.run(1_450 * MS);
        let want = [(0x2F, 2, 0), (1, 0x2F, 0x22)][which];
        assert_eq!(states(&s), want);
        let lost = s.frames().iter().filter(|f| f.t > 40 * MS && f.data.channels[7] == NOT_MEASURED).count() as u64;
        assert!(lost * FRAME_NS < 40 * MS, "channel 7 lost {lost} frames of 70,000");
        assert_eq!(s.last_slow(11, u64::MAX), 0x8333);
        let tries = [&s.chip1.parts.door, &s.chip1.parts.air][which].addressed_at.len();
        assert!((2..=4).contains(&tries), "{tries} tries in 1.4 s");
        s.never_near_a_restart();
        assert!(s.longest_pass <= bus::LIMIT_NS + 20_000);
    }
}

/// The door's converter (0) or the other (1).
fn part(s: &mut Sim, which: usize) -> &mut Converter {
    [&mut s.chip1.parts.door, &mut s.chip1.parts.air].into_iter().nth(which).unwrap()
}

#[test]
fn a_converter_that_goes_on_jamming_is_tried_ever_less_and_a_good_reading_starts_again() {
    assert_eq!([0, 1, 2, 3, 4, 5, 6, 7, 255].map(pause_ns), [1, 2, 4, 8, 16, 32, 60, 60, 60].map(|s| s * 1_000 * MS));
    for which in [0, 1] {
        let mut s = climate_sim(8_500);
        part(&mut s, which).jams_ns = 3 * MS;
        let near = |tries: &[u64], want: &[u64]| {
            assert_eq!(tries.len(), want.len(), "{tries:?}");
            assert!(tries.iter().zip(want).all(|(t, w)| t.abs_diff(w * MS) < 40 * MS), "{tries:?}");
        };
        s.run(3_100 * MS);
        near(&part(&mut s, which).addressed_at, &[0, 1_000, 3_000]);
        // What each try costs the light: one stretch, each under 30 ms.
        let lost: Vec<u64> = s.frames().iter().filter(|f| f.t > 40 * MS && f.data.channels[7] == NOT_MEASURED).map(|f| f.t).collect();
        let stretches: Vec<(u64, u64)> = lost.chunk_by(|a, b| b - a <= FRAME_NS + 1_000).map(|c| (c[0], c[c.len() - 1] - c[0])).collect();
        println!("the light lost: {stretches:?}");
        assert!(stretches.len() <= 2 && stretches.iter().all(|&(_, long)| long < 30 * MS), "{stretches:?}");
        part(&mut s, which).jams_ns = 0;
        s.run(7_250 * MS);
        assert_eq!(states(&s), (1, 2, 0), "read again at the next try");
        part(&mut s, which).jams_ns = 3 * MS;
        let n = part(&mut s, which).addressed_at.len();
        s.run(8_450 * MS);
        let again = &part(&mut s, which).addressed_at[n..];
        assert_eq!(again.len(), 2, "{again:?}");
        assert!((again[1] - again[0]).abs_diff(1_000 * MS) < 40 * MS, "a second again: {again:?}");
    }
}

#[test]
fn the_air_is_read_first_when_its_converter_answers_again() {
    let mut s = climate_sim(850);
    s.run(430 * MS); // the next turn of the air would be at a second
    s.chip1.parts.air.absent = true;
    s.run(560 * MS);
    assert_eq!(climate(&s)[1..3], [NM, NM]);
    s.chip1.parts.air.absent = false;
    s.run(800 * MS);
    assert_eq!(climate(&s)[1..5], [TEMP, RH, 0x0002, 0], "within 0.24 s, not at its next turn");
}

#[test]
fn a_converter_that_gives_only_ones_is_a_fault_and_not_a_voltage() {
    let mut s = climate_sim(450);
    (s.chip1.parts.door.mute, s.chip1.parts.air.mute) = (true, true);
    s.run(420 * MS);
    assert_eq!((states(&s), climate(&s)[7]), ((0x2F, 0x2F, 0x22), 0xFFFF));
}

#[test]
fn a_held_line_and_a_tripped_supply_are_faults_that_end() {
    let mut s = climate_sim(3_500);
    s.run(400 * MS);
    for held in [(true, false), (false, true)] {
        let from = s.chip1.now_ns();
        s.chip1.held = held;
        s.run(from + 200 * MS);
        assert_eq!(states(&s), (0x2F, 0x2F, 0x22), "{held:?}");
        s.chip1.held = (false, false);
        // One that was cut in its own transfer is left alone for a second.
        s.run(from + 1_400 * MS);
        assert_eq!((states(&s).0, states(&s).1), (1, 2), "{held:?}");
    }
    s.chip1.ambient_fault = true;
    let from = s.chip1.now_ns();
    s.run(from + 120 * MS);
    let n = s.chip1.parts.door.addressed_at.len();
    s.run(from + 220 * MS);
    assert_eq!((states(&s), s.chip1.parts.door.addressed_at.len()), ((0x2F, 0x2F, 0x22), n));
}

// --- the slow bus quieted for the noise test ----------------------------------------------------------

#[test]
fn the_bus_can_be_quieted_and_runs_again_by_itself() {
    use xmultitap_link::slow::bus::{LIGHT_ONLY, STOPPED};
    for mode in [LIGHT_ONLY, STOPPED] {
        let mut w = World::new(2_700 * 50);
        let sent = 400 * 50;
        w.send(sent, Command::SlowBus { mode, seconds: 1 });
        w.send(sent + 100, Command::PdThresh { pd1: 1000, pd2: 2000 });
        let mut s = Sim::new(w);
        s.run(410 * MS);
        let seen = |s: &Sim| {
            let (d, a) = (&s.chip1.parts.door.addressed_at, &s.chip1.parts.air.addressed_at);
            (s.chip1.edges, s.chip1.parts.light.read_at.len(), d.len() + a.len(), s.chip1.parts.dac.addressed)
        };
        let before = seen(&s);
        s.run(1_390 * MS);
        let after = seen(&s);
        assert_eq!((before.2, before.3), (after.2, after.3), "the converters and the DAC are left alone");
        if mode == STOPPED {
            assert_eq!(before, after, "no edge on either line");
            assert_eq!(s.frames().last().unwrap().data.channels[7], NOT_MEASURED);
            assert_eq!(s.last_slow(21, u64::MAX) >> 12, 3, "stale");
        } else {
            assert!(after.1 - before.1 > 145, "the light is read on");
            assert_ne!(s.frames().last().unwrap().data.channels[7], NOT_MEASURED);
        }
        let c = climate(&s);
        assert_eq!((c[0], c[1], c[2]), ((mode as u16) << 8 | 1, NM, NM), "said so, 1 s left at the most");
        assert_eq!(states(&s), (0x7F, 0x7F, 0x77), "not read, and why");
        assert_eq!(s.last_slow(11, u64::MAX), 0x8333, "the DAC holds what it held");
        // A second after the command, by itself.
        s.run(2_650 * MS);
        assert_eq!(climate(&s)[..3], [0x0100, TEMP, RH]);
        assert_eq!(states(&s), (1, 2, 0));
        assert_eq!((s.last_slow(11, u64::MAX), s.last_slow(12, u64::MAX)), (1000, 2000), "the setting waited");
        assert_ne!(s.frames().last().unwrap().data.channels[7], NOT_MEASURED);
        s.never_near_a_restart();
    }
}

#[test]
fn a_quiet_bus_is_ended_by_a_command_and_started_again_by_the_same_one() {
    let mut w = World::new(1_900 * 50);
    let stop = Command::SlowBus { mode: 3, seconds: 1 };
    w.send(100 * 50, stop);
    w.send(900 * 50, stop); // the time starts again
    w.send(1_500 * 50, Command::SlowBus { mode: 1, seconds: 200 });
    let mut s = Sim::new(w);
    s.run(1_490 * MS);
    assert_eq!(climate(&s)[0], 0x0301, "still stopped 1.4 s after the first");
    s.run(1_520 * MS);
    assert_eq!(climate(&s)[0], 0x0100, "normal at once, and no time counted");
    let mut w = World::new(200 * 50);
    w.send(100 * 50, stop);
    w.send(150 * 50, Command::SlowBus { mode: 3, seconds: 0 });
    let mut s = Sim::new(w);
    s.run(190 * MS);
    assert_eq!(climate(&s)[0], 0x0100, "0 seconds is normal now");
}

#[test]
fn a_hub_that_restarts_runs_the_bus() {
    assert_eq!(Cross::new().slow_bus(), Hub::new(UnitBlock::DEFAULT, FW).slow_bus());
    let mut s = climate_sim(60);
    s.run(50 * MS);
    assert_eq!(climate(&s)[0], 0x0100);
    assert!(!s.chip1.parts.light.read_at.is_empty() && !s.chip1.parts.door.addressed_at.is_empty());
}

#[test]
fn the_link_idles_until_ticks_come() {
    let mut s = Sim::new(World::new(0));
    s.run(5 * MS);
    assert!(s.frames().is_empty());
    // One every 100 µs, the first at once.
    assert!((50..=51).contains(&s.chip0.bytes.len()), "{}", s.chip0.bytes.len());
    assert!(s.chip0.bytes.iter().all(|&b| b == IDLE));
    s.never_near_a_restart();
}

#[test]
fn the_cores_start_agreed() {
    let hub = Hub::new(UnitBlock::DEFAULT, FW);
    assert_eq!(Cross::new().thresholds(), hub.thresholds());
    let _ = (Core0::new(hub, true, Busy::new(|_| ())), Core1::new(&Sim::new(World::new(0)).chip1, &Cross::new()));
    assert_eq!(pins::BUTTON_N, 18);
}

#[test]
fn a_resting_pack_near_empty_is_critical_and_the_one_in_use_is_not() {
    let mut s = Sim::new(World::new(20_100));
    // Bay A 14.20 V, bay B 13.50 V (codes from house::bay_mv): B rests.
    s.chip1.bays = [Some(2688), Some(2556)];
    s.run(200 * MS);
    assert_eq!(s.last_slow(8, u64::MAX), 0x0013, "not before the bays have settled");
    s.run(400 * MS);
    assert_eq!((s.last_slow(6, u64::MAX), s.last_slow(7, u64::MAX), s.last_slow(8, u64::MAX)), (14200, 13503, 0x00D3));
}
