# Design — r007-flask-ext

## Overview

A single-file migration rule in `engine/rules/r007-flask-ext.py`, loaded by
`engine/rules/__init__.py` and selected by the runner via `first_matching_rule`.
It rewrites the two supported `flask.ext.X` import forms to their `flask_X`
equivalents in a package's own source, skipping every test file. The rule is
registered by appending `"r007-flask-ext"` to `RULE_FILES` in
`engine/rules/__init__.py`; dashed filenames are loaded via `importlib.util` in
that registry. It exposes the standard rule interface: `RULE_ID`, `TITLE`,
`SPEC_PATH`, `matches(error_text)`, and `apply(src_dir, ctx=None)`.

## Interface

| Symbol | Value / behavior |
|---|---|
| `RULE_ID` | `MR-2026-007-flask-ext` |
| `TITLE` | `flask.ext.X imports -> flask_X` |
| `SPEC_PATH` | `.kiro/specs/r007-flask-ext/` |
| `matches(error_text)` | substring/regex `No module named 'flask.ext'` |
| `apply(src_dir, ctx)` | returns the list of changed relative paths |

## Matching

`matches` returns true only when the error text contains the exact phrase
`No module named 'flask.ext'`, the `ModuleNotFoundError` Flask raises once the
`flask.ext` compatibility namespace is gone. Any other failure (for example a
`pkg_resources` error or an `assertEquals` error) returns false, so the rule is
never tried against unrelated errors in the same census family (Req 1).

```python
_ERROR = re.compile(r"No module named 'flask\.ext'")

def matches(error_text):
    return bool(_ERROR.search(error_text))
```

## Transformation (per source `.py`, skipping test files)

`apply` iterates `src_dir.relpaths(".py")`. For each relpath it skips the file
when `src_dir.is_test(rel)` is true, so tests are never read for rewriting
(Req 6.1). For every remaining file it reads the text via `src_dir.read(rel)`
and applies two regex substitutions, where `X` is a single identifier segment
`[A-Za-z_]\w*`:

1. `from` imports (Req 2). Rewrite `from flask.ext.X import Y` to
   `from flask_X import Y`, capturing the module segment and leaving the
   remainder of the line (the imported-names list `Y` and any trailing content)
   untouched:

   ```python
   _FROM = re.compile(r"\bfrom flask\.ext\.([A-Za-z_]\w*) import\b")
   text = _FROM.sub(r"from flask_\1 import", text)
   ```

2. Bare `import` statements (Req 3). Rewrite `import flask.ext.X` to
   `import flask_X`; the optional `as Z` alias is preserved because the pattern
   stops at the module segment and the alias is simply not consumed:

   ```python
   _IMPORT = re.compile(r"\bimport flask\.ext\.([A-Za-z_]\w*)\b")
   text = _IMPORT.sub(r"import flask_\1", text)
   ```

   `import flask.ext.X` becomes `import flask_X`; `import flask.ext.X as Z`
   becomes `import flask_X as Z` with `Z` intact (Req 3.2).

3. Write only on change. If the resulting text differs from what was read, write
   it back through the guarded `src_dir.write(rel, text)` and append `rel` to the
   changed-files list; otherwise leave the file untouched (Req 4, Req 5.1).

4. Return the accumulated list of changed relative paths (Req 4.1).

The rule rewrites only these two forms and attempts no other `flask.ext`
handling. A file with no `from flask.ext.X import` or `import flask.ext.X`
statement produces identical text, is never written, and is left byte-for-byte
unchanged (Req 5).

## Policy enforcement

The rule reads and writes only via `SourceTree`. It calls `src_dir.is_test` to
skip test paths during iteration (Req 6.1), and every write goes through
`src_dir.write`, which raises `GuardViolation` on any test path
(`tests/`, `test/`, `test_*.py`, `*_test.py`, `conftest.py`) (Req 6.2). The
runner checksum-verifies all test files before emitting a verdict, so a frozen
acceptance oracle cannot be altered by this rule.

## Known behavioral edges (as implemented)

- **Test-only import leaves the run blocked (by design).** If the only
  `flask.ext` import in a package lives in a test file, the rule skips that file
  during iteration, makes no source change, and never edits the test. `apply`
  then returns an empty changed-files list and the run stays blocked (Req 6.3).
  This is the migration policy working as intended: the test suite is the frozen
  oracle, and a fix that could only be achieved by editing a test is no fix at
  all.
- **Single-segment scope.** Both patterns match a single identifier segment
  `X`. Deeper references such as `flask.ext.X.Y` are rewritten only at the
  `flask.ext.X` prefix (to `flask_X.Y`), which is the correct `flask_X`
  equivalent; no form other than the two documented imports is handled (Req 5.2).

These edges are recorded as gaps in `tasks.md`; this design documents current
behavior and does not change it.
