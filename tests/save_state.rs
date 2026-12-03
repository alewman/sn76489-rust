// SPDX-License-Identifier: MIT
//! Not a transcribed test (sn76489-python has no restore: its boards walk the attributes).
//! With the `serde` feature a chip saved half way through a stream and read back goes on
//! exactly as the one that was never saved, on every part and with a replaced variant.
#![cfg(feature = "serde")]

use sn76489::{PSGVariant, SN76489, SN76489AN, VARIANTS};

/// (clocks to run, byte, stereo byte or none, test value) from a small LCG.
fn steps(count: usize) -> Vec<(u64, u32, Option<u32>, u32)> {
    let mut seed = 12345u32;
    (0..count)
        .map(|_| {
            seed = seed.wrapping_mul(1_103_515_245).wrapping_add(12_345);
            let stereo = (seed & 0x10 != 0).then_some(seed >> 3);
            (u64::from(seed >> 20) % 900, seed >> 8, stereo, seed >> 1)
        })
        .collect()
}

fn play(chip: &mut SN76489, steps: &[(u64, u32, Option<u32>, u32)]) {
    for &(clocks, value, stereo, test) in steps {
        chip.run(clocks);
        chip.write(value);
        if let Some(s) = stereo {
            chip.write_stereo(s);
        }
        let _ = chip.write_test(test);
    }
}

#[test]
fn a_saved_chip_goes_on_as_the_original() {
    let measured: [f64; 16] = std::array::from_fn(|i| 1.0 / (i as f64 + 1.0));
    let mut parts = VARIANTS.to_vec();
    parts.push(PSGVariant {
        volume_table: measured,
        power_on_latch: 3,
        ..SN76489AN
    });
    let script = steps(600);
    for part in parts {
        let mut chip = SN76489::new(part);
        play(&mut chip, &script[..300]);
        let saved = serde_json::to_string(&chip).unwrap();
        let mut restored: SN76489 = serde_json::from_str(&saved).unwrap();
        assert_eq!(restored, chip);
        play(&mut chip, &script[300..]);
        play(&mut restored, &script[300..]);
        assert_eq!(restored, chip);
        assert!(!chip.samples.is_empty());
    }
}

#[test]
fn an_unknown_part_name_is_refused() {
    let chip = SN76489::default();
    let saved = serde_json::to_string(&chip)
        .unwrap()
        .replace("Sega VDP PSG", "Sega VDP PSX");
    assert!(serde_json::from_str::<SN76489>(&saved).is_err());
}

#[test]
fn a_saved_chip_is_the_bytes_it_was_before_clocks_per_tick() {
    // clocks_per_tick (sn76489-python 7354593) is not saved, so a board's saved PSG keeps
    // its bytes; it comes back from the named part, 2 for the TMS9919.
    for part in VARIANTS {
        let chip = SN76489::new(part);
        let saved = serde_json::to_string(&chip).unwrap();
        assert!(!saved.contains("clocks_per_tick"));
        let restored: SN76489 = serde_json::from_str(&saved).unwrap();
        assert_eq!(restored.variant.clocks_per_tick, part.clocks_per_tick);
    }
}
