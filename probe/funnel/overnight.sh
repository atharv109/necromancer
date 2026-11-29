#!/usr/bin/env bash
# Overnight funnel, steps 2-5, from main. Resumable: every step skips rows already
# in its jsonl state and retries its *-transient.jsonl rows, so rerunning this
# script after a kill picks up where it stopped.
#   bash probe/funnel/overnight.sh [target]     (target: step-2 passes, default 3000)
# Step 2 (network only, one container) runs in the background; steps 3 and 4
# alternate on whatever step 2 has produced so far (step 3 in chunks of 200 so
# step 4 keeps pace). Concurrency: probe/funnel/guard.py (8 -> 4 -> 2 -> 1).
# When nothing is left: report.py, then commit and push.
set -u
cd "$(dirname "$0")/../.."
F=probe/funnel
CACHE=${NECRO_CACHE:-C:/necro-cache}
S=$CACHE/step2/probe/funnel
TARGET=${1:-3000}
LOG=$F/overnight.log
say() { echo "$(date '+%F %T') $*" | tee -a "$LOG"; }
passes() { python -c "
import json,sys
n=0
for l in open(sys.argv[1],encoding='utf-8'):
    try: n+=json.loads(l)['has_tests'] in ('sdist','repo')
    except Exception: pass
print(n)" "$1"; }

step2_loop() {
  # rerun step 2 while it is short of the target and the last run made progress
  last=-1
  while true; do
    n=$(passes $F/has-tests.jsonl)
    [ "$n" -ge "$TARGET" ] && break
    [ "$n" = "$last" ] && { say "step 2 stopped at $n passes (no progress: pool exhausted or network down)"; break; }
    last=$n
    say "step 2 start ($n of $TARGET passes)"
    bash $F/step2.sh "$TARGET" >> $F/step2.log 2>&1
    say "step 2 exited rc=$?"
  done
  touch $F/.step2-finished
}

rm -f $F/.step2-finished
say "overnight start, target $TARGET step-2 passes, guard level $(cat "$CACHE/concurrency.txt" 2>/dev/null)"
step2_loop &

while true; do
  finished=0; [ -f $F/.step2-finished ] && finished=1
  # step 2 writes its live state in the staging dir; copy it in (cut lines are skipped)
  [ -f $S/has-tests.jsonl ] && cp $S/has-tests.jsonl $S/has-tests-transient.jsonl $F/ 2>/dev/null
  # "recorded=N" counts new results; a row that keeps failing as transient (e.g. a
  # package deleted from PyPI) is retried every pass but never recorded
  e=$(uv run --no-sync python $F/era.py era 200 2>&1 | tee -a $F/era.log | sed -n 's/^DONE era recorded=\([0-9]*\).*/\1/p')
  r=$(uv run --no-sync python $F/step4.py 2>&1 | tee -a $F/step4.log | sed -n 's/^DONE revive recorded=\([0-9]*\).*/\1/p')
  say "pass: step-2 passes $(passes $F/has-tests.jsonl), era recorded ${e:-?}, revive recorded ${r:-?}, guard level $(cat "$CACHE/concurrency.txt" 2>/dev/null)"
  if [ "${e:-0}" = 0 ] && [ "${r:-0}" = 0 ]; then
    [ "$finished" = 1 ] && [ "${prev_finished:-0}" = 1 ] && break  # a full pass after step 2 ended
    sleep 120
  fi
  prev_finished=$finished
done

say "all steps done; writing report"
uv run --no-sync python $F/report.py >> $LOG 2>&1
[ -f $F/overnight-notes.md ] && cat $F/overnight-notes.md >> probe/funnel-report.md
git add probe/funnel/*.jsonl probe/funnel/overnight.log probe/funnel-report.md probe/targets.md \
  probe/behavior-candidates.md probe/behavior-match.md runs 2>/dev/null
git commit -q -m "overnight funnel steps 2-5: $(passes $F/has-tests.jsonl) packages with tests, $(wc -l < $F/era.jsonl) era baselines, $(wc -l < $F/revive.jsonl) engine verdicts" \
  && git push -q origin main && say "committed and pushed $(git log --oneline -1)" || say "commit/push failed"
say "OVERNIGHT DONE"
