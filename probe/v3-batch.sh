#!/usr/bin/env bash
# Run every package in the given list (default probe/v3-list.txt) through the
# full revive pipeline, 4 at a time. Resumable: queue-v3.py rebuilds the
# queue; this script just runs whatever the list says.
LIST="${1:-probe/v3-list.txt}"
LOG="${LOG:-runs/v3-batch.log}"
cd "$(dirname "$0")/.."
rm -f "$LOG"
run_one() {
  pkg=$(printf '%s' "$1" | tr -d '\r\n')
  uv run necro revive "$pkg" >> "$LOG" 2>&1 || true
  echo "done $pkg $(date +%H:%M:%S)" >> "$LOG"
}
export -f run_one
export LOG
tr -d '\r' < "$LIST" | xargs -P 4 -I {} bash -c 'run_one "$@"' _ {}
echo "ALL DONE $(date +%H:%M:%S)" >> "$LOG"
