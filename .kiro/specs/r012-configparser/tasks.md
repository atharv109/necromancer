# Implementation Plan: r012-configparser

## Overview

Build the `MR-2026-012-configparser` migration rule as a single file in
`engine/rules/`, register it in the rule registry so the runner can select it,
then cover its behavior with engine-side unit tests and two property-based tests
in `tests/rules/`. Work proceeds strictly in that order — rule file, then
registration, then tests — so each step builds on the previous one and the rule
is wired into the loaded `RULES` list before any test imports it.

The design document uses concrete Python, so no implementation-language choice is
needed. Following the project convention, every source `.py` and build-metadata
file is read and written through `SourceTree` (never the host filesystem
directly). The `ALIAS_MAP`, the file-aware matcher, the five mapped rewrites, and
the conditional bare-name call-site rewrite are taken from `design.md`. Unlike
r009 (which edits only `setup.py`), r012 iterates every NON-TEST source file via
`SourceTree.relpaths` because a `SafeConfigParser`/`readfp` usage can live in any
module; `setup.py` at the source root is included as non-test build source. The
rule refuses rather than half-fixes any `configparser` usage the table does not
cover unambiguously, and an ambiguous bare `SafeConfigParser` free name is left
on the Refuse_Path.

Because `design.md` includes a "Correctness Properties" section (Property 1:
idempotence; Property 2: tests never modified), the plan adds two property-based
test sub-tasks, each marked optional with `*` and tagged with the design property
it implements.

## Tasks

- [x] 1. Create the rule module `engine/rules/r012-configparser.py`
  - [x] 1.1 Define the rule's identity and the `ALIAS_MAP` data model
    - Create `engine/rules/r012-configparser.py` with a module docstring stating
      the rule's intent and scope (Python 3.12 removed `configparser.SafeConfigParser`
      and `RawConfigParser.readfp()`, both exact aliases, still absent in 3.13; the
      rule edits only NON-TEST source including `setup.py`, rewrites only the exact
      mapped alias forms, and refuses everything outside them).
    - Expose the module-level constants `RULE_ID = "MR-2026-012-configparser"`,
      `TITLE = "configparser.SafeConfigParser / RawConfigParser.readfp removed in Python 3.12 -> ConfigParser / read_file"`,
      and `SPEC_PATH = ".kiro/specs/r012-configparser/"`.
    - Define the ordered `ALIAS_MAP` as the rule's single source of truth: the
      five (Mapped_Form pattern → modern-equivalent replacement) compiled
      regex/replacement pairs, ordered exactly as the design's data-model table —
      (1) `SafeConfigParser` within a multi-name `from configparser import …` list
      (only that name replaced, every other name and order preserved);
      (2) `from configparser import SafeConfigParser as X` →
      `from configparser import ConfigParser as X` (alias `X` preserved);
      (3) bare `from configparser import SafeConfigParser` →
      `from configparser import ConfigParser`;
      (4) qualified `configparser.SafeConfigParser` → `configparser.ConfigParser`;
      (5) `.readfp(` → `.read_file(`. Each pattern is narrow, whitespace-tolerant,
      and word-boundary anchored so `configparser.SafeConfigParserFoo` and
      `.myreadfp(` are never touched. Order the multi-name and aliased from-import
      forms (rows 1–2) before the bare from-import form (row 3), the from-import
      family (rows 1–3) before the qualified-attribute form (row 4), mirroring how
      r009 orders its two-name `distutils.core` pattern before its single-name form.
    - _Requirements: 2.1, 2.2, 3.1, 3.2, 3.3, 4.1, 4.2, 5.1, 5.2_

  - [x] 1.2 Implement the file-aware `matches(error_text, owner_file=None)`
    - First decide whether the error text is one of the three removed-alias errors
      with narrow regexes mirroring r009's matcher style: a `SafeConfigParser`
      `AttributeError` (e.g. `module 'configparser' has no attribute
      'SafeConfigParser'`), a `SafeConfigParser` `ImportError` (e.g. `cannot import
      name 'SafeConfigParser' from 'configparser'`), or a `readfp` `AttributeError`
      (e.g. `'ConfigParser' object has no attribute 'readfp'`). Detect the alias
      tokens `SafeConfigParser` and `readfp` as whole words so a longer identifier
      is not claimed; return false for any unrelated failure (`invalid mode: 'U'`,
      `No module named 'imp'`, or any error with no alias signal).
    - Gate a candidate error on the owning file: normalize `owner_file` to forward
      slashes, then return false when the owner is a test file
      (`SourceTree.is_test` / `is_test_path` true), true when the owner is non-test
      source (including `setup.py` at the source root), and true when `owner_file`
      is None (the documented pre-split fallback so nothing regresses when the owner
      is unknown). The second parameter is optional and additive — it only narrows
      the claim by declining a test-file owner and never changes `apply`.
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 9.1, 9.2, 9.3, 9.4_

  - [x] 1.3 Implement the mapped rewrites in `apply(src_dir, ctx=None)`
    - Enumerate candidate files via `src_dir.relpaths(".py")`; for each relpath,
      skip it when `src_dir.is_test(rel)` is true so test files are never read for
      rewriting, and include `setup.py` at the source root as non-test build source.
    - For each non-test file, `src_dir.read(rel)` the current text and apply the
      `ALIAS_MAP` substitutions in order: the multi-name and aliased from-import
      forms before the bare from-import form, the from-import family before the
      qualified-attribute form, then `.readfp(` → `.read_file(`. Each rewrite
      preserves the surrounding source byte-for-byte except the mapped tokens — for
      the qualified form every other token on the line is unchanged; for `.readfp(`
      the receiver expression and the call arguments are unchanged.
    - When the transformed text differs from the text read, write it back through
      the guarded `src_dir.write(rel, content)` and record `rel` in the changed
      list; when identical, do not write and leave the file byte-for-byte
      unchanged. Accumulate and return the list of changed relative paths.
    - _Requirements: 2.1, 2.2, 3.1, 3.2, 3.3, 4.1, 4.2, 5.1, 5.2, 7.1, 7.2, 8.1, 8.2_

  - [x] 1.4 Implement the conditional bare-name call-site rewrite
    - In a file that contained an unaliased `from configparser import
      SafeConfigParser` (row 3 matched), also rewrite bare `SafeConfigParser` name
      usages to `ConfigParser` in that same file, word-boundary anchored and not
      preceded by a dot so it never touches the qualified
      `configparser.SafeConfigParser` form (which row 4 already handles). Example:
      an unaliased import plus `cfg = SafeConfigParser()` becomes
      `from configparser import ConfigParser` and `cfg = ConfigParser()`.
    - Apply this rewrite only when the same file imported the name unaliased, so the
      name is genuinely unbound after the import rewrite. When the file imported it
      aliased (`… as X`), leave the local name `X` and its `X()` call-sites
      unchanged — no call-site rewrite is performed. A bare `SafeConfigParser` free
      name in a file that did not import it unaliased from `configparser` is
      ambiguous and stays on the Refuse_Path.
    - _Requirements: 3.1, 5.1, 5.2, 6.2_

  - [x] 1.5 Implement the refuse-to-half-fix path and return the changed list
    - Any `configparser` usage not in the `ALIAS_MAP` — an already-correct
      `configparser.ConfigParser` or `read_file`, or any other `configparser` form
      the table does not cover — matches no pattern, so the file is left
      byte-for-byte unchanged and is not added to the changed list. Add no
      special-case branch that guesses at an unmapped form; an unmapped form falls
      through to the Refuse_Path.
    - An ambiguous bare `SafeConfigParser` free name in a file that did not import
      it unaliased is left unchanged rather than guessed at. Return the accumulated
      list of changed relative paths (empty when nothing changed).
    - _Requirements: 6.1, 6.2, 6.3_

- [x] 2. Register the rule in the rule registry
  - Append `"r012-configparser"` to the `RULE_FILES` list in
    `engine/rules/__init__.py`, matching how the existing rules are registered (the
    registry loads each dashed filename via `importlib.util`).
  - Confirm the new entry is picked up by `RULES = [_load(f) for f in RULE_FILES]`
    so `first_matching_rule(error_text, owner_file=None)` can select it and forward
    the owning file to r012's two-parameter matcher via `_matcher_accepts_owner`.
  - _Requirements: 9.5_

- [x] 3. Checkpoint - rule file and registration
  - Ensure all tests pass, ask the user if questions arise.

- [x] 4. Set up / extend the engine-side test module `tests/rules/`
  - Create `tests/rules/test_r012_configparser.py` reusing the `tree(tmp_path,
    files)` helper convention from `tests/rules/test_r009_distutils_setup.py` — it
    writes the given `{relpath: text}` files and returns a `SourceTree` — and
    resolving the r012 rule from the loaded registry with
    `R012 = next(r for r in RULES if r.RULE_ID == "MR-2026-012-configparser")`.
  - Add a smoke test asserting `RULE_ID`, `TITLE`, and `SPEC_PATH` match the
    design's identity table. These are engine tests for the rule, not a revived
    package's frozen suite, so the migration policy's "never edit tests" rule does
    not apply to this file.
  - _Requirements: 9.5_

- [x] 5. Cover the matcher and the file-aware gating
  - [x] 5.1 Test `matches()` true/false on error text
    - Assert `matches` is true for the `SafeConfigParser` `AttributeError`, the
      `SafeConfigParser` `ImportError`, and the `readfp` `AttributeError`, and false
      for `invalid mode: 'U'` and `No module named 'imp'`.
    - _Requirements: 1.1, 1.2, 1.3, 1.4_

  - [x] 5.2 Test the file-aware owner gating
    - Assert `matches(error, owner_file="src/pkg.py")` is true (non-test source),
      `owner_file="setup.py"` is true (build source),
      `owner_file="tests/test_x.py"` is false (test file untouched), and that
      calling `matches` with no `owner_file` preserves the claim (documented
      fallback). Assert via `first_matching_rule(error, owner)` that a non-test
      owner selects r012 and a test-file owner does not select r012.
    - _Requirements: 9.1, 9.2, 9.3, 9.4, 9.5_

- [x] 6. Cover the qualified-attribute and readfp rewrites
  - [x] 6.1 Test the qualified `SafeConfigParser` attribute rewrite
    - Given a non-test source file containing `configparser.SafeConfigParser`,
      assert it becomes `configparser.ConfigParser` with every other token on the
      line preserved and `apply` returning that file in the changed list. Add a
      negative check that `configparser.SafeConfigParserFoo` is left unchanged.
    - _Requirements: 2.1, 2.2_

  - [x] 6.2 Test the `.readfp(` method-call rewrite
    - Given a `.readfp(` call on a non-trivial receiver, assert it becomes
      `.read_file(` with the receiver expression and call arguments preserved
      byte-for-byte. Add a negative check that `.myreadfp(` is left unchanged.
    - _Requirements: 4.1, 4.2_

- [x] 7. Cover the from-import rewrites and the bare-name call-site rewrite
  - [x] 7.1 Test the three from-import forms
    - Assert the bare form `from configparser import SafeConfigParser` becomes
      `from configparser import ConfigParser`; the aliased form `… as CP` becomes
      `… ConfigParser as CP` with the alias preserved; and the multi-name-list form
      replaces only `SafeConfigParser` with `ConfigParser`, preserving every other
      imported name and the list order.
    - _Requirements: 3.1, 3.2, 3.3_

  - [x] 7.2 Test the conditional bare-name call-site rewrite
    - Given an unaliased `from configparser import SafeConfigParser` plus a bare
      `SafeConfigParser()` call-site, assert both the import and the call-site are
      rewritten to `ConfigParser`. Given the aliased case `… as CP` with a `CP()`
      call-site, assert only the import name is rewritten and the `CP()` call-site
      is left unchanged.
    - _Requirements: 3.1, 5.1, 5.2_

- [x] 8. Cover the Refuse_Path and narrow scope
  - [x] 8.1 Test refusal for unmapped and already-correct `configparser` forms
    - Given already-correct `configparser.ConfigParser` / `read_file` code and an
      unmapped `configparser` usage the table does not cover, assert `apply` makes
      no change, returns an empty changed list, and leaves every file byte-for-byte
      identical.
    - _Requirements: 6.1, 6.2, 6.3_

  - [x] 8.2 Test refusal for an ambiguous bare `SafeConfigParser` free name
    - Given a file with a bare `SafeConfigParser(...)` free name that was NOT
      imported unaliased from `configparser` (no `from configparser import
      SafeConfigParser` line in that file), assert the rule leaves it unchanged and
      returns an empty changed list.
    - _Requirements: 6.1, 6.2_

- [x] 9. Cover policy edges, multi-file scope, and the end-to-end anchor
  - Assert test paths are skipped while sibling source is rewritten (a mapped alias
    inside a `tests/` file is left byte-for-byte unchanged and never appears in the
    changed list), that a direct `src_dir.write(<test_path>, ...)` raises
    `GuardViolation`, and that `setup.py` is rewritten as non-test build source.
    Assert unrelated lines are preserved exactly and a file left textually
    unchanged is reported as unchanged.
    - Include a realistic multi-file tree where a mapped alias appears in two
      non-test modules (and in `setup.py`) so the changed list contains every
      rewritten relpath and no test file.
  - _Requirements: 7.1, 7.2, 8.1, 8.2_

- [x] 10. Final checkpoint - full suite
  - Ensure all tests pass, ask the user if questions arise.

- [x] 11. Property-based tests for the design's correctness properties
  - [x] 11.1 Write the idempotence property test
    - **Property 1: Rewriting is idempotent**
    - **Validates: Requirements 5.1, 5.2, 7.2**
    - Using the project's `hypothesis` dependency (minimum 100 iterations),
      generate source text containing a random mix of mapped and unmapped
      `configparser` forms and assert applying the rule twice equals applying it
      once (the modern `ConfigParser` / `read_file` names contain no further mapped
      alias, so a second pass changes nothing). Tag with
      `# Feature: r012-configparser, Property 1: Rewriting is idempotent`.

  - [x] 11.2 Write the tests-never-modified property test
    - **Property 2: Test files are never modified**
    - **Validates: Requirements 8.1**
    - Using `hypothesis` (minimum 100 iterations), generate a tree with random test
      files that contain mapped alias forms and assert `apply` never adds a test
      path to the changed list and leaves every `SourceTree.is_test` file
      byte-for-byte unchanged. Tag with
      `# Feature: r012-configparser, Property 2: Test files are never modified`.

- [x] 12. Final verification - run the r012 suite and the full suite
  - Run `uv run pytest tests/rules/test_r012_configparser.py` and confirm it is
    green, then run `uv run pytest` to confirm the broader suite still passes with
    the new rule registered.
  - _Requirements: 9.5_

## Notes

- Tasks marked with `*` (11.1, 11.2) are optional property-based tests
  implementing the two universal properties in the design's "Correctness
  Properties" section; the example-based unit tests (tasks 5–9) are the primary,
  required verification, matching the sibling rule specs that are verified mostly
  by example.
- Each task references the specific requirement sub-clauses it satisfies for
  traceability.
- The `ALIAS_MAP`, the file-aware matcher, the five mapped rewrites, and the
  conditional bare-name call-site rewrite are taken from `design.md`;
  implementation tasks must not widen the rule's scope — any `configparser` form
  beyond the mapped shapes, and any ambiguous bare `SafeConfigParser` free name,
  must fall to the Refuse_Path rather than be guessed at.
- Unlike r009, r012 iterates every NON-TEST source file via `SourceTree.relpaths`
  and writes each changed file through the guard; `setup.py` is non-test build
  source and is included, while any `is_test` path is skipped before it is read.
- r012 owns the `SafeConfigParser`/`readfp` error for all non-test source; there
  is no sibling rule splitting this error, so the file-aware matcher only declines
  a test-file owner and otherwise claims the error (including the owner-unknown
  fallback). The shared `first_matching_rule(error_text, owner_file=None)` and
  `_matcher_accepts_owner` machinery already exists; r012 only needs its two-
  parameter `matches` and the `RULE_FILES` registration.
- `tests/rules/` and its `tree(tmp_path, files)` helper convention are reused from
  `tests/rules/test_r009_distutils_setup.py`.

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1"] },
    { "id": 1, "tasks": ["1.2", "1.3"] },
    { "id": 2, "tasks": ["1.4"] },
    { "id": 3, "tasks": ["1.5"] },
    { "id": 4, "tasks": ["2"] },
    { "id": 5, "tasks": ["3"] },
    { "id": 6, "tasks": ["4"] },
    { "id": 7, "tasks": ["5.1", "5.2", "6.1", "6.2", "7.1", "7.2", "8.1", "8.2", "9"] },
    { "id": 8, "tasks": ["10"] },
    { "id": 9, "tasks": ["11.1", "11.2"] },
    { "id": 10, "tasks": ["12"] }
  ]
}
```
