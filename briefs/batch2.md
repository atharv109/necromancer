# Brief: funnel batch 2 prep (Codex worker)

Repo: C:/Users/athar/OneDrive/Desktop/kiroween (main). Do NOT commit/push. Do NOT start the funnel.
HARD RULE: no changes to engine/ (rules, runner, tiers, verdict logic). Only probe/funnel/ + tests.

Context: probe/funnel/overnight.sh drives steps 2-5 (step2.sh -> has-tests.jsonl, era.py -> era.jsonl,
step4.py -> revive.jsonl), guard.py (Gate ladder 8->4->2->1, drop to 4 on < 2 GB free host memory,
OomWatcher). Batch 1 = everything recorded so far. Batch 2 = `overnight.sh 6000` (target is cumulative
step-2 passes; 3000 exist). Read probe/funnel/overnight-notes.md for batch-1 decisions.

## 1. Automatic quarantine (era.py and step4.py)
Today an OOM kill / exit 137 is an infra event: the guard drops a level and the package is retried
later. Last night thgcmd (its own 2 GB container cap, not host memory) dragged the guard 4->2->1 and
was quarantined by hand (see overnight-notes.md; era.jsonl row has `quarantined: true`).
Make it automatic: record memory kills per package in `probe/funnel/oom-strikes.jsonl`
({name, step, ts, reason}). On a package's 2nd strike (any step): write its result row as not
run with `quarantined: true` and reason "quarantined: container memory cap hit twice (<step>, <step>)"
(same shape as the thgcmd row), never retry it, and do NOT drop the guard level for that 2nd strike.
Append each quarantine to `probe/funnel/quarantine.md` (name, steps, timestamps, reason). Host-memory
drops (< 2 GB free) are unchanged. Make quarantined rows count as "recorded" so the driver's
"pass recorded nothing" logic doesn't spin.

## 2. Batch boundary
`probe/funnel/batch.py mark 2` writes `probe/funnel/batches.json` with, for batch 2, the current line
counts of has-tests.jsonl, era.jsonl, revive.jsonl, has-tests-transient.jsonl (rows after those
offsets are batch 2) plus a start timestamp. Idempotent: refuses to overwrite an existing mark.

## 3. Report (probe/funnel/report.py, output only)
Keep everything it writes today, and add:
- funnel numbers (same table as now) for batch 1, batch 2, and combined;
- brought-back count per tier WITH names for batch 2 and for combined. Tiers ONLY from
  engine/tiers.py via verdict.tier / report.run_tier (BROUGHT_BACK). For a package that appears in
  probe/funnel/rerun.jsonl, its LATEST result (the rerun row) supersedes its revive.jsonl row in the
  combined view (say so in the report);
- probe/targets.md: the top 5 failure families across ALL broken packages of both batches (latest
  result per package, same family grouping and "exact error lines" table format as today), counts.
- a "Quarantined" section listing quarantine.md entries.

## Tests
tests/test_funnel_batch2.py: strike counting (1st strike = infra retry + guard drop as today, 2nd
= quarantine, no drop, never retried), batch offsets split, combined view prefers rerun rows,
targets across both batches. `uv run pytest` must pass in full. Final message: files changed,
tests, pytest line, and the exact command to start batch 2.
