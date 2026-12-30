// SPDX-License-Identifier: MIT
//! Every part against sn76489-python, with nothing fetched.
//!
//! `digests.txt` holds digests of what the reference does, written by
//! `scripts/make_digests.py`, whose docstring says what a case is; the cases are made here
//! from the same seeds and must give the same digests. Both files state one recipe, so a
//! change to one is a change to both. A digest says which part and which kind of case
//! differs, not how: the rungs say that.

use sn76489::{
    PSGVariant, PsgState, GAME_GEAR_PSG, SEGA_VDP_PSG, SN76489, SN76489AN, STATE_FIELDS,
    STATE_VERSION, TMS9919, YM7101_PSG,
};

const DIGESTS: &str = include_str!("digests.txt");
const PERIODS: [u32; 8] = [0, 1, 2, 3, 0x0F, 0x10, 0x3FE, 0x3FF];
const CASES: u64 = 600;
const CLOCKS: [u64; 8] = [0, 1, 2, 15, 16, 17, 31, 32];

/// splitmix64's output function.
fn mix(value: u64) -> u64 {
    let mut v = value.wrapping_add(0x9E37_79B9_7F4A_7C15);
    v = (v ^ (v >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
    v = (v ^ (v >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
    v ^ (v >> 31)
}

struct Digest(u64);

impl Digest {
    fn new() -> Self {
        Digest(0xCBF2_9CE4_8422_2325)
    }
    fn number(&mut self, number: impl Into<u64>) {
        self.0 = (self.0 ^ number.into()).wrapping_mul(0x100_0000_01B3);
        self.0 ^= self.0 >> 32;
    }
    fn numbers(&mut self, numbers: &[u32]) {
        for &number in numbers {
            self.number(number);
        }
    }
    fn text(&mut self, text: &str) {
        for byte in text.bytes() {
            self.number(byte);
        }
        self.number(256u32);
    }
    fn levels(&mut self, levels: &[(f64, f64)]) {
        self.number(levels.len() as u64);
        for (left, right) in levels {
            self.number(left.to_bits());
            self.number(right.to_bits());
        }
    }
    fn state(&mut self, chip: &SN76489) {
        let s = chip.save_state();
        self.numbers(&s.tone);
        self.number(s.noise);
        self.numbers(&s.volume);
        self.numbers(&[s.stereo, s.latched]);
        self.numbers(&s.counters);
        self.numbers(&s.outputs);
        self.numbers(&[s.noise_counter, s.noise_input, s.lfsr, s.test]);
        self.number(s.clock_remainder);
        self.number(chip.samples.len() as u64);
    }
}

fn part(name: &str) -> PSGVariant {
    match name {
        "SN76489AN" => SN76489AN,
        "SEGA_VDP_PSG" => SEGA_VDP_PSG,
        "GAME_GEAR_PSG" => GAME_GEAR_PSG,
        "YM7101_PSG" => YM7101_PSG,
        "TMS9919" => TMS9919,
        // No factory made it: the values the five never have.
        "ODD" => PSGVariant {
            name: "SN76489AN",
            lfsr_bits: 17,
            white_noise_taps: 0x0015,
            tone_zero_period: 5,
            power_on_attenuation: 6,
            power_on_latch: 7,
            noise_shift_level: 0,
            data_byte_reaches_all_registers: false,
            test_override: true,
            ready_clocks: 9,
            clocks_per_tick: 3,
            volume_table: std::array::from_fn(|n| 1.0 / (3 * n + 1) as f64),
            ..GAME_GEAR_PSG
        },
        _ => panic!("no part {name}"),
    }
}

fn data(v: PSGVariant, digest: &mut Digest) {
    digest.text(v.name);
    digest.numbers(&[v.lfsr_bits, v.white_noise_taps, v.stereo.into()]);
    digest.numbers(&[v.tone_zero_period, v.power_on_attenuation, v.power_on_latch]);
    digest.number(v.data_byte_reaches_all_registers);
    digest.numbers(&[v.noise_shift_level, v.test_override.into(), v.ready_clocks]);
    digest.number(v.clocks_per_tick);
    for level in v.volume_table {
        digest.number(level.to_bits());
    }
    let mut chip = SN76489::new(v);
    digest.state(&chip);
    digest.text("version");
    for name in STATE_FIELDS {
        digest.text(name);
    }
    let mut another = SN76489::with_silent_start(v, true).save_state();
    another.variant = "another".to_string();
    if chip.load_state(&another).is_err() {
        digest.text("refused");
    }
    digest.state(&chip);
    digest.state(&SN76489::with_silent_start(v, true));
}

/// A write to the noise register at every phase of the divider and of tone 2.
fn noise(v: PSGVariant, rate: u32, digest: &mut Digest) {
    for ticks in 0..128 {
        let random = mix(ticks << 8 | u64::from(rate));
        let r = random as u32;
        let mut chip = SN76489::new(v);
        chip.write(0xC0 | (r & 15));
        chip.write((random >> 4) as u32 & 1);
        chip.write(if r & 0x100 != 0 { 0xFF } else { 0xF0 });
        chip.write(0xE0 | ((r >> 6) & 4) | rate);
        chip.run(ticks * v.clocks_per_tick);
        chip.write(0xE0 | ((r >> 12) & 15));
        chip.run(150 * v.clocks_per_tick);
        digest.levels(&chip.take_samples());
        digest.state(&chip);
    }
}

/// A chip in a random state: any register, any place of any counter.
fn begin(v: PSGVariant, seed: u64) -> SN76489 {
    let r = [mix(seed), mix(seed ^ 1), mix(seed ^ 2)];
    let bits = |word: usize, at: u32, mask: u32| (r[word] >> at) as u32 & mask;
    let period = |at| match bits(0, at, 0x7FF) {
        value if value & 0x400 != 0 => PERIODS[value as usize & 7],
        value => value,
    };
    let mut chip = SN76489::new(v);
    chip.load_state(&PsgState {
        variant: v.name.to_string(),
        tone: [period(0), period(11), period(22)],
        noise: bits(1, 0, 7),
        volume: [4, 8, 12, 16].map(|at| bits(1, at, 15)),
        stereo: bits(1, 20, 0xFF),
        latched: bits(1, 28, 7),
        counters: [period(33), period(44), bits(0, 55, 7)],
        outputs: [32, 33, 34].map(|at| bits(1, at, 1)),
        noise_counter: bits(1, 36, 0x7F),
        noise_input: bits(1, 35, 1),
        lfsr: bits(2, 0, (1 << v.lfsr_bits) - 1).max(1),
        test: if bits(2, 35, 3) == 0 {
            bits(2, 32, 7)
        } else {
            0
        },
        clock_remainder: (r[2] >> 40) % v.clocks_per_tick,
    })
    .unwrap();
    chip
}

fn operations(v: PSGVariant, tones: bool, case: u64, digest: &mut Digest) {
    let seed = mix(case << 1 | u64::from(tones));
    let mut chip = begin(v, seed);
    digest.state(&chip);
    for number in 0..24 {
        let r = mix(seed ^ (0x100 + number));
        let (what, value, few) = (r & 15, (r >> 8) as u32 & 0x3FF, (r >> 20) as usize & 7);
        match what {
            0..=7 if tones => {
                let edge = (r >> 24) & 1 != 0;
                let period = if edge { PERIODS[few] } else { value };
                chip.write(0x80 | (((r >> 28) % 3) << 5) as u32 | (period & 15));
                chip.write(period >> 4);
            }
            0..=3 => chip.write(value),
            4..=5 => chip.write(0xE0 | (value & 15)),
            6..=7 => chip.write(0x90 | (value & 0x6F)),
            8 => chip.run(CLOCKS[few]),
            9..=11 => {
                let ticks = (r >> 32) & if what < 11 { 0x7F } else { 0x3FF };
                chip.run(ticks * v.clocks_per_tick + few as u64);
            }
            12 => chip.write_stereo(value),
            13 => {
                if let Err(error) = chip.write_test(value << 6) {
                    digest.text(&error.to_string());
                }
            }
            14 => digest.levels(&chip.take_samples()),
            _ if few == 0 => chip.reset(value & 1 != 0),
            _ => {
                // Saved, and loaded into a chip that was doing something else.
                let saved = chip.save_state();
                digest.text(&saved.variant);
                digest.number(STATE_VERSION as u64);
                chip = begin(v, r);
                chip.run(value.into());
                chip.load_state(&saved).unwrap();
            }
        }
        digest.state(&chip);
    }
    chip.run(20 * v.clocks_per_tick);
    digest.levels(&chip.take_samples());
    digest.state(&chip);
}

fn compare(name: &str) {
    let v = part(name);
    let (mut wrong, mut seen) = (Vec::new(), 0);
    for line in DIGESTS.lines() {
        let (case, expected) = line.rsplit_once(' ').unwrap();
        let Some(kind) = case.strip_prefix(name).and_then(|k| k.strip_prefix(' ')) else {
            continue;
        };
        let mut digest = Digest::new();
        match kind {
            "data" => data(v, &mut digest),
            "tone" | "any" => {
                for case in 0..CASES {
                    operations(v, kind == "tone", case, &mut digest);
                }
            }
            _ => noise(v, kind["noise ".len()..].parse().unwrap(), &mut digest),
        }
        if digest.0 != u64::from_str_radix(expected, 16).unwrap() {
            wrong.push(kind);
        }
        seen += 1;
    }
    assert_eq!(seen, 7, "digests of {name} in digests.txt");
    assert!(
        wrong.is_empty(),
        "{name} differs from the reference: {wrong:?}"
    );
}

#[test]
fn the_sn76489an() {
    compare("SN76489AN");
}

#[test]
fn the_master_systems() {
    compare("SEGA_VDP_PSG");
}

#[test]
fn the_game_gears() {
    compare("GAME_GEAR_PSG");
}

#[test]
fn the_mega_drives() {
    compare("YM7101_PSG");
}

#[test]
fn the_tms9919() {
    compare("TMS9919");
}

#[test]
fn a_part_with_the_values_the_others_never_have() {
    compare("ODD");
}
