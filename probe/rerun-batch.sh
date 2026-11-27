#!/usr/bin/env bash
# Re-run every queued package with source=auto (tags -> verified commits -> runners).
cd "$(dirname "$0")/.."
rm -f runs/sweep-batch.log
run_one() {
  pkg=$(printf '%s' "$1" | tr -d '\r\n')
  uv run necro revive "$pkg" >> runs/sweep-batch.log 2>&1 || true
  echo "done $pkg $(date +%H:%M:%S)" >> runs/sweep-batch.log
}
export -f run_one
tr -d '\r' < probe/rerun-list.txt | xargs -P 4 -I {} bash -c 'run_one "$@"' _ {}
echo "ALL DONE $(date +%H:%M:%S)" >> runs/sweep-batch.log
