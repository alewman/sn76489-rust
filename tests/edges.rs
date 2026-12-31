// SPDX-License-Identifier: MIT
//! What sn76489-python's suite asks beyond this crate's pin (78ec1bf): the tests its main took
//! in December 2026 after one-token faults of its core got past the others. Same names, and
//! every value is the Python test's.
//! The last test is this crate's own.

mod common;

use common::{solo, write_tone, write_volume, ALL};
use sn76489::{
    GAME_GEAR_PSG, SEGA_VDP_PSG, SN76489, SN76489AN, STATE_VERSION, TMS9919, YM7101_PSG,
};

/// `test_community.py`, the last row of `test_maxims_table_of_tone0_after_each_byte`: the
/// table's own first row has a 0 in bit 0 already, so it cannot show that bit replaced
/// (spec 3.2).
#[test]
fn test_maxims_table_of_tone0_after_each_byte_with_every_bit_set_before() {
    let mut psg = SN76489::new(SEGA_VDP_PSG);
    psg.write(0b1000_1111);
    psg.write(0b0011_1111);
    assert_eq!(psg.tone[0], 0b11_1111_1111);
    psg.write(0b1000_0000);
    assert_eq!(psg.tone[0], 0b11_1111_0000);
}

/// S4 main-4: "1" enables, and the same four channels are on each side, so at $FF (the
/// power-on state, main-2) left and right are one signal. The other parts have no such
/// register: both sides carry every channel (spec 9.4, a choice).
#[test]
fn test_with_every_stereo_bit_set_both_sides_are_the_same() {
    for variant in ALL {
        let mut psg = SN76489::with_silent_start(variant, true);
        for channel in 0..3 {
            write_tone(&mut psg, channel, 3 + 2 * channel);
        }
        psg.write(0xE7);
        for channel in 0..4 {
            write_volume(&mut psg, channel, 1 + 3 * channel); // four levels, none of them full
        }
        psg.run(psg.variant.clocks_per_tick * 2000);
        let samples = psg.take_samples();
        let mut lefts: Vec<f64> = samples.iter().map(|pair| pair.0).collect();
        lefts.sort_by(f64::total_cmp);
        lefts.dedup();
        assert_eq!(lefts.len(), 16); // each channel seen on and off
        assert!(samples.iter().all(|pair| pair.1 == pair.0));
    }
}

/// Tier 3 (S6, spec 6.1.2): the noise counter's output toggles, and the register shifts on
/// each rising edge. Where the divider stands at power-on is the CHOICE of spec 10.6; that a
/// shift is a rise and never a fall is the source's.
#[test]
fn test_the_fixed_rates_shift_when_the_dividers_output_rises() {
    for variant in ALL {
        for rate in 0..3u32 {
            let mut psg = solo(variant, 3);
            psg.write(0xE0 | rate);
            let mut shifts = 0;
            for _ in 0..(0x20 << (rate + 2)) {
                // four shift periods of 32, 64 or 128 ticks
                let before = (psg.lfsr, psg.noise_input);
                psg.run(psg.variant.clocks_per_tick);
                let shifted = psg.lfsr != before.0;
                assert_eq!(shifted, (before.1, psg.noise_input) == (0, 1));
                shifts += u32::from(shifted);
            }
            assert_eq!(shifts, 4);
        }
    }
}

/// docs/api.md there, "Save states". Python also finds it in the state; here the state is a
/// record without it.
#[test]
fn test_the_state_version_is_the_one_api_md_prints() {
    assert_eq!(STATE_VERSION, 1);
}

/// docs/api.md there: a loaded chip has made no levels.
#[test]
fn test_loading_drops_the_levels_not_yet_taken() {
    let mut psg = SN76489::new(SN76489AN);
    let saved = psg.save_state();
    psg.run(160);
    assert_eq!(psg.samples.len(), 10);
    psg.load_state(&saved).unwrap();
    assert!(psg.take_samples().is_empty());
}

/// spec 5.1: each generator counts its own counter and toggles when that one is at zero. A
/// chip that runs never shows a zero beside counters still counting; a state can.
#[test]
fn test_a_loaded_counter_at_zero_falls_due_alone() {
    for channel in 0..3 {
        let mut psg = SN76489::new(SEGA_VDP_PSG);
        let mut saved = psg.save_state();
        saved.tone = [9, 9, 9];
        saved.counters = [5, 5, 5];
        saved.counters[channel] = 0;
        psg.load_state(&saved).unwrap();
        psg.run(16);
        let mut after = [4, 4, 4];
        after[channel] = 9;
        assert_eq!(psg.counters, after);
        assert_eq!(
            psg.outputs,
            std::array::from_fn(|tone| u32::from(tone != channel))
        );
    }
}

/// Python's `reset` is where its fields are made, so a field left out of it cannot go unseen
/// there; here the constructor has filled every field with 0 before `reset` runs, and only a
/// chip that has been used shows it. The values are those of `test_provisional.py`
/// (`test_the_starting_state_no_source_describes`, `test_the_first_tone_value_is_latched_at_power_on`)
/// and `test_manuals.py` (`test_the_stereo_register_is_all_ones_after_power_on`).
#[test]
fn a_used_chip_is_reset_to_the_starting_state() {
    for variant in [SN76489AN, SEGA_VDP_PSG, GAME_GEAR_PSG, YM7101_PSG, TMS9919] {
        let mut psg = SN76489::new(variant);
        for channel in 0..3 {
            write_tone(&mut psg, channel, 0x155 + channel);
            write_volume(&mut psg, channel, 4 + channel);
        }
        psg.write_stereo(0x5A);
        assert_eq!(psg.write_test(0x0E00).is_ok(), variant.test_override);
        psg.write(0xE5);
        while psg.noise_input == 0 || psg.outputs == [1, 1, 1] {
            psg.run(variant.clocks_per_tick);
        }
        psg.run(variant.clocks_per_tick + 1);
        write_volume(&mut psg, 3, 7);
        // Everything has moved, so everything has to be put back.
        assert!(psg.noise == 5 && psg.latched == 7 && psg.clock_remainder == 1);
        assert!(psg.noise_counter != 0 && psg.noise_input == 1 && !psg.counters.contains(&0));
        psg.reset(false);
        assert_eq!((psg.tone, psg.noise), ([0, 0, 0], 0));
        assert_eq!(psg.volume, [variant.power_on_attenuation; 4]);
        assert_eq!((psg.stereo, psg.latched), (0xFF, 0));
        assert_eq!((psg.counters, psg.outputs), ([0, 0, 0], [1, 1, 1]));
        assert_eq!((psg.noise_counter, psg.noise_input), (0, 0));
        assert_eq!(psg.lfsr, 1 << (variant.lfsr_bits - 1));
        assert_eq!((psg.clock_remainder, psg.test), (0, 0));
        assert!(psg.samples.is_empty());
    }
}
