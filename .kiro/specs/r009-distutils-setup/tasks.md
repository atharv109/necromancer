# Implementation Plan: r009-distutils-setup
## Overview
Build the `MR-2026-009-distutils-setup` migration rule as a single file in
`engine/rules/`, register it in the rule registry so the runner can select it,
then cover its behavior with engine-side unit tests in `tests/rules/`. Work
proceeds strictly in that order — rule file, registration, tests — so each step
builds on the previous one and the rule is wired into the loaded `RULES` list
before any test imports it.
The design document uses concrete Python, so no implementation-language choice is
needed. Following the project convention, every source `.py` and build-metadata
file is read and written through `SourceTree` (never the host filesystem
directly). The `IMPORT_MAP`, the matcher, and the three worked
`from distutils … import …` rewrites are taken from `design.md`; the rule edits
ONLY the package's own `setup.py` at the source root and refuses rather than
half-fixes any `distutils` usage the table does not cover unambiguously.
Tasks 1–8 (the rule file, registration, and the engine-side tests) are complete.
Tasks 9–10 add the file-aware matcher that splits the `distutils` error with r010:
r009 claims it only for `setup.py`, r010 for package source. The shared selection
change (`first_matching_rule(error_text, owner_file=None)` and the runner passing
`owner`) is owned by the r010 spec (its task 9); r009 depends on that and does not
edit `engine/rules/__init__.py` itself. `apply()` is unchanged.
## Tasks
- [x] 1. Create the rule module `engine/rules/r009-distutils-setup.py`
  - [x] 1.1 Define the rule's identity and the `IMPORT_MAP` data model
    - Create `engine/rules/r009-distutils-setup.py` with a module docstring stating
      the rule's intent and scope (PEP 632 removed `distutils` in Python 3.12 and
      it is still absent in 3.13; the rule edits `setup.py` only and refuses
      everything outside the mapped import forms).
    - Expose the module-level constants `RULE_ID = "MR-2026-009-distutils-setup"`,
      `TITLE = "distutils removed in Python 3.12 (PEP 632) -> setuptools equivalents in setup.py"`,
      and `SPEC_PATH = ".kiro/specs/r009-distutils-setup/"`.
    - Define the ordered `IMPORT_MAP` as the rule's single source of truth: the
      three (Distutils_Import_Form → Setuptools_Equivalent) regex/replacement
      pairs — `from distutils.core import setup, Extension` →
      `from setuptools import setup, Extension`;
      `from distutils.core import setup` → `from setuptools import setup`;
      `from distutils.extension import Extension` → `from setuptools import Extension`.
      Each pattern is line-anchored (`^…$` with `re.M`), whitespace-tolerant but
      narrow, and preserves the imported-name list and its order exactly. Order
      the two-name `distutils.core` form before the single-name `setup` form so the
      bare pattern cannot mis-rewrite a two-name line.
    - _Requirements: 2.1, 2.2, 2.3_
  - [x] 1.2 Implement `matches(error_text)`
    - Capture the quoted module from `No module named '<mod>'` with a regex such as
      `No module named '([^']+)'`, then test the captured name against the
      `distutils` package.
    - Return true only when the captured module is exactly `distutils` or starts
      with the prefix `distutils.` (so a submodule form such as
      `No module named 'distutils.core'` also matches); return false for an `imp`
      error and for any unrelated failure such as `invalid mode: 'U'`.
    - _Requirements: 1.1, 1.2, 1.3_
  - [x] 1.3 Implement the `setup.py` rewrite in `apply(src_dir, ctx=None)`
    - Resolve `setup.py` via `src_dir.exists("setup.py")`; if it is absent, make no
      change and return an empty changed list.
    - Read the file via `src_dir.read("setup.py")`; never iterate or rewrite any
      file other than `setup.py`, and skip any path for which `src_dir.is_test(rel)`
      is true so test files are never read for rewriting.
    - Apply the `IMPORT_MAP` rewrites in order — the two-name `distutils.core` form
      before the single-name form — each matched line-anchored on its own line,
      preserving the imported-name list and its order exactly:
      `from distutils.core import setup` → `from setuptools import setup`;
      `from distutils.core import setup, Extension` →
      `from setuptools import setup, Extension`;
      `from distutils.extension import Extension` → `from setuptools import Extension`.
    - These are source rewrites of `setup.py` (not an install-requirement addition)
      because a `distutils` import failure surfaces at build time: `setup.py` runs
      before any requirement is installed, and setuptools is already present in
      every modern build environment.
    - When the transformed text differs from the text read, write it back through
      `src_dir.write("setup.py", content)` and record `"setup.py"` in the
      changed-files list; when identical, do not write and leave the file
      byte-for-byte unchanged. Return the accumulated changed relpaths.
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 4.1, 4.2, 5.1, 5.2_
  - [x] 1.4 Implement the refuse-to-half-fix path and return the changed list
    - Any `setup.py` `distutils` form not in the `IMPORT_MAP` (for example
      `import distutils`, `from distutils import core`,
      `from distutils.command.build_ext import build_ext`, or a call-site
      `distutils.core.setup(...)` usage) matches no pattern, so `setup.py` is left
      byte-for-byte unchanged rather than guessed at.
    - A `distutils` import or usage in any file other than `setup.py` is never
      iterated — the rule only ever touches `setup.py` — so that file is left
      byte-for-byte unchanged and no change is reported.
    - Return the accumulated list of changed relative paths (empty when nothing
      changed).
    - _Requirements: 3.1, 3.2, 3.3, 4.2_
- [x] 2. Register the rule in the rule registry
  - Append `"r009-distutils-setup"` to the `RULE_FILES` list in
    `engine/rules/__init__.py`, matching how the existing rules are registered (the
    registry loads each dashed filename via `importlib.util`).
  - Confirm the new entry is picked up by `RULES = [_load(f) for f in RULE_FILES]`
    so `first_matching_rule` can select it.
  - _Requirements: 1.1_
- [x] 3. Checkpoint - rule file and registration
  - Ensure the module imports cleanly via the registry and all tests pass, ask the
    user if questions arise.
- [x] 4. Set up / extend the engine-side test package `tests/rules/`
  - Create `tests/rules/__init__.py` if it is not already present so pytest
    discovers the package under the configured `testpaths = ["tests"]`.
  - Create `tests/rules/test_r009_distutils_setup.py` reusing the
    `tree(tmp_path, files)` helper convention from the r006 tests — it writes the
    given files and returns a `SourceTree` — and importing the r009 rule module
    from the loaded `engine.rules.RULES` registry.
  - These are engine tests for the rule, not a revived package's tests, so the
    migration policy's "never edit tests" rule does not apply to this file.
  - _Requirements: 1.1_
- [x] 5. Cover the matcher and the three import rewrites
  - [x] 5.1 Test `matches()` true/false behavior
    - Assert `matches("ModuleNotFoundError: No module named '<mod>'")` is true for
      `distutils`, `distutils.core`, and `distutils.extension`.
    - Assert `matches()` is false for an `imp` error and for an unrelated error such
      as `invalid mode: 'U'`.
    - _Requirements: 1.1, 1.2, 1.3_
  - [x] 5.2 Test the three `setup.py` import rewrites
    - Given `setup.py` containing `from distutils.core import setup`, assert it
      becomes `from setuptools import setup`; given
      `from distutils.core import setup, Extension`, assert it becomes
      `from setuptools import setup, Extension` with the name order preserved; given
      `from distutils.extension import Extension`, assert it becomes
      `from setuptools import Extension`.
    - Assert `apply` returns `["setup.py"]` in the changed list and that every other
      file is left unchanged.
    - _Requirements: 2.1, 2.2, 2.3, 2.4_
- [x] 6. Cover refusal and scope
  - [x] 6.1 Test refusal for unmapped `setup.py` forms
    - Given a `setup.py` whose `distutils` use is an unmapped form (`import
      distutils`, `from distutils import core`,
      `from distutils.command.build_ext import build_ext`, or a call-site
      `distutils.core.setup(...)`), assert `apply` makes no change, returns an empty
      list, and leaves `setup.py` byte-for-byte identical.
    - _Requirements: 3.2, 3.3, 4.2_
  - [x] 6.2 Test non-`setup.py` distutils use and missing `setup.py`
    - Given a `distutils` import in a non-`setup.py` source file, assert the file is
      left unchanged and `apply` returns an empty changed list.
    - Given a package with no `setup.py`, assert `apply` refuses cleanly: no change
      and an empty changed list.
    - _Requirements: 3.1, 3.3, 4.2_
- [x] 7. Cover policy edges and the end-to-end anchor
  - Assert that test paths are skipped (`is_test`) and that writes go through the
    guard — a direct `src_dir.write(<test_path>, ...)` raises — while `setup.py` is
    treated as non-test build source so its guarded write succeeds.
  - Assert unrelated `setup.py` lines are preserved exactly and a file left
    textually unchanged is reported as unchanged.
  - Reference the **money** example package, whose `setup.py` imports from
    `distutils`, as the end-to-end anchor revived by this rule with its own frozen
    test suite left untouched as the acceptance oracle.
  - _Requirements: 4.1, 4.2, 5.1, 5.2_
- [x] 8. Final checkpoint - full suite
  - Ensure all tests pass, ask the user if questions arise.
- [x] 9. Make `r009.matches` file-aware (split the distutils error with r010)
  - Change `r009.matches(error_text)` to `matches(error_text, owner_file=None)`.
    For a candidate `distutils` error (the `matches` test today), return true only
    when the owning file is `setup.py` at the source root; return false when the
    owner is package source (not `setup.py`) or a test file, so r010 adds
    `setuptools` to `install_requires` for the source case and r010's
    test-dependency branch handles a test file. When `owner_file` is None, preserve
    today's behavior and still claim the error, as a documented fallback so nothing
    regresses when the owner cannot be determined.
  - The second parameter is optional and additive; it only narrows the `distutils`
    claim and does not change `apply()` (which still edits only `setup.py`).
  - DEPENDENCY: this task relies on the shared selection change
    (`first_matching_rule(error_text, owner_file=None)` passing the owning file to
    file-aware matchers, and the runner passing `owner`) that is owned by the r010
    spec's task 9. Do not edit `engine/rules/__init__.py` in this task; it is r010's
    to change. Sequence this task after r010 task 9.1 lands.
  - _Requirements: 6.1, 6.2, 6.3, 6.4, 6.5_
- [x] 10. Test the `setup.py` side of the split
  - In `tests/rules/test_r009_distutils_setup.py`, assert
    `matches("No module named 'distutils'", owner_file="setup.py")` is true (r009's
    side), `owner_file="src/pkg.py"` is false (r010's side),
    `owner_file="tests/test_x.py"` is false (test file → r010's test-dependency
    branch), and that calling `matches` with no `owner_file` preserves the pre-split
    claim (the documented fallback).
  - Assert the non-`distutils` behavior is unchanged: the three mapped import
    rewrites and the refuse cases still hold.
  - These are engine tests (normal code), not a revived package's frozen suite.
  - _Requirements: 6.1, 6.2, 6.3, 6.4_
## Notes
- Tasks contain no `*`-marked sub-tasks because `design.md` has no "Correctness
  Properties" section; the rule is a small, data-driven string transformer, so its
  test tasks are the primary, required verification rather than optional property
  tests.
- Each task references the specific requirement sub-clauses it satisfies for
  traceability.
- The `IMPORT_MAP`, the matcher, and the `setup.py`-only scope are taken from
  `design.md`; implementation tasks must not widen the rule's scope — any
  `distutils` import form beyond the three mapped shapes, or any `distutils` usage
  outside `setup.py`, must fall to the refuse path.
- The shared `first_matching_rule(error_text, owner_file=None)` change and the
  runner passing `owner` are owned by the r010 spec (its task 9). r009 task 9
  depends on that and does not edit `engine/rules/__init__.py` itself.
- `tests/rules/` is the location the r006 tests introduced; reuse it and its
  `tree(tmp_path, files)` helper convention, adding `tests/rules/__init__.py` only
  if it is not already present.
## Task Dependency Graph
```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1"] },
    { "id": 1, "tasks": ["1.2"] },
    { "id": 2, "tasks": ["1.3"] },
    { "id": 3, "tasks": ["1.4"] },
    { "id": 4, "tasks": ["2"] },
    { "id": 5, "tasks": ["3"] },
    { "id": 6, "tasks": ["4"] },
    { "id": 7, "tasks": ["5.1", "5.2", "6.1", "6.2", "7"] },
    { "id": 8, "tasks": ["8"] },
    { "id": 9, "tasks": ["9"] },
    { "id": 10, "tasks": ["10"] }
  ]
}
```
