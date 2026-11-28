#!/usr/bin/env bash
# Engine phase: rerun behavior_match.py run every 2 min (it only takes finished
# batches); after the worker lanes print ALL BATCHES DONE, one last pass, then stop.
cd "$(dirname "$0")/../.."
while true; do
  last=0; grep -q "ALL BATCHES DONE" probe/funnel/behavior-workers.log && last=1
  uv run --no-sync python probe/funnel/behavior_match.py run
  [ "$last" = 1 ] && { echo ENGINE-LOOP-END; break; }
  sleep 120
done
