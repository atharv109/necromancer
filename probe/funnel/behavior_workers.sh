#!/usr/bin/env bash
# Run one herdr worker (Claude Haiku) per batch file that has no .done yet,
# LANES at a time. Each worker follows behavior-worker-brief.md and writes
# batches/<b>.done when finished; a worker is killed after CAP_S seconds.
#   bash probe/funnel/behavior_workers.sh            (from the repo root)
set -u
cd "$(dirname "$0")/../.."
LANES=${LANES:-4}
CAP_S=${CAP_S:-2400}
export CAP_S

one() {
  b=$1                                   # e.g. b007
  done_f=probe/funnel/batches/$b.done
  [ -f "$done_f" ] && return 0
  name=bw-$b
  hc kill "$name" >/dev/null 2>&1
  hc rm "$name" >/dev/null 2>&1
  hc run --bg --outlive-parent --name "$name" --cwd "$PWD" claude --model haiku \
    "Read probe/funnel/behavior-worker-brief.md and follow it exactly. Your batch file is probe/funnel/batches/$b.txt. Do not start subagents and do not use hc send. When the whole batch is done, write one line 'OK=<n> SKIPPED=<n>' to probe/funnel/batches/$b.done and stop." \
    >/dev/null 2>&1 || { echo "$b: launch failed"; return 0; }
  waited=0
  while [ ! -f "$done_f" ] && [ "$waited" -lt "$CAP_S" ]; do
    sleep 30; waited=$((waited + 30))
  done
  sleep 5
  hc kill "$name" >/dev/null 2>&1
  echo "$b: $( [ -f "$done_f" ] && cat "$done_f" || echo 'TIMEOUT (no .done)' ) after ${waited}s"
}
export -f one

ls probe/funnel/batches/ | sed -n 's/^\(b[0-9]*\)\.txt$/\1/p' | sort | xargs -P "$LANES" -I{} bash -c 'one {}'
echo "ALL BATCHES DONE"
