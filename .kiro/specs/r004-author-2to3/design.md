# Design — r004-author-2to3

## Overview

Single-file rule `engine/rules/r004-author-2to3.py` with the standard interface.
This is the only rule permitted to modify test files, and only because the
package author's own install ran `2to3` over the whole tree (`use_2to3=True`).
Every change is bounded to exactly what stock `2to3` produces, verified against
an independent re-run.

| Symbol | Value |
|---|---|
| `RULE_ID` | `MR-2026-004-author-2to3` |
| `TITLE` | `author-sanctioned use_2to3 -> stock 2to3 whole tree` |
| `SPEC_PATH` | `.kiro/specs/r004-author-2to3.md` |

## Matching

`matches` searches for `2to3 tool` or `use_2to3`.

## Guard: author sanction from the pristine baseline

`pristine_has_use_2to3(pristine_texts)` returns true only when a file whose
basename is `setup.py` in the **pristine** text map matches
`use_2to3\s*=\s*True`. `apply` reads `ctx["pristine_texts"]` (captured from the
baseline, never the live patched tree) and refuses (`return []`) if the sanction
is absent. A patch that adds `use_2to3=True` to the live `setup.py` cannot unlock
the rule.

## apply() flow

1. `return []` unless `pristine_has_use_2to3(ctx["pristine_texts"])`.
2. `return []` unless `ctx["sdist_root"]` is set and equals `src_dir.root`
   (operate only on the whole live tree).
3. Run stock 2to3 over the live tree inside the container:
   `sandbox.run_2to3_over(src_dir.root, <cname>-r4)`, which executes
   `python -m lib2to3 -w -n --no-diffs` in `python:3.12-slim`.
4. Compute `ctx["r004_expected"]`: copy the pristine texts into a scratch dir
   (`work/_pristine2to3`), run 2to3 over that copy
   (`<cname>-exp`), and record the sha256 of every `.py` file.
5. Return `_changed_files`: every pristine path whose live content now differs
   (or that was deleted).

## Runner-side verification

After the rule runs, the runner compares each live file against
`ctx["r004_expected"]` (via `r004_mismatches`) instead of the normal test-file
checksum check. Any file whose live hash is not the independently-computed 2to3
hash — or any expected file missing — raises `GuardViolation` and aborts the run
before a verdict. The engine performs no edits beyond the stock 2to3 pass.

## Contract output

When a run's revival chain included this rule, the runner sets `author_2to3:
true` on the `verdict` event (additive field; defaults to false when absent).
Reported status wording for such a run: "revived (author's 2to3)".

## Policy relationship

This is the single explicit exception in `migration-policy.md`: 2to3 may run over
tests because the author's own install did. No hand edits to tests are ever
allowed; the independent-re-run checksum map is what proves the live tree equals
pure 2to3 output and nothing else.
