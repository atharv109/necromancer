# Funnel status

**STOPPED 14:54 EST.** Claude Code killed the step 3 run because the host was
critically low on memory, and says not to restart it unless asked. Host free
RAM right after: 0.3 of 15.7 GB. Disk: 3.0 GB free (pause floor 1.5 GB). The
three containers it left running were stopped. The memory guard never fired:
no exit 137, OOM kill or Docker error was seen.

| step | state |
|---|---|
| 0 sync | done |
| 1 pool | done: 131,160 |
| 2 test filter | partial: 1316 checked, 380 with tests (281 sdist, 99 repo), 930 none, 6 skipped |
| 3 era baseline | partial: **157 of 380** recorded; 118 installed; **23 worked then** (12 repo, 11 sdist) |
| 3 behavior check | not run |
| 4 engine on 3.13 | not run (`step4.py` written, never run on a real package) |
| 5 reports | not run (`report.py` written; only its error grouping was tested) |

**Open question before trusting "worked then":** 62 of the 118 installed
packages collected 0 tests (all exit 0). Not verified whether that is real or a
harness problem; those rows kept no test output. Debug one or two first (e.g.
`ShortStr`, `asynchronize`). `era.py` now saves `output_tail` for such rows. If it
is a harness bug, delete the 62 rows from `era.jsonl` and rerun.

Resume (only when asked, after memory is freed):

1. `uv run --no-sync python -u probe/funnel/era.py era` (skips recorded rows)
2. `uv run --no-sync python probe/funnel/step4.py 3` as a trial, then without the number
3. `uv run --no-sync python probe/funnel/report.py`
4. `era.py behavior`, then `bash probe/funnel/step2.sh 600`, then repeat 1-3
