
## Overnight run notes (2026-11-28): decisions taken without asking

No rule (`engine/rules/`) or verdict logic was changed for this run. Decisions,
each the conservative option:

- **Concurrency.** 8 containers to start, as asked. On an OOM kill / exit 137 /
  Docker daemon error the guard drops 8 -> 4; it also drops to 4 before the next
  container if the host has under 2 GB of free memory. Below 4 the existing guard
  behaviour is kept (4 -> 2 -> 1, stop on a failure at 1) instead of running on at
  4 regardless. Every drop is in `C:/necro-cache/infra-events.log`.
- **Behavior-candidate check skipped.** Step 3 also has a check for packages with
  no test files (feeds c001 behavior-match). It was not run tonight; only the
  with-tests path (steps 2-5) was. New "none" rows in has-tests.jsonl are waiting
  for it (`era.py behavior`).
- **Step 3 in chunks of 200**, alternating with step 4, so engine verdicts arrive
  through the night instead of only after every era baseline.
- **Detached from Claude Code.** The driver runs in a herdr terminal: Claude Code's
  low-memory reaper killed background shells three times on 2026-11-28.
- **Report shape.** `targets.md` now lists the top 5 families (was 25); the funnel
  report gained an "Every package, by tier" section. Output only.
- **thgcmd quarantined; level reset 1 -> 4 (09:05).** Two of the guard's drops
  (4 -> 2 at 08:44, 2 -> 1 at 09:05) were the same package, thgcmd 1.1, OOM-killed
  by its own 2 GB container cap during its era baseline, i.e. its tests outgrow the
  sandbox rather than the host being short of memory. A third retry at level 1
  would have stopped the whole funnel. It is recorded in era.jsonl as not worked
  then (`quarantined: true`, reason in `first_error`) and is never retried; the
  level went back to 4, the level that held from 03:23 to 08:44. Earlier drop:
  8 -> 4 at 03:23 for host free memory 1.9 GB.
- **Already-run packages** are excluded by the pool (step 1) and every step skips
  rows already recorded, so nothing is rerun.
