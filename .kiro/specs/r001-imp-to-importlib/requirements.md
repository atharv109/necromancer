# Requirements — r001-imp-to-importlib

**Rule ID:** `MR-2026-001-imp-to-importlib`
**Spec path (as recorded in events):** `.kiro/specs/r001-imp-to-importlib.md`

## Introduction

The `imp` module was removed in Python 3.12. Packages that still `import imp` or
call `imp.load_source` / `imp.reload` fail at import time on Python 3.13. This
rule rewrites the supported subset of `imp` usage to `importlib` equivalents in
the package's own source, without touching tests, and refuses to half-fix a file
it cannot fully convert.

Scope is intentionally narrow: three transformation families. Any other `imp.*`
usage (`find_module`, `load_module`, `get_suffixes`, …) is out of scope and must
cause the rule to leave the file untouched rather than partially rewrite it.

## Requirements

### Requirement 1 — Match only imp-removal errors

**User story:** As the revive engine, I want the rule to claim an error only when
it is an `imp`-module failure, so that it is never tried against unrelated errors.

#### Acceptance criteria
1. WHEN the error text contains `No module named 'imp'` or `module 'imp'` THEN
   `matches()` SHALL return true.
2. WHEN the error text is any other failure (e.g. `invalid mode: 'U'`) THEN
   `matches()` SHALL return false.

### Requirement 2 — Rewrite `imp.load_source`

**User story:** As a maintainer of a revived package, I want `imp.load_source`
calls replaced with an `importlib`-based helper so the package imports on 3.13.

#### Acceptance criteria
1. WHEN a source file calls `imp.load_source(name, path)` THEN the rule SHALL
   inject (once per file) a local `_importlib_load_source` helper built on
   `importlib.util.spec_from_file_location`, `module_from_spec`, and
   `loader.exec_module`.
2. WHEN the helper is injected THEN every `imp.load_source(` call in that file
   SHALL be rewritten to `_importlib_load_source(`.
3. WHEN the rule rewrites a file THEN it SHALL return that file's relative path
   in its changed-files list.

### Requirement 3 — Remove bare `import imp` and rewrite `imp.reload`

**User story:** As the engine, I want the top-level `import imp` removed and
`imp.reload` rewritten so no reference to the removed module survives.

#### Acceptance criteria
1. WHEN a source file has a top-level `import imp` line THEN the rule SHALL remove
   that line.
2. WHEN a source file calls `imp.reload(x)` THEN the rule SHALL rewrite it to
   `importlib.reload(x)`.

### Requirement 4 — Refuse to half-fix

**User story:** As the policy owner, I want a file left untouched when it contains
`imp.*` usage the rule cannot convert, so the engine never ships a partial fix.

#### Acceptance criteria
1. WHEN a file contains unsupported `imp.*` usage (e.g. `imp.find_module`) THEN the
   rule SHALL make no change to that file and SHALL NOT report it as changed.
2. WHEN no supported transformation applies to a file THEN that file SHALL be left
   byte-for-byte unchanged.

### Requirement 5 — Never touch tests (migration policy)

**User story:** As the policy owner, I want the rule to skip every test file so the
frozen acceptance oracle is never modified.

#### Acceptance criteria
1. WHEN iterating source files THEN the rule SHALL skip any path for which
   `SourceTree.is_test` is true (`tests/`, `test/`, `test_*.py`, `*_test.py`,
   `conftest.py`).
2. The rule SHALL write only through `SourceTree.write`, which enforces the guard.
