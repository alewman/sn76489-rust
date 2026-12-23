<!-- SPDX-License-Identifier: MIT -->
# Provenance

Where this crate's code came from, and the licence of each source. Written 2026-11-25 by the
family's provenance audit, wave 2, from this repository's own history, documents and comments.
No third-party source was opened to write this file.

## Verdict: clean

| Part | Source | Licence | Verdict |
| --- | --- | --- | --- |
| `src/` (`chip.rs`, `variants.rs`, `lib.rs`) | transcribed from sn76489-python alone, at `f8157f4` (now `3c5d703` after the core's 2026-11-22 history rewrite, the same code); the TMS9919 (SN94624) row carried from `7354593` on 2026-12-03 (`fc093de`'s code, `7354593` docs only); docs/status.md "How it was made" | MIT (the family's own work) | **clean** |
| Facts the comments attribute to MAME ("a medium volume tone", the Sega part's noise notes, the SN94624 "lacks the /8 divider"), to Maxim's SMS Power page, to TI's and Sega's manuals and to TI's TI-99/4A schematic and GPL Programmer's Guide | restated through the reference, each tagged PROVISIONAL or with its document | documents; MAME as a description, no code | **clean** |
| `tests/closed_box/*.txt` | the reference's `validation/closed_box.py` stream table, written out by `scripts/export_closed_box.py` as lockstep scripts (writes and run lengths only); the Nuked-PSG model it once fed was never built or run here | MIT (our own stream definitions) | **clean** |
| `tests/`, `scripts/`, `examples/` | the reference's tests transcribed; the ladder's drivers | MIT | **clean** |

What the reference rests on is recorded with its chain in sn76489-python's
`docs/provenance.md`; this crate adds no source of its own.

## How it was checked

- Commit messages (7 commits, 2026-11-13 to 2026-11-22) and docs/status.md: "No other emulator
  was read, no closed-box model was run, and nothing of the withdrawn predecessor (in Python or
  Rust) or of any GPL or LGPL emulator was opened." The only third-party file opened is
  Kortink's hardware capture, by one test, from the reference's git-ignored `reference/`.
- Every mention of an emulator in the tree (`git grep`): MAME (facts named as MAME's) and
  Nuked-PSG (named as the reference's closed box, not used here). No GPL or LGPL code, no quoted
  fragment of one, no function or variable name taken from one.
- History: every commit by the family's handle; no third-party file was ever committed.

## Notes since the audit

- **2026-12-22** (a documentation pass; no code, test or script changed). The table above stops
  at the TMS9919 row. Since then `save_state` and `load_state` were added to `src/chip.rs`, with
  `tests/psg_state.rs` (commits `070d380` and `0311253`, 2026-12-07). By their commit messages
  and docs/status.md their source is sn76489-python `78ec1bf` alone, the family's own MIT work;
  this note records that from the history and is not a new audit. No third-party source was
  opened for the pass. The README's history of the restart and its credits were kept in full.
- **2026-12-22** (the pin moved to `78ec1bf`). `tests/psg_state.rs` became `tests/state.rs`, a
  transcription of the reference's `tests/test_state.py`, and the reference's save-state faults
  joined `scripts/seeded_faults.py`: sn76489-python's own MIT work, nothing else opened.
