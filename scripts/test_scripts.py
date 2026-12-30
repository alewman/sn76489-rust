#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Offline tests of the rung scripts themselves: python3 scripts/test_scripts.py

Each works in a temporary folder with stand-ins for the reference, its interpreter and the trace
program, so nothing is fetched or built.
"""

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent

# Both stand-ins write, for each script named, a trace: the reference's holds its source text.
WRITER = """#!/bin/bash
while [ $# -gt 0 ]; do case $1 in
  --out-dir) out=$2; shift;; *.txt) names+=("$1");; esac; shift; done
for n in "${names[@]}"; do echo "r %s" > "$out/$(basename "$n" .txt).trace"; done
"""


class Scripts(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        shutil.copytree(SCRIPTS, self.root / "scripts")
        self.source = self.root / "external/sn76489-python/src/sn76489_python/chip.py"
        self.source.parent.mkdir(parents=True)
        self.source.write_text("one\n")
        closed_box = self.root / "external/sn76489-python/validation/closed_box.py"
        closed_box.parent.mkdir()
        closed_box.write_text("")
        self.program("python", WRITER % f'$(cat "{self.source}")')
        self.program("trace", WRITER % "one")

    def program(self, name, text):
        (self.root / name).write_text(text)
        (self.root / name).chmod(0o755)

    def rung2(self, **env):
        env = {"PYTHON": str(self.root / "python"), "BIN": str(self.root / "trace"), **env}
        command = [str(self.root / "scripts/rung2.sh"), "1", "1", "2"]
        return subprocess.run(command, env={**os.environ, **env}, capture_output=True, text=True)

    def test_reuse_only_while_the_reference_is_the_same(self):
        self.assertEqual(self.rung2().returncode, 0)
        same = self.rung2(REUSE="1")
        self.assertEqual(same.returncode, 0)
        self.assertNotIn("anew", same.stdout)
        self.source.write_text("two\n")
        changed = self.rung2(REUSE="1")
        self.assertEqual(changed.returncode, 1)
        self.assertIn("recording them anew", changed.stdout)

    def test_rung4_says_why_it_cannot_start(self):
        self.program("trace", WRITER % "another answer")
        env = {**os.environ, "PYTHON": str(self.root / "python"), "BIN": str(self.root / "trace")}
        command = [str(self.root / "scripts/rung4.sh")]
        result = subprocess.run(command, env=env, capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn("rung2 fails without a fault", result.stdout)

    def test_nothing_written_is_not_a_pass(self):
        self.assertEqual(self.rung2().returncode, 0)
        self.program("trace", "#!/bin/bash\n")
        silent = self.rung2(REUSE="1")  # the first run's traces are there, and are not judged
        self.assertEqual(silent.returncode, 2)
        self.assertIn("NOT RUN: no trace of", silent.stdout)
        self.program("python", "#!/bin/bash\n")
        self.assertEqual(self.rung2().returncode, 2)

    def test_no_trace_program_is_not_a_difference(self):
        result = self.rung2(BIN="/nonexistent")
        self.assertEqual(result.returncode, 2)
        self.assertIn("no trace program", result.stderr)

    def test_fetch_refuses_an_edited_or_partial_reference(self):
        shutil.rmtree(self.root / "external/sn76489-python")
        git = ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-C"]
        origin = self.root / "origin"
        (origin / "src").mkdir(parents=True)
        (origin / "src/a").write_text("a")
        for args in (["init", "-q"], ["add", "."], ["commit", "-qm", "a"]):
            subprocess.run([*git, str(origin), *args], check=True)
        head = subprocess.check_output([*git, str(origin), "rev-parse", "HEAD"], text=True).strip()
        script = self.root / "scripts/fetch_sn76489python.sh"
        text = script.read_text()

        def fetch(pin):
            pinned = [f"PIN={pin}" if ln.startswith("PIN=") else ln for ln in text.splitlines()]
            script.write_text("\n".join(pinned) + "\n")
            return subprocess.run([str(script), str(origin)], capture_output=True, text=True)

        self.assertEqual(fetch(head).returncode, 0)
        self.assertIn("has no commit", fetch("1" * 40).stderr)
        (self.root / "external/sn76489-python/src/a").write_text("b")
        self.assertIn("local changes", fetch(head).stderr)


if __name__ == "__main__":
    unittest.main()
