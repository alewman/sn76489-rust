// SPDX-License-Identifier: MIT
//! The chip written a second time from sn76489-python's `docs/spec.md`, and compared with the
//! crate's after every input clock. The model keeps no counters and no shift register: a tone
//! generator is the tick of its next toggle, the noise the number of shifts since the last
//! write of its register, an index into the sequence that the documents' rule gives.
//!
//! Where each rule comes from, and which are only this family's choices, is in
//! `docs/test-sources.md`. Agreement on a choice says nothing about a real chip.

use sn76489::{
    PSGVariant, GAME_GEAR_PSG, SEGA_VDP_PSG, SN76489, SN76489AN, TMS9919, VARIANTS, YM7101_PSG,
};

struct Rng(u64);

impl Rng {
    fn below(&mut self, n: u64) -> u64 {
        self.0 = self.0.wrapping_add(0x9E37_79B9_7F4A_7C15);
        let mut z = self.0;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
        (z ^ (z >> 31)) % n
    }

    fn pick(&mut self, of: &[u64]) -> u64 {
        of[self.below(of.len() as u64) as usize]
    }
}

/// A part as the specification describes it.
#[derive(Clone, Copy, PartialEq)]
enum Part {
    Discrete,
    /// The discrete chip behind a divide-by-2 (section 16).
    Tms9919,
    MasterSystem,
    GameGear,
    MegaDrive,
}

const PARTS: [(Part, PSGVariant); 5] = [
    (Part::Discrete, SN76489AN),
    (Part::Tms9919, TMS9919),
    (Part::MasterSystem, SEGA_VDP_PSG),
    (Part::GameGear, GAME_GEAR_PSG),
    (Part::MegaDrive, YM7101_PSG),
];

struct Paper {
    part: Part,
    clock: u64,
    /// Tone values, by low four and high six bits (3.2, 3.5).
    low: [u64; 3],
    high: [u64; 3],
    attenuation: [u32; 4],
    latched: u8,
    stereo: u8,
    test: u32,
    /// The tick at which each tone generator's output next turns over, and how often it has.
    turns: [u64; 3],
    turned: [u64; 3],
    rate: u32,
    white: bool,
    /// Shifts since the noise register was written.
    shifts: usize,
    /// The fixed-rate divider: ticks it has run, the one of its next turn, turns.
    divider: (u64, u64, u64),
    periodic_bits: Vec<u8>,
    white_bits: Vec<u8>,
}

impl Paper {
    fn new(part: Part, silent: bool) -> Self {
        let ti = matches!(part, Part::Discrete | Part::Tms9919);
        // 6.2 and 6.4.1: a single 1 at the input end, then each new bit from the ones about to
        // leave: the leaving one itself, or with the next (TI) or the third after it (Sega).
        let (stages, other) = if ti { (15, 1) } else { (16, 3) };
        let sequence = |white: bool| {
            let mut bits = vec![0u8; stages];
            bits[stages - 1] = 1;
            for n in 0..200_000 {
                bits.push(bits[n] ^ if white { bits[n + other] } else { 0 });
            }
            bits
        };
        Paper {
            part,
            clock: 0,
            low: [0; 3],
            high: [0; 3],
            // 10.2 to 10.4: Sega's parts silent, TI's loud unless the board says otherwise.
            attenuation: [if ti && !silent { 0 } else { 15 }; 4],
            latched: 0,
            stereo: 0xFF,
            test: 0,
            turns: [1; 3],
            turned: [0; 3],
            rate: 0,
            white: false,
            shifts: 0,
            divider: (0, 1, 0),
            periodic_bits: sequence(false),
            white_bits: sequence(true),
        }
    }

    fn write(&mut self, byte: u8) {
        if byte >= 0x80 {
            self.latched = byte >> 4 & 7;
        }
        match self.latched {
            6 => {
                self.white = byte & 4 != 0;
                self.rate = byte as u32 % 4;
                self.shifts = 0;
            }
            1 | 3 | 5 | 7 => self.attenuation[self.latched as usize / 2] = byte as u32 % 16,
            tone if byte >= 0x80 => self.low[tone as usize / 2] = byte as u64 % 16,
            tone => self.high[tone as usize / 2] = byte as u64 % 64,
        }
    }

    fn write_stereo(&mut self, byte: u8) {
        if self.part == Part::GameGear {
            self.stereo = byte;
        }
    }

    /// Ticks between two turns of a tone generator (5.2, 5.5 to 5.7).
    fn half_period(&self, tone: usize) -> u64 {
        match self.high[tone] * 16 + self.low[tone] {
            0 if matches!(self.part, Part::Discrete | Part::Tms9919) => 1024,
            0 => 1,
            n => n,
        }
    }

    fn clocks_per_tick(&self) -> u64 {
        if self.part == Part::Tms9919 {
            2
        } else {
            16
        }
    }

    fn tick(&self) -> u64 {
        self.clock / self.clocks_per_tick()
    }

    fn high(&self, tone: usize) -> bool {
        self.turned[tone] % 2 == 0 // they start high, and fall at the first tick
    }

    /// One input clock: the two sides' levels, when it completes a tick.
    fn clock(&mut self) -> Option<(f64, f64)> {
        self.clock += 1;
        if self.clock % self.clocks_per_tick() != 0 {
            return None;
        }
        let tick = self.tick();
        let mut rose = false;
        for tone in 0..3 {
            if self.turns[tone] == tick {
                self.turned[tone] += 1;
                self.turns[tone] = tick + self.half_period(tone);
                rose = tone == 2 && self.high(2);
            }
        }
        if self.rate == 3 {
            self.shifts += rose as usize;
        } else {
            // 6.1.2: a turn every $10, $20 or $40 ticks, a shift at every other one.
            let (ran, next, turns) = &mut self.divider;
            *ran += 1;
            if ran == next {
                *turns += 1;
                *next += 16 << self.rate;
                self.shifts += (*turns % 2) as usize;
            }
        }
        Some(self.levels())
    }

    fn levels(&self) -> (f64, f64) {
        // 7.1: 2 dB a step, 15 is off.
        let level = |channel: usize| match self.attenuation[channel] {
            15 => 0.0,
            step => 10f64.powf(step as f64 / -10.0),
        };
        if self.test & 0x200 != 0 {
            let held = 4.0 * level(self.test as usize >> 10 & 3);
            return (held, held);
        }
        let noise = if self.white {
            &self.white_bits
        } else {
            &self.periodic_bits
        };
        let on = [
            self.high(0),
            self.high(1),
            self.high(2),
            noise[self.shifts] == 1,
        ];
        let side = |bits: u8| {
            (0..4)
                .filter(|&c| on[c] && bits >> c & 1 == 1)
                .map(level)
                .sum()
        };
        (side(self.stereo >> 4), side(self.stereo))
    }
}

/// One of the things a program can do, chosen so that every register is met often.
fn act(r: &mut Rng, paper: &mut Paper, chip: &mut SN76489) {
    match r.below(16) {
        0 => {
            let byte = r.below(256) as u8;
            paper.write_stereo(byte);
            chip.write_stereo(byte as u32);
        }
        1 if paper.part == Part::MegaDrive => {
            paper.test = r.pick(&[0, 0, 0xFFFF]) as u32 & r.below(0x10000) as u32;
            chip.write_test(paper.test).unwrap();
        }
        _ => {
            let byte = match r.below(8) {
                // A tone's high bits, mostly 0 so that periods are short; or a small value.
                0..=2 => r.pick(&[0x00, 0x40, 0x01, 0x3F]) as u8,
                3 | 4 => 0x80 | (r.below(3) << 5 | r.below(4)) as u8,
                5 => 0xE0 | r.below(16) as u8,
                _ => r.below(256) as u8,
            };
            paper.write(byte);
            chip.write(byte as u32);
        }
    }
}

fn compare(part: Part, variant: PSGVariant, seed: u64, clocks: u64) {
    let mut r = Rng(seed);
    let silent = r.below(2) == 1;
    let mut paper = Paper::new(part, silent);
    let mut chip = SN76489::with_silent_start(variant, silent);
    // The chip a state is moved to has played something else.
    let mut used = SN76489::new(variant);
    let mut busy = r.pick(&[1, 40, 400]);
    while paper.clock < clocks {
        // On to a random clock, or to one beside the next turn of a generator.
        let per = paper.clocks_per_tick();
        let turn = paper.turns[r.below(3) as usize] * per;
        let mut left = match r.below(4) {
            0 => r.below(4),
            1 => (turn + r.below(3)).saturating_sub(paper.clock + 1),
            _ => r.below(per * busy + 1),
        };
        while left > 0 {
            let step = r.pick(&[1, 1, 3, 200]).min(left);
            left -= step;
            chip.run(step);
            let expected: Vec<_> = (0..step).filter_map(|_| paper.clock()).collect();
            let got = chip.take_samples();
            let at = paper.clock;
            assert_eq!(
                got.len(),
                expected.len(),
                "{} seed {seed} clock {at}",
                variant.name
            );
            for (g, e) in got.iter().zip(&expected) {
                assert!(
                    (g.0 - e.0).abs() < 1e-9 && (g.1 - e.1).abs() < 1e-9,
                    "{} seed {seed}, by clock {at}: {g:?}, the documents' rules give {e:?}",
                    variant.name
                );
            }
        }
        act(&mut r, &mut paper, &mut chip);
        if r.below(30) == 0 {
            busy = r.pick(&[1, 40, 400]);
        }
        if r.below(20) == 0 {
            for _ in 0..r.below(12) {
                used.write(r.below(256) as u32);
                used.write_stereo(r.below(256) as u32);
                used.run(r.below(5_000));
            }
            // Levels left over from its own life would come out with the next ones compared.
            used.load_state(&chip.save_state()).unwrap();
            std::mem::swap(&mut chip, &mut used);
        }
    }
}

#[test]
fn every_part_in_every_clock() {
    assert_eq!(VARIANTS.len(), PARTS.len());
    for (part, variant) in PARTS {
        for seed in 0..30 {
            compare(part, variant, seed, 200_000);
        }
    }
}

/// 6.2: how long the noise takes to come round, at the third tone's pace of a shift every
/// second tick.
#[test]
fn the_noise_comes_round() {
    for (part, variant) in PARTS {
        let ti = matches!(part, Part::Discrete | Part::Tms9919);
        let (periodic, white) = if ti { (15, 32_767) } else { (16, 57_337) };
        for (control, period) in [(0xE3, periodic), (0xE7, white)] {
            let mut chip = SN76489::with_silent_start(variant, true);
            for byte in [0xC1, 0x00, 0xF0, control] {
                chip.write(byte);
            }
            chip.run(variant.clocks_per_tick * 4096); // past the first turn at value 0
            chip.take_samples();
            chip.run(variant.clocks_per_tick * 2 * (2 * period + 100));
            let bits: Vec<bool> = chip
                .take_samples()
                .chunks(2)
                .map(|shift| shift[0].0 > 0.5)
                .collect();
            let first = (1..=period as usize).find(|&n| bits[n..].starts_with(&bits[..100]));
            assert_eq!(first, Some(period as usize), "{} {control:X}", variant.name);
        }
    }
}
