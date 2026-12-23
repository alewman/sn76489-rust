#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Write lockstep scripts for rung 2: seeded random and scripted call sequences that
scripts/lockstep_ref.py (sn76489-python) and examples/sn76489-trace.rs (this core) both run.

    python3 scripts/lockstep_gen.py OUT_DIR [--count 64] [--seed 1] [--steps 400]

``--count`` scripts per part (the five parts), each about ``--steps`` operations; a quarter of
them also replace fields of the part first, as a board's ``dataclasses.replace`` would. A
quarter as many again have save-state operations among the others. The scripted ones are added
once per part. Script lines:

    variant NAME                 SN76489AN, SEGA_VDP_PSG, GAME_GEAR_PSG, YM7101_PSG or TMS9919
    field NAME VALUE ...         replace a field (volume_table: sixteen f64s as 16-hex-digit bits)
    new SILENT                   construct the chip (silent_start 0 or 1); after the fields
    run N | w V | s V | t V      run(N), write(V), write_stereo(V), write_test(V)
    reset SILENT                 reset(silent_start)
    take | state                 traced: take_samples(), and every state field
    save                         save_state(), traced and kept
    load                         load_state(the kept state) into the chip as it stands
    restore SILENT               a fresh chip (silent_start 0 or 1) loads the kept state and
                                 takes the chip's place
    refuse PART                  load_state(the kept state, naming PART instead); traced
"""

from __future__ import annotations

import argparse
import random
import struct
from pathlib import Path

PARTS = ("SN76489AN", "SEGA_VDP_PSG", "GAME_GEAR_PSG", "YM7101_PSG", "TMS9919")


def bits(x: float) -> str:
    return "%016x" % struct.unpack("<Q", struct.pack("<d", x))[0]


class Script:
    def __init__(self, rng: random.Random, part: str) -> None:
        self.rng = rng
        self.lines = [f"variant {part}"]

    def emit(self, line: str) -> None:
        self.lines.append(line)

    def fields(self) -> None:
        """Replace some of the part's fields, within what the core indexes safely."""
        rng = self.rng
        if rng.random() < 0.5:
            self.emit(f"field power_on_latch {rng.randrange(8)}")
        if rng.random() < 0.4:
            self.emit(f"field data_byte_reaches_all_registers {rng.randrange(2)}")
        if rng.random() < 0.4:
            self.emit(f"field noise_shift_level {rng.randrange(2)}")
        if rng.random() < 0.4:
            self.emit(f"field tone_zero_period {rng.choice([1, 2, 7, 1024, 0x3FF])}")
        if rng.random() < 0.4:
            self.emit(f"field power_on_attenuation {rng.randrange(16)}")
        if rng.random() < 0.3:
            self.emit(f"field stereo {rng.randrange(2)}")
        if rng.random() < 0.3:
            self.emit(f"field test_override {rng.randrange(2)}")
        if rng.random() < 0.3:
            width = rng.randrange(2, 18)
            self.emit(f"field lfsr_bits {width}")
            self.emit(f"field white_noise_taps {rng.randrange(1, 1 << width)}")
        if rng.random() < 0.4:
            table = [rng.random() for _ in range(15)] + [rng.choice([0.0, rng.random()])]
            self.emit("field volume_table " + " ".join(bits(x) for x in table))

    def clocks(self) -> int:
        roll = self.rng.random()
        if roll < 0.3:
            return self.rng.randrange(0, 16)
        if roll < 0.8:
            return self.rng.randrange(0, 2000)
        if roll < 0.97:
            return self.rng.randrange(2000, 40000)
        return self.rng.randrange(40000, 400000)

    def byte(self) -> int:
        rng = self.rng
        roll = rng.random()
        if roll < 0.45:
            return 0x80 | (rng.randrange(8) << 4) | rng.randrange(16)
        if roll < 0.75:
            return rng.randrange(0x40) if rng.random() < 0.5 else rng.randrange(4)
        if roll < 0.95:
            return 0x90 | (rng.randrange(4) << 5) | rng.randrange(16)
        return rng.randrange(1 << 12)  # wider than a byte: write() masks it

    def random_ops(self, steps: int) -> None:
        rng = self.rng
        for _ in range(steps):
            roll = rng.random()
            if roll < 0.40:
                self.emit(f"w {self.byte()}")
            elif roll < 0.75:
                self.emit(f"run {self.clocks()}")
            elif roll < 0.80:
                self.emit(f"s {rng.randrange(256) if rng.random() < 0.9 else rng.randrange(1 << 12)}")
            elif roll < 0.85:
                self.emit(f"t {rng.randrange(1 << 16)}")
            elif roll < 0.86:
                self.emit(f"reset {rng.randrange(2)}")
            elif roll < 0.93:
                self.emit("take")
            else:
                self.emit("state")
        self.emit("state")
        self.emit("take")

    def saving_ops(self, steps: int) -> None:
        """Random operations with save-state ones among them, levels not yet taken included."""
        rng = self.rng
        first = len(self.lines)
        self.random_ops(steps)
        ops, self.lines = self.lines[first:], self.lines[:first]
        self.emit("save")
        for op in ops:
            roll = rng.random()
            if roll < 0.08:
                self.emit("save")
            elif roll < 0.13:
                self.emit(f"restore {rng.randrange(2)}")
            elif roll < 0.15:
                self.emit("load")
            elif roll < 0.18:
                self.emit(f"refuse {rng.choice(PARTS)}")
            self.emit(op)
        self.emit("save")


def tone(channel: int, value: int) -> list[str]:
    return [f"w {0x80 | (channel << 5) | (value & 0x0F)}", f"w {(value >> 4) & 0x3F}"]


def scripted(part: str) -> dict[str, list[str]]:
    """Fixed sequences over the behaviours the tests name, each ending traced."""
    out: dict[str, list[str]] = {}
    head = [f"variant {part}", "new 0"]
    # every tone value of interest on every channel, run by odd amounts
    lines = list(head)
    for channel in range(3):
        lines.append(f"w {0x90 | (channel << 5)}")
        for value in (0, 1, 2, 3, 4, 15, 16, 254, 0x3FF):
            lines += tone(channel, value) + ["run 4097", "take", "state", "run 333", "take"]
    out["tones"] = lines
    # every noise control, with the third tone at several values, and rewrites of the same
    lines = list(head) + ["w 240"]
    for tone2 in (0, 1, 2, 7, 37):
        lines += tone(2, tone2)
        for control in range(8):
            lines += [f"w {0xE0 | control}", "run 20011", "take", "state", f"w {0xE0 | control}",
                      "run 1601", "take", f"w {control}", "run 977", "take", "state"]  # fmt: skip
    out["noise"] = lines
    # the test override, every source, on and off, under all four channels
    lines = list(head)
    for channel, attenuation in enumerate((2, 5, 8, 11)):
        lines += tone(channel, 3 + channel) + [f"w {0x90 | (channel << 5) | attenuation}"]
    lines.append("w 228")
    for source in range(4):
        lines += [f"t {0x0200 | (source << 10)}", "run 3203", "take", "state",
                  f"t {source << 10}", "run 3203", "take", "state"]  # fmt: skip
    out["test"] = lines
    # stereo: every single bit, then every value in steps
    lines = list(head)
    for channel in range(3):
        lines += tone(channel, 1 + channel)
    lines.append("w 231")
    for channel in range(4):
        lines.append(f"w {0x90 | (channel << 5) | (2 * channel)}")
    for value in [1 << b for b in range(8)] + list(range(0, 256, 17)):
        lines += [f"s {value}", "run 517", "take"]
    out["stereo"] = lines
    # power-on: first writes are data bytes, silent and loud starts, resets mid-run
    for silent in (0, 1):
        lines = [f"variant {part}", f"new {silent}", "w 63", "state", "run 70001", "take",
                 "reset 0", "w 5", "state", "run 16385", "take", "reset 1", "w 7", "run 99",
                 "take", "state"]  # fmt: skip
        out[f"power-on-{silent}"] = lines
    # run(0), run(1), run(15) and (16) in a row, between writes
    lines = list(head) + ["w 144"] + tone(0, 5)
    for clocks in (0, 1, 15, 16, 17, 31, 32, 33, 0, 7, 9):
        lines += [f"run {clocks}", "state", "take"]
    out["small-runs"] = lines
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("out_dir", type=Path)
    parser.add_argument("--count", type=int, default=64)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--steps", type=int, default=400)
    args = parser.parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    written = 0
    for part in PARTS:
        for index in range(args.count):
            rng = random.Random(f"{args.seed}-{part}-{index}")
            script = Script(rng, part)
            if index % 4 == 3:
                script.fields()
                # clocks_per_tick (sn76489-python 7354593) from a stream of its own, so the
                # scripts written before it existed stay as they were.
                extra = random.Random(f"{args.seed}-{part}-{index}-clocks_per_tick")
                if extra.random() < 0.5:
                    script.emit(f"field clocks_per_tick {extra.choice([1, 2, 3, 8, 16, 17])}")
            script.emit(f"new {1 if rng.random() < 0.3 else 0}")
            script.random_ops(args.steps)
            (args.out_dir / f"random-{part}-{index:03d}.txt").write_text("\n".join(script.lines) + "\n")
            written += 1
        for index in range(args.count // 4):
            # Save states (sn76489-python 78ec1bf), from streams of their own again.
            rng = random.Random(f"{args.seed}-{part}-{index}-saves")
            script = Script(rng, part)
            if index % 4 == 3:
                script.fields()
            script.emit(f"new {rng.randrange(2)}")
            script.saving_ops(args.steps)
            (args.out_dir / f"saves-{part}-{index:03d}.txt").write_text("\n".join(script.lines) + "\n")
            written += 1
        for name, lines in scripted(part).items():
            (args.out_dir / f"scripted-{part}-{name}.txt").write_text("\n".join(lines) + "\n")
            written += 1
    print(f"{written} scripts in {args.out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
