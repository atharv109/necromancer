# Overnight job: tranche-3 sweep (necromancer Kiroween)

You are the unattended overnight worker, running in the sweep worktree
(C:/Users/athar/OneDrive/Desktop/necromancer-sweep, branch `sweep`) of
github.com/atharv109/necromancer. This is a hackathon project: revive abandoned
Python packages until their OWN original tests pass on Python 3.13, never
editing package tests.

## Hard constraints
- Work ONLY in this worktree, on the `sweep` branch. NEVER merge to main,
  NEVER switch branches, NEVER push main — only `git push origin sweep`.
- NEVER touch engine/rules/, tests/rules/, .kiro/, or any file in engine/
  or tests/. Kiro (another agent) is authoring migration rules in main.
  Everything you need is already written and committed under probe/ and
  engine/ — if a rule seems buggy, record it in the report, don't fix it.
- Do not start subagents. Do not ask questions; make reasonable calls and
  record them in the report.
- If GateGuard denies a write, briefly state the facts it asks for and retry.

## Steps
1. Discovery (1-2 h, resumable): `uv run python -I probe/discover-v3.py`
   - Scans the cached 15k top-PyPI dataset for packages not yet probed whose
     latest release predates 2020-01-01, ships an sdist, has no
     platform-specific wheels, and has a github.com repo. Target: 300
     candidates -> probe/candidates-v3.txt. If the pool runs short it prints
     [SHORTFALL]; proceed with what it yielded (do not loosen filters).
2. Queue: `uv run python -I probe/queue-v3.py` (writes probe/v3-list.txt,
   excluding packages that already have verdicts).
3. Batch (the long part): `bash probe/v3-batch.sh` — runs every queued
   package through the full engine (`necro revive` with source=auto, verified
   git fallback, unittest runner fallback), 4 containers at a time, logging
   to runs/v3-batch.log. Launch it in the background and wait. If it dies
   (this Windows box reaps background shells under memory pressure), simply
   re-run `uv run python -I probe/queue-v3.py && bash probe/v3-batch.sh` —
   the queue excludes completed verdicts. Keep repeating until the queue is
   empty; if two consecutive retries make no progress, move on with what
   finished. Do not edit engine files while batches run.
4. Census + targets:
   `uv run python probe/census.py --title 3` then
   `uv run python -I probe/targets.py`.
5. Report -> probe/v3-report.md (plain markdown) with:
   - the census v3 table (copy of probe/census.md),
   - the full content of probe/targets.md,
   - how many of tonight's runs finished, by verdict status
     (revived / partial / blocked / failed / already_works / still_no_tests),
   - discovery statistics (candidates found vs requested 300, exact
     shortfall reason if any),
   - every crash / process kill / docker error you had to recover from and
     what you did,
   - any rule bug observations (not fixes).
6. Commit ONLY probe/ and runs/ paths (never .claude/): `git add probe runs`,
   commit with a clear message, `git push origin sweep`.

## Environment notes
- bash on Windows; the batch script handles CRLF itself. Avoid double
  backslashes in any file you write.
- Docker is running with prebaked images (necro-base:3.13, necro-git:3.13);
  containers run 180s-max each.
- This may take the whole night — let step 3 run rather than rushing.
- When done (or irrecoverably stuck), write the report, commit, push, and
  end your turn with a short summary line.
