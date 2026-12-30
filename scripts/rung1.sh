#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Rung 1: every test in sn76489-python's tests/ that exercises the core, transcribed
# (tests/contract.rs, capture.rs, manuals.rs, community.rs, provisional.rs, tms9919.rs,
# state.rs), then tests/digests.rs, which holds the reference's answers, after a check that the
# answers are the ones the reference at the pin gives (REF or external/sn76489-python; without
# it that check is NOT RUN, exit 2).
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
cd "$ROOT"
total=0
for t in contract capture manuals community provisional tms9919 state; do
    out=$(nice cargo test --release -q --test "$t" 2>&1) || { echo "$out"; echo "rung 1: FAIL ($t)"; exit 1; }
    n=$(echo "$out" | grep -oE '[0-9]+ passed' | grep -oE '[0-9]+')
    echo "tests/$t.rs: $n passed"
    total=$((total + n))
done
scripts/make_digests.py --check || { c=$?; echo "rung 1: tests/digests.txt not confirmed (exit $c)"; exit "$c"; }
out=$(nice cargo test --release -q --test digests 2>&1) || { echo "$out"; echo "rung 1: FAIL (digests)"; exit 1; }
n=$(echo "$out" | grep -oE '[0-9]+ passed' | grep -oE '[0-9]+') || { echo "rung 1: FAIL (no digest test ran)"; exit 1; }
echo "rung 1: PASS ($total transcribed tests, $n parts by digests)"
