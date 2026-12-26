//! The two NP-F bays: each pack's voltage, its charge, and the "low" and "critical" warnings
//! (design §9; the plan's Calls 6 and 10). The report fills slow-word sub-slots 6-9.
//!
//! - **Absent:** a bay with no reading, or one below 2.0 V, for half a second ([`GONE_UPDATES`]) is absent: 0 mV, charge
//!   `0xFF`, and none of its bits set, whatever its supplying line says (§9: "a pack the hub cannot read is reported
//!   absent"). Until then the pack is taken as still there: its last voltage and its flags stand, for its neighbor's rule too.
//! - **Charge:** interpolated in a [`ChargeTable`] measured by bench discharge at the hub's load
//!   (test P2, the plan's Task 21). Until that table is committed the hub runs on [`PROVISIONAL`],
//!   and every charge reads `0xFF`, unknown (Call 10).
//! - **"Low", per bay,** sets at 15 % (§9's "near 15 %") and clears at 17 %, so a pack whose reading wanders across
//!   the threshold does not flap; on the provisional table at 7.00 V and 50 mV above it (Call 10).
//! - **"Critical", per bay,** is in volts, whatever the table: a pack that rests takes the whole load at once when the
//!   other is pulled, and near empty it then falls so far that the hub stops. So it sets at [`CRITICAL_MV`]. The hub
//!   cannot see which pack rests, only two voltages; a pack that is alone, or reads [`CLEARLY_ABOVE_MV`] above the other,
//!   is surely the one in use and sets at [`CRITICAL_IN_USE_MV`]. A measured table adds §9's "near 5 %".
//!   It comes at the first reading and goes only after [`BACK_UPDATES`] in a row at 6.85 V or more (and 7 %).
//! - **A bay in motion is not judged:** a pack seated or pulled passes every voltage on its way through the sense
//!   filter ([`SETTLE_UPDATES`]); its voltage and flags stay as they were, for a second at most.
//! - **A pulled pack forgets its flags:** the pack seated next is judged on its own voltage alone.
//!
//! No allocation and bounded work: one pass over the table per bay per update. Core 1 calls
//! [`Battery::update`] with its housekeeping readings (Task 8's `Housekeeping`).

/// Below this a bay reads absent (Call 10: "absent below 2.0 V").
pub const ABSENT_BELOW_MV: u16 = 2000;
/// A charge that is not known: the bay is absent, or no measured table is committed yet.
pub const UNKNOWN: u8 = 0xFF;

/// Sub-slot 8, per bay (Call 6): bay A in bits 0-3, bay B the same in bits 4-7; see [`bay_bit`].
pub const PRESENT: u16 = 1 << 0;
/// The ideal-diode OR is taking the load from this bay.
pub const SUPPLYING: u16 = 1 << 1;
/// The pack is at or below 15 % (or the provisional "low" voltage), until it clears.
pub const LOW: u16 = 1 << 2;
/// The pack is at or below its critical voltage, or 5 %, until it clears.
pub const CRITICAL: u16 = 1 << 3;
/// Sub-slot 8, bit 8: USB power is present (Call 6).
pub const USB: u16 = 1 << 8;

/// `flag` ([`PRESENT`], [`SUPPLYING`], [`LOW`] or [`CRITICAL`]) for bay `bay` (0 = A, 1 = B).
pub const fn bay_bit(bay: usize, flag: u16) -> u16 {
    flag << (4 * bay)
}

/// "Low" sets at this charge, % (§9).
pub const LOW_PCT: u8 = 15;
/// "Critical" sets at this charge on a measured table, % (§9), or before it at its voltage.
pub const CRITICAL_PCT: u8 = 5;
/// "Critical" for a pack that may be resting, mV: what one must hold to take the whole load at once with every part at its
/// worst, and the reading 3 % high (dividers 1.45 %, +3V3 1.5 %): 6.67 V with the add-on board, 6.55 V without. Calculated
/// (5.52 V + 6.54 W / 5.52 V x 0.808 ohm), and **only for the board of the repair of 2026-12-26** (branch `hub-repair`), whose wider battery
/// copper is 18 mohm at the most; with the 124 mohm before it, 6.79 V. The reserve is 0.13 V: 0.02 V is the chip's converter at 9 effective
/// bits, the rest for its offset, which no sheet gives, and for a pack of more than the 0.2 ohm assumed (0.1 ohm more takes 0.12 V).
/// Nothing tells the hub that the add-on board is there, so one figure serves for both.
pub const CRITICAL_MV: u16 = 6800;
/// "Critical" for a pack surely in use, mV: it carries the load already, and is read behind its fuse and resistor. The
/// builder's placeholder (XH-010).
pub const CRITICAL_IN_USE_MV: u16 = 6600;
/// A pack that reads this far above the other carries the load, and the other does not, mV [call]:
/// - **0.20 V, the dividers' error:** 1 Mohm over 390 kohm, 1 % each (`hardware/gen/sheet_power.py`), read 1.45 % high or
///   1.43 % low, so two equal packs read up to 2.9 % apart, 0.20 V at 6.8 V;
/// - **0.08 V, sharing:** a pack this far below already gives current: 0.985 A (6.50 W at 6.6 V) through 84.5 mohm
///   of the bay's copper and MOSFET, before that repair (0.05 V since);
/// - **0.02 V, reserve.** Tested at the dividers' extremes in `firmware/hub/tests/hub_fw.rs`.
pub const CLEARLY_ABOVE_MV: u16 = 300;
/// The time between two updates, ns: the counts below are in updates.
pub const UPDATE_NS: u64 = 1_000_000;
/// "Critical" goes after this many good readings in a row: ten seconds [call].
pub const BACK_UPDATES: u16 = 10_000;
/// A bay is judged after this many readings at rest: 0.3 s, ten times the sense filter's 28 ms (281 kohm, 100 nF).
pub const SETTLE_UPDATES: u16 = 300;
/// A pack is gone once its readings have been missing for this long, half a second [call]: a contact that bounces is back
/// within tens of milliseconds and one lost reading is one, and a hand needs longer to slide one pack off and the next one on. A
/// swap quicker than that keeps the old flags until the new pack has been judged. Less than [`RESTLESS_UPDATES`], so that
/// a quick swap is not judged on its way up.
pub const GONE_UPDATES: u16 = 500;
/// A reading this far from the last is a pack being seated or pulled, mV [call]: at 6.8 V a pulled one falls 0.24 V in a
/// millisecond, and the whole load's step, 0.6 V at most, moves it 0.02 V.
const MOVING_MV: u16 = 100;
/// A bay that has not come to rest for this long is judged as it is: a second [call].
const RESTLESS_UPDATES: u16 = 1_000;
const _: () = assert!(GONE_UPDATES + SETTLE_UPDATES < RESTLESS_UPDATES);

/// A flag clears this far past where it set: 2 percentage points, in 0.1 % (Call 10).
const CLEAR_PAST_X10: u16 = 20;
/// The same on the provisional table, which has no charge: 50 mV (Call 10).
const CLEAR_PAST_MV: u16 = 50;

/// A voltage-to-charge table for one pack type.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct ChargeTable {
    /// `(mV, %)`: measured, at least two points, voltages strictly rising, charge never falling
    /// and at most 100; between points the charge is interpolated, outside them it is the end
    /// point's. Provisional: exactly `[(critical mV, 5), (low mV, 15)]`, critical below low.
    pub points: &'static [(u16, u8)],
    /// The table holds only the two warning voltages, not a measured discharge: charge reads
    /// [`UNKNOWN`].
    pub provisional: bool,
}

impl ChargeTable {
    /// Whether the table has the shape its kind requires (see [`ChargeTable::points`]).
    pub const fn is_valid(&self) -> bool {
        let p = self.points;
        if self.provisional {
            return p.len() == 2
                && p[0].1 == CRITICAL_PCT
                && p[1].1 == LOW_PCT
                && p[0].0 >= ABSENT_BELOW_MV
                && p[0].0 < p[1].0;
        }
        if p.len() < 2 {
            return false;
        }
        let mut i = 0;
        while i < p.len() {
            if p[i].1 > 100 {
                return false;
            }
            if i > 0 && (p[i].0 <= p[i - 1].0 || p[i].1 < p[i - 1].1) {
                return false;
            }
            i += 1;
        }
        true
    }
}

/// The warnings until test P2's measured table replaces this one (Call 10; the plan's Task 21):
/// "critical" at 6.60 V for a pack in use ([`CRITICAL_MV`] is any other's) and "low" at 7.00 V per pack.
///
/// **UNVERIFIED.** These two voltages are the builder's placeholders, not read from any data
/// sheet. They assume an NP-F pack is two lithium-ion cells in series (7.2 V nominal, as sellers
/// list it) and put "low" at 3.50 V a cell and "critical" at 3.30 V a cell, the builder's guess at
/// where such cells sit late in a light-load discharge. Sony's own NP-F pages could not be read
/// (HTTP 403, 2026-12-19), so no maker's figure stands behind either voltage: the bench discharge at
/// the hub's own load (P2) is what replaces them.
pub const PROVISIONAL: ChargeTable = ChargeTable {
    points: &[(CRITICAL_IN_USE_MV, CRITICAL_PCT), (7000, LOW_PCT)],
    provisional: true,
};
const _: () = assert!(PROVISIONAL.is_valid());

/// Sub-slots 6-9 (Call 6).
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct BatteryReport {
    /// Bay A, bay B voltage, mV; 0 = absent (sub-slots 6, 7).
    pub bay_mv: [u16; 2],
    /// Bay A, bay B charge, %; [`UNKNOWN`] when absent or before a measured table (sub-slot 9).
    pub charge_pct: [u8; 2],
    /// Sub-slot 8: [`PRESENT`], [`SUPPLYING`], [`LOW`], [`CRITICAL`] per bay via [`bay_bit`], and
    /// [`USB`].
    pub bits: u16,
}

/// One bay between updates. A reading is "missing" when it was not made or is below [`ABSENT_BELOW_MV`].
#[derive(Clone, Copy, Debug)]
struct Bay {
    /// A pack is here: seen, and not missing for [`GONE_UPDATES`] since.
    here: bool,
    /// The last reading that was not missing, mV.
    last: u16,
    /// The last reading the pack was judged on, mV: what it stands at while it moves or is missing.
    judged_at: Option<u16>,
    /// Missing readings in a row, and those of them not made at all.
    missing: u16,
    unread: u16,
    /// Readings still to come at rest before the bay is judged.
    settling: u16,
    /// Updates since the bay was last at rest.
    restless: u16,
    /// Alone, or clearly the pack in use: critical at [`CRITICAL_IN_USE_MV`].
    in_use: bool,
    low: bool,
    critical: bool,
    /// Good readings in a row that would let "critical" go.
    well: u16,
}

impl Bay {
    const EMPTY: Bay = Bay {
        here: false,
        last: 0,
        judged_at: None,
        missing: 0,
        unread: 0,
        settling: 0,
        restless: 0,
        in_use: false,
        low: false,
        critical: false,
        well: 0,
    };

    /// Takes a reading; the voltage the bay may be judged on now, if any.
    fn take(&mut self, reading: Option<u16>) -> Option<u16> {
        self.unread = if reading.is_none() { self.unread.saturating_add(1) } else { 0 };
        let mv = reading.filter(|&mv| mv >= ABSENT_BELOW_MV);
        if !self.here && mv.is_none() {
            return None;
        }
        match mv {
            None => {
                self.missing += 1;
                if self.missing >= GONE_UPDATES {
                    *self = Bay { unread: self.unread, ..Bay::EMPTY };
                    return None;
                }
            }
            Some(mv) => {
                if !self.here || mv.abs_diff(self.last) > MOVING_MV {
                    self.settling = SETTLE_UPDATES;
                } else {
                    self.settling = self.settling.saturating_sub(1);
                }
                (self.here, self.last, self.missing) = (true, mv, 0);
            }
        }
        // The time runs through a gap, so readings that come and go are judged like any others.
        self.restless = if self.settling == 0 { 0 } else { self.restless.saturating_add(1) };
        let judged = mv.filter(|_| self.settling == 0 || self.restless > RESTLESS_UPDATES);
        self.judged_at = judged.or(self.judged_at);
        judged
    }
}

/// The two bays' state between updates: which flags are set, and for how long.
#[derive(Clone, Copy, Debug)]
pub struct Battery {
    table: &'static ChargeTable,
    bays: [Bay; 2],
}

impl Battery {
    /// A hub with both bays' flags clear, judging packs by `table`.
    ///
    /// # Panics
    /// If `table` is not valid ([`ChargeTable::is_valid`]): the hub refuses to start on a table
    /// it would misread, rather than report charges from it.
    pub const fn new(table: &'static ChargeTable) -> Self {
        assert!(table.is_valid(), "the charge table is not valid");
        Self { table, bays: [Bay::EMPTY; 2] }
    }

    /// One housekeeping reading, one every [`UPDATE_NS`]: each bay's voltage (`None` when it could not be read), whether
    /// the ideal-diode OR takes the load from it, and whether USB power is present.
    pub fn update(&mut self, bay_mv: [Option<u16>; 2], supplying: [bool; 2], usb: bool) -> BatteryReport {
        let mut r = BatteryReport {
            bay_mv: [0; 2],
            charge_pct: [UNKNOWN; 2],
            bits: if usb { USB } else { 0 },
        };
        let judged = [0, 1].map(|bay| self.bays[bay].take(bay_mv[bay]));
        for bay in 0..2 {
            let other = self.bays[1 - bay];
            let b = &mut self.bays[bay];
            if !b.here {
                continue;
            }
            // What the pack stands at: a pack being pulled keeps its last voltage until it is gone.
            let mv = judged[bay].or(b.judged_at).unwrap_or(b.last);
            b.in_use = match other.judged_at {
                Some(o) => mv >= o.saturating_add(CLEARLY_ABOVE_MV),
                // Another pack is being seated: not yet a reason to take the exception away.
                None if other.here => b.in_use,
                // Alone, unless the other bay has not been read for so long that a pack may be there.
                None => other.unread < GONE_UPDATES,
            };

            let t = self.table;
            // The level "low" is judged on, where it sets, and how far past it clears; "critical" by charge.
            let (level, low_at, past, spent, charged) = if t.provisional {
                (mv, t.points[1].0, CLEAR_PAST_MV, false, true)
            } else {
                r.charge_pct[bay] = charge(t.points, mv, 1) as u8;
                let x10 = charge(t.points, mv, 10) as u16;
                let at = CRITICAL_PCT as u16 * 10;
                (x10, LOW_PCT as u16 * 10, CLEAR_PAST_X10, x10 <= at, x10 >= at + CLEAR_PAST_X10)
            };
            if judged[bay].is_some() {
                if mv <= if b.in_use { CRITICAL_IN_USE_MV } else { CRITICAL_MV } || spent {
                    (b.critical, b.well) = (true, 0);
                } else if b.critical {
                    // It goes only above the higher threshold, so losing the other pack never ends it.
                    b.well = if mv >= CRITICAL_MV + CLEAR_PAST_MV && charged { b.well + 1 } else { 0 };
                    b.critical = b.well < BACK_UPDATES;
                }
                b.low = judge(b.low, level, low_at, past) || b.critical;
            }

            r.bay_mv[bay] = mv;
            let mut bits = PRESENT;
            if supplying[bay] {
                bits |= SUPPLYING;
            }
            if b.low {
                bits |= LOW;
            }
            if b.critical {
                bits |= CRITICAL;
            }
            r.bits |= bay_bit(bay, bits);
        }
        r
    }
}

/// A flag that was `was`: it sets at `level <= at` and, once set, holds until `level >= at + past`.
fn judge(was: bool, level: u16, at: u16, past: u16) -> bool {
    if was { level < at.saturating_add(past) } else { level <= at }
}

/// The charge at `mv` in units of `1 / scale` %, rounded half up, from a measured table's points.
fn charge(points: &[(u16, u8)], mv: u16, scale: u32) -> u32 {
    let (v_first, p_first) = points[0];
    if mv <= v_first {
        return p_first as u32 * scale;
    }
    for w in points.windows(2) {
        let ((v0, p0), (v1, p1)) = (w[0], w[1]);
        if mv <= v1 {
            let num = (mv - v0) as u32 * (p1 - p0) as u32 * scale;
            let den = (v1 - v0) as u32;
            return p0 as u32 * scale + (num + den / 2) / den;
        }
    }
    points[points.len() - 1].1 as u32 * scale
}
