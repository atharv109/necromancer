## Funnel batch 2 (started 2026-11-28 evening): decisions taken without asking

No rule (`engine/rules/`), runner, tier or verdict logic was changed. Engine = main with r011, r012,
the sdist-missing-file git switch, and the tier rule (engine/tiers.py). Each choice is the
conservative option.

- **Target.** `overnight.sh 6000`: the step-2 target is cumulative and batch 1 has 3000 with-tests
  passes, so batch 2 stops at 3000 MORE. `batch.py mark 2` saved batch 1's row counts in
  `batches.json`; rows after them are batch 2. Everything already in has-tests.jsonl is skipped.
- **Concurrency.** Reset to 8 at start. Guard as in batch 1: an OOM/exit 137/docker error drops a
  level, host free memory < 2 GB drops to 4 before the next container.
- **Automatic quarantine.** A package's own container memory cap (OOM kill / exit 137) is a strike
  (`oom-strikes.jsonl`). Strike 1 = infra retry + guard drop (as before). Strike 2 (any step) =
  recorded as not run with `quarantined: true` and the reason, never retried, no guard drop;
  listed in `quarantine.md`. Docker-daemon errors and host-memory drops are NOT strikes (review fix:
  step4 first counted every infra error). thgcmd (batch 1, hand-quarantined) stays quarantined.
- **No behavior-candidate (c001) check**, same as batch 1: only the with-tests path runs; packages
  with no test files are recorded in has-tests.jsonl for later.
- **Combined view uses the latest result per package.** For the 312 re-run packages the re-run
  (rerun.jsonl, final engine) supersedes the batch-1 overnight row. Re-run rows were backfilled with
  install_ok / error / after from their run events + runs/<id>/log-tail.txt (same extraction as
  step4) so no stale batch-1 error line is used in targets.md.
- **Brought-back tiers come only from verdict.tier / engine/tiers.py.**
- **Guard floor lowered (23:31, lead on user request "lower to 1gb and do 8").** Host-memory
  floor 2 GB -> 1 GB (probe/funnel/guard.py MIN_HOST_FREE) and level reset 4 -> 8. Level 8 had held
  under 3 minutes at the 2 GB floor (22:03 host free 2.0 GB -> level 4).
- **Parallel finish (00:3x, user: "do it faster").** overnight.sh alternated era chunks of 200
  with step 4, so each chunk waited on its slowest package (up to 10 min). Replaced for steps 3-4
  by probe/funnel/fast.sh: one era pass over all remaining rows + step 4 looped beside it (one
  instance each, shared guard). Switching killed the in-flight containers; their exit 137 were
  recorded as memory strikes and dropped the guard to 4. Those 5 strikes (eurostat-deaths,
  moto-ext-s3kmspatch, modulestest, CakeApi, torchplasma) were voided (oom-strikes-void-0033.jsonl)
  and the level reset to 8; the packages are retried normally.
