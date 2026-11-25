# r004-author-2to3

**Rule ID:** MR-2026-004-author-2to3
**Error trigger:** `2to3 tool` / `use_2to3` build failures (modern setuptools
dropped `use_2to3` support).

## Guardrails (all enforced in code)
1. Applies ONLY if the ORIGINAL setup.py — the text captured from the PRISTINE
   baseline, never the live patched file — contains `use_2to3=True` passed to
   `setup()`. A patch adding use_2to3 does not unlock the rule.
2. The rewrite is the stock 2to3 from python:3.12-slim, run inside the
   container over the whole tree (`python -m lib2to3 -w -n --no-diffs`). The
   engine adds no other edits.
3. It is the ONLY rule allowed to modify test files, and only in the exact
   shape 2to3 itself produces: the engine also runs 2to3 over a copy of the
   pristine tree and the checksum check compares every live file to that
   expected map. Any difference -> abort the run.

## Contract
When a run's chain used this rule, its `verdict` carries
`author_2to3: true`.
