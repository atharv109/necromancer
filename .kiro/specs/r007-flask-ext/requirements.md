# Requirements — r007-flask-ext

**Rule ID:** `MR-2026-007-flask-ext`
**Spec path (as recorded in events):** `.kiro/specs/r007-flask-ext/`

## Introduction

Flask removed the `flask.ext` compatibility namespace in Flask 1.0. Packages that
still do `from flask.ext.X import Y` or `import flask.ext.X` fail at import time on
modern Flask / Python 3.13 with `ModuleNotFoundError: No module named 'flask.ext'`
(e.g. flask-basicauth, Flask-Cache). This rule rewrites the two supported
`flask.ext` import forms to their `flask_X` equivalents in the package's own
source, without touching tests, and leaves any file it cannot convert
byte-for-byte unchanged.

Scope is intentionally narrow: two transformation forms (`from` imports and bare
`import` statements, including the `as` alias). The rule claims only the
`flask.ext` failure and does not attempt any other `flask.ext` handling.

## Requirements

### Requirement 1 — Match only flask.ext-removal errors

**User story:** As the revive engine, I want the rule to claim an error only when
it is a `flask.ext` namespace failure, so that it is never tried against unrelated
errors in the same census family.

#### Acceptance criteria
1. WHEN the error text contains `No module named 'flask.ext'` THEN `matches()`
   SHALL return true.
2. WHEN the error text is any other failure (e.g. a `pkg_resources` or
   `assertEquals` error) THEN `matches()` SHALL return false.

### Requirement 2 — Rewrite `from flask.ext.X import Y`

**User story:** As a maintainer of a revived package, I want `from flask.ext.X`
imports replaced with the `flask_X` form so the package imports on modern Flask.

#### Acceptance criteria
1. WHEN a source file contains `from flask.ext.X import Y`, where `X` is a single
   identifier segment, THEN the rule SHALL rewrite the statement to
   `from flask_X import Y`.
2. WHEN the statement is rewritten THEN the rule SHALL preserve the imported names
   list (`Y`) and any trailing content on that line.

### Requirement 3 — Rewrite `import flask.ext.X`

**User story:** As the engine, I want bare `import flask.ext.X` statements rewritten
so no reference to the removed namespace survives.

#### Acceptance criteria
1. WHEN a source file contains `import flask.ext.X`, where `X` is a single
   identifier segment, THEN the rule SHALL rewrite the statement to `import flask_X`.
2. WHEN the statement is `import flask.ext.X as Z` THEN the rule SHALL rewrite it to
   `import flask_X as Z`, preserving the alias `Z`.

### Requirement 4 — Report changed files

**User story:** As the engine, I want the rule to report every file it rewrites so
the run record matches the other rules' return contract.

#### Acceptance criteria
1. WHEN the rule rewrites a file THEN it SHALL return that file's relative path in
   its changed-files list.

### Requirement 5 — Refuse to half-fix / stay narrow

**User story:** As the policy owner, I want a file left untouched when no supported
transformation applies, so the engine never ships a partial or unrelated fix.

#### Acceptance criteria
1. WHEN no supported transformation applies to a file THEN that file SHALL be left
   byte-for-byte unchanged.
2. THE rule SHALL rewrite only the two supported `flask.ext` forms and SHALL NOT
   attempt any other `flask.ext` handling.

### Requirement 6 — Never touch tests (migration policy)

**User story:** As the policy owner, I want the rule to skip every test file so the
frozen acceptance oracle is never modified, even when that leaves the run blocked.

#### Acceptance criteria
1. WHEN iterating source files THEN the rule SHALL skip any path for which
   `SourceTree.is_test` is true (`tests/`, `test/`, `test_*.py`, `*_test.py`,
   `conftest.py`).
2. THE rule SHALL write only through `SourceTree.write`, which enforces the guard.
3. IF the only `flask.ext` import is located in a test file THEN the rule SHALL make
   no source change and SHALL NOT edit the test, so the run stays blocked.
