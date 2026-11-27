# Implementation Plan: r010-missing-dependency

## Overview

Build the `MR-2026-010-missing-dependency` migration rule as a single file in
`engine/rules/`, register it in the rule registry so the runner can select it,
then cover its behavior with example-based tests in Necromancer's own
`tests/test_rules.py`. Work proceeds strictly in that order — rule file,
registration, tests — so each step builds on the previous one and the rule is
wired into the loaded `RULES` list before any test imports it.

The design document uses concrete Python, so no implementation-language choice is
needed. Following the project convention, every build-metadata file is read and
written through `SourceTree` (never the host filesystem directly). The
`MODULE_TO_DIST` table, the matcher, the source-import `install_requires` edit,
and the test-import Test_Dependency outcome are taken from `design.md`; the rule
edits ONLY the package's own build metadata on the source path, writes no file on
the test path, and refuses rather than half-fixes any missing module the table
does not cover.

The design flags two pieces of plumbing that do NOT exist today: a `ctx` channel
by which the rule requests a test-environment install, and an additive run-event
field recording a Test_Dependency distinct from `install_requires`. These are
split into their own tasks so the source path can land first and the test path's
contract/plumbing work is explicit and clearly separable; if that plumbing is
deferred, task 6 is the gap marker.

## Tasks

- [x] 1. Create the rule module `engine/rules/r010-missing-dependency.py`
  - [x] 1.1 Define the rule's identity and the `MODULE_TO_DIST` data model
    - Create `engine/rules/r010-missing-dependency.py` with a module docstring
      stating the rule's intent and scope (an undeclared third-party import surfaces
      as `ModuleNotFoundError` on a clean Python 3.13 build; the rule adds a mapped
      PyPI distribution to `install_requires` for a source import, requests a
      test-only environment install for a test import, and refuses any module not in
      the table — never guessing a distribution name).
    - Expose the module-level constants `RULE_ID = "MR-2026-010-missing-dependency"`,
      `TITLE = "undeclared third-party import (ModuleNotFoundError) -> mapped PyPI distribution in install_requires, or a test-only env install"`,
      and `SPEC_PATH = ".kiro/specs/r010-missing-dependency/"`.
    - Define `MODULE_TO_DIST` as the rule's single source of truth with exactly the
      eight starting entries: `mock`→`mock`, `six`→`six`, `nose`→`pynose`,
      `yaml`→`PyYAML`, `dateutil`→`python-dateutil`, `simplejson`→`simplejson`,
      `lxml`→`lxml`, `requests`→`requests`. Keep `yaml`, `dateutil`, and `nose`
      mapped to their differing distribution names; the rule always uses the value,
      never the key, as the distribution.
    - _Requirements: 2.1, 2.2, 2.3, 2.4_
  - [x] 1.2 Implement `matches(error_text)`
    - Capture the quoted module from `No module named '<mod>'` with a regex such as
      `No module named '([^']+)'`, then reduce the captured name to its top-level
      (first dotted) segment.
    - Return true only when that top-level segment is a key in `MODULE_TO_DIST`:
      true for `yaml`, `dateutil.parser` (top-level `dateutil`), and `nose`
      (differing distribution name); false for `numpy` (unmapped) and for any
      unrelated failure such as `invalid mode: 'U'` or text that does not parse to a
      known top-level key.
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5_

- [x] 2. Implement the source-import branch in `apply(src_dir, ctx=None)`
  - [x] 2.1 Resolve the missing module and classify the importing file
    - Re-parse the quoted module from the current error text (the runner passes the
      same text `matches` saw), reduce it to its top-level segment, and look it up in
      `MODULE_TO_DIST` to get the mapped distribution; a top-level segment absent
      from the table takes the Refuse_Path (handled in task 4).
    - Determine the importing file and classify it with `src_dir.is_test(rel)`; on
      the source path the import is treated as package source (a test-owned break is
      routed elsewhere by the runner before a source-only rule runs). Never iterate
      into or read a path for which `is_test` is true for a source-path rewrite.
    - _Requirements: 1.1, 3.1, 6.1_
  - [x] 2.2 Locate build metadata and append the mapped distribution to `install_requires`
    - Probe the metadata files in a fixed order and edit the first that declares the
      dependency list: `setup.py` (`install_requires=[ ... ]` list literal),
      `setup.cfg` (`install_requires =` block under `[options]`, one requirement per
      indented line), then `pyproject.toml` (the `project.dependencies` array or
      tool-specific equivalent). Narrowly locate the list region and append a
      `"<dist>"` element, leaving every other argument and line unchanged.
    - When an entry is added, write the edited file through the guarded
      `src_dir.write(rel, new)` and record that relative path in the changed list.
    - _Requirements: 3.1, 3.2, 3.4, 6.3, 7.1_
  - [x] 2.3 Dedupe the source-import edit
    - If the mapped distribution is already present in the dependency list — by
      distribution name, case-insensitively, ignoring any version specifier
      (e.g. `PyYAML>=5` counts as present) — leave the file byte-for-byte unchanged
      and report that no file was changed.
    - _Requirements: 3.3, 7.2_

- [x] 3. Register the rule in the rule registry
  - Append `"r010-missing-dependency"` to the `RULE_FILES` list in
    `engine/rules/__init__.py`, matching how the existing rules are registered (the
    registry loads each dashed filename via `importlib.util`).
  - Confirm the new entry is picked up by `RULES = [_load(f) for f in RULE_FILES]`
    so `first_matching_rule` can select it.
  - _Requirements: 1.1_

- [x] 4. Implement the Refuse_Path and return the changed list
  - An error whose top-level module is not a `MODULE_TO_DIST` key is rejected in
    `matches`, so `apply` is never entered for it; if `apply` is reached (source
    path) but no build-metadata file declares an editable `install_requires`, make
    no change, synthesize no distribution name, and return an empty changed list —
    the runner treats an empty result as "no progress" rather than letting a
    half-fix win.
  - Leave the source tree byte-for-byte unchanged on any refusal and return the
    accumulated list of changed relative paths (empty when nothing changed).
  - _Requirements: 5.1, 5.2, 5.3, 7.2_

- [x] 5. Checkpoint - source path and registration
  - Ensure the module imports cleanly via the registry and all tests pass, ask the
    user if questions arise.

- [x] 6. Implement the test-import branch (test-environment install + Test_Dependency plumbing)
  - [x] 6.1 Add the `ctx` test-install channel the rule signals through
    - Add the `ctx` mechanism by which a rule requests a test-environment-only
      install (e.g. appending the mapped distribution to a `ctx["test_dependencies"]`
      list, or a `ctx["install_test_dependency"](dist)` hook), and have the runner
      (`engine/runner.py`) drain it when it next builds the test image so the frozen
      test suite can import the module. This channel does not exist today; if it is
      deferred, this sub-task is the gap marker — do not emit a silent half-fix.
    - _Requirements: 4.1_
  - [x] 6.2 Add the additive run-event Test_Dependency recording
    - Record the installed distribution in the run events as a Test_Dependency,
      distinct from `install_requires`. The run-event schema's `type` enum is closed
      with `unevaluatedProperties: false`, so this is an **additive** contract change
      (a new event type, or a `test_dependencies` field on an existing event) made
      together across `contract/run-event.schema.json`, `dashboard/fixtures/`, and
      `tests/test_contract.py` per `CONTRACT.md`. Keep the change additive so
      validators still accept events without the new field. If deferred, this
      sub-task is the gap marker.
    - _Requirements: 4.3_
  - [x] 6.3 Wire the test-import branch in `apply`
    - When the importing file is a test file, make no file edit: signal the
      test-environment install via the task 6.1 `ctx` channel, add the distribution
      to neither `install_requires` nor any package file, leave the test file
      byte-for-byte unchanged, and return an empty changed list.
    - _Requirements: 4.1, 4.2, 4.4, 6.2, 7.3_

- [ ] 7. Add example-based tests to `tests/test_rules.py`
  - These are Necromancer's own engine tests (normal code, not a revived package's
    frozen suite), so update them as the rule is added; reuse the existing
    `tree(tmp_path, files)` helper and `_by_rule_id` accessor, binding
    `R10 = _by_rule_id("MR-2026-010-missing-dependency")`.
  - [-] 7.1 Test `matches()` and the `MODULE_TO_DIST` table
    - Assert `matches` is true for `No module named 'yaml'`,
      `No module named 'dateutil.parser'` (top-level extraction), and
      `No module named 'nose'` (differing distribution name); false for
      `No module named 'numpy'` (unmapped) and `invalid mode: 'U'` (unrelated).
    - Assert `MODULE_TO_DIST` has exactly the eight entries with the three
      differing-name mappings (`nose`→`pynose`, `yaml`→`PyYAML`,
      `dateutil`→`python-dateutil`), and that `apply` uses the value, not the key.
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 2.1, 2.2, 2.3_
  - [~] 7.2 Test the source-import `install_requires` edits across metadata formats
    - Across `setup.py` (list literal), `setup.cfg` (`[options]` block), and
      `pyproject.toml` (dependency array), assert the mapped distribution is
      appended, every existing entry is preserved, only the dependency-list region
      changes, and the edited file is reported as changed via `SourceTree.write`.
    - Assert the dedupe case (distribution already present, incl. with a version
      specifier) leaves the file byte-for-byte unchanged and reports no change.
    - _Requirements: 3.1, 3.2, 3.3, 3.4, 7.1, 7.2_
  - [~] 7.3 Test the test-import Test_Dependency outcome
    - With a fake `ctx` that captures the test-install request, assert a test-file
      import records the mapped distribution as a test-only dependency, writes to no
      package file (empty changed list), adds nothing to `install_requires`, and
      leaves the test file byte-for-byte unchanged. Gate any run-event assertion on
      the additive contract support from task 6.2, asserting against the captured
      `ctx` request otherwise.
    - _Requirements: 4.1, 4.2, 4.3, 4.4, 6.2, 7.3_
  - [~] 7.4 Test the Refuse_Path and scope/policy
    - Assert an unmapped top-level module (`numpy`) yields `matches` false and, if
      `apply` is forced, an empty changed list with byte-identical files and no
      synthesized distribution name; assert the source path with no editable
      `install_requires` returns an empty changed list.
    - Assert unrelated metadata lines are preserved exactly, an unchanged file is
      reported unchanged, test paths are never written (a direct
      `src_dir.write(<test_path>, ...)` raises), and build metadata is treated as
      non-test build source so its guarded write succeeds.
    - _Requirements: 5.1, 5.2, 5.3, 6.1, 6.3, 7.1, 7.2_

- [~] 8. Final checkpoint - full suite
  - Ensure all tests pass, ask the user if questions arise.

## Notes

- Tasks contain no `*`-marked sub-tasks because `design.md` has no "Correctness
  Properties" section; the rule is a small, data-driven transformer, so its
  example-based test tasks are the primary, required verification rather than
  optional property tests.
- Each task references the specific requirement sub-clauses it satisfies for
  traceability.
- The `MODULE_TO_DIST` table, the matcher, the source `install_requires` edit, and
  the test-import outcome are taken from `design.md`; implementation tasks must not
  widen the rule's scope — any missing module beyond the eight mapped keys, or any
  metadata form the rule cannot narrowly locate, must fall to the refuse path.
- Task 6 isolates the two pieces of plumbing the design flagged as absent today
  (the `ctx` test-install channel and the additive run-event Test_Dependency
  recording). Any contract change there MUST be additive and land together across
  `contract/run-event.schema.json`, `dashboard/fixtures/`, and
  `tests/test_contract.py` per `CONTRACT.md`. If that plumbing is deferred, tasks
  6.1 and 6.2 are the explicit gap markers — the source path (tasks 1–4) still
  lands independently.
- Tests go in Necromancer's own `tests/test_rules.py`, which the migration policy
  treats as normal code to update when a rule is added — not a revived package's
  frozen suite.

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1"] },
    { "id": 1, "tasks": ["1.2"] },
    { "id": 2, "tasks": ["2.1"] },
    { "id": 3, "tasks": ["2.2"] },
    { "id": 4, "tasks": ["2.3", "4"] },
    { "id": 5, "tasks": ["3"] },
    { "id": 6, "tasks": ["5"] },
    { "id": 7, "tasks": ["6.1", "6.2"] },
    { "id": 8, "tasks": ["6.3"] },
    { "id": 9, "tasks": ["7.1", "7.2", "7.3", "7.4"] },
    { "id": 10, "tasks": ["8"] }
  ]
}
```
