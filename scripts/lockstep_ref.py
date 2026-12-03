#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Run lockstep scripts (scripts/lockstep_gen.py, or rung 3's closed-box streams) on
sn76489-python and print the trace that examples/sn76489-trace.rs prints for this core.

    PYTHONPATH=REFERENCE/src pypy3 scripts/lockstep_ref.py SCRIPT [SCRIPT ...] [--out-dir DIR]

With one script and no --out-dir the trace goes to stdout; otherwise each script's trace is
written to DIR/<name>.trace. Trace lines:

    S tone noise volume stereo latched counters outputs noise_counter noise_input lfsr test
      clock_remainder pending      every state field, after every operation
    t ok | t err MESSAGE           what write_test did
    take COUNT RUN ...             take_samples(), run-length coded: each RUN is
                                   REPEAT*LEFT,RIGHT with the levels as their f64 bits in hex
"""

from __future__ import annotations

import dataclasses
import struct
import sys
from pathlib import Path

import sn76489_python
from sn76489_python import SN76489


def h(x: float) -> str:
    return "%016x" % struct.unpack("<Q", struct.pack("<d", x))[0]


def unh(text: str) -> float:
    return struct.unpack("<d", struct.pack("<Q", int(text, 16)))[0]


def ints(values) -> str:
    return ",".join(str(v) for v in values)


def state(psg: SN76489) -> str:
    return (
        f"S {ints(psg.tone)} {psg.noise} {ints(psg.volume)} {psg.stereo} {psg.latched} "
        f"{ints(psg.counters)} {ints(psg.outputs)} {psg.noise_counter} {psg.noise_input} "
        f"{psg.lfsr} {psg.test} {psg.clock_remainder} {len(psg.samples)}"
    )


def take(psg: SN76489) -> str:
    samples = psg.take_samples()
    out = [f"take {len(samples)}"]
    index = 0
    while index < len(samples):
        pair = samples[index]
        end = index + 1
        while end < len(samples) and samples[end] == pair:
            end += 1
        out.append(f"{end - index}*{h(pair[0])},{h(pair[1])}")
        index = end
    return " ".join(out)


INT_FIELDS = {
    "lfsr_bits", "white_noise_taps", "tone_zero_period", "power_on_attenuation",
    "power_on_latch", "noise_shift_level", "ready_clocks", "clocks_per_tick",
}  # fmt: skip
BOOL_FIELDS = {"stereo", "data_byte_reaches_all_registers", "test_override"}


def trace(lines: list[str]) -> list[str]:
    out: list[str] = []
    variant = getattr(sn76489_python, lines[0].split()[1])
    psg = None
    for line in lines[1:]:
        op, *args = line.split()
        if op == "field":
            name = args[0]
            if name == "volume_table":
                value = tuple(unh(x) for x in args[1:])
            elif name in BOOL_FIELDS:
                value = bool(int(args[1]))
            elif name in INT_FIELDS:
                value = int(args[1])
            else:
                raise ValueError(f"unknown field {name}")
            variant = dataclasses.replace(variant, **{name: value})
            continue
        if op == "new":
            psg = SN76489(variant, silent_start=bool(int(args[0])))
        elif op == "run":
            psg.run(int(args[0]))
        elif op == "w":
            psg.write(int(args[0]))
        elif op == "s":
            psg.write_stereo(int(args[0]))
        elif op == "t":
            try:
                psg.write_test(int(args[0]))
                out.append("t ok")
            except AttributeError as error:
                out.append(f"t err {error}")
        elif op == "reset":
            psg.reset(silent_start=bool(int(args[0])))
        elif op == "take":
            out.append(take(psg))
        elif op == "state":
            pass  # the state line below is written after every operation
        else:
            raise ValueError(f"unknown op {op!r}")
        out.append(state(psg))
    return out


def main() -> int:
    args = sys.argv[1:]
    out_dir = None
    if "--out-dir" in args:
        i = args.index("--out-dir")
        out_dir = Path(args[i + 1])
        del args[i : i + 2]
    for name in args:
        result = "\n".join(trace(Path(name).read_text().splitlines())) + "\n"
        if out_dir is None:
            sys.stdout.write(result)
        else:
            (out_dir / (Path(name).stem + ".trace")).write_text(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
