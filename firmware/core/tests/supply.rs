//! The ±14 V supply's switch (design §11; XH-150): the signs that the supply is off, and what ends the finding.

use xmultitap_core::supply::{DRAWS_100UA, GLITCH_READINGS, LEVER_CODES, LeverSign, PROVEN_TICKS, START_NS, Supply, SupplyWatch, TOGETHER_NS, UNPROVEN_TICKS};

use LeverSign::{Absent, Fails, Works};

const TICK_NS: u64 = 20_000;
const HIGH: [bool; 3] = [true; 3];
const LOW: [bool; 3] = [false; 3];
const YES: Option<bool> = Some(true);
const NO: Option<bool> = Some(false);
const PROVEN: u64 = PROVEN_TICKS as u64;
const UNPROVEN: u64 = UNPROVEN_TICKS as u64;

/// A hub: what its parts say at the next tick.
#[derive(Clone, Copy)]
struct Hub {
    s: SupplyWatch,
    now: u64,
    converts: bool,
    mics: [Option<bool>; 2],
    lever: LeverSign,
}

/// One past its start, with everything plugged in, or nothing.
fn full() -> Hub {
    Hub { s: SupplyWatch::new(), now: START_NS, converts: true, mics: [YES; 2], lever: Works }
}

fn bare() -> Hub {
    Hub { mics: [NO; 2], lever: Absent, ..full() }
}

impl Hub {
    fn tick(&mut self, high: &[bool]) -> Supply {
        self.now += TICK_NS;
        self.s.on_tick(self.now, high, self.converts, self.mics, self.lever)
    }

    /// How many ticks it stays off, the line so, up to `most`.
    fn off_for(&mut self, high: &[bool], most: u64) -> u64 {
        (0..most).take_while(|_| self.tick(high) == Supply::Off).count() as u64
    }
}

#[test]
fn three_low_readings_in_a_row_are_off_wherever_the_ticks_cut_them() {
    for first in 0..3 {
        let mut h = full();
        assert_eq!(h.tick(&HIGH), Supply::On);
        let got = h.tick(&[0, 1, 2].map(|i| i < first));
        assert_eq!(got, if first == 0 { Supply::Off } else { Supply::Unsure }, "low from reading {first}");
        assert_eq!(h.tick(&LOW), Supply::Off, "low from reading {first}");
    }
}

#[test]
fn a_glitch_voids_its_own_ticks_alone() {
    let mut h = bare();
    for low in 0..3 {
        assert_eq!(h.tick(&[0, 1, 2].map(|i| i != low)), Supply::Unsure);
        assert_eq!(h.tick(&HIGH), Supply::On, "a single low reading, the tick after it");
    }
    // Two in a row across two ticks are still a glitch, and single ones never add up.
    for high in [[true, true, false], [false, true, false], [false, true, true]] {
        assert_eq!(h.tick(&high), Supply::Unsure);
    }
    assert_eq!(h.tick(&HIGH), Supply::On);
}

#[test]
fn a_line_stuck_low_on_a_working_supply_ends_with_the_proof_and_is_not_believed_again() {
    // Each proof alone is enough: one mic, or the lever.
    for (mics, lever) in [([YES, NO], Absent), ([NO, YES], Fails), ([NO; 2], Works), ([None; 2], Works)] {
        let mut h = Hub { mics, lever, ..full() };
        assert_eq!(h.off_for(&LOW, 2 * PROVEN), PROVEN - 1);
        for _ in 0..3 * PROVEN {
            assert_eq!(h.tick(&LOW), Supply::On);
        }
        // Loose rather than stuck: still the same broken line, until it was quiet as long as a proof.
        for k in 0..2_000 {
            assert_eq!(h.tick(&[k % 40 < 20; 3]), Supply::On);
        }
        (0..PROVEN).for_each(|_| assert_eq!(h.tick(&HIGH), Supply::On));
        assert_eq!(h.tick(&LOW), Supply::Off, "whole again, so it counts again");
    }
}

#[test]
fn a_sensor_plugged_in_frees_a_bare_hub_with_a_stuck_line_as_long_as_it_stays_in() {
    // What the staff text says to do first.
    for lever in [false, true] {
        let mut h = bare();
        h.off_for(&LOW, 2 * UNPROVEN);
        if lever { h.lever = Works } else { h.mics[0] = YES }
        assert_eq!(h.off_for(&LOW, 2 * PROVEN), PROVEN - 1);
        (0..3 * PROVEN).for_each(|_| assert_eq!(h.tick(&LOW), Supply::On));
        (h.mics, h.lever) = ([NO; 2], Absent);
        assert_eq!(h.off_for(&LOW, 2 * UNPROVEN), 2 * UNPROVEN, "pulled out again");
    }
}

#[test]
fn a_trip_is_seen_behind_a_line_that_was_stuck_low() {
    let mut h = full();
    h.off_for(&LOW, 2 * PROVEN);
    assert_eq!(h.tick(&LOW), Supply::On);
    // The line can say nothing new: the proof ends.
    (h.mics, h.lever) = ([NO; 2], Fails);
    assert_eq!(h.tick(&LOW), Supply::Off);
    assert_eq!(h.off_for(&LOW, 2 * UNPROVEN), 2 * UNPROVEN);
}

#[test]
fn a_trip_is_marked_from_its_sign_on_though_the_proof_lingers() {
    // The capacitors feed a mic of 1.0 mA for up to 576 ms after a trip.
    let mut h = full();
    assert_eq!(h.off_for(&LOW, 576_000_000 / TICK_NS), 576_000_000 / TICK_NS);
    (h.mics, h.lever) = ([NO; 2], Fails);
    assert_eq!(h.off_for(&LOW, 2 * UNPROVEN), 2 * UNPROVEN, "no proof and the line low: for ever");
}

#[test]
fn without_a_mic_or_a_lever_the_marking_ends_by_time_once_the_line_is_high() {
    let mut h = bare();
    assert_eq!(h.off_for(&LOW, UNPROVEN * 2), UNPROVEN * 2);
    assert_eq!(h.off_for(&HIGH, UNPROVEN * 2), UNPROVEN - 1);
    assert_eq!(h.tick(&HIGH), Supply::On);
    // A low reading, or a tick without a conversion, starts the time again.
    for silent in [false, true] {
        h.off_for(&LOW, 1);
        h.off_for(&HIGH, UNPROVEN - 2);
        h.converts = !silent;
        assert_eq!(h.tick(&[true, silent, true]), Supply::Off);
        h.converts = true;
        assert_eq!(h.off_for(&HIGH, UNPROVEN * 2), UNPROVEN - 1);
    }
}

#[test]
fn every_finding_is_held_however_short_its_sign() {
    let short = [false; GLITCH_READINGS as usize];
    let mut h = full();
    assert_eq!(h.tick(&short), Supply::Off);
    assert_eq!(h.off_for(&HIGH, 2 * PROVEN), PROVEN - 2);
    let mut h = bare();
    assert_eq!(h.tick(&short), Supply::Off);
    assert_eq!(h.off_for(&HIGH, 2 * UNPROVEN), UNPROVEN - 1);
}

#[test]
fn a_line_low_without_a_trip_marks_for_a_while_and_counts_again_the_next_time() {
    // A brown-out: 20 ms low, then high by itself. No broken line, so the next low is a sign as well.
    for (hub, held) in [(full(), PROVEN - 1_000), (bare(), UNPROVEN)] {
        let mut h = hub;
        for _ in 0..2 {
            assert_eq!(h.off_for(&LOW, 1_000), 1_000);
            assert_eq!(h.off_for(&HIGH, 2 * UNPROVEN), held - 1);
            (0..100).for_each(|_| assert_eq!(h.tick(&HIGH), Supply::On));
        }
    }
}

#[test]
fn a_gap_in_the_proof_starts_it_again() {
    for gap in ["no conversion", "nothing draws"] {
        let mut h = Hub { lever: Fails, ..full() };
        h.off_for(&LOW, PROVEN - 1);
        if gap == "no conversion" { h.converts = false } else { h.mics = [NO; 2] }
        assert_eq!(h.tick(&LOW), Supply::Off, "{gap}");
        (h.converts, h.mics) = (true, [YES; 2]);
        assert_eq!(h.off_for(&LOW, 2 * PROVEN), PROVEN - 1, "{gap}");
    }
}

#[test]
fn any_two_that_end_together_are_a_sign() {
    // The first of them, the second, and the third that goes on or was never there.
    let end = |h: &mut Hub, k: usize| if k < 2 { h.mics[k] = NO } else { h.lever = Fails };
    let ticks = TOGETHER_NS / TICK_NS;
    for (a, b) in [(0, 1), (1, 0), (0, 2), (2, 0), (1, 2), (2, 1)] {
        for third in [true, false] {
            for apart in [0, 1, ticks - 1, ticks, ticks + 1] {
                let mut h = full();
                if !third { end(&mut h, 3 - a - b) }
                (0..2_000).for_each(|_| assert_eq!(h.tick(&HIGH), Supply::On));
                end(&mut h, a);
                (0..apart).for_each(|_| assert_eq!(h.tick(&HIGH), Supply::On, "one alone is unplugged or broken"));
                end(&mut h, b);
                let seen = apart < ticks;
                assert_eq!(h.tick(&HIGH), if seen { Supply::Off } else { Supply::On }, "{a}, {b} after {apart} ticks");
                // On a good supply it ends: soon by the third's proof, else by time.
                if seen {
                    assert_eq!(h.off_for(&HIGH, 2 * UNPROVEN), if third { PROVEN } else { UNPROVEN } - 2);
                }
                (0..2_000).for_each(|_| assert_eq!(h.tick(&HIGH), Supply::On));
            }
        }
    }
}

#[test]
fn what_was_pulled_out_or_never_there_or_not_read_is_no_sign() {
    // The lever's plug and a mic pulled at once: its presence pin says why the lever ended.
    let mut h = full();
    h.tick(&HIGH);
    (h.mics, h.lever) = ([NO, YES], Absent);
    assert_eq!(h.tick(&HIGH), Supply::On);
    // Its line fell a tick before its presence pin opened.
    let mut h = full();
    h.tick(&HIGH);
    h.lever = Fails;
    h.tick(&HIGH);
    (h.mics, h.lever) = ([NO, YES], Absent);
    assert_eq!(h.tick(&HIGH), Supply::On);
    // Never there.
    let mut h = Hub { mics: [NO; 2], lever: Fails, ..full() };
    assert!((0..5_000).all(|_| h.tick(&HIGH) == Supply::On));
    // Not read: neither an end nor a proof.
    let mut h = Hub { lever: Fails, ..full() };
    h.tick(&HIGH);
    h.mics = [None; 2];
    assert!((0..5_000).all(|_| h.tick(&HIGH) == Supply::On));
    assert_eq!(h.off_for(&LOW, 2 * PROVEN), 2 * PROVEN);
}

#[test]
fn a_sign_at_the_hubs_start_is_not_yet_and_is_held_too() {
    // Low for a moment only, let go within the start: starting until proven, never measured before.
    for (start, ticks) in [(full(), PROVEN), (bare(), UNPROVEN)] {
        let mut h = Hub { now: 0, ..start };
        assert_eq!(h.tick(&LOW), Supply::Starting);
        for k in 1..ticks {
            // Proven while the line was low as well; without a proof the time runs from the line's rise.
            assert_eq!(h.tick(&HIGH), Supply::Starting, "tick {k}");
            if k == PROVEN - 2 && ticks == PROVEN { break }
        }
        h.tick(&HIGH);
        assert_eq!(h.tick(&HIGH), Supply::On);
    }
    // From the first reading on.
    assert_eq!(Hub { now: 0, ..full() }.tick(&[true, true, false]), Supply::Starting);
    // Still low when the time is up: a fault, not "not yet".
    let mut h = Hub { now: 0, ..bare() };
    while h.now < START_NS - TICK_NS {
        assert_eq!(h.tick(&LOW), Supply::Starting);
    }
    assert_eq!(h.tick(&LOW), Supply::Off);
}

#[test]
fn one_reading_a_tick_does_as_well() {
    // No records: the pin itself, once a tick.
    let mut h = Hub { converts: false, ..bare() };
    for k in 1..=10 {
        assert_eq!(h.tick(&[false]), if k < GLITCH_READINGS { Supply::Unsure } else { Supply::Off }, "tick {k}");
    }
}

#[test]
fn the_limits_are_the_sheets() {
    assert_eq!(DRAWS_100UA, 10, "1.0 mA");
    // 7 and 93 % of 5.000 V, 32,768 codes: within one code, and neither 0 nor full scale.
    assert!((*LEVER_CODES.start() as f64 - 0.07 * 32_768.0).abs() < 1.0);
    assert!((*LEVER_CODES.end() as f64 - 0.93 * 32_768.0).abs() < 1.0);
    // The proof outlasts what 40 µF, 20 % over, at 12.05 V give the least current that counts.
    let lingers_ns = 40e-6 * 1.2 * 12.05 / 1.0e-3 * 1e9;
    assert!(PROVEN_TICKS as f64 * TICK_NS as f64 > lingers_ns);
}
