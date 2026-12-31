<!-- SPDX-License-Identifier: MIT -->
# Where the expected values of `tests/clock_by_clock.rs` come from

The model in that test is written from sn76489-python's `docs/spec.md`; the numbers below are
its sections, its unknowns (U) and its contradictions (C). None of the documents behind the
specification was opened for this test. Where the last column says choice or provisional, the
test holds this family's answer, not the chip's.

| Rule | Section | Standing |
| --- | --- | --- |
| Latch and data bytes; which bits of a tone value each replaces; noise's bit 3 and data's bit 6 ignored | 3.1 to 3.5 | documented by the makers |
| A data byte reaches attenuation and noise | 3.6 | documented (community) for Sega's part; provisional on TI's (U8) |
| A write counts from the next tick, at any clock of this one | 3.9 | choice (U9) |
| 16 clocks a tick; 2 on the TMS9919 | 4.1, 16.2 | documented; by arithmetic on two of TI's statements |
| An output turns over every n ticks; a new value waits for the reload | 5.1, 5.2, 5.4 | documented; the wait is a choice (U11) |
| Tone value 1 turns every tick | 5.5 | documented, measured; sources disagree (C1) |
| Tone value 0: as 1 on Sega's parts, 1,024 on TI's | 5.6, 5.7 | provisional: ONLY EMULATORS and an inference (U1, U2) |
| Noise shifts every 32, 64, 128 ticks, or once a cycle of tone 2 | 6.1 | documented; which edge is a choice (U6) |
| A new rate waits for the divider; the divider stands still at rate 3 | 15 | choice |
| 15 stages, taps 0 and 1 on TI's part | 6.2.1, 6.2.3 | measured |
| 16 stages, taps 0 and 3 on Sega's | 6.2.1, 6.2.4 | documented; the taps by the community only (U3) |
| Any write of the noise register restarts the sequence; its output is 0 at once | 6.4 | documented; the output until the first shift is a choice (U7) |
| 2 dB a step, 15 is off, the channels add | 7.1, 7.5 | documented; a nominal curve (U4) |
| The stereo register's bits, all 1 at power-on | 9.1, 9.2 | documented |
| No stereo register on the other parts | 9.4 | choice |
| Power-on: silent on Sega's parts, loud on TI's; tone 0 latched; outputs high, falling at the first tick | 10, 15 | provisional and choices (U10, U12 to U14) |
| The Mega Drive's test bits: four times one channel's level, the generators running on | 11, 15 | provisional (U15) |
| A saved state goes on in a chip that has played something else | none | this repository's own promise |

READY's time (3.8, 16.4) is a number the board reads; the core does nothing with it and the test
does not look at it.
