# Implementation Plan: r007-flask-ext

## Overview

Build the `MR-2026-007-flask-ext` migration rule as a single file in
`engine/rules/`, register it in the rule registry so the runner can select it,
then cover its behavior with engine-side unit tests in a new `tests/rules/`
package. Work proceeds strictly in that order — rule file, registration, tests —
so each step builds on the previous one and the rule is wired into the loaded
`RULES` list before any test imports it.

The design document uses concrete Python, so no implementation-language choice is
needed. Following the project convention, every source `.py` is read and written
through `SourceTree` (never the host filesystem directly), and the two regex
rewrites and matcher are taken verbatim from `design.md`.

## Tasks

- [ ] 1. Create the rule module `engine/rules/r007-flask-ext.py`
  - [-] 1.1 Define the rule's identity and matcher
    - Create `engine/rules/r007-flask-ext.py` with a module docstring stating the
      rule's intent and scope (two supported `flask.ext` import forms only).
    - Expose the module-level constants `RULE_ID = "MR-2026-007-flask-ext"`,
      `TITLE = "flask.ext.X imports -> flask_X"`, and
      `SPEC_PATH = ".kiro/specs/r007-flask-ext/"`.
    - Implement `matches(error_text)` using the compiled pattern
      `re.compile(r"No module named 'flask\.ext'")`, returning `True` only when
      that phrase is present and `False` for any other failure.
    - _Requirements: 1.1, 1.2_

  - [~] 1.2 Implement the two import rewrites in `apply(src_dir, ctx=None)`
    - Iterate `src_dir.relpaths(".py")`; for each relpath, skip it when
      `src_dir.is_test(rel)` is true so test files are never read for rewriting.
    - Read each remaining file via `src_dir.read(rel)` and apply the `from`
      rewrite: `re.compile(r"\bfrom flask\.ext\.([A-Za-z_]\w*) import\b")`
      substituted with `r"from flask_\1 import"`, preserving the imported-names
      list `Y` and any trailing content on the line.
    - Apply the bare-import rewrite:
      `re.compile(r"\bimport flask\.ext\.([A-Za-z_]\w*)\b")` substituted with
      `r"import flask_\1"`, so `import flask.ext.X` becomes `import flask_X` and
      `import flask.ext.X as Z` becomes `import flask_X as Z` with `Z` intact.
    - Rewrite only these two forms; attempt no other `flask.ext` handling.
    - _Requirements: 2.1, 2.2, 3.1, 3.2, 5.2_

  - [~] 1.3 Write-on-change and return the changed-files list
    - When the transformed text differs from the text read, write it back through
      `src_dir.write(rel, text)` and append `rel` to the changed-files list.
    - When the transformed text is identical, do not write, leaving the file
      byte-for-byte unchanged.
    - Return the accumulated list of changed relative paths.
    - _Requirements: 4.1, 5.1, 6.1, 6.2_

- [~] 2. Register the rule in the rule registry
  - Append `"r007-flask-ext"` to the `RULE_FILES` list in
    `engine/rules/__init__.py`, matching how r001–r005 are registered (the
    registry loads each dashed filename via `importlib.util`).
  - Confirm the new entry is picked up by `RULES = [_load(f) for f in RULE_FILES]`
    so `first_matching_rule` can select it.
  - _Requirements: 1.1_

- [~] 3. Checkpoint - rule file and registration
  - Ensure the module imports cleanly via the registry and all tests pass, ask the
    user if questions arise.

- [~] 4. Set up the engine-side test package `tests/rules/`
  - Create the directory `tests/rules/` with an empty `tests/rules/__init__.py`
    so pytest discovers it under the configured `testpaths = ["tests"]`.
  - Create `tests/rules/test_r007_flask_ext.py` with a `tree(tmp_path, files)`
    helper that writes the given files and returns a `SourceTree`, and that
    imports the r007 rule module from the loaded `engine.rules.RULES` registry.
  - These are engine tests for the rule, not a revived package's tests, so the
    migration policy's "never edit tests" rule does not apply to this file.
  - _Requirements: 1.1_

- [ ] 5. Cover the matcher and the two rewrites
  - [~] 5.1 Test `matches()` true/false behavior
    - Assert `matches("ModuleNotFoundError: No module named 'flask.ext'")` is true.
    - Assert `matches()` is false for unrelated errors (e.g. a `pkg_resources`
      error and an `assertEquals`/`AttributeError` error).
    - _Requirements: 1.1, 1.2_

  - [~] 5.2 Test the `from flask.ext.X import Y` rewrite
    - Given a source file with `from flask.ext.cache import Cache, ...`, assert the
      rewritten text is `from flask_cache import Cache, ...` with the imported-names
      list and trailing content preserved.
    - _Requirements: 2.1, 2.2_

  - [~] 5.3 Test the bare `import` and `import ... as Z` rewrites
    - Given `import flask.ext.basicauth`, assert it becomes `import flask_basicauth`.
    - Given `import flask.ext.cache as cache`, assert it becomes
      `import flask_cache as cache` with the alias intact.
    - _Requirements: 3.1, 3.2_

  - [~] 5.4 Test that `apply` returns the changed-files list
    - Given a non-test source file containing a `flask.ext` import, assert `apply`
      returns a list containing that file's relative path.
    - _Requirements: 4.1_

- [ ] 6. Cover the no-op and policy edges
  - [~] 6.1 Test a file with no flask.ext import is left unchanged
    - Given a source file with no `flask.ext` import, assert `apply` returns an
      empty list and the file text is byte-for-byte identical to the input.
    - _Requirements: 5.1, 5.2_

  - [~] 6.2 Test a test-only flask.ext import is not rewritten and the run stays blocked
    - Build a tree whose only `flask.ext` import lives in a test file (e.g.
      `tests/test_app.py` or `test_app.py`); assert `apply` returns an empty list
      and the test file is unchanged.
    - _Requirements: 6.1, 6.3_

  - [~] 6.3 Test writes go through the guard
    - Assert a direct `src_dir.write(<test_path>, ...)` raises `GuardViolation`,
      confirming the rule's writes are routed through the guarded `SourceTree.write`.
    - _Requirements: 6.1, 6.2_

- [~] 7. Final checkpoint - full suite
  - Ensure all tests pass, ask the user if questions arise.

## Notes

- Tasks contain no `*`-marked sub-tasks because `design.md` has no "Correctness
  Properties" section; the test tasks here are the primary verification of the
  rule and are therefore required, not optional.
- Each task references the specific requirement sub-clauses it satisfies for
  traceability.
- The matcher pattern, both rewrite patterns, and the write-on-change contract are
  taken verbatim from `design.md`; implementation tasks must not widen the rule's
  scope beyond the two documented import forms.
- `tests/rules/` is a deliberately new location (the current suite uses a flat
  `tests/test_rules.py`); the `__init__.py` ensures discovery under
  `testpaths = ["tests"]`.

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1"] },
    { "id": 1, "tasks": ["1.2"] },
    { "id": 2, "tasks": ["1.3"] },
    { "id": 3, "tasks": ["2"] },
    { "id": 4, "tasks": ["3"] },
    { "id": 5, "tasks": ["4"] },
    { "id": 6, "tasks": ["5.1", "5.2", "5.3", "5.4", "6.1", "6.2", "6.3"] },
    { "id": 7, "tasks": ["7"] }
  ]
}
```
