//! The ±14 V supply's switch (design §11; XH-150): when its FAULT line or the two phantom currents mean that the supply
//! is off, and what proves it good again.

use xmultitap_core::supply::{GLITCH_READINGS, PROVEN_TICKS, PhantomPair, START_NS, Supply, SupplyWatch, TOGETHER_UPDATES, TRIP_READINGS};

const ON: Option<u8> = Some(48);
const OFF: Option<u8> = Some(0);

const MICS: [u8; 2] = [48, 48];

/// A watch past the hub's start, and a tick with everything good but the line's levels.
fn line(s: &mut SupplyWatch, high: &[bool]) -> Supply {
    s.on_tick(START_NS, high, true, MICS, false)
}

/// Low for a whole trip.
fn tripped() -> SupplyWatch {
    let mut s = SupplyWatch::new();
    for _ in 0..TRIP_READINGS / 3 {
        assert_eq!(line(&mut s, &[false; 3]), Supply::Off);
    }
    s
}

#[test]
fn three_low_readings_in_a_row_are_off_wherever_the_ticks_cut_them() {
    for first in 0..3 {
        let mut s = SupplyWatch::new();
        assert_eq!(line(&mut s, &[true; 3]), Supply::On);
        // Low from reading `first` of this tick on.
        let got = line(&mut s, &[0, 1, 2].map(|i| i < first));
        assert_eq!(got, if first == 0 { Supply::Off } else { Supply::Unsure }, "low from reading {first}");
        assert_eq!(line(&mut s, &[false; 3]), Supply::Off, "low from reading {first}");
    }
}

#[test]
fn a_glitch_voids_its_own_ticks_alone() {
    let mut s = SupplyWatch::new();
    for low in 0..3 {
        assert_eq!(line(&mut s, &[0, 1, 2].map(|i| i != low)), Supply::Unsure);
        assert_eq!(line(&mut s, &[true; 3]), Supply::On, "a single low reading, the tick after it");
    }
    // Two in a row across two ticks are still a glitch, and single ones never add up.
    assert_eq!(line(&mut s, &[true, true, false]), Supply::Unsure);
    assert_eq!(line(&mut s, &[false, true, false]), Supply::Unsure);
    assert_eq!(line(&mut s, &[false, true, true]), Supply::Unsure);
    assert_eq!(line(&mut s, &[true; 3]), Supply::On);
    // Shorter than a trip: off as long as it lasts.
    for _ in 0..TRIP_READINGS / 3 - 1 {
        assert_eq!(line(&mut s, &[false; 3]), Supply::Off);
    }
    assert_eq!(line(&mut s, &[true; 3]), Supply::On);
}

#[test]
fn a_trip_ends_only_when_every_sign_was_good_for_long_enough() {
    let mut s = tripped();
    for k in 1..PROVEN_TICKS {
        assert_eq!(line(&mut s, &[true; 3]), Supply::Off, "tick {k}");
    }
    assert_eq!(line(&mut s, &[true; 3]), Supply::On, "a switch that started again, proven good");
    assert_eq!(line(&mut s, &[true; 3]), Supply::On);

    // One bad tick just before the end, of each kind, starts the proof again.
    type Bad = (&'static str, [bool; 3], bool, [u8; 2], bool);
    let bad: [Bad; 4] = [
        ("a low reading", [true, false, true], true, MICS, false),
        ("no conversion", [true; 3], false, MICS, false),
        ("no working mic", [true; 3], true, [0, 30], false),
        ("the phantom sign", [true; 3], true, MICS, true),
    ];
    for (what, high, converts, ma, gone) in bad {
        let mut s = tripped();
        for _ in 1..PROVEN_TICKS {
            line(&mut s, &[true; 3]);
        }
        assert_eq!(s.on_tick(START_NS, &high, converts, ma, gone), Supply::Off, "{what}");
        for _ in 1..PROVEN_TICKS {
            assert_eq!(line(&mut s, &[true; 3]), Supply::Off, "{what}");
        }
        assert_eq!(line(&mut s, &[true; 3]), Supply::On, "{what}");
    }
}

#[test]
fn a_line_that_rises_proves_nothing_on_a_hub_without_a_mic() {
    let mut s = tripped();
    assert!((0..100_000).all(|_| s.on_tick(START_NS, &[true; 3], true, [0; 2], false) == Supply::Off));
    // One mic is proof enough: its current comes from the same supply.
    let mut s = tripped();
    let last = (0..PROVEN_TICKS).map(|_| s.on_tick(START_NS, &[true; 3], true, [0, 48], false)).last();
    assert_eq!(last, Some(Supply::On));
}

#[test]
fn the_phantom_sign_alone_is_a_trip() {
    let mut s = SupplyWatch::new();
    assert_eq!(s.on_tick(START_NS, &[true; 3], true, [0; 2], true), Supply::Off);
    assert_eq!(line(&mut s, &[true; 3]), Supply::Off, "a mic draws again: not proven yet");
}

#[test]
fn a_sign_at_the_hubs_start_is_not_yet_and_never_a_trip() {
    for (high, gone) in [([false; 3], false), ([true, false, true], false), ([true; 3], true)] {
        let mut s = SupplyWatch::new();
        for t in (0..START_NS).step_by(1_000_000) {
            assert_eq!(s.on_tick(t, &high, true, MICS, gone), Supply::Starting);
        }
        assert_eq!(s.on_tick(START_NS - 1, &[true; 3], true, MICS, false), Supply::On, "it came up in time");
        assert_eq!(line(&mut s, &[true; 3]), Supply::On, "and nothing is held against it");
    }
    // Still low when the time is up.
    let mut s = SupplyWatch::new();
    for t in (0..START_NS).step_by(1_000_000) {
        s.on_tick(t, &[false; 3], true, MICS, false);
    }
    assert_eq!(line(&mut s, &[false; 3]), Supply::Off);
}

#[test]
fn one_reading_a_tick_does_as_well() {
    // No records: the pin itself, once a tick.
    let mut s = SupplyWatch::new();
    for k in 1..=10 {
        let got = s.on_tick(START_NS, &[false], false, [0; 2], false);
        assert_eq!(got, if k < GLITCH_READINGS { Supply::Unsure } else { Supply::Off }, "tick {k}");
    }
}

#[test]
fn both_phantom_currents_gone_together_mean_the_supply() {
    // At once, and the second up to TOGETHER_UPDATES - 1 readings after the first.
    for apart in 0..TOGETHER_UPDATES + 5 {
        let mut p = PhantomPair::new();
        assert!(!p.update([ON; 2]));
        for _ in 0..apart {
            assert!(!p.update([OFF, ON]), "one mic alone is an unplugged mic");
        }
        let gone = apart < TOGETHER_UPDATES;
        for _ in 0..1_000 {
            assert_eq!(p.update([OFF; 2]), gone, "{apart} readings apart");
        }
        // Either one drawing again shows that the supply is there.
        assert!(!p.update([OFF, ON]));
        assert!(!p.update([OFF, ON]));
    }
}

#[test]
fn a_hub_without_two_working_mics_has_no_such_sign() {
    let mut none = PhantomPair::new();
    let mut one = PhantomPair::new();
    assert!((0..1_000).all(|_| !none.update([OFF; 2])));
    assert!((0..1_000).all(|_| !one.update([ON, OFF])));
    assert!((0..1_000).all(|_| !one.update([OFF; 2])), "the only mic unplugged");
}

#[test]
fn a_reading_that_was_not_made_is_no_sign() {
    let mut p = PhantomPair::new();
    p.update([ON; 2]);
    for ma in [[None, None], [OFF, None], [None, OFF]] {
        assert!((0..1_000).all(|_| !p.update(ma)), "{ma:?}");
    }
    // Nor does it end one.
    p.update([ON; 2]);
    assert!(p.update([OFF; 2]) && p.update([None, None]) && p.update([OFF, None]));
}

#[test]
fn the_edge_is_the_mics_own() {
    // Under 1.0 mA nothing is plugged in (Call 14); at 1.0 mA something draws.
    let mut p = PhantomPair::new();
    p.update([Some(10); 2]);
    assert!(!p.update([Some(10), Some(9)]));
    assert!(p.update([Some(9), Some(9)]));
    assert!(!p.update([Some(9), Some(10)]));
}
