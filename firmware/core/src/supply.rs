//! Whether the ±14 V supply is there: the joystick, the tilt, the lever, the photodiodes' amplifiers (and so their edges),
//! both mics and the ADC hang on it (design §11; `docs/hardware/parts.md`, "The +-14 V converter's switch").
//!
//! Its switch turns off when a short lasts some milliseconds, and holds its FAULT line low until the hub's power is taken away: the
//! firmware has no way to start it again and does not try. The line also goes low without a trip (reverse current, a brown-out)
//! and comes back by itself, so it alone never marks for good. [`SupplyWatch`] says of each tick:
//!
//! **Signs that it is gone:** the FAULT line low in [`GLITCH_READINGS`] readings in a row; or two of mic 1's current, mic 2's
//! and the plugged lever ending within [`TOGETHER_NS`] of each other. The ADC's silence is one more, and `front` sees it (reason 4).
//!
//! **Proof that it works:** the ADC converts, and a mic draws its current ([`DRAWS_100UA`]) or a plugged lever's line is good with
//! its code in [`LEVER_CODES`]. Both come from +14 V; **nothing proves -14 V**, whose loss alone gives no sign either.
//!
//! From a sign on the supply is **off**, until either
//! - it was proven for [`PROVEN_TICKS`] in a row, whatever the line says: a line still low then is broken, and is not
//!   believed as long as the proof lasts; or
//! - for a hub with nothing to prove it by: the line was high and the ADC converted for [`UNPROVEN_TICKS`] in a row.
//!
//! In the hub's first [`START_NS`] a sign means **starting**: a supply still coming up, not a trip. One or two low readings are
//! a glitch so far, **unsure**: void for that tick, no more.
//!
//! The signs do not come at once: in the milliseconds before, samples can be wrong and unmarked (design §11).
//!
//! Hot path: a few compares per tick; nothing allocates.

use core::ops::RangeInclusive;

use crate::phantom::ABSENT_BELOW;

/// How long after the hub's start a sign that the supply is off means "not yet", not a trip [call]: the start-up check of
/// the ADC waits at most 550 ms for the same supply (`xmultitap_fw::selfcheck`), and this is the next round figure.
pub const START_NS: u64 = 600_000_000;
/// FAULT low in fewer readings in a row is a glitch: 13 µs at the ADC's 150,000 a second (ARITH) [call].
pub const GLITCH_READINGS: u8 = 3;
/// Two of the three that end so close to each other (10 ms) ended together [call].
pub const TOGETHER_NS: u64 = 10_000_000;
/// The proof's time, 600 ms [call]. It must outlast what the capacitors feed after a trip: +12V_PH's 40 µF, 20 % over, from
/// 12 V, give a mic 4.8 mA for 120 ms, and the least current that counts, 1.0 mA, for 576 ms (ARITH).
pub const PROVEN_TICKS: u16 = 30_000;
/// The time without proof, 5 s [call].
pub const UNPROVEN_TICKS: u32 = 250_000;
/// A line low in the last 100 ms of a proof is broken [call].
const BROKEN_WITHIN: u16 = 5_000;
/// A mic that draws this, 0.1 mA, is fed: 1.0 mA, under which none is plugged in (Call 14). More than a working mic draws, or
/// less, comes from the same supply.
pub const DRAWS_100UA: u16 = ABSENT_BELOW;
/// The lever's codes that a working sensor gives: 7 to 93 % of 5.000 V, as its line's window has them (design §5.6). An ADC
/// without its supply gives 0 or -1, if anything.
pub const LEVER_CODES: RangeInclusive<i16> = 2_294..=30_474;

/// What a tick's signs say of the supply.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Supply {
    On,
    /// FAULT low at least once and not yet for long: this tick's analog samples are not to be trusted, the next may be.
    Unsure,
    /// Not there yet: the hub has only just started.
    Starting,
    Off,
}

/// The lever, as far as it tells of the supply.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum LeverSign {
    /// No plug: it says nothing.
    Absent,
    /// Plugged in, its line good and its code among [`LEVER_CODES`].
    Works,
    /// Plugged in, and not so.
    Fails,
}

/// The supply, over ticks.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct SupplyWatch {
    /// Low readings in a row, saturating.
    lows: u8,
    /// Ticks since the last low reading, saturating.
    since_low: u16,
    /// When mic 1, mic 2 and the lever each last worked, ns.
    worked: [Option<u64>; 3],
    off: bool,
    /// The sign came in the hub's first moments.
    at_start: bool,
    /// While off: ticks in a row with proof, and with the line high and the ADC converting.
    proven: u16,
    quiet: u32,
    /// The line was low while the supply was proven good.
    broken: bool,
}

impl SupplyWatch {
    pub const fn new() -> Self {
        SupplyWatch { lows: 0, since_low: 0, worked: [None; 3], off: false, at_start: false, proven: 0, quiet: 0, broken: false }
    }

    /// One tick, `now_ns` after the hub's start: the FAULT line's levels in time order (high = `true`), whether the ADC
    /// converted, whether each mic draws current (`None`: not read, which says nothing), and the lever.
    pub fn on_tick(&mut self, now_ns: u64, high: &[bool], converts: bool, mics: [Option<bool>; 2], lever: LeverSign) -> Supply {
        let (mut low, mut line) = (false, false);
        for &h in high {
            self.lows = if h { 0 } else { self.lows.saturating_add(1) };
            low |= !h;
            line |= self.lows >= GLITCH_READINGS;
        }
        self.since_low = if low { 0 } else { self.since_low.saturating_add(1) };
        let proof = converts && (mics.contains(&Some(true)) || lever == LeverSign::Works);
        if !proof || self.since_low >= PROVEN_TICKS {
            self.broken = false;
        }
        let ended = self.ended_together(now_ns, mics, lever);
        if !self.off && ((line && !self.broken) || ended) {
            (self.off, self.at_start) = (true, now_ns < START_NS);
            (self.proven, self.quiet) = (0, 0);
        }
        if self.off {
            self.proven = if proof { self.proven + 1 } else { 0 };
            self.quiet = if converts && !low { self.quiet + 1 } else { 0 };
            if self.proven >= PROVEN_TICKS {
                (self.off, self.broken) = (false, self.since_low < BROKEN_WITHIN);
            } else if self.quiet >= UNPROVEN_TICKS {
                self.off = false;
            }
        }
        match (self.off, low && !self.broken) {
            (true, _) if now_ns < START_NS || (self.at_start && !line) => Supply::Starting,
            (true, _) => Supply::Off,
            (false, true) if now_ns < START_NS => Supply::Starting,
            (false, true) => Supply::Unsure,
            (false, false) => Supply::On,
        }
    }

    /// At least two of the three do not work and did until just now. A lever whose plug is out was pulled: the presence pin
    /// does not hang on this supply.
    fn ended_together(&mut self, now_ns: u64, mics: [Option<bool>; 2], lever: LeverSign) -> bool {
        let lever = match lever {
            LeverSign::Absent => {
                self.worked[2] = None;
                None
            }
            l => Some(l == LeverSign::Works),
        };
        let mut ended = 0;
        for (at, works) in self.worked.iter_mut().zip([mics[0], mics[1], lever]) {
            if works == Some(true) {
                *at = Some(now_ns);
            } else if works == Some(false) && at.is_some_and(|t| now_ns.saturating_sub(t) <= TOGETHER_NS) {
                ended += 1;
            }
        }
        ended >= 2
    }
}
