# Requirements — r004-author-2to3

**Rule ID:** `MR-2026-004-author-2to3`
**Spec path (as recorded in events):** `.kiro/specs/r004-author-2to3.md`

## Introduction

Modern setuptools dropped `use_2to3` support, so packages whose original install
ran `2to3` fail to build with `requires the 2to3 tool` / `use_2to3` errors. This
rule reproduces exactly what the author's own install did: run the stock `2to3`
over the whole tree. Because the author sanctioned it, this is the one rule
allowed to modify test files — but only to the exact shape stock `2to3` produces,
verified by an independent re-run. This is the explicit exception in
`.kiro/steering/migration-policy.md`.

## Requirements

### Requirement 1 — Match only 2to3 build failures

#### Acceptance criteria
1. WHEN the error text contains `2to3 tool` or `use_2to3` THEN `matches()` SHALL
   return true.

### Requirement 2 — Apply only when the pristine baseline sanctions it

**User story:** As the policy owner, I want the whole-tree 2to3 to run only when
the author's original (unpatched) `setup.py` passed `use_2to3=True`.

#### Acceptance criteria
1. WHEN the pristine `setup.py` text contains `use_2to3=True` THEN
   `pristine_has_use_2to3()` SHALL return true.
2. WHEN only a patched/live copy contains `use_2to3=True` but the pristine
   baseline does not THEN `apply()` SHALL make no change and return `[]`.
3. WHEN `ctx` lacks the sdist root, or the rule is not operating on the whole live
   tree (`src_dir.root != ctx["sdist_root"]`) THEN `apply()` SHALL return `[]`.

### Requirement 3 — Run stock 2to3 over the whole tree and nothing else

**User story:** As the policy owner, I want the only edits to be what stock 2to3
produces, with no engine hand-edits.

#### Acceptance criteria
1. WHEN the rule applies THEN it SHALL run `python -m lib2to3 -w -n --no-diffs`
   over the tree inside the `python:3.12-slim` container.
2. The rule SHALL perform no edits of its own beyond that 2to3 pass.

### Requirement 4 — Independently verify the result shape

**User story:** As the policy owner, I want proof the live tree equals pure 2to3
output, so no stray change can hide inside an "author 2to3" run.

#### Acceptance criteria
1. WHEN the rule applies THEN it SHALL produce `ctx["r004_expected"]`: the sha256
   of every `.py` file obtained by running 2to3 over an independent copy of the
   pristine tree.
2. WHEN any live file differs from the expected map, or an expected file is
   missing THEN the run SHALL abort with `GuardViolation` before any verdict.

### Requirement 5 — Record the sanction in the contract

#### Acceptance criteria
1. WHEN a run's revival chain included this rule THEN the `verdict` event SHALL
   carry `author_2to3: true` (additive field).
