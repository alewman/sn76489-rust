#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Rung 3: the reference's validation streams, the 51 of validation/closed_box.py's streams(),
# replayed through both cores (never the closed-box model) on each of the five parts.
# 1. the committed scripts in tests/closed_box/ must be what scripts/export_closed_box.py
#    writes from the reference at the pin;
# 2. sn76489-python's traces and this core's must be identical byte for byte;
# 3. the same again with save states (--saves): after every run both cores take the levels,
#    save, trace the value and go on with a fresh chip that has loaded it;
# 4. `cargo test --test closed_box` (the committed SHA-256 of the reference's traces of 2).
# BIN/OURS as for rung 2 (scripts/seeded_faults.py uses them); the traces of 3 go to OURS-saves.
set -euo pipefail
source "$(dirname "$0")/env.sh"
DIR="$ROOT/external/closed_box"
mkdir -p "$DIR/ref" "$DIR/ref-saves"
if ! reusable "$DIR/ref.done" "$DIR/ref-saves.done"; then
    rm -f "$DIR/ref.done" "$DIR/ref-saves.done"
    emptied "$DIR/ref"; emptied "$DIR/ref-saves"
    mkdir -p "$DIR/scripts"
    PYTHONPATH="$REF/src" "$PYTHON" "$ROOT/scripts/export_closed_box.py" "$REF" "$DIR/scripts" >/dev/null
    for f in "$DIR"/scripts/*.txt; do
        cmp -s "$f" "$ROOT/tests/closed_box/$(basename "$f")" || { echo "tests/closed_box/$(basename "$f") is not the reference's stream"; exit 1; }
    done
    [ "$(ls "$DIR"/scripts/*.txt | wc -l)" = "$(ls "$ROOT"/tests/closed_box/*.txt | wc -l)" ] || { echo "tests/closed_box has a different number of streams"; exit 1; }
    echo "streams: $(ls "$DIR"/scripts/*.txt | wc -l) scripts, the reference's at the pin"
    ls "$DIR"/scripts/*.txt | nice xargs -P "$JOBS" -n 8 env PYTHONPATH="$REF/src" "$PYTHON" "$ROOT/scripts/lockstep_ref.py" --out-dir "$DIR/ref"
    whole "rung 3" "$DIR/ref" "$ROOT"/tests/closed_box/*.txt
    reference_key > "$DIR/ref.done"
    ls "$DIR"/scripts/*.txt | nice xargs -P "$JOBS" -n 8 env PYTHONPATH="$REF/src" "$PYTHON" "$ROOT/scripts/lockstep_ref.py" --saves --out-dir "$DIR/ref-saves"
    whole "rung 3" "$DIR/ref-saves" "$ROOT"/tests/closed_box/*.txt
    reference_key > "$DIR/ref-saves.done"
fi
trace_binary
OURS=${OURS:-"$DIR/ours"}
whole "rung 3" "$DIR/ref" "$ROOT"/tests/closed_box/*.txt
whole "rung 3" "$DIR/ref-saves" "$ROOT"/tests/closed_box/*.txt
emptied "$OURS"; emptied "$OURS-saves"
ls "$ROOT"/tests/closed_box/*.txt | nice xargs -P "$JOBS" -n 16 "$BIN" --out-dir "$OURS"
ls "$ROOT"/tests/closed_box/*.txt | nice xargs -P "$JOBS" -n 16 "$BIN" --saves --out-dir "$OURS-saves"
whole "rung 3" "$OURS" "$ROOT"/tests/closed_box/*.txt
whole "rung 3" "$OURS-saves" "$ROOT"/tests/closed_box/*.txt
status=0
"$ROOT/scripts/compare_traces.sh" "$DIR/ref" "$OURS" "rung 3 (traces)" | tail -2 || status=1
"$ROOT/scripts/compare_traces.sh" "$DIR/ref-saves" "$OURS-saves" "rung 3 (with save states)" | tail -2 || status=1
if [ -z "${SKIP_CARGO_TEST:-}" ]; then
    out=$(cd "$ROOT" && nice cargo test --release -q --test closed_box -- --nocapture 2>&1) || status=1
    echo "$out" | grep -E "closed-box traces identical|differ" || { echo "rung 3: tests/closed_box.rs said nothing of the traces"; status=1; }
fi
[ $status = 0 ] && echo "rung 3: PASS" || { echo "rung 3: FAIL"; exit 1; }
