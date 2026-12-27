//! The battery logic (design §9; the plan's Calls 6 and 10): each bay's voltage, its charge from a
//! measured table or `0xFF` before one exists, "low" near 15 % and "critical" near 5 % per bay,
//! cleared only 2 points (100 mV on the provisional table) past where they set, and absent below
//! 2.0 V. The report fills slow-word sub-slots 6-9.

use xmultitap_core::battery::{
    BACK_UPDATES, Battery, BatteryReport, CLEARLY_ABOVE_MV, CRITICAL, CRITICAL_IN_USE_MV, CRITICAL_MV, ChargeTable, GONE_UPDATES, LOW, PRESENT, PROVISIONAL,
    SETTLE_UPDATES, SUPPLYING, UNKNOWN, USB, bay_bit,
};

/// A measured table for the tests: 14.0 V empty, 16.0 V half, 18.0 V full, all of it over the critical voltages.
static FIXTURE: ChargeTable = ChargeTable {
    points: &[(14000, 0), (16000, 50), (18000, 100)],
    provisional: false,
};

/// The voltage at which the fixture reads `pct_x10` tenths of a percent (14000 mV + 4 mV per 0.1 %).
fn fixture_mv(pct_x10: u16) -> u16 {
    14000 + 4 * pct_x10
}

fn one_bay(b: &mut Battery, mv: Option<u16>) -> BatteryReport {
    settle(b, [mv, Some(0)], [true, false], false)
}

/// The same readings until both bays have been judged on them, or are gone; the last report.
fn settle(b: &mut Battery, bay_mv: [Option<u16>; 2], supplying: [bool; 2], usb: bool) -> BatteryReport {
    for _ in 0..SETTLE_UPDATES.max(GONE_UPDATES) {
        b.update(bay_mv, supplying, usb);
    }
    b.update(bay_mv, supplying, usb)
}

fn has(r: &BatteryReport, bay: usize, flag: u16) -> bool {
    r.bits & bay_bit(bay, flag) != 0
}

/// A small deterministic generator (xorshift32), so the noise tests replay exactly.
struct Noise(u32);
impl Noise {
    fn next(&mut self) -> u32 {
        let mut x = self.0;
        x ^= x << 13;
        x ^= x >> 17;
        x ^= x << 5;
        self.0 = x;
        x
    }
    /// Uniform in `-half..=half`.
    fn pm(&mut self, half: u32) -> i32 {
        (self.next() % (2 * half + 1)) as i32 - half as i32
    }
}

#[test]
fn test_bits_follow_sub_slot_8() {
    // Call 6: bits 0-3 bay A present, supplying, low, critical; 4-7 bay B the same; 8 USB.
    assert_eq!((PRESENT, SUPPLYING, LOW, CRITICAL, USB), (0x1, 0x2, 0x4, 0x8, 0x100));
    assert_eq!(bay_bit(0, CRITICAL), 0x08);
    assert_eq!(bay_bit(1, PRESENT), 0x10);
    assert_eq!(bay_bit(1, CRITICAL), 0x80);
    assert_eq!(UNKNOWN, 0xFF);

    let mut b = Battery::new(&FIXTURE);
    // A at 3 % (low and critical) supplying, B at 75 % idle, USB present.
    let r = settle(&mut b, [Some(fixture_mv(30)), Some(17000)], [true, false], true);
    assert_eq!(r.bits, 0x1 | 0x2 | 0x4 | 0x8 | 0x10 | 0x100);
    assert_eq!(r.bay_mv, [14120, 17000]);
    assert_eq!(r.charge_pct, [3, 75]);
    // Nothing above bit 8 is ever set.
    let r = settle(&mut b, [Some(14000), Some(14000)], [true, true], true);
    assert_eq!(r.bits, 0x1FF);
}

#[test]
fn test_absent_below_2v() {
    for t in [&FIXTURE, &PROVISIONAL] {
        let mut b = Battery::new(t);
        let r = settle(&mut b, [Some(1900), Some(12000)], [true, true], false);
        assert_eq!(r.bay_mv, [0, 12000], "1.9 V reads 0 mV");
        assert_eq!(r.charge_pct[0], 0xFF, "an absent bay's charge is unknown");
        assert!(!has(&r, 0, PRESENT));
        assert!(has(&r, 1, PRESENT), "12.0 V reads present");
        // An absent bay reports nothing else either, whatever its supplying line says.
        assert_eq!(r.bits & 0x0F, 0);

        // The edge: 1999 mV is below 2.0 V, 2000 mV is not; no reading at all is absent.
        let r = settle(&mut b, [Some(1999), Some(2000)], [false, false], false);
        assert_eq!(r.bay_mv, [0, 2000]);
        assert!(!has(&r, 0, PRESENT) && has(&r, 1, PRESENT));
        let r = settle(&mut b, [None, Some(0)], [false, false], false);
        assert_eq!((r.bay_mv, r.charge_pct, r.bits), ([0, 0], [0xFF, 0xFF], 0));
    }
}

#[test]
fn test_provisional_table_reports_unknown_charge() {
    assert!(PROVISIONAL.provisional);
    assert!(PROVISIONAL.is_valid());
    let mut b = Battery::new(&PROVISIONAL);
    for mv in (0..=u16::MAX).step_by(97) {
        let r = settle(&mut b, [Some(mv), Some(u16::MAX - mv)], [true, false], false);
        assert_eq!(r.charge_pct, [0xFF, 0xFF], "{mv} mV");
    }
}

#[test]
fn test_measured_table_interpolates() {
    let mut b = Battery::new(&FIXTURE);
    let pct = |b: &mut Battery, mv: u16| b.update([Some(mv), None], [true, false], false).charge_pct[0];
    assert_eq!(pct(&mut b, 15000), 25);
    assert_eq!(pct(&mut b, 17000), 75, "the second segment");
    assert_eq!(pct(&mut b, 16000), 50, "on a point");
    assert_eq!(pct(&mut b, 14000), 0);
    assert_eq!(pct(&mut b, 18000), 100);
    assert_eq!(pct(&mut b, 12000), 0, "below the table: its first point");
    assert_eq!(pct(&mut b, 2000), 0);
    assert_eq!(pct(&mut b, 19800), 100, "above the table: its last point");
    assert_eq!(pct(&mut b, 14019), 0, "0.45 % rounds down");
    assert_eq!(pct(&mut b, 14020), 1, "0.5 % rounds up");
    assert_eq!(pct(&mut b, 17978), 99);
    assert_eq!(pct(&mut b, 17980), 100);

    // Outside a table whose ends are not 0 and 100: the end points' charges.
    static ENDS: ChargeTable = ChargeTable { points: &[(13000, 10), (16000, 90)], provisional: false };
    let mut b = Battery::new(&ENDS);
    assert_eq!(pct(&mut b, 12000), 10);
    assert_eq!(pct(&mut b, 18000), 90);
    assert_eq!(pct(&mut b, 14500), 50);
}

#[test]
fn test_low_and_critical_per_bay() {
    let mut b = Battery::new(&FIXTURE);
    // Bay A at 15 %: low, not critical; bay B full: nothing.
    let r = settle(&mut b, [Some(fixture_mv(150)), Some(18000)], [true, false], false);
    assert!(has(&r, 0, LOW) && !has(&r, 0, CRITICAL));
    assert!(!has(&r, 1, LOW) && !has(&r, 1, CRITICAL));
    // Just above 15 % on a fresh hub: not low.
    let mut b = Battery::new(&FIXTURE);
    let r = settle(&mut b, [Some(fixture_mv(151)), Some(18000)], [true, false], false);
    assert!(!has(&r, 0, LOW));

    // Bay B at 5 %: low and critical; bay A full: nothing.
    let mut b = Battery::new(&FIXTURE);
    let r = settle(&mut b, [Some(18000), Some(fixture_mv(50))], [false, true], false);
    assert!(has(&r, 1, LOW) && has(&r, 1, CRITICAL));
    assert!(!has(&r, 0, LOW) && !has(&r, 0, CRITICAL));
    let mut b = Battery::new(&FIXTURE);
    let r = settle(&mut b, [Some(18000), Some(fixture_mv(51))], [false, true], false);
    assert!(has(&r, 1, LOW) && !has(&r, 1, CRITICAL));

    // The provisional table sets the same flags at its two voltages.
    let (crit, low) = (CRITICAL_MV, PROVISIONAL.points[1].0);
    for (mv, want_low, want_crit) in
        [(low + 1, false, false), (low, true, false), (crit + 1, true, false), (crit, true, true)]
    {
        let mut b = Battery::new(&PROVISIONAL);
        let r = settle(&mut b, [Some(16000), Some(mv)], [true, false], false);
        assert_eq!((has(&r, 1, LOW), has(&r, 1, CRITICAL)), (want_low, want_crit), "{mv} mV");
        assert!(!has(&r, 0, LOW) && !has(&r, 0, CRITICAL));
    }
}

#[test]
fn test_flags_clear_two_points_past() {
    // Measured: low sets at 15.0 % and clears at 17.0 %; critical sets at 5.0 % and clears at 7.0 %, held for ten seconds.
    let mut b = Battery::new(&FIXTURE);
    let step = |b: &mut Battery, x10: u16| {
        let r = one_bay(b, Some(fixture_mv(x10)));
        (has(&r, 0, LOW), has(&r, 0, CRITICAL))
    };
    let ten_seconds = |b: &mut Battery, x10: u16| {
        for _ in 0..BACK_UPDATES {
            b.update([Some(fixture_mv(x10)), Some(0)], [true, false], false);
        }
    };
    assert_eq!(step(&mut b, 50), (true, true));
    ten_seconds(&mut b, 69);
    assert_eq!(step(&mut b, 69), (true, true), "6.9 %: still critical");
    assert_eq!(step(&mut b, 70), (true, true), "7.0 %: not yet");
    ten_seconds(&mut b, 70);
    assert_eq!(step(&mut b, 70), (true, false), "7.0 % for ten seconds: critical clears");
    assert_eq!(step(&mut b, 51), (true, false), "5.1 %: not critical again");
    assert_eq!(step(&mut b, 169), (true, false), "16.9 %: still low");
    assert_eq!(step(&mut b, 170), (false, false), "17.0 %: low clears");
    assert_eq!(step(&mut b, 151), (false, false), "15.1 %: not low again");
    assert_eq!(step(&mut b, 150), (true, false));

    // Provisional: low clears 100 mV above its voltage.
    let low = PROVISIONAL.points[1].0;
    let mut b = Battery::new(&PROVISIONAL);
    let mut is_low = |mv: u16| has(&one_bay(&mut b, Some(mv)), 0, LOW);
    assert!(is_low(low) && is_low(low + 99) && !is_low(low + 100) && !is_low(low + 1) && is_low(low));
}

#[test]
fn test_a_pack_at_a_threshold_does_not_flap() {
    // Counts the changes of `flag` over 10,000 updates of a bay at `centre` ± `half` mV.
    fn changes(t: &'static ChargeTable, centre: u16, half: u32, flag: u16, seed: u32) -> u32 {
        let mut b = Battery::new(t);
        let mut noise = Noise(seed);
        let (mut last, mut n) = (None, 0);
        let (mut below, mut above) = (false, false);
        one_bay(&mut b, Some(centre + half as u16 + 1));
        for _ in 0..10_000 {
            let d = noise.pm(half);
            (below, above) = (below || d < 0, above || d > 0);
            let on = has(&b.update([Some((centre as i32 + d) as u16), Some(0)], [true, false], false), 0, flag);
            if last.is_some_and(|l| l != on) {
                n += 1;
            }
            last = Some(on);
        }
        // The noise really straddles the threshold, so a flag without hysteresis would flap.
        assert!(below && above);
        n
    }
    for seed in [1, 0x2545_F491, 0xDEAD_BEEF] {
        // Measured: 15.0 % ± 0.5 % is 14600 ± 20 mV on the fixture; 5.0 % ± 0.5 % is 14200 ± 20 mV.
        assert!(changes(&FIXTURE, fixture_mv(150), 20, LOW, seed) <= 1);
        assert!(changes(&FIXTURE, fixture_mv(50), 20, CRITICAL, seed) <= 1);
        // Provisional: ± 40 mV around each of its voltages.
        let (crit, low) = (PROVISIONAL.points[0].0, PROVISIONAL.points[1].0);
        assert!(changes(&PROVISIONAL, low, 40, LOW, seed) <= 1);
        assert!(changes(&PROVISIONAL, crit, 40, CRITICAL, seed) <= 1);
    }

    // And the flag does change once when the noise is centred inside the band: it sets.
    let mut b = Battery::new(&FIXTURE);
    let mut noise = Noise(7);
    let mut ever = false;
    for _ in 0..10_000 {
        let mv = (fixture_mv(150) as i32 + noise.pm(20)) as u16;
        ever |= has(&b.update([Some(mv), Some(0)], [true, false], false), 0, LOW);
    }
    assert!(ever, "a pack at 15 % does read low");
}

#[test]
fn test_pull_and_reseat() {
    let mut b = Battery::new(&FIXTURE);
    // A at 12.5 % (low), B at 80 % supplying.
    let r = settle(&mut b, [Some(fixture_mv(125)), Some(17200)], [false, true], false);
    assert!(has(&r, 0, PRESENT) && has(&r, 0, LOW));
    assert_eq!(r.bits & 0xF0, 0x30, "B present and supplying, no flag");

    // A pulled while B supplies: A absent and reporting nothing, B unflagged.
    for mv in [None, Some(0), Some(1500)] {
        let r = settle(&mut b, [mv, Some(17200)], [false, true], false);
        assert_eq!(r.bay_mv, [0, 17200]);
        assert_eq!(r.charge_pct, [0xFF, 80]);
        assert_eq!(r.bits, 0x30);
    }

    // Reseated with a pack at 16 %, inside the old flag's clearing band: the new pack's flags
    // come from its own voltage, not from the pack that was pulled.
    let r = settle(&mut b, [Some(fixture_mv(160)), Some(17200)], [false, true], false);
    assert!(has(&r, 0, PRESENT));
    assert_eq!(r.bay_mv[0], fixture_mv(160));
    assert_eq!(r.charge_pct[0], 16);
    assert!(!has(&r, 0, LOW) && !has(&r, 0, CRITICAL));
    assert_eq!(r.bits & 0xF0, 0x30);

    // Reseated with a pack at 4 %: low and critical at once, still only on A.
    settle(&mut b, [None, Some(17200)], [false, true], false);
    let r = settle(&mut b, [Some(fixture_mv(40)), Some(17200)], [false, true], false);
    assert_eq!(r.bits, 0x1 | 0x4 | 0x8 | 0x30);
}

/// Both bays at `mv` once: (bay A critical, bay B critical).
fn both(b: &mut Battery, mv: [u16; 2]) -> [bool; 2] {
    let r = b.update(mv.map(Some), [false; 2], false);
    [has(&r, 0, CRITICAL), has(&r, 1, CRITICAL)]
}

#[test]
fn test_a_pack_is_critical_at_13_60_v_unless_it_is_surely_the_one_in_use() {
    assert_eq!((CRITICAL_MV, CRITICAL_IN_USE_MV, CLEARLY_ABOVE_MV), (13600, 13200, 600));
    assert_eq!(PROVISIONAL.points[0].0, CRITICAL_IN_USE_MV);
    // (this pack, the other, critical)
    for (mv, other, want) in [
        (13601, 14800, false), (13600, 14800, true), (13600, 13600, true), (13600, 13001, true), (13600, 13000, false),
        (13201, 12601, false), (13201, 12602, true), (13200, 12600, true), (13400, 0, false), (13201, 0, false), (13200, 0, true),
        (13400, 1999, false), (13400, 2000, false),
    ] {
        for bay in 0..2 {
            let mut r = [Some(other); 2];
            r[bay] = Some(mv);
            let got = settle(&mut Battery::new(&PROVISIONAL), r, [false; 2], false);
            assert_eq!(has(&got, bay, CRITICAL), want, "bay {bay} at {mv}, the other at {other}");
        }
    }
    // The other bay could not be read: that is not "alone".
    let r = settle(&mut Battery::new(&PROVISIONAL), [Some(13400), None], [true, false], false);
    assert!(has(&r, 0, CRITICAL));
    // But an empty bay with a reading lost now and then is empty, from the start and later.
    let mut b = Battery::new(&PROVISIONAL);
    for k in 0..5_000 {
        let r = b.update([Some(13400), if k % 100 == 0 { None } else { Some(0) }], [true, false], false);
        assert!(!has(&r, 0, CRITICAL), "{k}");
    }
    // A measured table does not lift it: the hub's stop is in volts, whatever charge is left.
    static HIGH: ChargeTable = ChargeTable { points: &[(12000, 0), (13000, 50), (16000, 100)], provisional: false };
    let r = settle(&mut Battery::new(&HIGH), [Some(13600), Some(14800)], [false, true], false);
    assert!(r.charge_pct[0] > 50 && has(&r, 0, CRITICAL) && !has(&r, 1, CRITICAL));
}

#[test]
fn test_critical_comes_at_once_and_goes_after_ten_seconds() {
    assert_eq!((SETTLE_UPDATES, BACK_UPDATES), (300, 10_000));
    let mut b = Battery::new(&PROVISIONAL);
    settle(&mut b, [Some(13660), Some(14800)], [false, true], false);
    assert_eq!(both(&mut b, [13660, 14800]), [false, false]);
    assert_eq!(both(&mut b, [13600, 14800]), [true, false], "at the first reading");
    // Not at 13.699 V however long, and a dip starts the ten seconds again.
    for _ in 0..3 * BACK_UPDATES as u32 {
        assert!(both(&mut b, [13699, 14800])[0]);
    }
    for _ in 1..BACK_UPDATES {
        assert!(both(&mut b, [13700, 14800])[0]);
    }
    assert!(both(&mut b, [13699, 14800])[0]);
    for _ in 1..BACK_UPDATES {
        assert!(both(&mut b, [13700, 14800])[0]);
    }
    assert_eq!(both(&mut b, [13700, 14800]), [false, false]);
    // "Critical" never stands without "low".
    let mut b = Battery::new(&PROVISIONAL);
    settle(&mut b, [Some(13560), Some(14800)], [false, true], false);
    let r = settle(&mut b, [Some(14400), Some(14800)], [false, true], false);
    assert!(has(&r, 0, CRITICAL) && has(&r, 0, LOW));
}

#[test]
fn test_low_comes_before_critical_by_two_fifths_of_a_volt() {
    for other in [0u16, 12800, 13400, 14800, 16800] {
        let mut b = Battery::new(&PROVISIONAL);
        settle(&mut b, [Some(14600), Some(other)], [true, false], false);
        let (mut low, mut critical) = (0, 0);
        for mv in (13000..=14600).rev() {
            let r = b.update([Some(mv), Some(other)], [true, false], false);
            low = low.max(if has(&r, 0, LOW) { mv } else { 0 });
            critical = critical.max(if has(&r, 0, CRITICAL) { mv } else { 0 });
        }
        assert_eq!(low, 14000);
        assert!(low - critical >= 400, "the other at {other}: low at {low}, critical at {critical}");
    }
}

#[test]
fn test_readings_that_jitter_change_critical_once_at_most() {
    // (this pack's middle, the other's, the noise's half width): round 0.60 V between them, round 13.60 V, round both.
    for (mv, other, half) in [(13400, 12800, 40u32), (13400, 12760, 60), (13600, 14800, 60), (13650, 14800, 80), (13600, 13000, 60), (13200, 12400, 60)] {
        for seed in [1, 0x2545_F491, 0xDEAD_BEEF] {
            let mut b = Battery::new(&PROVISIONAL);
            settle(&mut b, [Some(13800), Some(other)], [true, false], false);
            let (mut noise, mut last, mut changes) = (Noise(seed), false, 0);
            for _ in 0..60_000 {
                let read = [mv, other].map(|v| (v as i32 + noise.pm(half)) as u16);
                let now = both(&mut b, read)[0];
                changes += (now != last) as u32;
                last = now;
            }
            assert_eq!((changes, last), (1, true), "{mv} beside {other}, +-{half}");
        }
    }
}

/// Bay readings as the hub's filter gives them, a millisecond a step: 15 ms (153 kohm and 100 nF, `sheet_power.py`)
/// towards `to`, for `ms`; which of the bays was ever critical on the way.
fn drift(b: &mut Battery, v: &mut [f64; 2], to: [f64; 2], ms: u32) -> [bool; 2] {
    let mut ever = [false; 2];
    for _ in 0..ms {
        for k in 0..2 {
            v[k] += (to[k] - v[k]) * (1.0 - (-1.0f64 / 15.0).exp());
        }
        let now = both(b, v.map(|x| x as u16));
        ever = [ever[0] || now[0], ever[1] || now[1]];
    }
    ever
}

#[test]
fn test_packs_that_change_roles() {
    // A pack seated or pulled passes every voltage on its way: neither says "critical", nor does the other.
    let (mut b, mut v) = (Battery::new(&PROVISIONAL), [0.0, 14000.0]);
    drift(&mut b, &mut v, [0.0, 14000.0], 2_000);
    for full in [16800.0, 14400.0, 13800.0] {
        assert_eq!(drift(&mut b, &mut v, [full, 14000.0], 2_000), [false; 2], "seated at {full}");
        assert_eq!(drift(&mut b, &mut v, [0.0, 14000.0], 2_000), [false; 2], "pulled from {full}");
    }

    // A alone and in use at 13.40 V: no warning. A fresh pack goes in: A rests now, and is critical.
    let (mut b, mut v) = (Battery::new(&PROVISIONAL), [13400.0, 0.0]);
    assert_eq!(drift(&mut b, &mut v, [13400.0, 0.0], 2_000), [false; 2]);
    // A contact that touches for a tenth of a second changes nothing.
    assert_eq!(drift(&mut b, &mut v, [13400.0, 16600.0], 100), [false; 2]);
    assert_eq!(drift(&mut b, &mut v, [13400.0, 0.0], 2_000), [false; 2]);
    assert_eq!(drift(&mut b, &mut v, [13440.0, 16600.0], 2_000), [true, false]);
    // The fresh pack pulled: A is alone, and the warning that stood still stands, for as long as it reads so.
    for _ in 0..30 {
        assert!(both(&mut b, v.map(|x| x as u16))[0]);
        drift(&mut b, &mut v, [13400.0, 0.0], 1_000);
    }
    assert_eq!(both(&mut b, v.map(|x| x as u16)), [true, false]);

    // The pack in use is pulled, and B falls to 13.70 V under the load: once A is gone B is alone, so 13.40 V is no warning.
    let (mut b, mut v) = (Battery::new(&PROVISIONAL), [15000.0, 14400.0]);
    assert_eq!(drift(&mut b, &mut v, [15000.0, 14400.0], 2_000), [false; 2]);
    assert_eq!(drift(&mut b, &mut v, [0.0, 13700.0], 1_000), [false; 2]);
    assert_eq!(drift(&mut b, &mut v, [0.0, 13400.0], 5_000), [false; 2]);
    assert_eq!(drift(&mut b, &mut v, [0.0, 13180.0], 5_000), [false, true]);
    // One that falls under 13.60 V before A is known to be gone is critical: A might still be there.
    let (mut b, mut v) = (Battery::new(&PROVISIONAL), [15000.0, 13900.0]);
    assert_eq!(drift(&mut b, &mut v, [15000.0, 13900.0], 2_000), [false; 2]);
    assert_eq!(drift(&mut b, &mut v, [0.0, 13400.0], 2_000), [false, true]);

    // One pack passes the other, slowly, down and up: each warns once.
    let mut b = Battery::new(&PROVISIONAL);
    settle(&mut b, [Some(14600), Some(13640)], [true, false], false);
    let (mut last, mut changes) = ([false; 2], [0; 2]);
    for a in (12600..=14600).rev().chain(12600..=13680) {
        for _ in 0..20 {
            let now = both(&mut b, [a, 13640]);
            changes = [0, 1].map(|k| changes[k] + (now[k] != last[k]) as u32);
            last = now;
        }
    }
    assert_eq!((changes, last), ([1, 0], [true, false]));
}

/// What a gap holds: no reading, nothing at the pin, a reading just too low.
const GAPS: [Option<u16>; 3] = [None, Some(0), Some(1_999)];
/// How long gaps are, in readings: up to one short of a pack that is gone.
const LONG: [u16; 7] = [1, 2, 10, 50, 150, 300, GONE_UPDATES - 1];

/// `ms` of bays A and B, bay `at` with gaps; the reading at which each bay was first critical, and how often its flag, and
/// its presence, changed.
fn with_gaps(b: &mut Battery, mv: [u16; 2], at: usize, ms: u32, mut gap: impl FnMut(u32) -> Option<Option<u16>>) -> [(Option<u32>, u32); 2] {
    let mut out = [(None, 0); 2];
    let mut last = [None; 2];
    for k in 0..ms {
        let mut read = mv.map(Some);
        if let Some(g) = gap(k) {
            read[at] = g;
        }
        let r = b.update(read, [false; 2], false);
        for bay in 0..2 {
            let now = (has(&r, bay, PRESENT), has(&r, bay, CRITICAL));
            if now.1 && out[bay].0.is_none() {
                out[bay].0 = Some(k);
            }
            out[bay].1 += last[bay].is_some_and(|l| l != now) as u32;
            last[bay] = Some(now);
        }
    }
    out
}

#[test]
fn test_gaps_at_any_spacing_hide_no_critical_pack() {
    assert_eq!(GONE_UPDATES, 500);
    for bay in 0..2 {
        // The pack that waits at 13.40 V, or its neighbor, reads with gaps from the first moment on.
        let mut mv = [14800; 2];
        mv[bay] = 13400;
        for at in 0..2 {
            for long in LONG {
                for apart in (1..=120).chain((121..700).step_by(7)).chain([999, 1_500]) {
                    let what = GAPS[(apart as usize + long as usize) % 3];
                    let mut b = Battery::new(&PROVISIONAL);
                    let every = (apart + long) as u32;
                    let out = with_gaps(&mut b, mv, at, 4_000, |k| (k % every >= apart as u32).then_some(what));
                    let first = out[bay].0.unwrap_or(u32::MAX);
                    assert!(first <= 1_000 + every, "bay {bay}, gaps of {long} in bay {at} after {apart}: {first}");
                    // Once it stands it stands; its neighbor is never critical, and neither pack ever seems to be gone.
                    assert_eq!((out[bay].1, out[1 - bay]), (1, (None, 0)), "bay {bay}, gaps of {long} in bay {at} after {apart}");
                }
            }
        }
    }
}

#[test]
fn test_random_gaps_hide_no_critical_pack() {
    for seed in 1..=60u32 {
        let mut noise = Noise(seed.wrapping_mul(0x9E37_79B9));
        let mut left = [0i32; 2];
        let (longest, apart) = (1 + noise.next() % (GONE_UPDATES as u32 - 1), 1 + noise.next() % 600);
        let mut b = Battery::new(&PROVISIONAL);
        let (mut first, mut last, mut changes) = (None, false, 0);
        for k in 0..20_000u32 {
            // Both bays at once, each with gaps of its own: at least one good reading between two.
            let read = [13400, 14800].map(|v| Some((v + noise.pm(30)) as u16));
            let read = [0, 1].map(|bay| {
                left[bay] -= 1;
                if left[bay] < -1 && noise.next() % apart == 0 {
                    left[bay] = 1 + (noise.next() % longest) as i32;
                }
                if left[bay] > 0 { GAPS[noise.next() as usize % 3] } else { read[bay] }
            });
            let r = b.update(read, [false; 2], false);
            let now = has(&r, 0, CRITICAL);
            assert!(!has(&r, 1, CRITICAL));
            if now && first.is_none() {
                first = Some(k);
            }
            changes += (now != last) as u32;
            last = now;
        }
        assert!(first.is_some_and(|k| k <= 1_000 + 2 * longest) && changes == 1, "seed {seed}: {first:?}, {changes}");
    }
}

#[test]
fn test_gaps_leave_the_ten_seconds_running() {
    let mut b = Battery::new(&PROVISIONAL);
    settle(&mut b, [Some(13400), Some(14800)], [false; 2], false);
    // A reading lost every 0.1 s: neither good nor bad, so "critical" goes after ten seconds of good ones.
    let gone = (0..20_000u32).find(|k| !has(&b.update([if k % 100 == 50 { None } else { Some(13800) }, Some(14800)], [false; 2], false), 0, CRITICAL));
    assert!(gone.is_some_and(|k| (10_000..10_600).contains(&k)), "{gone:?}");
}

#[test]
fn test_a_real_pull_and_a_real_swap_are_recognized() {
    for gap in GAPS {
        let mut b = Battery::new(&PROVISIONAL);
        let r = settle(&mut b, [Some(13400), Some(14800)], [false; 2], false);
        assert!(has(&r, 0, CRITICAL));
        // Pulled: it stands as it was until it has been missing for half a second, then nothing of it is left.
        for k in 1..=GONE_UPDATES {
            let r = b.update([gap, Some(14800)], [false; 2], false);
            assert_eq!((has(&r, 0, PRESENT), has(&r, 0, CRITICAL), r.bay_mv[0]), if k < GONE_UPDATES { (true, true, 13400) } else { (false, false, 0) }, "{k}");
        }
        // The next pack is judged on its own voltage alone.
        for _ in 0..2_000 {
            assert_eq!(both(&mut b, [13900, 14800]), [false; 2]);
        }
    }

    // The neighbor is pulled: 13.40 V is critical while it may still be there, and is not once it has gone.
    for (fall, want) in [(GONE_UPDATES - 1, true), (GONE_UPDATES, false)] {
        let mut b = Battery::new(&PROVISIONAL);
        settle(&mut b, [Some(13640), Some(14800)], [false; 2], false);
        for _ in 1..fall {
            b.update([Some(13640), Some(0)], [false; 2], false);
        }
        let mut ever = false;
        for k in 0..3_000 {
            ever |= has(&b.update([Some(if k < 1 { 13540 } else { 13400 }), Some(0)], [false; 2], false), 0, CRITICAL);
        }
        assert_eq!(ever, want, "{fall}");
    }

    // And while the neighbor is missing, a pack is still held against where that last stood: under 0.60 V above it is not surely in use.
    let mut b = Battery::new(&PROVISIONAL);
    settle(&mut b, [Some(13800), Some(12900)], [false; 2], false);
    for (mv, want) in [(13800, false), (13640, false), (13500, false), (13499, true)] {
        assert_eq!(has(&b.update([Some(mv), None], [false; 2], false), 0, CRITICAL), want, "{mv}");
    }

    // A swap by hand, through the sense filter, from 0.1 s to 3 s: the fresh pack is never called critical for good.
    for away in [100, 300, 460, 500, 700, 1_000, 3_000] {
        let (mut b, mut v) = (Battery::new(&PROVISIONAL), [13800.0, 14800.0]);
        assert_eq!(drift(&mut b, &mut v, [13800.0, 14800.0], 2_000), [false; 2]);
        assert_eq!(drift(&mut b, &mut v, [0.0, 14800.0], away), [false; 2]);
        assert_eq!(drift(&mut b, &mut v, [16600.0, 14800.0], 2_000), [false; 2], "away for {away} ms");
        assert_eq!(b.update([Some(16600), Some(14800)], [false; 2], false).bay_mv, [16600, 14800]);
    }
}

#[test]
fn test_a_reading_that_never_comes_to_rest_is_judged_all_the_same() {
    let mut b = Battery::new(&PROVISIONAL);
    let mut ever = false;
    for k in 0..2_000 {
        ever |= both(&mut b, [if k % 2 == 0 { 12600 } else { 13000 }, 14800])[0];
    }
    assert!(ever);
}

#[test]
fn test_tables_are_judged() {
    assert!(FIXTURE.is_valid());
    let bad: [&ChargeTable; 8] = [
        &ChargeTable { points: &[(12000, 0)], provisional: false },
        &ChargeTable { points: &[(12000, 0), (12000, 50)], provisional: false },
        &ChargeTable { points: &[(14000, 0), (12000, 50)], provisional: false },
        &ChargeTable { points: &[(12000, 50), (14000, 40)], provisional: false },
        &ChargeTable { points: &[(12000, 0), (14000, 101)], provisional: false },
        // A provisional table is the 5 % and the 15 % voltages, in that order, nothing else.
        &ChargeTable { points: &[(13200, 5), (14000, 15), (14800, 50)], provisional: true },
        &ChargeTable { points: &[(14000, 5), (13200, 15)], provisional: true },
        // A warning voltage below 2.0 V could never be reached by a present pack.
        &ChargeTable { points: &[(1999, 5), (14000, 15)], provisional: true },
    ];
    for t in bad {
        assert!(!t.is_valid(), "{:?}", t.points);
    }
    assert!(!ChargeTable { points: &[(13200, 5), (14000, 16)], provisional: true }.is_valid());
    assert!(ChargeTable { points: &[(12000, 0), (14000, 0), (16000, 100)], provisional: false }.is_valid());
}

#[test]
#[should_panic(expected = "charge table")]
fn test_a_bad_table_refuses_to_start() {
    static BAD: ChargeTable = ChargeTable { points: &[(14000, 0), (12000, 50)], provisional: false };
    let _ = Battery::new(&BAD);
}
