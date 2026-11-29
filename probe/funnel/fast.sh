#!/usr/bin/env bash
# Batch-2 finish (lead, 2026-11-29 00:3x, user: "do it faster"): step 2 is done, so run step 3
# (era.py, ALL remaining rows in one pass, no chunk barrier) and step 4 (step4.py, looped) side by
# side instead of alternating chunks. One instance of each step, so no package runs twice; both
# share the guard ($NECRO_CACHE/concurrency.txt and the configured host floor). Resumable.
F=probe/funnel; LOG=$F/overnight.log; CACHE=${NECRO_CACHE:-C:/necro-cache}
say() { echo "$(date '+%F %T') [fast] $*" | tee -a $LOG; }
cd "$(dirname "$0")/../.."
rm -f $F/.era-done
( z=0
  while [ $z -lt 2 ]; do   # two empty passes in a row: only permanent transients left
    e=$(uv run --no-sync python $F/era.py era 2>&1 | tee -a $F/era.log | sed -n 's/^DONE era recorded=\([0-9]*\).*/\1/p')
    say "era pass recorded ${e:-?}, guard level $(cat "$CACHE/concurrency.txt")"
    if [ "${e:-0}" = 0 ]; then z=$((z+1)); sleep 60; else z=0; fi
  done
  touch $F/.era-done ) &
z=0
while true; do
  done_era=0; [ -f $F/.era-done ] && done_era=1
  r=$(uv run --no-sync python $F/step4.py 2>&1 | tee -a $F/step4.log | sed -n 's/^DONE revive recorded=\([0-9]*\).*/\1/p')
  say "revive pass recorded ${r:-?}, era rows $(wc -l < $F/era.jsonl), guard level $(cat "$CACHE/concurrency.txt")"
  if [ "${r:-0}" = 0 ]; then
    if [ $done_era = 1 ]; then z=$((z+1)); [ $z -ge 2 ] && break; fi
    sleep 60
  else z=0; fi
done
wait
say "FAST DONE (steps 3-4 complete; report next)"
