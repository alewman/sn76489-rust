#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# The reference, sn76489-python, at the pin, into external/sn76489-python. It imports nothing,
# so no venv: the scripts run it with PYTHONPATH. PyPy is used when found.
# Usage: scripts/fetch_sn76489python.sh [source repo, default ../sn76489-python or the GitHub remote]
# The source defaults to the checkout beside this one when there is one; its git-ignored
# reference/ (fetched third-party files) is not cloned.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
PIN=78ec1bf6a2024eebe5b9973b3018e9ca50367298
SRC=${1:-}
if [ -z "$SRC" ]; then
    if [ -e "$ROOT/../sn76489-python/.git" ]; then SRC="$ROOT/../sn76489-python"
    else SRC=https://github.com/alewman/sn76489-python; fi
fi
DEST="$ROOT/external/sn76489-python"
mkdir -p "$ROOT/external"
[ -d "$DEST/.git" ] || git clone -q "$SRC" "$DEST"
git -C "$DEST" fetch -q origin 2>/dev/null || true
git -C "$DEST" cat-file -e "$PIN^{commit}" 2>/dev/null || {
    echo "$DEST has no commit $PIN: the clone was cut short, or its source ($SRC) is older than the pin." >&2
    echo "Move $DEST away and run this again, with https://github.com/alewman/sn76489-python as the argument." >&2
    exit 1
}
[ -z "$(git -C "$DEST" status --porcelain -- src validation)" ] || {
    echo "$DEST has local changes in src or validation, so it is not the reference at the pin:" >&2
    git -C "$DEST" status --short -- src validation >&2
    exit 1
}
git -C "$DEST" checkout -q --detach "$PIN"
echo "sn76489-python at $(git -C "$DEST" rev-parse --short HEAD) in $DEST"
