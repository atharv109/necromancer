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
Tasks 1–6 (the rule file, registration, and the `ctx`/contract plumbing) are
complete. Tasks 9–13 add the agreed design decisions on top of that base: the
shared file-aware matcher and the runner reaching the test branch, the
`distutils`→`setuptools` entry, the requirements-file and no-`install_requires`
source paths, and the static-only refusal. Task 7 (tests) is extended with
sub-tasks that cover the new behavior and reconcile the pre-seeded tests; task 8
remains the final checkpoint.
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
    - Define `MODULE_TO_DIST` as the rule's single source of truth with the
      starting entries: `mock`→`mock`, `six`→`six`, `nose`→`pynose`,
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
      install (appending the mapped distribution to a `ctx["test_dependencies"]`
      list), and have the runner (`engine/runner.py`) drain it when it next builds
      the test image so the frozen test suite can import the module.
    - _Requirements: 4.1_
  - [x] 6.2 Add the additive run-event Test_Dependency recording
    - Record the installed distribution in the run events as a Test_Dependency,
      distinct from `install_requires`, via the `test_dependency` event type added
      across `contract/run-event.schema.json`, `dashboard/fixtures/`, and
      `tests/test_contract.py` per `CONTRACT.md`. Additive: validators still accept
      events without the new type.
    - _Requirements: 4.3_
  - [x] 6.3 Wire the test-import branch in `apply`
    - When the importing file is a test file, make no file edit: signal the
      test-environment install via the task 6.1 `ctx` channel, add the distribution
      to neither `install_requires` nor any package file, leave the test file
      byte-for-byte unchanged, and return an empty changed list.
    - _Requirements: 4.1, 4.2, 4.4, 6.2, 7.3_
- [x] 7. Add example-based tests to `tests/test_rules.py`
  - These are Necromancer's own engine tests (normal code, not a revived package's
    frozen suite), so update them as the rule is added; reuse the existing
    `tree(tmp_path, files)` helper and `_by_rule_id` accessor, binding
    `R10 = _by_rule_id("MR-2026-010-missing-dependency")`.
  - [x] 7.1 Test `matches()` and the `MODULE_TO_DIST` table
    - Assert `matches` is true for `No module named 'yaml'`,
      `No module named 'dateutil.parser'` (top-level extraction), and
      `No module named 'nose'` (differing distribution name); false for
      `No module named 'numpy'` (unmapped) and `invalid mode: 'U'` (unrelated).
    - Assert `MODULE_TO_DIST` has the expected entries with the three
      differing-name mappings (`nose`→`pynose`, `yaml`→`PyYAML`,
      `dateutil`→`python-dateutil`) and the `distutils`→`setuptools` entry (task 10),
      and that `apply` uses the value, not the key.
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 2.1, 2.2, 2.3_
  - [x] 7.2 Test the source-import `install_requires` edits across metadata formats
    - Across `setup.py` (list literal), `setup.cfg` (`[options]` block), and
      `pyproject.toml` (dependency array), assert the mapped distribution is
      appended, every existing entry is preserved, only the dependency-list region
      changes, and the edited file is reported as changed via `SourceTree.write`.
    - Assert the dedupe case (distribution already present, incl. with a version
      specifier) leaves the file byte-for-byte unchanged and reports no change.
    - _Requirements: 3.1, 3.2, 3.3, 3.4, 7.1, 7.2_
  - [x] 7.3 Test the test-import Test_Dependency outcome
    - With a fake `ctx` that captures the test-install request, assert a test-file
      import records the mapped distribution as a test-only dependency, writes to no
      package file (empty changed list), adds nothing to `install_requires`, and
      leaves the test file byte-for-byte unchanged.
    - _Requirements: 4.1, 4.2, 4.3, 4.4, 6.2, 7.3_
  - [x] 7.4 Test the Refuse_Path and scope/policy
    - Assert an unmapped top-level module (`numpy`) yields `matches` false and, if
      `apply` is forced, an empty changed list with byte-identical files and no
      synthesized distribution name; assert the source path with no editable
      `install_requires` returns an empty changed list.
    - Assert unrelated metadata lines are preserved exactly, an unchanged file is
      reported unchanged, test paths are never written (a direct
      `src_dir.write(<test_path>, ...)` raises), and build metadata is treated as
      non-test build source so its guarded write succeeds.
    - _Requirements: 5.1, 5.2, 5.3, 6.1, 6.3, 7.1, 7.2_
  - [x] 7.5 Reconcile the pre-seeded and redundant tests in `tests/test_rules.py`
    - Fix the two pre-seeded r010 tests that assert the rule should auto-create
      `setup.py` when NO metadata file exists: the approved behavior is that a
      package with no `setup.py`/`setup.cfg`/`pyproject.toml` still REFUSES and
      creates nothing (returns `[]`), while a `setup.py` with a `setup()` call but no
      `install_requires` now gets one added. Rewrite the two tests to the approved
      behavior; never change an assertion into a weaker check elsewhere.
    - Remove the now-stale `xfail` on the `ctx` `test_dependencies` signal test,
      since task 6.3 landed that branch; the test now asserts the drained request
      directly.
    - De-duplicate the redundant 7.1 tests that were appended in the previous
      iteration so each behavior is asserted once.
    - These edits are to Necromancer's OWN engine tests (normal code), not a revived
      package's frozen suite, so the migration policy's "never edit tests" rule does
      not apply to this file.
    - _Requirements: 10.1, 10.3, 4.1, 2.5_
- [x] 8. Final checkpoint - full suite
  - Ensure all tests pass, ask the user if questions arise.
- [x] 9. Shared file-aware matcher and runner wiring (owned by this spec)
  - [x] 9.1 Make `first_matching_rule` pass the owning file to file-aware matchers
    - Change `first_matching_rule(error_text)` in `engine/rules/__init__.py` to
      `first_matching_rule(error_text, owner_file=None)`. Pass `owner_file` ONLY to
      matchers whose signature accepts a second parameter — introspect via
      `inspect.signature`, or call with the extra argument and fall back on
      `TypeError`. The other seven rules keep `matches(error_text)` unchanged and
      unaffected; the change is backward compatible and additive.
    - Have the runner (`engine/runner.py`) pass the already-computed `owner` into
      `first_matching_rule(first_error, owner)`.
    - NOTE: this task is the single owner of the `engine/rules/__init__.py` change.
      r009 task 9 depends on this task and does not edit `__init__.py` independently.
    - _Requirements: 8.1, 8.5_
  - [x] 9.2 Make `r010.matches` file-aware for its `distutils` entry
    - Change `r010.matches(error_text)` to `matches(error_text, owner_file=None)`.
      For the `distutils`→`setuptools` entry specifically, return true only when the
      owner is package SOURCE — not `setup.py` at the source root and not a test file
      (via `SourceTree.is_test` / `is_test_path` semantics). Return false for a
      `setup.py` owner (r009's side) and for a test-file owner on the source path.
      When `owner_file` is None, preserve the pre-split behavior (still claim the
      `distutils` entry) as a documented fallback. All eight non-`distutils` entries
      keep matching purely by table membership.
    - _Requirements: 8.1, 8.2, 8.3, 8.4_
  - [x] 9.3 Test the file-aware split in `tests/test_rules.py`
    - Assert `R10.matches("No module named 'distutils'", owner_file="src/pkg.py")`
      is true (package source), `owner_file="setup.py"` is false (r009's side),
      `owner_file="tests/test_x.py"` is false on the source path, and no `owner_file`
      preserves the pre-split claim.
    - Assert the non-`distutils` entries ignore `owner_file` (same result with and
      without it).
    - _Requirements: 8.1, 8.2, 8.3, 8.4_
- [x] 10. Add the `distutils`→`setuptools` entry to `MODULE_TO_DIST`
  - Add `distutils`→`setuptools` to the `MODULE_TO_DIST` table (setuptools provides
    distutils on Python 3.12+). This entry fires only on the package-source side of
    the split with r009 (task 9). When package source imports `distutils`, `apply`
    adds `setuptools` to `install_requires`.
  - Covered by the matcher/table assertions in task 7.1 and the split test in 9.3.
  - _Requirements: 2.1, 2.5, 8.2_
- [x] 11. Reach the test-dependency branch end-to-end in the runner
  - In `engine/runner.py`, before calling `modernize.try_modernize` in the
    Blocked_By_Test branch, consult r010 for the first error with the test-file
    owner (via the file-aware `first_matching_rule` from task 9). If r010 claims it
    (test-file owner, module whose top-level is a `MODULE_TO_DIST` key): call
    `apply` so the distribution is appended to `ctx["test_dependencies"]`, drain it
    into `sandbox.run_tests(..., test_dependencies=...)` (TEST ENVIRONMENT ONLY),
    rerun the suite, and emit the `test_dependency` run event carrying `module`,
    `distribution`, `rule_id`, and `test_file` (already defined in the contract; the
    runner now actually emits it). Never edit the test file.
  - Only if r010 does not claim the test-file error does the modernizer run as today.
  - Add a runner-flow test in `tests/test_runner_flow.py` (new file; the existing
    `tests/test_owner_detection.py` covers owner logic) asserting the routing, the
    drained install, the emitted `test_dependency` event fields, the untouched test
    file, and the fall-through to the modernizer when r010 does not claim.
  - _Requirements: 11.1, 11.2, 11.3, 11.4_
- [x] 12. Append the distribution to a computed-from-requirements-file source path
  - When `setup.py` computes `install_requires` from a requirements file named by a
    LITERAL filename (for example
    `install_requires = open('requirements.txt').read().splitlines()` or a
    `read('requirements.txt')` pattern) and that file EXISTS in the source tree,
    append the mapped distribution to that referenced file through the guarded
    `SourceTree.write` — one requirement per line, deduped by distribution name
    (case-insensitively, ignoring any version specifier) — and report that file as
    changed. Refuse (empty changed list) when the filename is not a literal or the
    file does not exist. Read the metadata statically; never execute package code to
    learn the filename.
  - Add a sub-task test in `tests/test_rules.py`: a literal `requirements.txt` that
    exists gets the distribution appended and reported changed; a non-literal
    filename and a missing file each refuse with an empty changed list.
  - _Requirements: 9.1, 9.2, 9.3, 5.4, 5.5, 7.1_
- [x] 13. Insert `install_requires` when a `setup()` call has none
  - When the importing file is package source and `setup.py` contains a `setup(...)`
    call with NO `install_requires` keyword argument, narrowly insert a new
    `install_requires=["<dist>"]` keyword argument into that call, leaving every
    other argument and line unchanged, write through `SourceTree.write`, and report
    `setup.py` as changed. A package with NO metadata file at all still refuses and
    creates nothing (this supersedes the old "refuse when no install_requires
    declared" wording on the source path for the `setup.py` case; no-metadata-file
    still refuses).
  - Add a sub-task test in `tests/test_rules.py`: a `setup.py` with a `setup()` call
    and no `install_requires` gains `install_requires=["<dist>"]` with other
    arguments intact and is reported changed; a package with no metadata file refuses
    and creates nothing. (Covered together with task 7.5's reconciliation of the two
    pre-seeded auto-create tests.)
  - _Requirements: 10.1, 10.2, 10.3, 5.4, 7.1_
- [x] 14. Follow `install_requires=<variable>` to its assignment
  - When `install_requires` is assigned a bare variable name (for example
    `install_requires=requirements`), statically locate that variable's module-level
    assignment in `setup.py` and dispatch: if the RHS is an inline `[ ... ]` list
    literal, append the mapped distribution to THAT list literal (deduped, other
    lines preserved) and report `setup.py` changed; if the RHS is computed (possibly
    through one further variable hop, e.g. `requirements = filter(..., packages)`
    where `packages` opens a literal requirements file) from a literal
    `Requirements_File` that exists, append to that file (deduped, one per line) and
    report it changed; otherwise refuse with an empty changed list. The chase is
    bounded to two hops and reads metadata statically; never execute package code.
  - Try the variable shape before the inline requirements-file scan in `apply`'s
    computed branch, since the RHS is where the list literal or filename lives.
  - Add tests in `tests/test_rules.py`: `install_requires=requirements` with
    `requirements = [...]` (pytoshop) appends to the list literal; with the variable
    computed from another variable that opens a literal `requirements.txt` (polyglot)
    appends to that file; an already-present distribution is a no-op; an unresolvable
    variable refuses.
  - _Requirements: 9.4, 5.4, 7.1_
- [x] 15. Install several test dependencies per run, and hand a source error back
  to the rule loop (runner wiring, owned by this spec)
  - In `engine/runner.py`, make the test-dependency route a loop: after each
    test-env install and rerun, recompute the first error; while it is still a
    test-file missing-module error r010 maps, install the next mapped distribution
    and rerun again, emitting one `test_dependency` event per install. Stop on a
    passing suite (revived), when r010 no longer claims the error, when no new
    distribution is requested, or on an install failure (talon: `pynose` then
    `mock`).
  - When the post-install first error's owner is PACKAGE SOURCE (not a test file),
    return to the normal rule loop (`continue`) rather than running the modernizer or
    emitting blocked, so a source rule clears it and the runner records a
    `rule_applied` (street-address: `six` in `streetaddress/streetaddress.py`). Never
    apply a rule for a non-test owner inside the test-dependency loop.
  - Add end-to-end tests in `tests/test_runner_flow.py`: a run missing two test-only
    dependencies installs both and ends revived with two `test_dependency` events; a
    run whose test-env install uncovers a package-source missing dependency ends
    revived via a `rule_applied` (not blocked).
  - _Requirements: 11.5, 11.6_
## Notes
- Tasks contain no `*`-marked sub-tasks because `design.md` has no "Correctness
  Properties" section; the rule is a small, data-driven transformer, so its
  example-based test tasks are the primary, required verification rather than
  optional property tests.
- Each task references the specific requirement sub-clauses it satisfies for
  traceability.
- The shared `first_matching_rule(error_text, owner_file=None)` change and the
  runner passing `owner` are owned by task 9 of THIS spec; r009's matcher task
  references it as a dependency so both specs do not edit `engine/rules/__init__.py`
  independently.
- Any contract work for the Test_Dependency recording MUST be additive and land
  together across `contract/run-event.schema.json`, `dashboard/fixtures/`, and
  `tests/test_contract.py` per `CONTRACT.md`. The `test_dependency` event is already
  defined in the contract; task 11 makes the runner emit it.
- Tests go in Necromancer's own `tests/test_rules.py` (rule behavior) and
  `tests/test_runner_flow.py` (new, the runner-flow reachability test), which the
  migration policy treats as normal code to update when a rule is added — not a
  revived package's frozen suite.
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
    { "id": 9, "tasks": ["9.1"] },
    { "id": 10, "tasks": ["9.2", "10"] },
    { "id": 11, "tasks": ["11", "12", "13", "14", "15"] },
    { "id": 12, "tasks": ["9.3", "7.1", "7.2", "7.3", "7.4", "7.5"] },
    { "id": 13, "tasks": ["8"] }
  ]
}
```
