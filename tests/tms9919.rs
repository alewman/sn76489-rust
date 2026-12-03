// SPDX-License-Identifier: MIT
//! The TMS9919 (SN94624) of the TI-99/4A, against Texas Instruments' own documents.
//!
//! Spec section 16. The sources, both TI's (tier 2), in ti99-python's reference tree:
//!
//! - [CTD] "TI-99/4A Console and Peripheral Expansion System Technical Data", the
//!   schematic sheet with U511 (PDF page 67, read as a 300-dpi page image): the sound
//!   chip's CLK pin takes "3.5MHZ" through W104 or GROMCLK through W502, with the note
//!   "SN76489 USES 3.58 MHZ CLOCK SUPPLIED THRU W104 COAX / SN94624 USES 447 KHZ
//!   SUPPLIED THRU W502"; its READY pin joins the console's READY/HOLD line.
//! - [GPL] "GPL Programmer's Guide", appendix C, "Sound Generator Chip (SGC) Control
//!   Summary": "N = 111860 / f"; "The lowest frequency possible is 110 Hz and the
//!   highest is 55,938 Hz"; attenuation "A = attenuation/2", 1000 = 16 dB, 1111 = off.
//!
//! GROMCLK is the TMS9918A's master clock divided by 24: 10,738,635 / 24 = 447,443
//! (ti99-python docs/video-and-sound.md; [CTD] fig. A says "447 kHz"), and the
//! "3.58 MHz" is the same crystal divided by 3, 3,579,545.
//!
//! A transcription of sn76489-python's `tests/test_tms9919.py` at 7354593. The parametrized
//! test is a loop. `pytest.approx` is `approx` below, with pytest's rule for the tolerance
//! (an `abs` alone is the whole tolerance; otherwise the larger of `rel` times the expected
//! value, default 1e-6, and 1e-12). `SN94624 is TMS9919` (one object in Python) is equality
//! of the two `const` values here.

mod common;

use common::{changes, solo, write_tone, write_volume, Rng};
use sn76489::{SN76489, SN76489AN, SN94624, TMS9919};

const VDP_CRYSTAL: u64 = 10_738_635;
const GROMCLK: f64 = VDP_CRYSTAL as f64 / 24.0; // 447,443.125 Hz
const SN76489_CLOCK: u64 = VDP_CRYSTAL / 3; // 3,579,545 Hz

/// `actual == pytest.approx(expected, rel=..., abs=...)`.
fn approx(actual: f64, expected: f64, rel: Option<f64>, abs: Option<f64>) -> bool {
    let tolerance = match (rel, abs) {
        (None, Some(abs)) => abs,
        _ => f64::max(rel.unwrap_or(1e-6) * expected.abs(), abs.unwrap_or(1e-12)),
    };
    (actual - expected).abs() <= tolerance
}

#[test]
fn test_both_names_are_one_part() {
    // C10: TI's block diagram says TMS9919, its schematic and MAME say SN94624.
    assert_eq!(SN94624, TMS9919);
}

#[test]
fn test_a_tick_is_two_input_clocks() {
    let mut psg = SN76489::new(TMS9919);
    psg.run(1);
    assert!(psg.take_samples().is_empty());
    psg.run(1);
    assert_eq!(psg.take_samples().len(), 1);
    psg.run(447_443);
    assert_eq!(psg.take_samples().len(), 447_443 / 2);
}

/// Input clocks per full cycle of tone 0 at tone value `value`, measured.
fn tone_cycle_clocks(value: u32) -> u64 {
    let mut psg = solo(TMS9919, 0);
    write_tone(&mut psg, 0, value);
    let ticks = 2 * value as u64 * 6 + 4;
    psg.run(ticks * TMS9919.clocks_per_tick);
    let levels: Vec<f64> = psg.take_samples().into_iter().map(|pair| pair.0).collect();
    let edges = changes(&levels);
    let half_cycles: Vec<usize> = edges.windows(2).map(|w| w[1] - w[0]).collect();
    // A square wave: every half cycle the same length (after the first reload).
    let mut rest = half_cycles[1..].to_vec();
    rest.dedup();
    assert_eq!(rest.len(), 1, "{half_cycles:?}");
    2 * *half_cycles.last().unwrap() as u64 * TMS9919.clocks_per_tick
}

#[test]
fn test_the_gpl_guides_formula() {
    // [GPL] C-3: N = 111860 / f. With GROMCLK as the input clock the cycle is 4N
    // input clocks, f = 447,443 / 4N = 111,860.8 / N.
    for value in [1, 2, 3, 100, 254, 1017, 1023] {
        let cycle = tone_cycle_clocks(value);
        assert_eq!(cycle, 4 * value as u64);
        let f = GROMCLK / cycle as f64;
        assert!(
            approx(f * value as f64, 111_860.0, Some(1e-5), None),
            "{value}"
        );
    }
}

#[test]
fn test_the_gpl_guides_range() {
    // [GPL] C-4: "The lowest frequency possible is 110 Hz and the highest is
    // 55,938 Hz." The lowest is N = 1017 (TI BASIC's limit of 110 Hz; the 10-bit
    // register reaches 1023, 109.3 Hz); the highest, N = 2, comes to 55,930 Hz,
    // 0.015 % from the printed figure (TI's rounding, not a different divider: a
    // divide-by-16 would give 1/8 of it).
    assert!(approx(
        GROMCLK / tone_cycle_clocks(1017) as f64,
        110.0,
        None,
        Some(0.01)
    ));
    assert!(approx(
        GROMCLK / tone_cycle_clocks(2) as f64,
        55_938.0,
        Some(2e-4),
        None
    ));
}

#[test]
fn test_the_schematics_two_parts_are_interchangeable() {
    // [CTD] PDF page 67: the console takes either an SN76489 at 3.58 MHz (W104) or
    // an SN94624 at 447 kHz (W502); the same programs ran on both. Fed the same
    // writes at the same moments, the two produce the same output, level for level.
    let mut rng = Rng::new(9919);
    let mut ti_chip = SN76489::new(TMS9919);
    let mut discrete = SN76489::new(SN76489AN);
    for _ in 0..400 {
        let gromclk = rng.range(0, 400);
        ti_chip.run(gromclk);
        discrete.run(gromclk * 8); // 3,579,545 = 447,443.125 x 8
        let value = rng.range(0, 256) as u32;
        ti_chip.write(value);
        discrete.write(value);
    }
    ti_chip.run(20_000);
    discrete.run(160_000);
    assert_eq!(ti_chip.take_samples(), discrete.take_samples());
}

#[test]
fn test_ready_lasts_as_long_as_the_discrete_chips() {
    // The discrete chip holds READY about 32 input clocks (spec 3.8, TI's data
    // sheet). Interchangeable on one board, the SN94624 is taken to hold it for the
    // same time: 4 clocks of 447 kHz = 32 of 3.58 MHz = 8.94 us. PROVISIONAL (D14,
    // U16); MAME's SN94624 holds it 4 input clocks too (emulator tier).
    assert_eq!(TMS9919.ready_clocks * 8, SN76489AN.ready_clocks);
    assert!(approx(
        TMS9919.ready_clocks as f64 / GROMCLK,
        SN76489AN.ready_clocks as f64 / SN76489_CLOCK as f64,
        None,
        None
    ));
}

#[test]
fn test_attenuation_as_the_gpl_guide_prints_it() {
    // [GPL] C-3: "A = attenuation/2 (e.g. A=0000 = 0 db = highest volume; A=1000 =
    // 16 db = medium volume; A=1111 = 30 db = off)". 30 dB is the 2 dB step's
    // last value; the data sheet's Table 1 calls code 15 off (spec 7.2).
    for (attenuation, decibels) in [(0u32, 0i32), (8, 16)] {
        let mut psg = SN76489::with_silent_start(TMS9919, true);
        write_tone(&mut psg, 0, 1);
        write_volume(&mut psg, 0, attenuation);
        psg.run(8);
        let top = psg
            .take_samples()
            .into_iter()
            .map(|pair| pair.0)
            .fold(f64::NEG_INFINITY, f64::max);
        assert!(
            approx(top, 10f64.powf(-decibels as f64 / 20.0), None, None),
            "{attenuation}"
        );
    }
    let mut psg = solo(TMS9919, 0);
    write_volume(&mut psg, 0, 15);
    psg.run(2_000);
    let samples = psg.take_samples();
    assert!(!samples.is_empty() && samples.iter().all(|pair| pair.0 == 0.0));
}
