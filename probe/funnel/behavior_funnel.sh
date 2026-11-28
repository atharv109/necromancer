#!/usr/bin/env bash
# Whole behavior funnel, resumable: behavior check in the background; meanwhile
# extract/batch/workers for the candidates known so far; when the check ends,
# one more extract/batch/workers round. Writes FUNNEL WORKERS FINISHED at the end
# (behavior_engine_loop.sh stops on it).
cd "$(dirname "$0")/../.."
F=probe/funnel
uv run --no-sync python $F/era.py behavior >> $F/behavior.log 2>&1 &
check=$!
round() {
  uv run --no-sync python $F/behavior_match.py prep >> $F/behavior-prep.log 2>&1
  uv run --no-sync python $F/behavior_match.py batches >> $F/behavior-prep.log 2>&1
  bash $F/behavior_workers.sh >> $F/behavior-workers.log 2>&1
}
round
wait $check
round
echo "FUNNEL WORKERS FINISHED" >> $F/behavior-workers.log
