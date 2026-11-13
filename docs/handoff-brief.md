> Historical: the brief this crate was built from, 2026-11-13; current state in [status.md](status.md).

# Handoff brief: sn76489-rust

## The request

A Rust transcription of the restarted pure-Python PSG core **sn76489-python** (the SN76489
and its Sega relatives), proven equivalent to it, by the method gb-apu-rust used for
gb-apu-python. Two sibling agents port ym2413-python and ym2612-python at the same time;
their directories are not touched.

## Why it exists, and the binding rules

The family's earlier sound cores were translations of GPL/LGPL C models published as MIT
and were withdrawn. sn76489-python was rebuilt from documents under the rules in its
`docs/restart.md` (rules 1-11 and the 2026-11-13 amendment). They bind this crate:

- Nothing under `/data/backup/nuked-derived/` is read (that includes the withdrawn
  `zzz-sn76489-rust` and `zzz-sn76489-rust-fast`); no Nuked `.c`/`.h` and no GPL emulator
  source anywhere on the machine. The reference repository's own git-ignored `reference/`
  holds fetched third-party code; the clone used here does not carry it, and of that
  directory only Kortink's capture file (`reference/kortink/white_noise.bin`, a hardware
  capture) is opened, by one test, as the reference's own test opens it.
- The **only source** is sn76489-python at
  `f8157f497d8a38d85c02198496761a66c1178818`: its code, tests, scripts and docs, cloned
  into the git-ignored `external/sn76489-python`.
- **Transcribe, don't redesign**: function for function, in the same order, same names
  (Rust case aside), same comments, spec citations and CHOICE/PROVISIONAL labels. Where
  Rust forces a difference the module header says so.
- If the Python looks wrong it is **not** fixed here: behaviour stays identical and the
  case goes to `docs/status.md`, "Suspected errors in the reference".
- No closed-box model is run. The reference's rung 5 (`validation/closed_box.py`) drives
  Nuked-PSG; here only its *streams* are used, through the two cores.

## Shape (modelled on gb-apu-rust)

- Package `sn76489-rust`, crate `sn76489`, edition 2021, MIT, `publish = false`.
- No dependencies by default; an optional `serde` feature makes `SN76489` (and its
  `PSGVariant`) serialisable for save states.
- `src/variants.rs` = `variants.py`, `src/chip.rs` = `chip.py`, `src/lib.rs` =
  `__init__.py`.
- `README.md`, this brief, `docs/status.md` (results with exact commands, the Rust API a
  board uses, suspected reference errors, open items).
- `scripts/rungN.sh`, `scripts/lockstep_gen.py`, `scripts/lockstep_ref.py`,
  `scripts/seeded_faults.py`, `examples/sn76489-trace.rs`.
- Minimal CI (`fmt`, `clippy -D warnings`, `cargo test --release`), main and PRs,
  concurrency cancel. Local only: no remote is created and nothing is pushed.

## The ladder (all four must pass)

1. **Rung 1**: every test in the reference's `tests/` that exercises the core,
   transcribed to `cargo test` (parametrized cases become loops). Tests about Python
   itself (PyPy's attribute limit, `__slots__`, dataclass freezing) are carried as far as
   Rust has an equivalent, and the rest are named in status.md.
2. **Rung 2**: register-stream lockstep. Seeded random and scripted scripts of writes,
   stereo writes, `write_test` (on every variant: the error must match too), resets,
   `run()` by odd amounts, every variant and replaced variant fields. Both cores print a
   trace (every sample, run-length coded but lossless, as exact float bits; the full
   state after every operation) and the traces must be identical byte for byte. The
   Python side runs under PyPy.
3. **Rung 3**: the reference's validation streams: the 51 streams of
   `validation/closed_box.py`'s `streams()`, replayed through both *cores* (never the
   model), on every variant, traced as in rung 2. Identical traces. Their scripts and
   the Python traces' SHA-256 are committed so `cargo test` replays them without Python.
4. **Rung 4**: the reference's 22 faults of `validation/faults.py`, the same rules broken
   the same way in the Rust source by `scripts/seeded_faults.py`; each must be caught by
   rung 1, 2 or 3, and the count per rung is reported.

Also: a real-time factor, release build, in the reference README's terms (seconds of the
Z80's 3,579,545 Hz clock per second of wall time).

## Working rules

- `git init`, local commits at good points, trailer
  `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. No remote, no push.
- No `rm -rf`, no `sed -i`, no forced git commands; set aside in git-ignored `trash/`.
- `target/` inside the repo (on /data); nothing large into home; no vendored crates.
- At most 8 parallel jobs.
- `cargo fmt --check` and `cargo clippy --all-targets -- -D warnings` clean.
- Chip-level judgement calls are taken and written down; policy questions are reported,
  not decided.
