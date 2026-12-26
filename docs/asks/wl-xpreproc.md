# What wl-xmultitap needs of wl-xpreproc

The hub's nine channels (format v1.2: the eight of v1.1 and channel 8, the lever's position,
design §5.6) reach the recording NI as analog voltages from wl-sync's board, and the
hub's identity and delays reach the session record through wl-xcon. Nothing here changes
wl-xpreproc. Written 2026-12-19, at the build plan's Task 1; the lever's position added at Task 5b,
the same day.

## The work (design §14)

1. **Read ≤ −4.90 V as "not measured", per channel and per sample, the lever's position included.** Real samples are clamped at
   −4.75 V, so nothing measured reads that low (design §8.3).
2. **Apply the ambient light's log scale** (design §5.5): V = 0.5 V × (log10(lux) + 4), so
   lux = 10^(V / 0.5 V − 4); 0 V means 10⁻⁴ lux or below the sensor's floor.
3. **Take the per-unit delays from the session record:** the tick-to-sample delay (`0xFFFF` = not yet
   measured, never a delay) and the mic FIR group delay, both from the hub's slow word.
4. **Optionally, check each photodiode waveform against its edges** over the whole session: a clear
   step above the threshold in force with no edge nearby is a dead edge line (design §5.4).
   **Leave out** (2026-12-26) every stretch where sub-slot 11 or 12 is `0x8000`, or the waveform is not measured, and the 20 ms before it: the edges are unknown there. The word's bits read as "threshold 0,
   default", which it is not.
5. **−14 V lost alone is not noticed (XH-165).** The hub's −14 V converter can fail with +14 V good, and no sample is marked. Negative joystick voltages then likely read near 0 V, a believable center, and both microphones are
   clipped or stuck. Worth a check over a whole session: a joystick that never goes negative, or a microphone whose samples have only one sign.
