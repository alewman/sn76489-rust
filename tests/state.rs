// SPDX-License-Identifier: MIT
//! Save states (sn76489-python's docs/api.md, "Save states"): a chip saved part way through
//! a run and loaded into a fresh chip of the same part continues exactly as the chip that was
//! never interrupted, level for level; the loaded chip saves the same value again; a state of
//! another part is refused before anything changes.
//!
//! Every field of the reference's `SN76489.STATE` is a seeded fault in
//! scripts/seeded_faults.py (left out of `load_state`); these tests catch each one.
//!
//! A transcription of sn76489-python's `tests/test_state.py` at 78ec1bf. Parametrized tests
//! are loops and the write streams are the reference's own (`common::Rng`). `save_state`
//! returns a typed record, `PsgState`, where Python returns a dict, so of the seven malformed
//! states Python refuses only another part's can be built: a wrong version, a missing or an
//! extra field, a list of the wrong length, a value of the wrong kind and a number for a list
//! do not compile.

mod common;

use common::Rng;
use sn76489::{
    PSGVariant, PsgState, GAME_GEAR_PSG, SEGA_VDP_PSG, SN76489, SN76489AN, STATE_FIELDS, TMS9919,
    YM7101_PSG,
};

const ALL: [PSGVariant; 5] = [SN76489AN, SEGA_VDP_PSG, GAME_GEAR_PSG, YM7101_PSG, TMS9919];

#[derive(Clone, Copy)]
enum Port {
    Write,
    Stereo,
    Test,
}

/// (input clocks to run first, port, byte): the write port, the Game Gear's stereo
/// port and the Mega Drive's test bits, with every register and noise rate 3 reached,
/// runs of odd lengths (so the tick remainder is not 0) and long enough runs for the
/// noise divider and the tone counters to stand anywhere.
fn stream(seed: u64, writes: usize) -> Vec<(u64, Port, u32)> {
    let mut rng = Rng::new(seed);
    let mut out = Vec::new();
    for _ in 0..writes {
        let roll = rng.random();
        let clocks = rng.range(0, 900);
        out.push(if roll < 0.04 {
            (clocks, Port::Stereo, rng.range(0, 256) as u32)
        } else if roll < 0.07 {
            (clocks, Port::Test, rng.range(0, 0x1000) as u32)
        } else if roll < 0.2 {
            (clocks, Port::Write, 0xE0 | rng.range(0, 8) as u32) // noise
        } else {
            (clocks, Port::Write, rng.range(0, 256) as u32)
        });
    }
    out
}

fn play(psg: &mut SN76489, items: &[(u64, Port, u32)]) {
    for &(clocks, port, value) in items {
        psg.run(clocks);
        match port {
            Port::Stereo => psg.write_stereo(value),
            Port::Test => {
                if psg.variant.test_override {
                    psg.write_test(value).unwrap();
                }
            }
            Port::Write => psg.write(value),
        }
    }
}

#[test]
fn test_a_loaded_chip_continues_as_the_one_never_interrupted() {
    for variant in ALL {
        for seed in 0..6u64 {
            let items = stream(seed * 31 + 7, 400);
            let half = items.len() / 2 + seed as usize; // a different point in each run
            let mut straight = SN76489::new(variant);
            play(&mut straight, &items[..half]);
            let saved = straight.save_state();
            assert_eq!(straight.save_state(), saved); // saving changes nothing
            let mut fresh = SN76489::new(variant);
            fresh.load_state(&saved).unwrap();
            assert_eq!(fresh.save_state(), saved); // nothing lost on the way in
            assert!(fresh.samples.is_empty());
            straight.take_samples();
            play(&mut straight, &items[half..]);
            play(&mut fresh, &items[half..]);
            assert_eq!(fresh.take_samples(), straight.take_samples());
            assert_eq!(fresh.save_state(), straight.save_state());
        }
    }
}

#[test]
fn test_the_state_is_plain_data_in_a_fixed_order() {
    // Python lists the dict's keys. Here they are the record's fields, read from its Debug
    // form: the part's name, then STATE_FIELDS in order. That each value is an integer or
    // an array of integers is its type; the version is the constant STATE_VERSION.
    for variant in ALL {
        let saved = SN76489::new(variant).save_state();
        assert_eq!(saved.variant, variant.name);
        let shown = format!("{saved:#?}");
        let names: Vec<&str> = shown
            .lines()
            .filter_map(|line| line.strip_prefix("    "))
            .filter(|line| line.starts_with(|c: char| c.is_ascii_lowercase()))
            .map(|line| line.split_once(':').unwrap().0)
            .collect();
        assert_eq!(names[0], "variant");
        assert_eq!(names[1..], STATE_FIELDS);
    }
}

#[test]
fn test_every_attribute_is_saved_or_named_not_saved() {
    // The two not saved: the configuration (named in the state) and the host's buffer.
    // Python compares vars() with STATE. Here both patterns name every field, so a field
    // added to one and not the other does not compile.
    let chip = SN76489::new(SN76489AN);
    let saved = chip.save_state();
    let SN76489 {
        variant: _,
        samples: _,
        tone,
        noise,
        volume,
        stereo,
        latched,
        counters,
        outputs,
        noise_counter,
        noise_input,
        lfsr,
        test,
        clock_remainder,
    } = chip;
    let rebuilt = PsgState {
        variant: SN76489AN.name.to_string(),
        tone,
        noise,
        volume,
        stereo,
        latched,
        counters,
        outputs,
        noise_counter,
        noise_input,
        lfsr,
        test,
        clock_remainder,
    };
    assert_eq!(rebuilt, saved);
}

#[test]
fn test_the_saved_lists_are_copies() {
    let psg = SN76489::new(SN76489AN);
    let mut saved = psg.save_state();
    saved.volume[0] = 3;
    assert_ne!(psg.volume[0], 3);
    let mut fresh = SN76489::new(SN76489AN);
    fresh.load_state(&saved).unwrap();
    saved.volume[1] = 7;
    assert_ne!(fresh.volume[1], 7);
}

#[test]
fn test_a_state_that_does_not_fit_is_refused_before_anything_changes() {
    // Python's "variant" case; its other six are refused by the type (the header says how).
    let mut source = SN76489::new(SN76489AN);
    play(&mut source, &stream(3, 100));
    let mut saved = source.save_state();
    saved.variant = "Sega VDP PSG".to_string();
    let mut target = SN76489::new(SN76489AN);
    play(&mut target, &stream(4, 50));
    let before = target.save_state();
    assert!(target.load_state(&saved).is_err());
    assert_eq!(target.save_state(), before);
}
