#!/usr/bin/env bash
# Run successive 3000-pass funnel batches on the Linux worker. Resumable.
set -u
cd "$(dirname "$0")/../.."
F=probe/funnel
CACHE=${NECRO_CACHE:-$HOME/necro-cache}
LOG=$F/vm.log
THROUGHPUT=$F/vm-throughput.log
CURRENT=$CACHE/vm-current-batch
mkdir -p "$CACHE"
say() { echo "$(date '+%F %T') $*" | tee -a "$LOG"; }
lines() { [ -f "$1" ] && wc -l < "$1" || echo 0; }
passes() { uv run --no-sync python -c "import json,sys; print(sum(json.loads(x).get('has_tests') in ('sdist','repo') for x in open(sys.argv[1], encoding='utf-8')))" "$1"; }
stopped() { [ -f "$F/STOP" ]; }

throughput() {
  h0=$(lines "$F/has-tests.jsonl"); e0=$(lines "$F/era.jsonl"); r0=$(lines "$F/revive.jsonl")
  while sleep 600; do
    h=$(lines "$F/has-tests.jsonl"); e=$(lines "$F/era.jsonl"); r=$(lines "$F/revive.jsonl")
    level=$(cat "$CACHE/concurrency.txt" 2>/dev/null || echo "${NECRO_LEVELS%%,*}")
    mem=$(awk '/^MemAvailable:/ {printf "%.1f GB", $2/1048576}' /proc/meminfo)
    echo "$(date '+%F %T') has-tests=$(((h-h0)/10))/min era=$(((e-e0)/10))/min revive=$(((r-r0)/10))/min level=$level MemAvailable=$mem" >> "$THROUGHPUT"
    h0=$h; e0=$e; r0=$r
  done
}
throughput & monitor=$!
trap 'kill "$monitor" 2>/dev/null || true' EXIT INT TERM

while ! stopped; do
  if [ -f "$CURRENT" ]; then
    read N target < "$CURRENT"
    say "resuming unfinished batch $N with target $target"
  else
    N=$(uv run --no-sync python -c "import json; from pathlib import Path; p=Path('$F/batches.json'); d=json.loads(p.read_text()) if p.exists() else {}; print(max(map(int,d), default=0)+1)")
    start=$(passes "$F/has-tests.jsonl")
    target=$((start + 3000))
    echo "$N $target" > "$CURRENT"
  fi
  # Safe across a crash on either side of the mark: the newest mark is reusable.
  uv run --no-sync python "$F/batch.py" mark "$N" >> "$LOG" 2>&1
  say "marked batch $N with target $target"

  last=-1
  while ! stopped; do
    now=$(passes "$F/has-tests.jsonl")
    [ "$now" -ge "$target" ] && break
    if [ "$now" = "$last" ]; then
      say "batch $N step 2 made no progress at $now passes; retrying"
      sleep 60
    fi
    last=$now
    say "batch $N step 2: $now of $target passes"
    bash "$F/step2.sh" "$target" >> "$F/step2.log" 2>&1 || say "step 2 exited rc=$?"
  done
  stopped && break

  say "batch $N starting fast steps 3-4"
  bash "$F/fast.sh" >> "$LOG" 2>&1
  stopped && break

  uv run --no-sync python "$F/report.py" >> "$LOG" 2>&1
  stopped && break

  read h0 e0 r0 <<< "$(uv run --no-sync python -c "import json; d=json.load(open('$F/batches.json'))[str($N)]['offsets']; print(d.get('has-tests.jsonl',0),d.get('era.jsonl',0),d.get('revive.jsonl',0))")"
  h=$(( $(lines "$F/has-tests.jsonl") - h0 ))
  e=$(( $(lines "$F/era.jsonl") - e0 ))
  r=$(( $(lines "$F/revive.jsonl") - r0 ))
  git add "$F"/*.jsonl "$F"/*.log "$F/batches.json" probe/funnel-report.md probe/targets.md \
    probe/behavior-candidates.md probe/behavior-match.md runs 2>/dev/null || true
  git commit -q -m "funnel-vultr batch $N: $h checked, $e era baselines, $r engine verdicts" \
    && say "committed batch $N: $h checked, $e era, $r revive" \
    || say "batch $N commit had no changes or failed"
  git push -q origin funnel-vultr && say "pushed through batch $N" \
    || say "push failed; it will be retried with the next batch"
  rm -f "$CURRENT"
done
say "STOP observed between steps; exiting"
