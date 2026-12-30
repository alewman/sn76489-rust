#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""A gate that cannot fail proves nothing: break this core one rule at a time and check that the
ladder catches every break.

    python3 scripts/seeded_faults.py [--jobs 4] [NAME ...]
    python3 scripts/seeded_faults.py --self-test     # the runner itself: a comment must be MISSED

The faults are 40 of sn76489-python's 41 (its ``validation/faults.py`` at 78ec1bf), each the
same rule broken the same way in ``src/``, and 2 of this crate's own in the save states. The one
left out, "save states: a short list taken", cannot be written here: the state's lists are
arrays of a fixed length. Each fault is applied to a copy of the repository under
``external/faults/<name>/`` (the working tree is never touched) and judged by every rung:

- rung 1: ``cargo test`` of the seven transcribed test files (each file's verdict is kept, as
  the reference's faults.py keeps its test files');
- rung 2: the lockstep scripts against the reference's traces already written by
  ``scripts/rung2.sh`` with its defaults (run it first; the reference must be fetched);
- rung 3: the closed-box streams against the reference's traces already written by
  ``scripts/rung3.sh``, and ``cargo test --test closed_box`` (the committed hashes).

A fault is caught when any rung fails; the table says which ones did, and the totals say how
many each rung and each rung 1 file caught.

The control comes first: an unbroken copy, made as the faults' copies are, must pass every judge,
or nothing is judged (exit code 2, with what the judge said). Only a test that fails, a trace that
differs or a panic in ``src/`` is a catch. A judge stopped at its time limit or killed by a signal
has NOT JUDGED the fault, whatever the others say; a fault that does not build BREAKS; a judge that
could not run is an ERROR; each of them fails the run. A judge whose input is missing is NOT RUN, by
name, and catches nothing; the last lines say which judges ran, and what a test skipped.
"""

from __future__ import annotations

import argparse
import os
import queue
import re
import shutil
import signal
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REFERENCE = Path(os.environ.get("SN76489_PYTHON", ROOT / "external" / "sn76489-python"))
TRACES = ROOT / "external" / "lockstep" / "seed1-n64-s400"  # rung2.sh's with its defaults
STREAMS = ROOT / "tests" / "closed_box"
CLOSED_BOX = ROOT / "external" / "closed_box"  # rung3.sh's traces of them
BUILD_LIMIT = 600  # seconds
LIMIT = 300  # seconds for one judge; the control's slowest takes a few
RUNG1 = ("contract", "capture", "manuals", "community", "provisional", "tms9919", "state")

VOLUME_TABLE = """    1.0,
    0.7943282347242815,
    0.6309573444801932,
    0.5011872336272722,
    0.3981071705534972,
    0.31622776601683794,
    0.25118864315095796,
    0.19952623149688792,
    0.15848931924611134,
    0.12589254117941673,
    0.1,
    0.07943282347242814,
    0.0630957344480193,
    0.05011872336272722,
    0.03981071705534971,
    0.0,
"""
#: The table faults.py's `10 ** (-0.1 * (step + 1))` makes: each step one lower, 15 still off.
VOLUME_TABLE_SHIFTED = (
    "\n".join(VOLUME_TABLE.splitlines()[1:15]) + "\n    0.03162277660168379,\n    0.0,\n"
)

TONE_DATA = "            self.tone[channel] = (self.tone[channel] & 0x00F) | ((value & 0x3F) << 4);\n"

#: (the reference's description, file under src/, exact text, replacement, every occurrence?)
FAULTS = [
    ("discrete chip: noise taps moved", "variants.rs", '"SN76489AN", 15, 0x0003)', '"SN76489AN", 15, 0x0005)', False),
    ("discrete chip: 16 stages", "variants.rs", '"SN76489AN", 15, 0x0003)', '"SN76489AN", 16, 0x0003)', False),
    ("Sega parts: the discrete chip's taps", "variants.rs", "16, 0x0009)", "16, 0x0003)", True),
    ("Sega parts: 15 stages", "variants.rs", "16, 0x0009)", "15, 0x0009)", True),
    ("volume table shifted one step", "variants.rs", VOLUME_TABLE, VOLUME_TABLE_SHIFTED, False),
    ("data bytes to attenuation and noise ignored", "variants.rs", "data_byte_reaches_all_registers: true,", "data_byte_reaches_all_registers: false,", False),
    ("Sega parts loud at power-on", "variants.rs", "power_on_attenuation: 15,", "power_on_attenuation: 0,", False),
    ("discrete chip: tone value 0 as on Sega's", "variants.rs", "tone_zero_period: 1024,", "tone_zero_period: 1,", False),
    ("register 3 latched at power-on", "variants.rs", "power_on_latch: 0,", "power_on_latch: 3,", False),
    ("no reset of the shift register on a noise write", "chip.rs", "            self.lfsr = 1 << (self.variant.lfsr_bits - 1);\n", "", False),
    ("divide by 8 instead of 16", "variants.rs", "pub const CLOCKS_PER_SAMPLE: u64 = 16;", "pub const CLOCKS_PER_SAMPLE: u64 = 8;", False),
    ("tone period one tick long", "chip.rs", "counter0 = period0;\n", "counter0 = period0 + 1;\n", False),
    ("fixed noise rates halved", "chip.rs", "let noise_period = 0x10 << rate;", "let noise_period = 0x20 << rate;", False),
    ("noise at rate 3 shifts on both edges", "chip.rs", "shift = follows_tone && output2 == shift_level;", "shift = follows_tone;", False),
    ("periodic noise fed back like white", "chip.rs", "        } else {\n            0x0001\n", "        } else {\n            0x0003\n", False),
    ("noise bit taken one stage early", "chip.rs", "let noise_bit = lfsr & 1;", "let noise_bit = (lfsr >> 1) & 1;", False),
    ("stereo: left reads the right-hand bits", "chip.rs", "let [left0, left1, left2, left3] = side(0x10);", "let [left0, left1, left2, left3] = side(0x01);", False),
    ("tone data byte lands in the low bits", "chip.rs", "((value & 0x3F) << 4)", "(value & 0x3F)", False),
    ("latch byte does not write the tone", "chip.rs", "(self.tone[channel] & 0x3F0) | (value & 0x0F)", "self.tone[channel]", False),
    ("a new tone value restarts the count", "chip.rs", TONE_DATA, TONE_DATA + "            self.counters[channel] = 0;\n", False),
    ("test override ignored", "chip.rs", "let overridden = self.test & 1;", "let overridden = 0;", False),
    ("noise divider not kept between runs", "chip.rs", "        self.noise_counter = noise_counter;\n", "", False),
    ("TMS9919: divide by 16 as the discrete chip", "variants.rs", "    clocks_per_tick: 2,", "    clocks_per_tick: 16,", False),
    ("TMS9919: divide by 4", "variants.rs", "    clocks_per_tick: 2,", "    clocks_per_tick: 4,", False),
    ("TMS9919: READY the discrete chip's 32 clocks", "variants.rs", "    ready_clocks: 4,\n    ..SN76489AN", "    ready_clocks: 32,\n    ..SN76489AN", False),
    ("TMS9919: Sega's noise taps", "variants.rs", "    ready_clocks: 4,\n    ..SN76489AN", "    ready_clocks: 4,\n    white_noise_taps: 0x0009,\n    ..SN76489AN", False),
    ("the core ignores the variant's prescaler", "chip.rs", "self.variant.clocks_per_tick", "CLOCKS_PER_SAMPLE", True),
    ("save states: another part's state taken", "chip.rs", "if self.variant.name != s.variant {", "if false {", False),
]  # fmt: skip

# Each field of STATE left out of load_state in turn, as faults.py does it.
STATE = (
    "tone", "noise", "volume", "stereo", "latched", "counters", "outputs",
    "noise_counter", "noise_input", "lfsr", "test", "clock_remainder",
)  # fmt: skip
FAULTS += [
    (f"save states: {name} not loaded", "chip.rs", f"        self.{name} = s.{name};\n", "", False)
    for name in STATE
]

# This crate's own: Python's save_state is one loop over STATE, here it is written out field by
# field; and the levels not yet taken, which load_state drops.
FAULTS += [
    ("save states: outputs saved from counters", "chip.rs", "            outputs: self.outputs,", "            outputs: self.counters,", False),
    ("save states: the levels not yet taken kept", "chip.rs", "        self.samples.clear();\n", "", False),
]  # fmt: skip


def slug(name: str) -> str:
    return "".join(c if c.isalnum() else "-" for c in name.lower()).strip("-").replace("--", "-")


COMMENT, STEP = "/// arrives; the next level produced shows it.", "    pub fn write(&mut self, value: u32) {\n"
#: What the runner itself must say of four changes (--self-test), one after another in one target
#: directory: a real fault first, so a stale build of it would show in the comment's verdict.
SELF_TEST = [
    ("caught", FAULTS[0]),
    ("MISSED", ("a comment only", "chip.rs", COMMENT, COMMENT + " (changed)", False)),
    ("NOT JUDGED", ("every judge killed by a signal", "chip.rs", STEP, STEP + "        std::process::abort();\n", False)),
    ("BREAKS", ("does not build", "chip.rs", STEP, STEP + "        let _: u8 = \"\";\n", False)),
]

#: Every judge by its name, with the rung it belongs to and what it is.
JUDGES = {
    **{test: ("1", f"tests/{test}.rs") for test in RUNG1},
    "2": ("2", "the lockstep scripts against the reference's traces"),
    "3": ("3", "the closed-box streams against the reference's traces"),
    "closed_box": ("3", "the closed-box streams against the committed hashes"),
}


def run(cmd: list[str], cwd: Path, limit: float, env: dict | None = None) -> tuple[int | None, str]:
    """The exit code, None past the limit, and all it said. ``--jobs`` counts processes, so cargo
    builds with one."""
    env = dict(os.environ, CARGO_BUILD_JOBS="1", **(env or {}))
    process = subprocess.Popen(["nice", *cmd], cwd=cwd, env=env, text=True, errors="replace",
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)  # fmt: skip
    try:
        said, _ = process.communicate(timeout=limit)
        return process.returncode, said
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)  # the command's own children with it
        said, _ = process.communicate()
        return None, said


def verdict(code: int | None, said: str, passed: str, failed: str) -> str:
    """"passed" and "failed" only where the judge itself said so in its words."""
    if code is None:
        return "stopped at its time limit"
    if code < 0 or re.search(r"\(signal: \d+|terminated by signal", said):
        return "killed by a signal"
    if code == 0 and re.search(passed, said, re.M | re.S):
        return "passed"
    if code != 0 and re.search(failed, said, re.M | re.S):
        return "failed"
    return "could not run"


def count(directory: Path, pattern: str) -> int:
    return len(list(directory.glob(pattern)))


def missing_inputs() -> dict[str, str]:
    """The judges that cannot run here, and what each lacks."""
    missing = {}
    if not (REFERENCE / "src" / "sn76489_python" / "chip.py").is_file():
        missing["2"] = missing["3"] = f"no reference at {REFERENCE} (scripts/fetch_sn76489python.sh)"
        return missing
    scripts, traces = count(TRACES, "scripts/*.txt"), count(TRACES, "ref/*.trace")
    if not (TRACES / "ref.done").is_file() or not scripts or scripts != traces:
        missing["2"] = f"{traces} reference traces for {scripts} scripts in {TRACES} (scripts/rung2.sh)"
    streams = count(STREAMS, "*.txt")
    for part in ("ref", "ref-saves"):
        traces = count(CLOSED_BOX, f"{part}/*.trace")
        if not (CLOSED_BOX / f"{part}.done").is_file() or not streams or streams != traces:
            missing["3"] = f"{traces} reference traces for {streams} streams in {CLOSED_BOX / part} (scripts/rung3.sh)"
    return missing


def judge(
    fault: tuple | None, targets: queue.Queue, limit: float, skip: dict
) -> tuple[str, dict[str, str], str, list[str]]:
    """(the name, what each judge says, a detail or what went wrong, what tests skipped)."""
    name = fault[0] if fault else "unbroken"
    copy = ROOT / "external" / "faults" / slug(name)
    copy.mkdir(parents=True, exist_ok=True)
    for item in ("Cargo.toml", "Cargo.lock", "src", "tests", "examples"):
        source = ROOT / item
        if source.is_dir():
            shutil.copytree(source, copy / item, dirs_exist_ok=True)
            for path in (copy / item).rglob("*"):  # what an earlier run's copy had and ROOT has not
                if path.is_file() and not (ROOT / path.relative_to(copy)).exists():
                    path.unlink()
        else:
            shutil.copy2(source, copy / item)
    if fault:
        _, file, old, new, every = fault
        text = (ROOT / "src" / file).read_text()
        count = text.count(old)
        if count == 0 or (count > 1 and not every):
            return name, {}, f"fault text found {count} times in {file}", []
        (copy / "src" / file).write_text(text.replace(old, new))
    target = targets.get()
    try:
        # The copies share a few target directories, and cargo names this crate's artifacts
        # the same whatever directory it sits in; it decides freshness by modification times.
        # A copy's files keep their old times (and the fault's may predate another copy's
        # build), so cargo could reuse an artifact built from another copy. Every source file
        # is therefore stamped now, while this copy holds the target directory alone.
        for path in copy.rglob("*"):
            if path.is_file():
                os.utime(path)
        env = {
            "CARGO_TARGET_DIR": str(target),
            "SN76489_REFERENCE": os.environ.get(
                "SN76489_REFERENCE", str(ROOT.parent / "sn76489-python" / "reference")
            ),
        }
        code, said = run(["cargo", "build", "--release", "-q", "--tests", "--examples"], copy, BUILD_LIMIT, env)
        if code != 0:
            how = "stopped at its time limit" if code is None else "fails"
            return name, {"the build": how}, said.strip()[-600:], []
        says, detail, skipped = {}, "", []

        def note(name: str, code: int | None, said: str, passed: str, failed: str) -> None:
            nonlocal detail
            says[name] = verdict(code, said, passed, failed)
            if says[name] == "could not run" or (not fault and says[name] != "passed"):
                detail += f"\n--- {name}:\n{said[-3000:]}"

        for test in (*RUNG1, "closed_box"):
            code, said = run(["cargo", "test", "--release", "-q", "--test", test, "--", "--nocapture"], copy, limit, env)
            skipped += re.findall(r"skipped: .*", said)
            note(test, code, said, r"^test result: ok\. [1-9]\d* passed",
                 r"^test result: FAILED\. \d+ passed; [1-9]\d* failed")  # fmt: skip
        for rung, scripts in (("2", TRACES / "scripts"), ("3", STREAMS)):
            if rung in skip:
                continue
            code, said = run(
                [str(ROOT / "scripts" / f"rung{rung}.sh")], ROOT, limit,
                {"BIN": str(target / "release" / "examples" / "sn76489-trace"), "REUSE": "1",
                 # one set for each target directory, not for each fault
                 "OURS": str(target / f"traces{rung}"), "JOBS": "1", "SKIP_CARGO_TEST": "1"},
            )  # fmt: skip
            total = len(list(scripts.glob("*.txt")))
            note(rung, code, said, rf"{total} of {total} traces identical.*^rung {rung}: PASS$",
                 rf" of {total} traces identical.*^rung {rung}: FAIL$|^thread [^\n]* panicked at src/")  # fmt: skip
            line = next((ln for ln in said.splitlines() if " traces identical" in ln), "a panic")
            if rung == "2" and says[rung] in ("passed", "failed"):
                detail = "lockstep " + line.removeprefix("rung 2: ").split(" (")[0] + detail
        return name, says, detail, skipped
    finally:
        targets.put(target)


def sum_up(says: dict[str, str]) -> str:
    """The verdict on a fault from what its judges say."""
    if says.get("the build") == "fails":
        return "BREAKS"
    if not says or "could not run" in says.values():
        return "ERROR"
    if set(says.values()) - {"passed", "failed"}:
        return "NOT JUDGED"
    return "caught" if "failed" in says.values() else "MISSED"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--limit", type=float, default=LIMIT, help="seconds for one judge")
    parser.add_argument("--self-test", action="store_true", help="judge the runner, not the ladder")
    parser.add_argument("names", nargs="*", help="only faults whose name contains one of these")
    args = parser.parse_args()
    if args.self_test:
        faults, args.jobs = [fault for _, fault in SELF_TEST], 1
    else:
        faults = [f for f in FAULTS if not args.names or any(n in f[0] for n in args.names)]
    if not faults:
        print("no such fault")
        return 2
    targets: queue.Queue = queue.Queue()
    for i in range(args.jobs):
        targets.put(ROOT / "external" / "faults-target" / str(i))

    skip = missing_inputs()
    _, says, detail, skipped = judge(None, targets, args.limit, skip)
    if not says or set(says.values()) != {"passed"}:
        print(f"the unbroken copy FAILS, nothing is judged: {says} {detail}")
        return 2
    print(f"unbroken copy: every judge that runs passes ({detail})\n", flush=True)

    verdicts: dict[str, str] = {}
    per_rung = dict.fromkeys("123", 0)
    per_file = dict.fromkeys(RUNG1, 0)
    with ThreadPoolExecutor(args.jobs) as pool:
        futures = [pool.submit(judge, fault, targets, args.limit, skip) for fault in faults]
        for index, future in enumerate(futures, start=1):
            name, says, detail, _ = future.result()
            verdicts[name] = sum_up(says)
            failed = [n for n, what in says.items() if what == "failed"]
            files = [n for n in failed if n in RUNG1]
            rungs = sorted({JUDGES[n][0] for n in failed})
            for rung in rungs:
                per_rung[rung] += 1
            for file in files:
                per_file[file] += 1
            other = [f"{n} {what}" for n, what in says.items() if what not in ("passed", "failed")]
            print(f"{index:2d}. {verdicts[name]:6}  rungs {'+'.join(rungs) or '-':6} {name}  "
                  f"(rung 1 files: {', '.join(files) or 'none'}; {'; '.join([*other, detail])})", flush=True)  # fmt: skip
    print()
    for rung, number in per_rung.items():
        print(f"rung {rung}: catches {number} of {len(faults)}")
    for file, number in per_file.items():
        print(f"  rung 1, tests/{file}.rs: {number} of {len(faults)}")
    print("judges that ran: " + ", ".join(name for name in JUDGES if name not in skip))
    for name, why in skip.items():
        print(f"judge {name} ({JUDGES[name][1]}) NOT RUN: {why}")
    for line in dict.fromkeys(skipped):
        print(f"NOT RUN, a test in rung 1 {line}")
    if args.self_test:
        wrong = [f"{name}: {verdicts[name]}, not {want}" for want, (name, *_) in SELF_TEST if verdicts[name] != want]
        print("self-test: " + ("; ".join(wrong) or f"{len(SELF_TEST)} of {len(SELF_TEST)} as they must be"))
        return 1 if wrong else 0
    caught = sum(v == "caught" for v in verdicts.values())
    print(f"{caught} of {len(faults)} caught")
    for bad in ("MISSED", "NOT JUDGED", "BREAKS", "ERROR"):
        if bad in verdicts.values():
            print(f"  {bad}: {', '.join(n for n, v in verdicts.items() if v == bad)}")
    return 0 if caught == len(faults) else 1


if __name__ == "__main__":
    sys.exit(main())
