# Implementation Plan: r006-pep594-modules

## Overview

Build the `MR-2026-006-pep594-modules` migration rule as a single file in
`engine/rules/`, register it in the rule registry so the runner can select it,
then cover its behavior with engine-side unit tests in `tests/rules/`. Work
proceeds strictly in that order — rule file, registration, tests — so each step
builds on the previous one and the rule is wired into the loaded `RULES` list
before any test imports it.

The design document uses concrete Python, so no implementation-language choice is
needed. Following the project convention, every source `.py` and build-metadata
file is read and written through `SourceTree` (never the host filesystem
directly). The `PEP594_MODULES` set, the `Mapping_Table`, the matcher, and the two
worked `cgi.escape` rewrites — the call-site rewrite to `html.escape` and the
`from cgi import escape` → Escape_Shim rewrite — are taken from `design.md`; the
rule refuses rather than half-fixes any case the table does not cover
unambiguously.

## Tasks

- [x] 1. Create the rule module `engine/rules/r006-pep594-modules.py`
  - [x] 1.1 Define the rule's identity and the data models
    - Create `engine/rules/r006-pep594-modules.py` with a module docstring stating
      the rule's intent and scope (the PEP 594 removal set, with `imp` deliberately
      excluded because r001 owns it).
    - Expose the module-level constants `RULE_ID = "MR-2026-006-pep594-modules"`,
      `TITLE = "PEP 594 removed stdlib modules -> stdlib replacement or backport requirement"`,
      and `SPEC_PATH = ".kiro/specs/r006-pep594-modules/"`.
    - Define the `PEP594_MODULES` frozen set: `cgi`, `cgitb`, `imghdr`, `pipes`,
      `telnetlib`, `uu`, `xdrlib`, `sndhdr`, `sunau`, `nntplib`, `mailcap`,
      `crypt`, `audioop`, `chunk`, `spwd`, `nis`, `msilib`, `ossaudiodev`
      (`imp` is deliberately absent).
    - Define the `Mapping_Table` data structure keyed by module/API, each entry
      tagged as EITHER a `Stdlib_Replacement` OR a `Backport_Requirement` (never
      both), with the worked entries: `cgi.escape` → stdlib `html.escape`, covering
      two source forms (call-site `cgi.escape(...)` rewritten in place with
      `import html` added when absent; and `from cgi import escape` replaced by the
      Escape_Shim, module-level `from html import escape as _html_escape` plus
      `def escape(s, quote=False): return _html_escape(s, quote=quote)`),
      `cgi` (module) → backport `legacy-cgi`, `imghdr` → backport
      `standard-imghdr`. A module with no entry (or an entry recording neither
      kind) falls through to the refuse path.
    - _Requirements: 2.1, 2.2, 2.5, 3.2, 3.3, 4.1_
  - [x] 1.2 Implement `matches(error_text)`
    - Capture the quoted module from `No module named '<mod>'` with a regex such as
      `No module named '([^']+)'`, then membership-test the captured name against
      `PEP594_MODULES`.
    - Return true only when the captured module is in `PEP594_MODULES`; return
      false for an `imp` error (so r001 keeps ownership) and for any unrelated
      failure such as `invalid mode: 'U'`.
    - _Requirements: 1.1, 1.2, 1.3_

  - [x] 1.3 Implement the stdlib-replacement path in `apply(src_dir, ctx=None)`
    - Iterate `src_dir.relpaths(".py")`; skip any path where `src_dir.is_test(rel)`
      is true so test files are never read for rewriting.
    - Read each remaining file via `src_dir.read(rel)`; if the text does not
      reference the detected removed module, leave it unchanged and continue.
    - For the worked `Stdlib_Replacement` entry, cover both `cgi.escape` source
      forms in non-test source:
      - *Call-site form:* rewrite `cgi.escape(s)` → `html.escape(s, quote=False)`
        and `cgi.escape(s, quote=True)` → `html.escape(s, quote=True)`, adding
        `import html` when the source lacks it.
      - *Import form:* replace a `from cgi import escape` line with the Escape_Shim
        (module-level `from html import escape as _html_escape` plus
        `def escape(s, quote=False): return _html_escape(s, quote=quote)`). Remove
        the `from cgi import escape` line so nothing still imports from `cgi`;
        keep the `escape` name bound so existing `escape(...)` call sites resolve
        unchanged; default the wrapper's `quote` to `False` to match `cgi.escape`
        and forward a passed `quote` value through to `_html_escape`.
    - *Dead `import cgi` removal:* after rewriting the `cgi.escape(...)` calls,
      remove a bare `import cgi` line when the `cgi` name no longer appears
      anywhere in the file (drop the import line, then test the remainder with a
      word-bounded `\bcgi\b`). This covers a file whose only `cgi.<attr>` use was
      `cgi.escape(...)` and a file that imports `cgi` but never references it (a
      dead import). When any `cgi` reference the rule cannot rewrite survives
      (e.g. `cgi.parse_qs`), keep the import so the module falls to the backport
      path. Only the bare single-module `import cgi` is removed; an aliased or
      multi-module import is left for the refuse path.
    - The import form is a source rewrite, not an `install_requires` addition,
      because setup.py often imports the package at build time: the
      `from cgi import escape` must resolve before any declared requirement is
      installed.
    - When the transformed text differs from the text read, write it back through
      `src_dir.write(rel, content)` and record `rel` in the changed-files list;
      when identical, do not write and leave the file byte-for-byte unchanged.
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 2.7, 2.8, 5.1, 5.2, 6.1_

  - [x] 1.4 Implement the backport path (metadata-only)
    - For a `Backport_Requirement` entry, change ONLY build metadata — locate the
      file among `setup.py`, `setup.cfg`, and `pyproject.toml` via
      `src_dir.exists(rel)` — and leave every source module untouched.
    - If the `Backport_Requirement` is already in the install requirements, leave
      the metadata file unchanged (no-op); otherwise add it to the
      install-requirements list and write the file back through
      `src_dir.write(rel, content)`, recording the metadata relpath in the changed
      list. Worked cases: `cgi` → add `legacy-cgi`, `imghdr` → add
      `standard-imghdr`.
    - Treat build metadata as non-test source so the same guarded write path
      applies.
    - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5, 6.2_

  - [x] 1.5 Implement the refuse-to-half-fix path and return the changed list
    - When the detected `PEP594_MODULES` member has neither a `Stdlib_Replacement`
      nor a `Backport_Requirement` in the `Mapping_Table`, make no change.
    - When the mapped change cannot be applied unambiguously (e.g. a `cgi.escape`
      call shape beyond the two worked forms, such as `quote` passed positionally
      or via a variable, or a metadata format the editor cannot amend), make no
      change rather than guessing.
    - Return the accumulated list of changed relative paths (empty when nothing
      changed).
    - _Requirements: 4.1, 4.2, 5.2_

- [x] 2. Register the rule in the rule registry
  - Append `"r006-pep594-modules"` to the `RULE_FILES` list in
    `engine/rules/__init__.py`, matching how r001–r005 are registered (the
    registry loads each dashed filename via `importlib.util`).
  - Preserve the relative ordering so r001 is still consulted before r006 and keeps
    ownership of the `imp` removal, and confirm the new entry is picked up by
    `RULES = [_load(f) for f in RULE_FILES]` so `first_matching_rule` can select it.
  - _Requirements: 1.1, 1.2_

- [~] 3. Checkpoint - rule file and registration
  - Ensure the module imports cleanly via the registry and all tests pass, ask the
    user if questions arise.

- [~] 4. Set up the engine-side test package `tests/rules/`
  - Create the directory `tests/rules/` with an empty `tests/rules/__init__.py` so
    pytest discovers it under the configured `testpaths = ["tests"]` (this is a
    deliberately new location; the current suite uses a flat `tests/test_rules.py`).
  - Create `tests/rules/test_r006_pep594_modules.py` with a `tree(tmp_path, files)`
    helper that writes the given files and returns a `SourceTree`, and that imports
    the r006 rule module from the loaded `engine.rules.RULES` registry.
  - These are engine tests for the rule, not a revived package's tests, so the
    migration policy's "never edit tests" rule does not apply to this file.
  - _Requirements: 1.1_

- [x] 5. Cover the matcher and the stdlib-replacement rewrites
  - [x] 5.1 Test `matches()` true/false behavior
    - Assert `matches("ModuleNotFoundError: No module named '<mod>'")` is true for
      several `PEP594_MODULES` members (e.g. `cgi`, `imghdr`, `telnetlib`).
    - Assert `matches()` is false for an `imp` error and for an unrelated error such
      as `invalid mode: 'U'`.
    - _Requirements: 1.1, 1.2, 1.3_

  - [x] 5.2 Test both `cgi.escape` stdlib rewrites
    - *Call-site form:* given source calling `cgi.escape(s)`, assert it becomes
      `html.escape(s, quote=False)`; given `cgi.escape(s, quote=True)`, assert it
      becomes `html.escape(s, quote=True)`; assert `import html` is added when the
      source lacked it.
    - *Import form:* given non-test source containing `from cgi import escape`,
      assert the rewrite inserts `from html import escape as _html_escape` and
      `def escape(s, quote=False): return _html_escape(s, quote=quote)`, that the
      `from cgi import escape` line no longer appears, that the `escape` name stays
      bound so an existing `escape(...)` call site resolves unchanged, and that the
      shim defaults `quote` to `False` and forwards a passed `quote` value through
      to `_html_escape`.
    - Assert `apply` returns the file's relpath in the changed list for each form.
    - *Dead `import cgi` removal:* given `import cgi` + `cgi.escape(s)`, assert the
      call is rewritten and `import cgi` is removed with no backport added; given a
      bare `import cgi` with no cgi use at all, assert the dead import is removed;
      given `import cgi` + `cgi.escape(s)` + `cgi.parse_qs(env)`, assert the escape
      call is rewritten, `import cgi` is kept, and the backport is added.
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 2.7, 2.8_

- [ ] 6. Cover the backport path
  - [~] 6.1 Test backport added to build metadata and source left unchanged
    - Given a package whose `cgi` use selects the backport path, assert
      `legacy-cgi` is added to build metadata; given `imghdr`, assert
      `standard-imghdr` is added. Assert source modules are left unchanged and only
      the metadata relpath is returned in the changed list.
    - _Requirements: 3.1, 3.2, 3.3, 3.4_

  - [~] 6.2 Test the backport no-op when the requirement is already present
    - Given build metadata that already lists the `Backport_Requirement`, assert a
      run leaves the metadata file unchanged and returns an empty changed list.
    - _Requirements: 3.5, 5.2_

- [ ] 7. Cover refusal, scope, and policy edges
  - [~] 7.1 Test refusal for unmapped and ambiguous cases
    - Given a detected `PEP594_MODULES` member with no `Mapping_Table` entry, assert
      `apply` makes no change and returns an empty list.
    - Given an ambiguous case the rule cannot apply unambiguously, assert `apply`
      makes no change and returns an empty list.
    - _Requirements: 4.1, 4.2_

  - [~] 7.2 Test narrow scope and unchanged-file reporting
    - Given a source file whose only `cgi` reference is an unmapped API (or
      unrelated code alongside a mapped call), assert unrelated code is preserved
      exactly and a file left textually unchanged is reported as unchanged.
    - _Requirements: 5.1, 5.2_

  - [~] 7.3 Test that test files are skipped and writes go through the guard
    - Build a tree whose only mapped use lives in a test file (e.g.
      `tests/test_app.py` or `test_app.py`); assert `apply` returns an empty list
      and the test file is unchanged.
    - Assert a direct `src_dir.write(<test_path>, ...)` raises `GuardViolation`, and
      that build metadata is treated as non-test source so its write succeeds
      through the guarded `SourceTree.write`.
    - _Requirements: 6.1, 6.2_

- [~] 8. Final checkpoint - full suite
  - Ensure all tests pass, ask the user if questions arise.

## Notes

- Tasks contain no `*`-marked sub-tasks because `design.md` has no "Correctness
  Properties" section; the rule is a small, data-driven string transformer, so its
  test tasks are the primary, required verification rather than optional property
  tests.
- Each task references the specific requirement sub-clauses it satisfies for
  traceability.
- The `PEP594_MODULES` set, the `Mapping_Table` shape, the matcher, and the two
  worked `cgi.escape` rewrites — the call-site rewrite to `html.escape` and the
  `from cgi import escape` → Escape_Shim rewrite — are taken from `design.md`;
  implementation tasks must not widen the rule's scope — a `cgi.escape` call shape
  beyond these two forms, or a metadata format the table does not cover
  unambiguously, must fall to the refuse path.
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
    { "id": 3, "tasks": ["1.4"] },
    { "id": 4, "tasks": ["1.5"] },
    { "id": 5, "tasks": ["2"] },
    { "id": 6, "tasks": ["3"] },
    { "id": 7, "tasks": ["4"] },
    { "id": 8, "tasks": ["5.1", "5.2", "6.1", "6.2", "7.1", "7.2", "7.3"] },
    { "id": 9, "tasks": ["8"] }
  ]
}
```
