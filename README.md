<!-- SPDX-License-Identifier: MIT -->
# sn76489-rust

> **Lineage:** sn76489-python → **sn76489-rust** · boards: megadrive-rust, megadrive-rust-fast,
> colecovision-rust · fixes start in sn76489-python and flow down by merges ·
> [family charter](https://github.com/alewman/emulator-lineage/blob/main/docs/charter.md)

[![CI](https://github.com/alewman/sn76489-rust/actions/workflows/ci.yml/badge.svg)](https://github.com/alewman/sn76489-rust/actions/workflows/ci.yml)

The SN76489 is Texas Instruments' sound chip with three square-wave tones and one noise
channel, each with a 4-bit volume. Sega used it in the SG-1000 and built copies of it into the
video chips of the Master System, the Game Gear and the Mega Drive (Genesis); the ColecoVision,
the BBC Micro and the TI-99/4A carry it or a close relative. This repository is that chip in
Rust, transcribed function by function from
[sn76489-python](https://github.com/alewman/sn76489-python), the Python reference where the
chip's behaviour is defined, and checked to do exactly what the Python does: the same output
level at every tick and the same state after every call.

**Choose this repository** for an SN76489 in a Rust program. To learn the chip, or to see what
is and is not known about it, start with sn76489-python: it has the specification, the
sources and the list of open questions, and this crate is as right as it is and no more.

## What works, and what does not

**Works.** Everything the reference has. Five parts, each a `PSGVariant` value: `SN76489AN`
(the TI chip of the SG-1000 and SC-3000), `SEGA_VDP_PSG` (Mark III, Master System),
`GAME_GEAR_PSG` (with the stereo register), `YM7101_PSG` (Mega Drive, with its test bits) and
`TMS9919`, also named `SN94624` (the TI-99/4A's). Output is a left and right level for each
tick of the chip's divider. Save states come two ways: the reference's record
(`save_state`, `load_state`) and, with the `serde` feature, the whole struct.

**Not here.** Everything after the chip's output pin: the console's filter and mixer, volts,
conversion to a sound card's rate (a machine built on the crate does that). The reference's
comparison with another model of the chip is not repeated here. The crate is version 0.1.0
and is not on crates.io; depend on it by git revision or path.

**Not known.** This repository adds no evidence about the real chip. Every check below
compares it with sn76489-python or runs that project's tests, and the reference says of itself
that only one of its checks comes from a real chip and that no recording of any Sega console
is in hand. One gap is this crate's own: the reference's save states were carried on
2026-12-07 without moving the commit this crate is compared against, so they have 2 tests
here, not the reference's 44, and its 14 save-state faults are not among the 27 put in here.

## A short example

```toml
[dependencies]
sn76489-rust = { git = "https://github.com/alewman/sn76489-rust" }
```

```rust
use sn76489::{CLOCKS_PER_SAMPLE, SEGA_VDP_PSG, SN76489};

fn main() -> std::io::Result<()> {
    const CLOCK: u64 = 3_579_545; // the Master System's clock, in Hz
    let mut psg = SN76489::new(SEGA_VDP_PSG);
    psg.write(0x8E); // choose tone 0 and give the low four bits of its period
    psg.write(0x0F); // the high six bits: period 254, which is 440 Hz
    psg.write(0x90); // tone 0 at full volume (this part starts silent)
    psg.run(CLOCK); // one second
    let levels: Vec<f64> = psg.take_samples().iter().map(|&(left, _right)| left).collect();

    assert_eq!(levels.len() as u64, CLOCK / CLOCKS_PER_SAMPLE); // one level per 16 clocks
    assert_eq!(levels.windows(2).filter(|pair| pair[1] > pair[0]).count(), 440);

    // Average five levels: 44,744 samples a second, written as a mono 16-bit WAV file.
    let pcm: Vec<u8> = levels
        .chunks_exact(5)
        .flat_map(|five| ((five.iter().sum::<f64>() * 1600.0) as i16).to_le_bytes())
        .collect();
    let rate = (CLOCK / CLOCKS_PER_SAMPLE / 5) as u32;
    let mut wav = b"RIFF".to_vec();
    wav.extend(&(36 + pcm.len() as u32).to_le_bytes());
    wav.extend(b"WAVEfmt \x10\0\0\0\x01\0\x01\0"); // 16-byte format block, PCM, one channel
    wav.extend(&rate.to_le_bytes());
    wav.extend(&(rate * 2).to_le_bytes()); // bytes a second
    wav.extend(b"\x02\0\x10\0data"); // 2 bytes a sample, 16 bits
    wav.extend(&(pcm.len() as u32).to_le_bytes());
    wav.extend(&pcm);
    std::fs::write("a440.wav", wav)
}
```

`a440.wav` is one second of the A above middle C as a square wave, and the same bytes as the
file the Python README's example writes. The program writes bytes to the chip's one port, as a
game does; a level runs from 0.0 (silence) to 4.0 (four channels at full volume). The package
is `sn76489-rust`, the crate `sn76489`. Rust 1.85 or newer; no dependencies without `serde`.

## How it is tested, and what each test proves

The checks are four "rungs", each a script that passes only when its count is complete. They
show that this crate is the reference in another language: levels are compared as the bits of
each number, with no tolerance. They do not show that either matches the chip or a console.

| Rung | What runs | Passing shows |
| --- | --- | --- |
| 1 | The reference's tests of the chip, rewritten in Rust: 74 functions for its 246 cases | 74 of 74: the same documents, capture and decisions judge this code as judge the Python |
| 2 | 355 scripts of writes and runs, random and hand-written, over the five parts, through both cores side by side | 355 of 355: every level and every field of state after every call are identical |
| 3 | The 51 write sequences of the reference's validation, on each of the five parts, through both cores | 255 of 255 identical |
| 4 | The reference's first 27 faults, put into this code one at a time | 27 of 27 caught, which shows the rungs can fail |

Rungs 1 to 3 and `cargo test --release --features serde` (83 tests) were run at `f9d4703` on
2026-12-22. Rung 4 was last run on 2026-12-03, before the save states were added to `src/`.
[docs/status.md](docs/status.md) has every command, count, commit and date.

```console
cargo test --release    # rung 1, and rung 3 against stored checksums: seconds
scripts/fetch_sn76489python.sh https://github.com/alewman/sn76489-python  # into external/
scripts/rung1.sh && scripts/rung2.sh && scripts/rung3.sh  # about a minute; PyPy or Python 3
scripts/rung4.sh        # the 27 faults
```

Speed, for scale: about 1,400 to 1,650 seconds of the chip's clock per second on a loaded,
shared Linux machine, against about 22 for the reference under PyPy (2026-12-03).

## Where it sits in the family

This is one of a family of emulators that keeps versions of each part. The Python one is the
specification, where hardware behaviour is defined and corrected; the Rust one (this)
transcribes it line by line and must match it at every tick. So a wrong behaviour found here
is not fixed here: it is reported to sn76489-python with a way to reproduce it, fixed there,
and carried down. This crate is compared against sn76489-python commit `7354593` and carries
the save states of `78ec1bf`. The family's Mega Drive and ColecoVision machines in Rust (not
public) build on it.

## More to read

- [docs/status.md](docs/status.md): every check with its command and count, how the
  transcription was made, the Rust API a machine uses, and what is owed.
- [docs/provenance.md](docs/provenance.md): where each part came from, and its licence.
- The chip itself, and what each behaviour rests on: sn76489-python's `docs/spec.md`.

## Licence and credits

MIT; see [LICENSE](LICENSE), like the reference. Nothing from outside is committed.
**History.** sn76489-python was rebuilt in November 2026. Its predecessor followed a
GPL-licensed model's source code too closely to be published under the MIT licence, and was
withdrawn, together with its Rust port. The reference is now written from manufacturer
documents and hardware measurements under the rules in its `docs/restart.md`; the model is
only run, as a closed box, to find differences. This crate transcribes the rebuilt reference;
the withdrawn Rust port was not read. Its only source was sn76489-python's code, tests, scripts
and docs; no other emulator and no closed-box model was read or run for it.

The behaviour is sn76489-python's, and through it the sources its README credits: John
Kortink's capture and noise rule, Maxim's account of Sega's part with Charles MacDonald's
captures, and Texas Instruments' and Sega's manuals. Two tests read files when they are on the
machine: Kortink's `white_noise.bin` (from sn76489-python's fetched `reference/`) and the SMS
Power wiki's two noise files (from an sms-python checkout). Where they are absent the tests say
so and pass, as the reference's skip; the comparison with Kortink's capture always runs by its
SHA-256.
