<!-- SPDX-License-Identifier: MIT -->
# Status

**As of 2026-12-22** (the commit that moved the pin, the child of `977fb33`): all four rungs and
the full `cargo test` pass at the new pin, save states included. Every check here compares this
crate with sn76489-python or runs its tests; none adds evidence about the chip.

sn76489-rust transcribes sn76489-python at **`78ec1bf6a2024eebe5b9973b3018e9ca50367298`**
(`78ec1bf`), which added the save states. `save_state` and `load_state` were carried on
2026-12-07 with the pin left at `7354593`; on 2026-12-22 the pin moved, the reference's
save-state tests and faults were transcribed, and rungs 2 and 3 took the save states in. No
behaviour changed here. The crate was made at `f8157f4` (2026-11-13); the core's
history rewrite of 2026-11-22 took its GPL harness out of every commit (`3c5d703`, the same
code); on 2026-12-03 the TMS9919 (SN94624) row of `fc093de` was carried (`clocks_per_tick` on
the variant, `CLOCKS_PER_SAMPLE` moved to `variants.rs`, READY 4 input clocks; spec section 16,
D14), with `7354593` (docs only). Between `3c5d703` and `fc093de` the reference's code changed
only in comments, SPDX headers and its closed-box harness's location.

## The fault runner's control means it (2026-12-29, `a1597ee`)

`scripts/seeded_faults.py` judged an unbroken copy first, but asked only whether a rung had caught
it: a copy that did not build, or a rung 2 that could not run, came out as "every rung passes".
And a fault's judge that was killed by a signal counted as a catch (tried with a change of a
comment only: caught by rung 1). Now every judge must say that the unbroken copy passed (exit
code 2 otherwise); only a failed test, a trace that differs or a panic in `src/` is a catch; a
judge stopped at its limit or killed has NOT JUDGED the fault, a fault that does not compile
BREAKS, and each fails the run; a judge whose input is missing, and a test that skips, is NOT RUN,
by name. Rung 4 first runs `--self-test`: a real fault, a change of a comment (must be missed), a
fault that aborts and one that does not compile.

| Check at `a1597ee`, 2026-12-29 | Result |
| --- | --- |
| `JOBS=3 scripts/rung4.sh` | the control passes all ten judges; self-test 4 of 4; **42 of 42 caught**, with the counts of 2026-12-22 for each rung (41, 41 and 37) and each test file |
| `scripts/rung2.sh` and `scripts/rung3.sh`, the reference's traces made anew (CPython 3.14.4) | 435 of 435; 255 of 255, again with save states, and 255 of 255 hashes; samples, state lines and saved states as below |
| `scripts/rung1.sh` | 79 pass, of which two compared nothing: NOT RUN, Kortink's capture and the SMS Power wiki's two noise files, which were not on this machine (the capture's hash was compared) |
| `cargo test --release --features serde`; `cargo fmt --check` | 86 pass; clean |

rustc 1.101.0, Linux x86_64; `src/` and `tests/` have not changed since the runs of 2026-12-22.

## How it was made

- The **only source** is sn76489-python at the pin: its code, tests, scripts and docs. No
  other emulator was read, no closed-box model was run, and nothing of the withdrawn
  predecessor (in Python or Rust) or of any GPL or LGPL emulator was opened. Of the
  reference's git-ignored `reference/` (fetched third-party files) only Kortink's hardware
  capture, `kortink/white_noise.bin`, is opened, by one test, as the reference's own test
  opens it.
- **Transcribed, not redesigned**: function for function, in the same order, with the same
  names (Rust case aside), comments, spec citations and CHOICE/PROVISIONAL labels. Where Rust
  forces a difference the module header says so.
- Where the Python looks wrong it is **not** fixed here: behaviour stays identical and the
  case is listed below under "Suspected errors in the reference".
- The reference's rung 5 (`validation/closed_box.py`) drives Nuked-PSG; here only its
  *streams* are used, through the two cores.

## Results and the exact commands

Run from the repository root. `cargo test --release` needs nothing else. Rungs 2-4 need the
reference: `scripts/fetch_sn76489python.sh` clones it at the pin into the git-ignored
`external/sn76489-python` (the default source is the checkout beside this one,
`../sn76489-python`; the first argument names another, for example
`https://github.com/alewman/sn76489-python`; `SN76489_PYTHON=` points the rung scripts at
another). The Python side
runs under PyPy when one is found (`~/.local/opt/pypy/bin/pypy3`, then `pypy3` on the `PATH`,
then `python3`; `PYTHON=` overrides, `JOBS=` sets the parallelism, default 8). The rung scripts
look for the built trace program under `target/` in the repository, so they are run without
`CARGO_TARGET_DIR` set.

| Rung | Command | Result | Commit | Date |
| --- | --- | --- | --- | --- |
| 1 | `scripts/rung1.sh` | PASS: 79 transcribed tests (contract 11, capture 4, manuals 24, community 14, provisional 14, tms9919 7, state 5) | the child of `977fb33` | 2026-12-22 |
| 2 | `scripts/rung2.sh` (64 scripts per part, and 16 with save states; seed 1, 400 operations) | PASS: 435 of 435 traces identical (91,183,788 samples, 171,361 state lines, 2,755 saved states) | the child of `977fb33` | 2026-12-22 |
| 3 | `scripts/rung3.sh` | PASS: 255 of 255 traces identical (51 streams x 5 parts; 24,650,372 samples, 35,465 state lines), and 255 of 255 again with a save and a load after every run (17,605 saved states); `cargo test --test closed_box` 255 of 255 hashes | the child of `977fb33` | 2026-12-22 |
| 4 | `scripts/rung4.sh` | PASS: 42 of 42 faults caught | the child of `977fb33` | 2026-12-22 |
| all tests | `cargo test --release --features serde` | 86 passed | the child of `977fb33` | 2026-12-22 |
| continuous integration | `.github/workflows/ci.yml`: fmt, clippy, the tests | success | `f9d4703` | 2026-12-12 |

The runs of 2026-12-22 were made in a fresh worktree on a shared Linux machine, with the
reference cloned at the pin and PyPy 3.11. The capture and the wiki's noise files were present
(named by `SN76489_REFERENCE` and `SMS_PYTHON_DIR`).

Also: `cargo fmt --check` clean; `cargo clippy --release --all-targets --features serde -- -D
warnings` and `cargo clippy --all-targets -- -D warnings` clean (2026-12-22, with rustup's stable
toolchain, 1.99.1; a clippy older than the crate's `rust-version`, 1.85, refuses the crate).
`cargo test --release --features serde`: 86 tests (the 79, the closed-box hashes, two checks of
the variants module, one of the test helpers' random generator and three save-state tests of the
`serde` form).

### Rung 1: what was transcribed

Every test of the reference's seven files: `test_contract.py` (12), `test_capture.py` (4),
`test_manuals.py` (24), `test_community.py` (14), `test_provisional.py` (14),
`test_tms9919.py` (7; 13 cases), `test_state.py` (5; 44 cases); 290 cases in pytest, 79
functions here with the parameters as loops.
`pytest.approx` in `tests/tms9919.rs` follows pytest's tolerance rule (an `abs` alone is the
whole tolerance, otherwise the larger of `rel` x expected, default 1e-6, and 1e-12). Left out,
with the reason:

- `test_an_instance_stays_under_pypys_eighty_attributes`: PyPy's attribute limit has no Rust
  counterpart.

Carried as far as Rust has an equivalent, said at each test:

- `test_the_names_api_md_lists_are_the_public_surface`: the `use` of the nine names is the
  check (the file does not build without them).
- `test_both_names_are_one_part` (`SN94624 is TMS9919`): the two `const`s are equal.
- `test_state_is_plain_attributes_and_copies_out_and_back`: every public field is copied by hand
  into a fresh chip, as a save-state walker sets Python's attributes; their plainness is their
  types.
- `test_a_variant_is_a_frozen_value_of_plain_fields`: a `Copy` struct; changing a copy leaves the
  part's constant unchanged.
- `test_the_logic_never_asks_which_variant_it_is`: the same scan of `src/chip.rs`, with the
  Rust spellings of the same questions added (`variant !=`, `matches!`, the other parts' names).
- `write_test` on a part without the register returns `Err(NoTestRegister)` where Python raises
  `AttributeError`.
- `test_a_state_that_does_not_fit_is_refused_before_anything_changes` (7 cases): only another
  part's state is tried. `PsgState` is a typed record, so the other six (a wrong version, a
  field missing or extra, a list of the wrong length, a value of the wrong kind, a number for a
  list) cannot be built: 38 of `test_state.py`'s 44 cases run here.
- `test_the_state_is_plain_data_in_a_fixed_order` and
  `test_every_attribute_is_saved_or_named_not_saved`: the record's field names are read from its
  `Debug` form, and patterns that name every field of the chip and of the record do not compile
  when one gains a field.

The tests' random streams are the reference's own: `tests/common/mod.rs` carries Python's
`random.Random` (MT19937, `randrange`, `random()`), checked against numbers Python prints
(`tests/helpers_check.rs`). Two tests read files when present, as the reference's do: Kortink's
capture (`$SN76489_REFERENCE`, else `external/sn76489-python/reference`, else
`../sn76489-python/reference`) and the SMS Power wiki's zipped noise files
(`reference/smspower-attach` in sms-python's checkout: `$SMS_PYTHON_DIR`, else the one beside
this checkout); absent, they print why and pass, where
pytest skips. Both were present for the results above.

### Rung 2: the lockstep

`scripts/lockstep_gen.py` writes the scripts (since 2026-12-03 for five parts, the TMS9919
added); `scripts/lockstep_ref.py` (sn76489-python, under
PyPy) and `examples/sn76489-trace.rs` (this core) run them and print traces, compared with
`cmp` by `scripts/compare_traces.sh`. Per part: 64 seeded random scripts (writes weighted toward
latch, data and attenuation bytes, some wider than a byte; `run` by amounts from 0 to 400,000
clocks, odd and even; stereo writes; `write_test` with any 16-bit value on every part, so the
missing register's error is compared too; resets with and without `silent_start`), a quarter of
them with replaced variant fields first (latch, data-byte flag, shift level, tone-zero period,
power-on attenuation, stereo, test override, register length and taps, a random volume table,
and `clocks_per_tick` from 1, 2, 3, 8, 16 or 17, drawn from a stream of its own so that the
four older parts' scripts are the ones written before it existed: 48 of the 80 replaced scripts
carry it),
and seven scripted ones (every tone value of interest on each channel, every noise control
under five third-tone values with rewrites, the test override for every source, every stereo
bit, power-on data bytes, small runs). Since 2026-12-22 also 16 random scripts with save-state
operations among the others, from streams of their own so that the older 355 scripts are
unchanged: `save` (the `save_state` value traced, every field, and kept), `load` (the kept
state into the chip as it stands), `restore` (a fresh chip loads it and goes on in the chip's
place) and `refuse` (the kept state naming any part: taken or refused, traced; the refusal's
message is not compared, since it quotes the name as each language does). The trace holds every state field after every call,
every `write_test` outcome with its message, and every sample as its `f64` bits, run-length
coded (losslessly). Levels are compared as bits, not within a tolerance.

### Rung 3: the reference's validation streams

`scripts/export_closed_box.py` imports the reference's `validation/closed_box.py` and writes its
`streams()` table (51 streams) as lockstep scripts, replayed as its `core_ticks` replays them
(run to each event's clock, then the write or test bits, then run to the end). No model is built
or run: `build()` is never called and the clone has no `reference/` to build one from. Two
differences from the reference's own use, both because the model is not run: the streams run on
all five parts (the reference compares only `YM7101_PSG`, against the model), and with each
part's own volume table (the reference substitutes the model's measured levels).
`scripts/rung3.sh` checks that the committed `tests/closed_box/*.txt` are what the exporter
writes from the reference, compares the two cores' traces byte for byte, compares them again
with `--saves` (after every run both cores take the levels, save, trace the value and go on with
a fresh chip that has loaded it), and runs the `cargo test` that checks this core's traces against the committed SHA-256 of the reference's.

### Rung 4: the seeded faults

`scripts/seeded_faults.py` applies 40 of the reference's 41 faults (`validation/faults.py`) as
the same rule broken the same way in `src/` (the volume-table fault replaces the written-out
table by the one `10 ** (-0.1 * (step + 1))` gives), each in a copy under `external/faults/`,
and judges it by every rung. The unbroken copy passes every rung first. The one left out, "save
states: a short list taken", cannot be written here: the state's lists are arrays of a fixed
length. Two are this crate's own: "outputs saved from counters" (Python's `save_state` is one
loop, here each field is written out) and "the levels not yet taken kept".

| Rung | Faults caught |
| --- | --- |
| 1 (transcribed tests) | 41 of 42 (not "the levels not yet taken kept": the reference's tests load only into chips that have none) |
| 2 (lockstep) | 41 of 42 (not "TMS9919: READY the discrete chip's 32 clocks": the core does nothing with `ready_clocks`, so only a test that reads it can see it) |
| 3 (closed-box streams, plain and with save states) | 37 of 42 (not the READY fault; not "stereo: left reads the right-hand bits" nor "stereo not loaded": the streams write no stereo register, so both sides carry every channel; not "another part's state taken" nor "the levels not yet taken kept": it never tries either) |

Per rung 1 file: contract 5, capture 5, manuals 13, community 13, provisional 16, tms9919 10,
state 14 of 42. For the first six files these are the reference's own counts; `state.rs`'s 14
are the 13 save-state faults carried and "outputs saved from counters", where the reference's
14 include the short list. For the 27 faults older than the save states the same files catch
the same faults, fault by fault (checked against `validation/faults.py` under PyPy, 2026-12-22).
The fault "the core ignores the variant's prescaler" replaces both
uses of `self.variant.clocks_per_tick` in `run` (Python's one `divmod`) by `CLOCKS_PER_SAMPLE`;
"divide by 8 instead of 16" now breaks the constant in `variants.rs`, where the reference moved
it.

An error in the fault harness, found and fixed on the way: the fault copies share four cargo target directories, cargo
names this crate's artifacts the same whatever directory the copy is in, and it judges freshness
by modification time. A copy's files kept their copied times, so a copy could be judged with an
artifact built from another copy. The script now stamps every file of a copy just before it
builds, while it holds its target directory alone. The table above is from after the fix.

### Speed

`cargo run --release --example speed [seconds]`: all four channels sounding (three tones, white
noise at rate 3), a `run(228)` per NTSC scan line, a volume write every line, `take_samples()`
once a frame. Measured as the reference's README measures time: seconds of the Z80's 3,579,545 Hz
clock per second of wall time. On a shared Linux machine (32 cores, load 10 to 27 during the runs):
about **1,400 to 1,650 times real time** for every part (600 s of clock in 0.42 s; 120 s in
0.072-0.077 s). 2026-12-03, after the TMS9919 row (load 30 to 40): the best of three 120 s runs
per part 1,593-1,638x for the four older parts against 1,582-1,646x for the build before it, no
difference the noise can show (single runs fell as low as 680x on both builds); the TMS9919,
with eight times the samples per second of clock, about 187x. The reference under PyPy 3.11 on the same load: 21.6 times real time (20 s of
clock in 0.93 s; script not committed, the same loop in Python).

## The Rust API a board uses

```rust
use sn76489::{
    SN76489, PSGVariant, CLOCKS_PER_SAMPLE,   // CLOCKS_PER_SAMPLE: u64 = 16
    SN76489AN, SEGA_VDP_PSG, GAME_GEAR_PSG, YM7101_PSG,
    TMS9919, SN94624,                         // the TI-99/4A's part, two names, one value
    NoTestRegister,                           // write_test's error on parts without it
    IDEAL_VOLUME_TABLE, VARIANTS, variant,    // the ideal curve; the five parts; by name
};

let mut psg = SN76489::new(SEGA_VDP_PSG);      // Python: SN76489(SEGA_VDP_PSG)
let mut sg = SN76489::with_silent_start(SN76489AN, true); // SN76489(v, silent_start=True)
let default = SN76489::default();              // SN76489(): the Master System's part
psg.write(value);                              // u32, masked to a byte, as Python does
psg.write_stereo(value);                       // Game Gear port $06; ignored elsewhere
psg.write_test(debug_register_0)?;             // Mega Drive only; Err(NoTestRegister) elsewhere
psg.run(cycles);                               // u64 input clocks
let samples: Vec<(f64, f64)> = psg.take_samples(); // one (left, right) per tick, 0.0-4.0
psg.reset(false);                              // reset(silent_start=False)
psg.stereo;                                    // readable state: every field is pub
```

State a save state carries (all `pub`): `variant`, `tone: [u32; 3]`, `noise`, `volume: [u32; 4]`,
`stereo`, `latched`, `counters: [u32; 3]`, `outputs: [u32; 3]`, `noise_counter`, `noise_input`,
`lfsr`, `test` (all `u32`), `clock_remainder: u64`, `samples: Vec<(f64, f64)>`. With the `serde`
feature `SN76489` and `PSGVariant` are `Serialize`/`Deserialize`; a variant is read back only
when its name is one of the five parts' (a replaced variant keeps its part's name).
`clocks_per_tick` is not saved but read back from the named part, so a saved chip is the same
bytes as before the TMS9919 row (checked 2026-12-03: the JSON of 200 writes on each of the four
older parts identical to the build at `069f40c`; megadrive-rust and megadrive-rust-fast, which
write the PSG with bincode in their save states, build against it unchanged). A board that
replaces `clocks_per_tick` must replace it again after loading.

From the README until 2026-12-22 (moved here whole when it was shortened): The five parts are
`PSGVariant` values: `SN76489AN`, `SEGA_VDP_PSG`, `GAME_GEAR_PSG`, `YM7101_PSG` and `TMS9919`
(also named `SN94624`), which divides its input clock by 2, not 16 (`clocks_per_tick`; a pair
per 2 clocks of the TI-99/4A's 447 kHz GROMCLK). A board replaces a field with struct update
syntax, for example a measured volume curve:
`SN76489::new(PSGVariant { volume_table: measured, ..SEGA_VDP_PSG })`.
**Save states: the `serde` feature.** With `features = ["serde"]` the whole `SN76489` is
`Serialize`/`Deserialize` (every field; the variant with all its fields and its part's name).
sn76489-python's boards walk its attributes instead; this is the Rust crate's own. Without the
feature the core has no dependencies. `tests/closed_box/` holds rung 3's scripts (the
reference's own streams, written by `scripts/export_closed_box.py`) and the SHA-256 of
sn76489-python's trace of each, so `cargo test` replays rung 3 without Python.

Save states as the reference writes them (2026-12-07, sn76489-python `78ec1bf`):
`psg.save_state() -> PsgState` (the part's name, then `STATE_FIELDS` in order, the reference's
`save_state` value as a record) and `psg.load_state(&PsgState) -> Result` (another part
refused before anything changes; the levels not yet taken dropped). `tests/state.rs`: on
every part a chip saved part way and loaded into a fresh one goes on level for level; rungs 2
and 3 compare the saved values with the reference's.
colecovision-rust encodes `PsgState` as the reference's dict, and its state rung shows the
bytes equal to colecovision-python's on 44 cases. The `serde` form above is unchanged.
`variant.clocks_per_tick: u64` is the input clocks per tick: 16, or 2 on the TMS9919.
`variant.ready_clocks` is 32 on the discrete chip, 4 on the TMS9919 (PROVISIONAL, D14) and 0
on Sega's parts; the core does nothing with it.

## Suspected errors in the reference

None in behaviour. Nothing in the transcription or the four rungs turned up a case where
sn76489-python looks wrong against its own spec or comments. One note on a comment, kept
verbatim:

- `chip.py`, `write()`: the comment "A data byte while an attenuation or the noise register is
  latched writes its low bits there, as a latch byte would (spec 3.6), on the parts where it
  does anything at all." sits in the branch that **drops** the byte (taken when
  `data_byte_reaches_all_registers` is false). The behaviour is right (the test
  `test_a_data_byte_reaches_every_register_on_the_discrete_chip_too` pins it); the comment
  describes the rule the branch is the exception to, which reads as if the branch did the
  writing.

## Open items

- CI (`.github/workflows/ci.yml`) runs fmt, clippy and `cargo test --release --features
  serde` on main and pull requests. Rungs 2 and 4 need the reference checked out and are not
  part of it.
- `tests/variants.rs` checks the written-out volume table against `10f64.powf(...)` bit for
  bit. That holds with glibc's `pow` (the Linux machine the rungs run on, and GitHub's Ubuntu runners); a platform whose
  `pow` rounds differently would fail that check without the core being wrong.
- Rung 3 does not use the closed-box model's measured volume levels (the model is not run here),
  and the stand-in of `validation/as_observed.py` is not part of the core and is not
  transcribed.

## Upstream and downstream (2026-12-22)

| Who | Relation | At | Checked in |
| --- | --- | --- | --- |
| sn76489-python (public) | the reference | `78ec1bf`. After it the reference has changed only documents and one word of a comment (`variants.py` says five parts, not four) | `scripts/fetch_sn76489python.sh`; `git diff 78ec1bf --stat` there |
| megadrive-rust, megadrive-rust-fast | use the crate with the `serde` feature | no fixed commit: by path, from a checkout beside them | their `Cargo.toml` |
| colecovision-rust | uses `save_state` and `load_state` | `0311253` | its `scripts/external.sh` |

The three machines are not public. Waiting to travel from the reference: nothing in behaviour.

## Owed

- `src/variants.rs` and `src/chip.rs` open with "the four parts", the reference's words at the
  pin; there are five. The reference has corrected `variants.py` since, and not yet `chip.py`.
- `.github/workflows/ci.yml` says in a comment that `cargo test` replays "204 closed-box
  stream replays"; it is 255 since the TMS9919 row (51 streams on five parts).
- An untracked symbolic link named `sn76489-rust`, pointing at the checkout itself, sits in the
  main checkout's root (seen 2026-12-22; not in git).
