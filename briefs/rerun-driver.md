# Brief: re-run driver for the broken-on-3.13 set (Codex worker)

Repo: C:/Users/athar/OneDrive/Desktop/kiroween (main). Do NOT commit/push. WRITE the driver and its
tests; do NOT start the real re-run (it waits for rule r011, which isn't merged yet). A dry-run that
prints the selected package list and the exact commands is required.

## Which packages (312 total, expected)
1. The 280 that broke on 3.13 in the funnel: rows of `probe/funnel/revive.jsonl` (engine verdicts from
   step 4; see `probe/funnel/step4.py` and `probe/funnel/report.py` for how rows/tiers are read)
   whose audited tier (`report.run_tier` / `engine.tiers.tier_of_run`) is one of: revived,
   revived (tests modernized), restored to era, alive (matches era), alive (no rule applied),
   partial, failed, blocked. i.e. every engine-run package EXCEPT already_works /
   engine_abort / version_mismatch. Print the count; it should be 280 (4+8+3+30+205+30).
2. The 32 c001 packages whose behavior tier is
   "failed: breaks on 3.13 before behavior-match (install/import)" (`report.btier` over
   `probe/funnel/behavior-revive.jsonl`). These re-run with `--calls` exactly as
   `probe/funnel/behavior_match.py run_one` does.
If the counts differ from 280 / 32, print why and continue with what the selection gives.

## How to run each
Reuse the exact invocations already used: step4.py (era baseline via `--era`, the funnel's era row)
for group 1, behavior_match.run_one for group 2. Reuse probe/funnel/guard.py (ladder 8->4->2->1,
drop to 4 on < 2 GB free host memory) and probe/funnel/common.py helpers. Concurrency starts at 8.
Do not duplicate those modules' logic: import them.

## Output (never overwrite the original funnel files)
- `probe/funnel/rerun.jsonl`: one row per package: name, group (tests|c001), run_id, verdict status,
  tier (verdict.tier from the new run), source (sdist|git + note from the last run_started),
  rules applied (rule ids), and the ORIGINAL tier for comparison.
- Resumable: skip names already in rerun.jsonl; transient infra failures (docker/network) go to
  `rerun-transient.jsonl` and get retried on the next pass, like overnight.sh does.
- `probe/funnel/rerun.py report` writes `probe/rerun-report.md`: counts per tier before vs after,
  a "moved" table (name, before tier -> after tier, rules applied, source note), and for each
  brought-back tier (revived, revived (tests modernized), revived (behavior-matched),
  restored to era) the count and every name. Brought-back tiers come ONLY from engine/tiers.py
  (verdict.tier); never recompute them differently.

## CLI
`uv run --no-sync python probe/funnel/rerun.py select|dry-run|run [N]|report`

## Tests
tests/test_funnel_rerun.py: selection over small fixture jsonl rows (both groups, excluded tiers),
resume skipping, report tier counting + brought-back name lists. `uv run pytest` must pass in full.

Final message: files written, the dry-run counts (group 1, group 2) and the first 5 commands, pytest line.
