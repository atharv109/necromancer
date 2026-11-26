# Implementation Plan: t001-test-modernizer

## Overview

This plan builds the Test Modernizer tier under `engine/modernize/` with tests
under `tests/modernize/`, following the module layout in `design.md`. Work
proceeds bottom-up: the closed data tables and AST analysis first, then the four
transform categories (with the `2to3` Docker runner), then the Verifier trust
boundary, then the tier entry point, and finally the runner/verdict wiring that
reports "revived (tests modernized)". Property-based tests for Properties 1–10
sit next to the code they check; container-backed `2to3` behavior is covered by
a small number of integration examples.

**External dependency — owned by Claude Code (do NOT implement here):** the
additive `tests_modernized` / `modernize_transforms` fields in
`contract/run-event.schema.json`, the dashboard fixtures, and
`tests/test_contract.py` are a separate work item. The `engine/modernize/` code
*emits* those fields and our own tests validate verdict payloads against a
**local schema-copy fixture** under `tests/modernize/fixtures/` so this spec's
tests pass before Claude Code's change lands. Tasks that belong to Claude Code
are labelled `[Claude Code]` and MUST NOT be implemented by the task-execution
agent.

## Tasks

- [x] 1. Set up the modernize package skeleton and shared errors
  - Create `engine/modernize/__init__.py`, `transforms.py`, `alias_table.py`,
    `twoto3.py`, `verifier.py`, `analysis.py` as a package with
    `from __future__ import annotations` headers and module docstrings stating
    intent and scope
  - Define the `ModernizeError` exception and the `ModernizeResult` and
    `VerifierResult` dataclasses (frozen) as declared in the design
  - Create the `tests/modernize/` directory with an empty `__init__.py` and a
    `fixtures/` folder (placeholder for the local schema copy)
  - _Requirements: 2.1_

- [x] 2. Define the closed data tables (single sources of truth)
  - [x] 2.1 Implement the Alias_Table
    - Add the 15-entry `ALIAS_TABLE` dict in `alias_table.py` with the exact
      mappings from the design, matching source rule `r008`
    - Provide a longest-alias-first ordering helper so a prefix rename cannot
      corrupt a longer alias (e.g. `assertNotAlmostEquals` before
      `assertAlmostEquals`)
    - _Requirements: 3.1_

  - [-]* 2.2 Write example test for the Alias_Table
    - Assert all 15 mappings are present and exact; assert longest-first ordering
    - _Requirements: 3.1_

  - [x] 2.3 Define the Fixer_Subset and the Transform_Set name set
    - Add `FIXER_SUBSET` (the eight fixer names) in `twoto3.py`
    - After the four transforms exist, expose `TRANSFORM_NAMES` from
      `transforms.py` equal to the four category names
    - _Requirements: 2.1, 4.1_

  - [-]* 2.4 Write example tests for the closed sets
    - Assert `TRANSFORM_NAMES` equals exactly the four category names (Req 2.1)
    - Assert `FIXER_SUBSET` equals exactly the eight fixer names (Req 4.1)
    - _Requirements: 2.1, 4.1_

- [x] 3. Implement AST analysis helpers
  - [x] 3.1 Implement test-function count, assert-call count, and expected-literal multiset
    - In `analysis.py` implement `test_function_count`, `assert_call_count`, and
      `expected_literals` using the standard-library `ast` module (parse only;
      execute nothing)
    - Count `FunctionDef`/`AsyncFunctionDef` named `test*`; count bare `assert`
      statements plus `assert*`/`fail*` attribute-call assertions; collect
      literal-valued assertion arguments (`Constant` and elements of literal
      list/tuple/set/dict args) into a `Counter`
    - _Requirements: 7.1, 8.1_

  - [-]* 3.2 Write property + example tests for analysis
    - **Feature: t001-test-modernizer, Property 3: Test-function and assert-call count invariance** (counting side)
    - **Validates: Requirements 3.3, 7.1, 7.4**
    - Add example tests for literal extraction incl. non-ASCII and nested literals
    - _Requirements: 7.1, 8.1_

- [x] 4. Implement the three host-only transforms
  - [x] 4.1 Implement the Alias_Rename transform
    - In `transforms.py` implement `AliasRename.apply(text)` as a word-boundary
      regex rename of only the alias method-name token at attribute/call sites,
      reading `ALIAS_TABLE`, leaving all call arguments byte-identical
    - _Requirements: 3.2, 3.3_

  - [x] 4.2 Implement the Moved_Import transform
    - Implement `MovedImport.apply(text)` rewriting `from flask.ext.X import Y` →
      `from flask_X import Y`, `import flask.ext.X` → `import flask_X` (alias
      preserved), and `collections.<ABC>` → `collections.abc.<ABC>` including the
      `from collections import <moved…>` form, mirroring `r005`/`r007`
    - _Requirements: 5.1, 5.3_

  - [x] 4.3 Implement the Open_Mode transform
    - Implement `OpenMode.apply(text)` rewriting mode `'U'`/`'rU'` to `'r'` on
      `open(`/`codecs.open(`/`io.open(` calls, leaving remaining arguments
      unchanged, mirroring `r002`
    - _Requirements: 5.2, 5.3_

  - [-]* 4.4 Write property tests for the host-only transforms
    - **Feature: t001-test-modernizer, Property 7: Alias rename preserves arguments** — **Validates: Requirements 3.2**
    - **Feature: t001-test-modernizer, Property 8: Moved-import rewrite correctness** — **Validates: Requirements 5.1**
    - **Feature: t001-test-modernizer, Property 9: Open-mode rewrite correctness** — **Validates: Requirements 5.2**
    - _Requirements: 3.2, 5.1, 5.2_

- [x] 5. Implement the 2to3 Docker runner and the Two_To_Three transform
  - [x] 5.1 Add the restricted 2to3 container invocation to the sandbox
    - Add `sandbox.run_2to3_fixers(src_dir, fixers, name)` alongside the existing
      `run_2to3_over`, invoking `python -m lib2to3 -w -n --no-diffs` with
      `-f <fixer>` repeated for each name, targeting `python:3.12-slim`, reusing
      `TWOTO3_IMAGE`, `_container_cmd`, and `_run` (uid 1000, `--memory 2g
      --cpus 1`, `HOME=/tmp`, only the work folder mounted); raise `SandboxError`
      if the container cannot run
    - _Requirements: 4.2, 4.3, 12.2_

  - [x] 5.2 Implement the Two_To_Three transform with the fixer-subset guard
    - In `twoto3.py` implement `_validate_fixers(requested)` raising
      `ModernizeError` for any name outside `FIXER_SUBSET`, and `run_2to3_subset`
      that copies pristine test files to a scratch dir, runs the subset via
      `sandbox.run_2to3_fixers`, and reads converted bytes back (never pointing
      2to3 at the live source tree); wrap `SandboxError` as `ModernizeError`
    - Wire `TwoToThree` into `transforms.py` delegating to this module
    - _Requirements: 4.1, 4.2, 4.3, 4.4, 12.2_

  - [-]* 5.3 Write edge + integration + smoke tests for the 2to3 path
    - EDGE: requesting a fixer outside `FIXER_SUBSET` raises and changes nothing (Req 4.4)
    - INTEGRATION (1–2 examples): one py2 snippet converted by the container, only subset fixers passed (Req 4.2); simulated container failure raises `ModernizeError` with no file change (Req 12.2)
    - SMOKE: the built command targets `python:3.12-slim`; no host `lib2to3` path exists (Req 4.3)
    - _Requirements: 4.2, 4.3, 4.4, 12.2_

- [x] 6. Assemble the Transform_Set registry and apply-all
  - [x] 6.1 Build the closed Transform_Set and `apply_all`
    - In `transforms.py` define `TRANSFORM_SET = (AliasRename(), TwoToThree(),
      MovedImport(), OpenMode())` and `apply_all(pristine_tests)` returning
      `(modernized_texts, transforms_applied)` where a category is listed iff it
      changed at least one file; non-matching input returned verbatim
    - _Requirements: 2.1, 2.2, 2.3, 10.4_

  - [ ]* 6.2 Write property tests for idempotence and attribution
    - **Feature: t001-test-modernizer, Property 1: Transform idempotence** — **Validates: Requirements 2.3, 10.4, 11.1, 11.2**
    - **Feature: t001-test-modernizer, Property 10: Transform attribution** — **Validates: Requirements 2.2**
    - _Requirements: 2.2, 2.3, 10.4, 11.1, 11.2_

- [x] 7. Checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [x] 8. Implement the Verifier trust boundary
  - [x] 8.1 Implement independent re-application and the three checks
    - In `verifier.py` implement `verify(pristine, modernized, transforms_applied)`
      returning `VerifierResult`: re-apply `transforms_applied` to pristine from
      scratch; require byte-for-byte identity (`failed_check="byte_identity"`),
      equal `test_function_count` and `assert_call_count`
      (`failed_check="counts"`), and equal `expected_literals` multiset
      (`failed_check="literals"`); accept only when all three pass; perform no
      writes
    - _Requirements: 6.1, 6.2, 6.3, 7.2, 7.3, 7.4, 8.2, 8.3_

  - [ ]* 8.2 Write property tests for the Verifier
    - **Feature: t001-test-modernizer, Property 2: Verifier re-application determinism (byte-identity)** — **Validates: Requirements 6.1, 6.3**
    - **Feature: t001-test-modernizer, Property 4: Expected-literal multiset invariance** — **Validates: Requirements 2.4, 5.3, 8.1, 8.3**
    - **Feature: t001-test-modernizer, Property 3: Test-function and assert-call count invariance** (verify side) — **Validates: Requirements 7.1, 7.4**
    - _Requirements: 6.1, 6.3, 7.4, 8.3_

  - [ ]* 8.3 Write property test for rejection + restoration (tampered candidates)
    - **Feature: t001-test-modernizer, Property 5: Rejection and restoration on any violated invariant**
    - **Validates: Requirements 6.2, 7.2, 7.3, 8.2, 9.1, 9.2**
    - Generate tampered candidates (injected byte, dropped assertion, changed literal) to drive each rejection branch; assert reason names the failed check (Req 9.3)
    - _Requirements: 9.1, 9.2, 9.3_

- [x] 9. Implement the tier entry point and the test-only write path
  - [x] 9.1 Implement `try_modernize` orchestration
    - In `engine/modernize/__init__.py` implement
      `try_modernize(tree, ctx) -> ModernizeResult`: collect pristine test texts
      from `ctx["pristine_texts"]` filtered by `tree.is_test(rel)`, raising
      `ModernizeError` if unresolvable (Req 12.1); apply the Transform_Set once;
      run the Verifier; on acceptance write files and return accepted result; on
      rejection restore pristine bytes and return a rejected result naming the
      failed check
    - _Requirements: 1.1, 9.1, 9.2, 9.3, 12.1_

  - [x] 9.2 Implement the audited test-only write path
    - Write accepted modernized files directly under `tree.root` with path
      confinement (`resolve()` + `is_relative_to`), restricted to paths where
      `tree.is_test(rel)` is true (the inverse of the source guard), using
      `encoding="utf-8", newline=""`; do not route through `SourceTree.write`
      and do not weaken `engine/guard.py`
    - _Requirements: 1.4, 12.3_

  - [ ]* 9.3 Write property + example tests for activation and write containment
    - **Feature: t001-test-modernizer, Property 6: Write-set containment** — **Validates: Requirements 1.2, 1.3, 1.4**
    - EXAMPLE: unresolvable pristine set raises (Req 12.1); writes are UTF-8 round-trippable with non-ASCII content (Req 12.3)
    - _Requirements: 1.2, 1.3, 1.4, 12.1, 12.3_

- [x] 10. Wire the tier into the runner and emit the modernized verdict
  - [x] 10.1 Insert the Modernizer between Blocked_By_Test and the blocked verdict
    - In `engine/runner.py`, when the first unresolved error's owner is a test
      file, call `modernize.try_modernize(tree, ctx)`; on acceptance re-run the
      suite in the container and, if it passes, emit a `verdict` with
      `tests_modernized=true` and `modernize_transforms=<transforms_applied>`
      and report status "revived (tests modernized)"; on rejection or still-
      failing suite fall through to the existing `blocked` verdict unchanged;
      leave `tests_modernized` false and `modernize_transforms` empty when no
      transform changed a file
    - _Requirements: 1.1, 1.2, 1.3, 9.2, 10.1, 10.2, 10.3, 10.4, 12.4_

  - [ ]* 10.2 Write activation + verdict example tests against the local schema copy
    - Place `run-event.local.schema.json` (schema copy incl. `tests_modernized`
      and `modernize_transforms`) under `tests/modernize/fixtures/`
    - ACTIVATION: tier runs exactly in `Blocked_By_Test`, not otherwise; non-test owner defers to source rules (Req 1.1, 1.2, 1.3)
    - EXAMPLE: accepted-and-passing sets `tests_modernized=true` and records transforms (Req 10.1, 10.2); status is "revived (tests modernized)" (Req 10.3); a verdict payload validates against the local schema copy and an invalid one is rejected (Req 12.4)
    - _Requirements: 1.1, 1.2, 1.3, 10.1, 10.2, 10.3, 12.4_

- [x] 11. Add hypothesis to dev dependencies
  - Add `hypothesis` to the dev dependency group in `pyproject.toml` alongside
    `pytest` and sync so the property-based tests can run
  - _Requirements: 2.3, 11.1_

- [x] 12. Final checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [~] 13. [Claude Code] Additive contract/schema/fixtures change — OWNED EXTERNALLY, do NOT implement
  - **This task is owned by Claude Code and MUST NOT be implemented by the
    task-execution agent for this spec.** It is listed only for traceability.
  - Add `tests_modernized` (boolean) and `modernize_transforms` (array of the
    four category names) to the verdict branch of
    `contract/run-event.schema.json`; update the dashboard fixtures in
    `dashboard/fixtures/`; update `tests/test_contract.py` — all together and
    additively (validators must still accept events without the new fields), per
    `CONTRACT.md`
  - Until this lands, `engine/modernize/` emits the fields and this spec's own
    tests validate against the local schema-copy fixture under
    `tests/modernize/fixtures/`; the real `EventWriter` write becomes valid only
    after this change
  - _Requirements: 10.1, 10.2, 12.4_

## Notes

- Tasks marked with `*` are optional (test-related) and can be skipped for a
  faster MVP; core implementation tasks are never optional.
- Task 13 is labelled `[Claude Code]` and is owned externally — the
  task-execution agent MUST NOT implement it. It appears only for traceability.
- Each task references specific requirements for traceability.
- Checkpoints (tasks 7 and 12) ensure incremental validation.
- Property tests validate the universal correctness properties (P1–P10); unit,
  example, edge, integration, and smoke tests cover the fixed tables, the
  Docker-backed `2to3` path, activation wiring, and error conditions.
- The `2to3` integration tests require Docker and are kept minimal because each
  container run is expensive.

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1"] },
    { "id": 1, "tasks": ["2.1", "2.3", "3.1"] },
    { "id": 2, "tasks": ["2.2", "2.4", "3.2", "4.1", "4.2", "4.3", "5.1"] },
    { "id": 3, "tasks": ["4.4", "5.2"] },
    { "id": 4, "tasks": ["5.3", "6.1"] },
    { "id": 5, "tasks": ["6.2"] },
    { "id": 6, "tasks": ["7"] },
    { "id": 7, "tasks": ["8.1"] },
    { "id": 8, "tasks": ["8.2", "8.3", "9.1"] },
    { "id": 9, "tasks": ["9.2"] },
    { "id": 10, "tasks": ["9.3", "10.1"] },
    { "id": 11, "tasks": ["10.2", "11"] },
    { "id": 12, "tasks": ["12"] },
    { "id": 13, "tasks": ["13"] }
  ]
}
```
