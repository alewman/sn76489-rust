#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Write tests/digests.txt: what sn76489-python does, as one 64-bit digest a line, so that
``cargo test`` compares this crate with the reference with nothing fetched (tests/digests.rs).

    python3 scripts/make_digests.py            # write it
    python3 scripts/make_digests.py --check    # is it current?

It refuses a reference that is not at the commit scripts/fetch_sn76489python.sh names, or
that has changes. SN76489_PYTHON says where it is, by default external/sn76489-python.

A line is a chip, a kind of case and a digest. The chips are the five parts and ``ODD``, a
part no factory made, with the values the five never have. ``data``: the part's fields, its
state at power-on, the names of a saved state and the refusal of another part's. ``noise
R``: a write to the noise register after each of 128 numbers of ticks at rate R. ``tone``,
``any``: seeded operations from a random state: writes of every kind at any clock, runs, the
stereo and test registers, levels taken, resets, and the chip saved and loaded into a new
one. Every state field and every level, as the bits of its f64, goes into the digest after
each operation. The digests are computed from the reference's answers and hold nobody's
program or data. A digest says that something differs, not what: the rungs say that.
"""

from __future__ import annotations

import argparse
import dataclasses
import os
import re
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = Path(os.environ.get("SN76489_PYTHON") or ROOT / "external" / "sn76489-python")
DIGESTS = ROOT / "tests" / "digests.txt"
sys.path.insert(0, str(REFERENCE / "src"))  # it imports nothing, so no environment
M64 = (1 << 64) - 1
START = 0xCBF29CE484222325
PARTS = ("SN76489AN", "SEGA_VDP_PSG", "GAME_GEAR_PSG", "YM7101_PSG", "TMS9919", "ODD")
KINDS = ("data", "noise 0", "noise 1", "noise 2", "noise 3", "tone", "any")
PERIODS = (0, 1, 2, 3, 0x0F, 0x10, 0x3FE, 0x3FF)
CASES = 600
CLOCKS = (0, 1, 2, 15, 16, 17, 31, 32)


def problem() -> str | None:
    """Why the reference cannot be used, or None."""
    script = (ROOT / "scripts" / "fetch_sn76489python.sh").read_text()
    pin = re.search(r"^PIN=(\w+)$", script, re.MULTILINE)[1]
    source = REFERENCE / "src"

    def git(*arguments: str) -> str | None:
        run = subprocess.run(
            ["git", "-C", source, *arguments], capture_output=True, text=True, check=False
        )
        return None if run.returncode else run.stdout.strip()

    if not git("ls-files", "sn76489_python/chip.py"):
        return f"no reference at {REFERENCE}; run scripts/fetch_sn76489python.sh"
    head = git("rev-parse", "HEAD")
    if head != pin:
        return f"{REFERENCE} is at {head}, not at the pin {pin}"
    if git("status", "--porcelain", ".") != "":
        return f"{source} has changes beside the pin {pin}"
    return None


def mix(value: int) -> int:
    """splitmix64's output function: 64 well-mixed bits of ``value``."""
    value = (value + 0x9E3779B97F4A7C15) & M64
    value = ((value ^ (value >> 30)) * 0xBF58476D1CE4E5B9) & M64
    value = ((value ^ (value >> 27)) * 0x94D049BB133111EB) & M64
    return value ^ (value >> 31)


class Digest:
    def __init__(self) -> None:
        self.value = START

    def words(self, packed: bytes) -> None:
        value = self.value
        for (word,) in struct.iter_unpack("<Q", packed):
            value = ((value ^ word) * 0x100000001B3) & M64
            value ^= value >> 32
        self.value = value

    def numbers(self, *numbers: int) -> None:
        self.words(struct.pack(f"<{len(numbers)}Q", *numbers))

    def text(self, text: str) -> None:
        self.numbers(*text.encode(), 256)

    def levels(self, levels: list[tuple[float, float]]) -> None:
        self.numbers(len(levels))
        self.words(b"".join(struct.pack("<2d", *pair) for pair in levels))

    def state(self, chip) -> None:
        saved = chip.save_state()
        assert tuple(saved) == ("version", "variant", *chip.STATE)
        for name in chip.STATE:
            value = saved[name]
            self.numbers(*(value if type(value) is list else [value]))
        self.numbers(len(chip.samples))


def part(name: str):
    import sn76489_python

    if name != "ODD":
        return getattr(sn76489_python, name)
    return dataclasses.replace(
        sn76489_python.GAME_GEAR_PSG, name="SN76489AN", lfsr_bits=17, white_noise_taps=0x0015,
        tone_zero_period=5, power_on_attenuation=6, power_on_latch=7, noise_shift_level=0,
        data_byte_reaches_all_registers=False, test_override=True, ready_clocks=9,
        clocks_per_tick=3, volume_table=tuple(1.0 / (3 * n + 1) for n in range(16)),
    )  # fmt: skip


def data(variant, digest: Digest) -> None:
    from sn76489_python import SN76489

    for field in dataclasses.fields(variant):
        value = getattr(variant, field.name)
        if field.name == "name":
            digest.text(value)
        elif field.name == "volume_table":
            digest.words(struct.pack("<16d", *value))
        else:
            digest.numbers(int(value))
    chip = SN76489(variant)
    digest.state(chip)
    for name in ("version", *chip.STATE):
        digest.text(name)
    try:
        chip.load_state({**SN76489(variant, silent_start=True).save_state(), "variant": "another"})
    except ValueError:
        digest.text("refused")
    digest.state(chip)
    digest.state(SN76489(variant, silent_start=True))


def noise(variant, rate: int, digest: Digest) -> None:
    """A write to the noise register at every phase of the divider and of tone 2."""
    from sn76489_python import SN76489

    for ticks in range(128):
        r = mix(ticks << 8 | rate)
        chip = SN76489(variant)
        for value in (
            0xC0 | r & 15,
            r >> 4 & 1,
            0xFF if r & 0x100 else 0xF0,
            0xE0 | r >> 6 & 4 | rate,
        ):
            chip.write(value)
        chip.run(ticks * variant.clocks_per_tick)
        chip.write(0xE0 | r >> 12 & 15)
        chip.run(150 * variant.clocks_per_tick)
        digest.levels(chip.take_samples())
        digest.state(chip)


def begin(variant, r: list[int]):
    """A chip in a random state: any register, any place of any counter."""
    from sn76489_python import SN76489

    def period(at: int) -> int:  # 0 to 1023, half of the time one of the edges
        value = r[0] >> at & 0x7FF
        return PERIODS[value & 7] if value & 0x400 else value & 0x3FF

    chip = SN76489(variant)
    other = chip.save_state()
    other.update(
        tone=[period(0), period(11), period(22)],
        noise=r[1] & 7,
        volume=[r[1] >> at & 15 for at in (4, 8, 12, 16)],
        stereo=r[1] >> 20 & 0xFF,
        latched=r[1] >> 28 & 7,
        counters=[period(33), period(44), r[0] >> 55 & 7],
        outputs=[r[1] >> at & 1 for at in (32, 33, 34)],
        noise_counter=r[1] >> 36 & 0x7F,
        noise_input=r[1] >> 35 & 1,
        lfsr=(r[2] & (1 << variant.lfsr_bits) - 1) or 1,
        test=r[2] >> 32 & 7 if r[2] >> 35 & 3 == 0 else 0,
        clock_remainder=(r[2] >> 40) % variant.clocks_per_tick,
    )
    chip.load_state(other)
    return chip


def operations(variant, tones: bool, case: int, digest: Digest) -> None:
    seed = mix(case << 1 | tones)
    chip = begin(variant, [mix(seed ^ n) for n in range(3)])
    digest.state(chip)
    for number in range(24):
        r = mix(seed ^ 0x100 + number)
        what, value, few = r & 15, r >> 8 & 0x3FF, r >> 20 & 7
        if tones and what < 8:  # a whole tone value, in its two bytes
            period = PERIODS[few] if r >> 24 & 1 else value
            chip.write(0x80 | (r >> 28) % 3 << 5 | period & 15)
            chip.write(period >> 4)
        elif what < 4:
            chip.write(value)
        elif what < 6:
            chip.write(0xE0 | value & 15)
        elif what < 8:
            chip.write(0x90 | value & 0x6F)
        elif what < 12:
            ticks = r >> 32 & (0x7F if what < 11 else 0x3FF)
            chip.run(CLOCKS[few] if what == 8 else ticks * variant.clocks_per_tick + few)
        elif what == 12:
            chip.write_stereo(value)
        elif what == 13:
            try:
                chip.write_test(value << 6)
            except AttributeError as error:
                digest.text(str(error))
        elif what == 14:
            digest.levels(chip.take_samples())
        elif few == 0:
            chip.reset(silent_start=value & 1 == 1)
        else:  # saved, and loaded into a chip that was doing something else
            saved = chip.save_state()
            digest.text(saved["variant"])
            digest.numbers(saved["version"])
            chip = begin(variant, [mix(r ^ n) for n in range(3)])
            chip.run(value)
            chip.load_state(saved)
        digest.state(chip)
    chip.run(20 * variant.clocks_per_tick)
    digest.levels(chip.take_samples())
    digest.state(chip)


def line(name: str, kind: str) -> str:
    variant, digest = part(name), Digest()
    if kind == "data":
        data(variant, digest)
    elif kind[:5] == "noise":
        noise(variant, int(kind[6:]), digest)
    else:
        for case in range(CASES):
            operations(variant, kind == "tone", case, digest)
    return f"{name} {kind} {digest.value:016x}\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--check", action="store_true", help="exit 1 if the file is not current")
    args = parser.parse_args()
    if reason := problem():
        print(f"make_digests: NOT RUN: {reason}", file=sys.stderr)
        return 2
    text = "".join(line(name, kind) for name in PARTS for kind in KINDS)
    if args.check:
        current = DIGESTS.exists() and DIGESTS.read_text() == text
        print(f"{DIGESTS.relative_to(ROOT)} is {'current' if current else 'NOT current'}")
        return 0 if current else 1
    DIGESTS.write_text(text)
    print(f"wrote {len(PARTS) * len(KINDS)} digests to {DIGESTS.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
