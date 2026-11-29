# Brief: run the funnel on a Linux VM (Codex worker)

Worktree: C:/Users/athar/OneDrive/Desktop/necromancer-vultr, branch funnel-vultr (from main 8994f0a).
Work ONLY here. Do NOT commit/push. HARD RULE: no changes under engine/ (rules, runner, tiers,
verdict logic) -- same engine as the laptop. Only probe/funnel/ + tests/ (+ this brief).
Never touch probe/funnel/vultr-destroy.sh.

Target host: Ubuntu 24.04, 32 vCPU, 62 GB RAM, user `necro` (docker group), repo at
~/necromancer, uv at ~/.local/bin/uv. No herdr (`hc`) there. The laptop (Windows) must keep working
exactly as before.

## 1. Portability (probe/funnel/)
- `common.CACHE`: env `NECRO_CACHE`, default `C:/necro-cache` on Windows, `~/necro-cache` elsewhere.
  Replace every hard-coded `C:/necro-cache` / `C:/` in probe/funnel/*.py and *.sh (overnight.sh,
  step2.sh, fast.sh, era.py, step4.py, pool.py, behavior_match.py, common.disk_low) with it
  (shell: `${NECRO_CACHE:-C:/necro-cache}`; disk check on the CACHE's filesystem).
- `guard.host_free_bytes`: keep the Windows ctypes path; on Linux read MemAvailable from
  /proc/meminfo. `tell_lead`: no-op (log only) when `hc` isn't on PATH.
- Guard levels: env `NECRO_LEVELS` (comma list, default "8,4,2,1"), env `NECRO_TIGHT_LEVEL`
  (level the host-memory floor drops to; default 4) and `NECRO_MIN_HOST_FREE_GB` (default 1, the
  laptop's current value). On the VM: NECRO_LEVELS=24,12,8,4,2,1, NECRO_TIGHT_LEVEL=12,
  NECRO_MIN_HOST_FREE_GB=4. START = first level.

## 2. Batch driver: probe/funnel/vm-batches.sh
Loop, batch after batch, until a stop file `probe/funnel/STOP` exists (checked between steps):
  1. next batch number N = 1 + max key in probe/funnel/batches.json; `batch.py mark N` (idempotent:
     on resume, an existing mark for an unfinished batch is reused, not an error).
  2. step 2 until has-tests passes reach (passes at batch start + 3000), using step2.sh as overnight.sh
     does (staging dir under $NECRO_CACHE).
  3. steps 3-4 exactly like probe/funnel/fast.sh (one era pass over all remaining rows + step4 loop
     beside it; reuse fast.sh, don't copy it).
  4. report.py, then `git add` the funnel jsonl/logs/reports/runs (same set overnight.sh commits) and
     commit "funnel-vultr batch N: ..." with the batch's numbers, `git push origin funnel-vultr`.
     A push failure is logged and retried next batch, never fatal.
  Resumable: rerunning vm-batches.sh after a crash/reboot continues the unfinished batch.
  Logs to probe/funnel/vm.log. A throughput line every 10 min (has-tests checked/min, era/min,
  revive/min, guard level, MemAvailable) to probe/funnel/vm-throughput.log.
- probe/funnel/vm-start.sh: `tmux new -d -s funnel` running vm-batches.sh with the VM env vars above
  (no-op if the session exists).
- The engine's docker images (engine/sandbox.py builds them on demand; era.py uses `necro-era:3.8`):
  check how the laptop got them and make the first VM run build them (a `vm-setup.sh` step is fine).

## 3. probe/funnel/partition.md
Write it: no laptop batch; the VM runs ALL remaining batches starting at pool row offset 20395
(0-based line index in probe/funnel/pool.jsonl; first VM row `bluesnow`), i.e. the first row after
batch 2's slice (last checked index 20394). The 187 earlier rows that are still transient in
has-tests-transient.jsonl are retried by the VM (no other machine runs them, so no overlap).
Step 2 already walks the pool in order skipping checked names; add a guard so the VM's step 2 never
selects a row below offset 20395 except those 187 transients.

## Tests
Update/add tests (tests/test_funnel_*.py) for: CACHE env, Linux MemAvailable parsing, levels from
env, tell_lead without hc, batch mark reuse on resume, partition guard. `uv run pytest` must pass in
full on Windows. Final message: files changed, tests, pytest line, and the exact VM commands.
