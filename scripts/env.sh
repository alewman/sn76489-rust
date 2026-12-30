# SPDX-License-Identifier: MIT
# Sourced by the rung scripts: the reference and its interpreter.
ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
REF=${SN76489_PYTHON:-"$ROOT/external/sn76489-python"}
[ -f "$REF/src/sn76489_python/chip.py" ] || { echo "no reference at $REF: run scripts/fetch_sn76489python.sh" >&2; exit 2; }
if [ -z "${PYTHON:-}" ]; then
    for candidate in "$HOME/.local/opt/pypy/bin/pypy3" "$(command -v pypy3 || true)" "$(command -v python3)"; do
        [ -n "$candidate" ] && [ -x "$candidate" ] && { PYTHON=$candidate; break; }
    done
fi
JOBS=${JOBS:-8}

# trace_binary: sets BIN, building the trace program unless BIN names one.
trace_binary() {
    if [ -z "${BIN:-}" ]; then
        (cd "$ROOT" && nice cargo build --release -q --example sn76489-trace)
        BIN="${CARGO_TARGET_DIR:-$ROOT/target}/release/examples/sn76489-trace"
    fi
    [ -x "$BIN" ] || { echo "no trace program at $BIN" >&2; exit 2; }
}

# What the reference traces depend on: the reference's revision, its files as they are now, the
# scripts here that write the streams and the traces.
reference_key() {
    echo "$(git -C "$REF" rev-parse HEAD 2>/dev/null || echo no-revision) $(cat "$REF"/src/sn76489_python/*.py "$REF/validation/closed_box.py" "$ROOT"/scripts/{lockstep_gen,lockstep_ref,export_closed_box}.py | sha256sum | cut -d' ' -f1)"
}

# reusable DONE...: whether REUSE=1 and every DONE file was written for this very reference;
# says so when it was not.
reusable() {
    [ "${REUSE:-0}" = 1 ] || return 1
    local key done
    key=$(reference_key)
    for done in "$@"; do
        [ "$(cat "$done" 2>/dev/null)" = "$key" ] || {
            echo "no reference traces for this reference in $(dirname "$done"): recording them anew"; return 1; }
    done
}

# whole WHAT DIR SCRIPT...: stop unless DIR holds a trace, not empty, of every script.
whole() {
    local what=$1 dir=$2 script; shift 2
    for script in "$@"; do
        [ -s "$dir/$(basename "$script" .txt).trace" ] || {
            echo "$what: NOT RUN: no trace of $(basename "$script" .txt) in $dir"; exit 2; }
    done
}

# emptied DIR: DIR without the traces of an earlier run, which must not be judged for this one's.
emptied() {
    mkdir -p "$1"
    find "$1" -maxdepth 1 -name '*.trace' -delete
}
