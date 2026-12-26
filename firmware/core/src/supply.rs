//! Whether the ±14 V supply is there: the joystick, the tilt, the lever, the photodiodes' amplifiers, both mics and the
//! ADC hang on it (design §11; `docs/hardware/parts.md`, "The +-14 V converter's switch").
//!
//! Its switch turns off when a short lasts some milliseconds, and pulls its FAULT line low. The firmware has no way to start
//! it again and does not try; whether the line stays low until the hub loses its power is the switch's affair, and nothing
//! here counts on it. [`SupplyWatch`] says of each tick:
//!
//! - **Off** from the third low reading in a row on. Once the line was low for [`TRIP_READINGS`], or both phantom currents
//!   ended together ([`PhantomPair`], for a line that is broken), the supply **stays off for the hub until it is proven good**: for
//!   [`PROVEN_TICKS`] in a row the line high, the ADC converting (its BUSY) and a mic drawing its phantom current. A hub
//!   without a mic has no such proof, and measures again only after a restart.
//! - **Starting:** any such sign in the hub's first [`START_NS`] is a supply still coming up, not a trip.
//! - **Unsure:** a low reading or two, a glitch so far: void for that tick, no more.
//!
//! The signs do not come at once: in the milliseconds before, samples can be wrong and unmarked (design §11).
//!
//! Hot path: a few compares per tick; nothing allocates.

use crate::phantom::{ABSENT_BELOW, phantom_reason};

/// How long after the hub's start a sign that the supply is off means "not yet", not a trip [call]: the start-up check of
/// the ADC waits at most 550 ms for the same supply (`xmultitap_fw::selfcheck`), and this is the next round figure.
pub const START_NS: u64 = 600_000_000;
/// FAULT low in fewer readings in a row is a glitch: 13 µs at the ADC's 150,000 a second (ARITH) [call].
pub const GLITCH_READINGS: u8 = 3;
/// Low in so many in a row (1 ms) it is a trip, and a line that rises again proves nothing by itself [call].
pub const TRIP_READINGS: u8 = 150;
/// Ticks in a row (100 ms) with every sign good that prove the supply good again [call].
pub const PROVEN_TICKS: u16 = 5_000;
/// Two phantom currents that end within so many readings of each other (10 ms) ended together: no hand pulls two plugs
/// that fast [call].
pub const TOGETHER_UPDATES: u8 = 10;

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

/// The supply, over ticks.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct SupplyWatch {
    /// Low readings in a row, saturating.
    lows: u8,
    tripped: bool,
    /// Ticks in a row with every sign good, while tripped.
    good: u16,
}

impl SupplyWatch {
    pub const fn new() -> Self {
        SupplyWatch { lows: 0, tripped: false, good: 0 }
    }

    /// One tick, `now_ns` after the hub's start: the FAULT line's levels in time order (high = `true`), whether the ADC
    /// converted, the phantom currents (0.1 mA), and whether they ended together ([`PhantomPair::update`]).
    pub fn on_tick(&mut self, now_ns: u64, high: &[bool], converts: bool, phantom_100ua: [u8; 2], phantoms_gone: bool) -> Supply {
        let (mut low, mut off, mut trip) = (false, phantoms_gone, phantoms_gone);
        for &h in high {
            self.lows = if h { 0 } else { self.lows.saturating_add(1) };
            low |= !h;
            off |= self.lows >= GLITCH_READINGS;
            trip |= self.lows >= TRIP_READINGS;
        }
        if now_ns < START_NS {
            return if low || off { Supply::Starting } else { Supply::On };
        }
        self.tripped |= trip;
        if self.tripped {
            let draws = phantom_100ua.iter().any(|&i| phantom_reason(i as u16).is_none());
            self.good = if low || off || !converts || !draws { 0 } else { self.good + 1 };
            if self.good >= PROVEN_TICKS {
                (self.tripped, self.good) = (false, 0);
            }
        }
        match (self.tripped || off, low) {
            (true, _) => Supply::Off,
            (false, true) => Supply::Unsure,
            (false, false) => Supply::On,
        }
    }
}

/// Both mics' phantom currents, over core 1's housekeeping readings.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct PhantomPair {
    /// Readings since each last drew current, saturating; 255 at start: never seen to.
    since: [u8; 2],
    gone: bool,
}

impl PhantomPair {
    pub const fn new() -> Self {
        PhantomPair { since: [u8::MAX; 2], gone: false }
    }

    /// One reading of both, 0.1 mA (`None`: not made, which says nothing). `true` from the reading that finds both ended
    /// together until either mic draws again. Two mics that never drew say nothing.
    pub fn update(&mut self, ma: [Option<u8>; 2]) -> bool {
        if let [Some(a), Some(b)] = ma {
            let draws = [a, b].map(|c| c as u16 >= ABSENT_BELOW);
            for (since, d) in self.since.iter_mut().zip(draws) {
                *since = if d { 0 } else { since.saturating_add(1) };
            }
            if draws[0] || draws[1] {
                self.gone = false;
            } else if self.since.iter().all(|&s| s <= TOGETHER_UPDATES) {
                self.gone = true;
            }
        }
        self.gone
    }
}

impl Default for PhantomPair {
    fn default() -> Self {
        Self::new()
    }
}
