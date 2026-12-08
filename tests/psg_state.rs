// SPDX-License-Identifier: MIT
//! sn76489-python's tests/test_state.py in kind (its own write streams: Python's `random` is
//! not transcribed): on every part, a chip saved part way through a run and loaded into a
//! fresh chip continues level for level and saves the same value; another part's state is
//! refused before anything changes. That the saved values are the reference's own is
//! colecovision-rust's state rung (byte-identical states at the same moment).

use sn76489::{PsgState, SN76489, SN76489AN, VARIANTS};

fn stream(seed: u32, count: usize) -> Vec<(u64, u8, u32)> {
    let mut x = seed.wrapping_mul(2_654_435_761) | 1;
    (0..count)
        .map(|_| {
            x ^= x << 13;
            x ^= x >> 17;
            x ^= x << 5;
            let port = match x % 100 {
                0..=3 => 1,
                4..=6 => 2,
                _ => 0,
            };
            let value = if port == 0 && x % 7 == 0 {
                0xE0 | ((x >> 8) % 8)
            } else {
                x >> 9
            };
            (u64::from((x >> 3) % 900), port, value)
        })
        .collect()
}

fn play(chip: &mut SN76489, items: &[(u64, u8, u32)]) {
    for &(clocks, port, value) in items {
        chip.run(clocks);
        match port {
            1 => chip.write_stereo(value & 0xFF),
            2 => {
                let _ = chip.write_test(value & 0xFFF);
            }
            _ => chip.write(value & 0xFF),
        }
    }
}

#[test]
fn a_loaded_chip_continues_as_the_one_never_interrupted() {
    for variant in VARIANTS {
        for seed in 0..6u32 {
            let items = stream(seed * 31 + 7, 400);
            let half = items.len() / 2 + seed as usize;
            let mut straight = SN76489::new(variant);
            play(&mut straight, &items[..half]);
            let saved = straight.save_state();
            assert_eq!(straight.save_state(), saved);
            let mut fresh = SN76489::new(variant);
            fresh.load_state(&saved).unwrap();
            assert_eq!(fresh.save_state(), saved);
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
fn another_parts_state_is_refused_before_anything_changes() {
    let mut source = SN76489::new(SN76489AN);
    play(&mut source, &stream(3, 100));
    let mut saved: PsgState = source.save_state();
    saved.variant = "Sega VDP PSG".to_string();
    let mut target = SN76489::new(SN76489AN);
    play(&mut target, &stream(4, 50));
    let before = target.save_state();
    assert!(target.load_state(&saved).is_err());
    assert_eq!(target.save_state(), before);
}
