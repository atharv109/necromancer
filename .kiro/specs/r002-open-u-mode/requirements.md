# Requirements — r002-open-u-mode

**Rule ID:** `MR-2026-002-open-u-mode`
**Spec path (as recorded in events):** `.kiro/specs/r002-open-u-mode.md`

## Introduction

The universal-newline mode flag (`'U'` / `'rU'`) was removed from `open()` in
Python 3.11; plain `'r'` is now equivalent. Packages that still pass `'U'` or
`'rU'` raise `ValueError: invalid mode: 'U'`. This rule rewrites the mode literal
to `'r'` only inside `open(` calls, in the package's own source, never in tests.

## Requirements

### Requirement 1 — Match only invalid-U-mode errors

**User story:** As the engine, I want the rule to claim only the invalid-mode
failure so it is not tried against unrelated errors.

#### Acceptance criteria
1. WHEN the error text is `ValueError: invalid mode: 'U'` (or the `'rU'` variant)
   THEN `matches()` SHALL return true.
2. WHEN the error is an unrelated failure THEN `matches()` SHALL return false.

### Requirement 2 — Rewrite the mode literal inside open() calls

**User story:** As a maintainer, I want `'U'` / `'rU'` mode arguments replaced with
`'r'` so file reads work on Python 3.11+.

#### Acceptance criteria
1. WHEN a line contains an `open(`, `io.open(`, or `codecs.open(` call with a `'U'`
   mode literal THEN the rule SHALL replace it with `'r'`.
2. WHEN a line contains such a call with a `'rU'` mode literal THEN the rule SHALL
   replace it with `'r'`.
3. WHEN a file is modified THEN the rule SHALL return that file's relative path.

### Requirement 3 — Leave non-open strings alone

**User story:** As a maintainer, I want unrelated `'U'` strings untouched so the
rule changes nothing it should not.

#### Acceptance criteria
1. WHEN a line has no `open(` / `io.open(` / `codecs.open(` call THEN any `'U'`
   string on that line SHALL remain unchanged.
2. WHEN no `open()` line is rewritten in the whole tree THEN the rule SHALL report
   no change.

### Requirement 4 — Never touch tests (migration policy)

**User story:** As the policy owner, I want every test file skipped.

#### Acceptance criteria
1. WHEN iterating source files THEN the rule SHALL skip any path for which
   `SourceTree.is_test` is true, and SHALL write only through `SourceTree.write`.
