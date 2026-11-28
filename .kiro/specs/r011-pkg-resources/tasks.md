# Implementation Plan: r011-pkg-resources

## Overview

Build the `MR-2026-011-pkg-resources` migration rule as a single file in
`engine/rules/r011-pkg-resources.py`, register it in the rule registry so the
runner can select it, then cover its behavior with engine-side example tests and
Hypothesis property tests in `tests/rules/`. Work proceeds in that order — rule
identity and data models, matcher, AST classifier, the two tiers, the
Refuse_Path and `apply` wiring, then registration, then tests — so each step
builds on the previous one and the rule is in the loaded `RULES` list before any
test imports it.

The design document uses concrete Python (`ast`, `importlib.metadata`,
`importlib.resources`, and reuse of r010's `install_requires` helpers), so no
implementation-language choice is needed. Every package `.py` and build-metadata
file is read and written through `SourceTree` (never the host filesystem
directly); `SourceTree.write` is the only write channel and raises on a test
path, which is the structural backstop for the never-touch-tests policy. r011 is
a two-parameter, file-aware matcher like r009 and r010 and slots into the
existing `first_matching_rule(error_text, owner_file=None)` /
`_matcher_accepts_owner` selection with no new plumbing — the only registry
change is appending `"r011-pkg-resources"` to `RULE_FILES`; r011 does not re-own
or edit the shared selection mechanism (Req 5.5).

The `ast`-first classifier decides per file whether every `pkg_resources` use is
in the Tier-1 set (rewrite to stdlib equivalents), whether any use is outside it
(Tier-2 `setuptools<82` pin via r010's metadata helpers), or whether the file is
unclassifiable (Refuse_Path). The decision is total and per file: exactly one of
Tier 1, Tier 2, or Refuse — never a mix, never a guess (Req 8.3, Req 6).

Because `design.md` includes a "Correctness Properties" section (Properties
1–11), the plan adds eleven Hypothesis property-test sub-tasks, each marked
optional with `*` and tagged with the design property it implements; the
example-based unit tests are the primary required verification. `tests/rules/`
and its `tree(tmp_path, files)` helper convention (an in-memory `SourceTree` over
written files) are reused from `tests/rules/test_r009_distutils_setup.py`. These
are Necromancer's OWN engine tests (normal code to add/update), not a revived
package's frozen suite, so the migration policy's never-edit-tests rule does not
apply to them.

## Tasks

- [x] 1. Create the rule module identity and data models
  - [x] 1.1 Create `engine/rules/r011-pkg-resources.py` with identity and constants
    - Create the module with a docstring stating intent and scope: recent
      setuptools removed the bundled `pkg_resources`, so on Python 3.13 an import
      fails with `ModuleNotFoundError: No module named 'pkg_resources'`; the rule
      claims this error only for package SOURCE owners, rewrites a known use set to
      stdlib equivalents (Tier 1) or pins `setuptools<82` (Tier 2), and refuses
      anything it cannot classify or locate (it refuses rather than half-fixes and
      never widens scope).
    - Expose `RULE_ID = "MR-2026-011-pkg-resources"`,
      `TITLE = "pkg_resources removed from setuptools -> stdlib rewrite (Tier 1) or setuptools<82 pin (Tier 2)"`,
      and `SPEC_PATH = ".kiro/specs/r011-pkg-resources/"`, matching the design's
      identity table.
    - Import `ast`, `re`, and `from engine.guard import is_test_path`.
    - _Requirements: 5.1_

  - [x] 1.2 Define `TIER1_REWRITES` and `TIER2_PIN` data models
    - Define `TIER1_REWRITES` as the single source of truth keyed by canonical
      member name, each entry recording the target-expression template and which
      stdlib import the target needs: `get_distribution(X).version` →
      `importlib.metadata.version(X)` (`importlib.metadata`); `require` →
      `importlib.metadata.version(X)` (`importlib.metadata`); `iter_entry_points`
      → `importlib.metadata.entry_points(group=...)` (+ optional name filter)
      (`importlib.metadata`); `resource_string` →
      `importlib.resources.files(pkg).joinpath(name).read_bytes()`
      (`importlib.resources`); `resource_stream` → `…joinpath(name).open("rb")`
      (`importlib.resources`); `resource_filename` → the `importlib.resources`
      path form only when identical (`importlib.resources`). It is extended only
      by adding entries.
    - Define `TIER2_PIN = "setuptools<82"` — the specifier whose satisfied
      versions (≤ 81.x) all still bundle `pkg_resources`, so pinning it guarantees
      `pkg_resources` stays importable (setuptools 82.0.0 removed it).
    - _Requirements: 2.1, 4.3_

- [x] 2. Implement the file-aware matcher `matches(error_text, owner_file=None)`
  - Capture the quoted module from `No module named '<mod>'` with a narrow
    `_NO_MODULE_RE = re.compile(r"No module named '([^']+)'")` (the same shape r009
    and r010 use), reduce the captured name to its top-level segment (first dotted
    component), and test that segment for equality with `pkg_resources`. A
    submodule form such as `No module named 'pkg_resources.extern'` reduces to
    `pkg_resources` and still matches; any other quoted top-level (e.g. `numpy`) or
    an unrelated failure (e.g. `invalid mode: 'U'`) returns false.
  - Gate a `pkg_resources` candidate on the owner, mirroring r010's distutils
    gate: normalize `owner_file` with `owner.replace("\\", "/")`; return true when
    `owner_file` is None (documented claiming fallback so nothing regresses when
    the owner is unknown), false when `is_test_path(owner)` is true (a test-file
    import is left unedited), and true for any other (package-source) owner.
    `matches` performs no file I/O and never executes code — it decides purely from
    the error text and owner path.
  - _Requirements: 1.1, 1.2, 1.3, 1.4, 5.1, 5.2, 5.3, 5.4, 7.1_

- [x] 3. Implement the AST-based per-file use classifier
  - [x] 3.1 Parse the owning file and collect `pkg_resources` uses via `ast`
    - Read the owning file through `src_dir.read(owner)` and `ast.parse(text)`;
      walk the tree with an `ast.NodeVisitor`. Resolve both import forms: qualified
      (`import pkg_resources` / `import pkg_resources as pr` then
      `pkg_resources.foo(...)` / `pr.foo(...)` matched as
      `Attribute(value=Name(alias), attr=foo)` calls) and direct (`from
      pkg_resources import foo` / `... as g` then `foo(...)` / `g(...)` calls).
      Record for each use its canonical member name and its exact source span
      (`lineno`, `col_offset`, `end_lineno`, `end_col_offset`), plus the bound
      `pkg_resources` aliases and the set of existing imports. A `pkg_resources`
      member accessed but not called (e.g. `pkg_resources.working_set` passed as a
      value) is recorded as a non-Tier-1 member. Parsing is static and never runs
      the module.
    - _Requirements: 7.1_

  - [x] 3.2 Implement the total per-file Tier decision
    - Compute `members = {canonical member of each recorded use}`. If there is a
      bare `import pkg_resources` with no analyzable use, return Refuse. Else if
      every member is a `TIER1_REWRITES` key AND every such use can be adapted to
      an identical runtime result (the Req 3.2 guard — a Tier-1 member whose
      specific call shape cannot be mapped identically, e.g. a lifetime-sensitive
      `resource_filename`, is treated as non-Tier-1), return Tier 1. Else return
      Tier 2. The decision is per file and total: Tier 1, Tier 2, or Refuse, never
      a mix.
    - _Requirements: 6.1, 8.3, 3.2_

- [x] 4. Checkpoint - identity, matcher, classifier
  - Ensure all tests pass, ask the user if questions arise.

- [x] 5. Implement the Tier-1 stdlib rewrites (span-local, byte-preserving)
  - [x] 5.1 Rewrite each recorded use's span to its stdlib equivalent
    - For a Tier-1 file, replace each recorded use's source span (applying span
      edits bottom-to-top so earlier offsets stay valid) with its
      `TIER1_REWRITES` target, editing only the `ast`-reported spans of the
      original text: `get_distribution(X).version` → `importlib.metadata.version(X)`
      (the whole attribute-access span; a bare `get_distribution(X)` used for
      anything else is non-Tier-1); a reducible single-literal `require(X)` →
      `importlib.metadata.version(X)`; `iter_entry_points(group)` →
      `importlib.metadata.entry_points(group=group)` and
      `iter_entry_points(group, name)` →
      `[e for e in importlib.metadata.entry_points(group=group) if e.name == name]`
      (designed to the Python 3.13 `entry_points` selection API, the target
      runtime); `resource_string(pkg, name)` →
      `importlib.resources.files(pkg).joinpath(name).read_bytes()`;
      `resource_stream(pkg, name)` → `…joinpath(name).open("rb")`.
    - Handle the `resource_filename` caveat: rewrite it to the
      `importlib.resources` path form ONLY when the surrounding use is a bounded
      `with`-style consumption whose identical semantics a span-local edit can
      preserve; otherwise the identical-result mapping cannot be constructed, so
      the member is treated as non-Tier-1 and the file falls to Tier 2 rather than
      a lossy rewrite that changes path-lifetime semantics.
    - _Requirements: 2.2, 2.3, 2.4, 2.5, 3.2_

  - [x] 5.2 Insert required stdlib imports idempotently and remove the dead import
    - Add `import importlib.metadata` iff at least one metadata rewrite fired and
      `import importlib.resources` iff at least one resource rewrite fired; never
      add an import no rewritten expression uses. Insert idempotently — check the
      parsed tree for an equivalent existing import and add nothing if present —
      placing new imports after the existing import block so later spans are not
      disturbed. Remove the `pkg_resources` import (the exact `import
      pkg_resources` / `from pkg_resources import ...` span) ONLY when no
      `pkg_resources` use remains after the rewrites.
    - _Requirements: 2.1, 3.3_

  - [x] 5.3 Write and report the Tier-1 result, preserving all other bytes
    - When the rewritten text differs from the original, write it through the
      guarded `src_dir.write(owner, new)` and record `owner` in the changed list;
      when the text is unchanged, write nothing and report the file unchanged.
      Every byte outside the rewritten spans and the edited import lines is
      preserved exactly.
    - _Requirements: 2.6, 3.1, 3.4, 8.1_

- [x] 6. Implement the Tier-2 `setuptools<82` pin reusing r010's helpers
  - [x] 6.1 Add `TIER2_PIN` to install_requires across the metadata formats
    - When the file is Tier 2, make no source rewrite; add `setuptools<82` to the
      package's `install_requires` reusing r010's narrow, static, dedupe-aware
      editing verbatim with `dist = TIER2_PIN`: the probe order `("setup.py",
      "setup.cfg", "pyproject.toml")`; the `setup.py` list-literal append; the
      `setup.cfg` indented-block append; the `pyproject.toml` array append; and,
      where present, the computed-from-requirements-file and variable-chase paths —
      all reading statically and never executing package code.
    - Implement the no-`install_requires` insert: when `setup.py` calls
      `setup(...)` with no `install_requires` keyword argument, insert
      `install_requires=["setuptools<82"]` into that call, leaving every other
      argument and line byte-identical.
    - _Requirements: 4.1, 4.4, 4.5, 7.1, 7.2, 8.2, 9.3_

  - [x] 6.2 Dedupe an existing setuptools entry by name
    - Dedupe by distribution NAME, case-insensitively, ignoring any version
      specifier or extras (r010's `_declares_distribution` / `_dist_name`
      semantics): if `setuptools` is already declared in any form (`setuptools`,
      `setuptools>=X`, even `setuptools>=99`), add nothing, rewrite nothing, and
      report the file unchanged — never tighten an existing entry to `<82`, never
      duplicate it. Preserve every existing `install_requires` entry.
    - _Requirements: 4.2_

- [x] 7. Implement the Refuse_Path and wire `apply(src_dir, ctx=None)`
  - Wire `apply` end to end: read the owning file (`ctx["owner_file"]`), run the
    classifier, and dispatch to exactly one of Tier 1 (source rewrite), Tier 2
    (metadata pin), or Refuse (nothing), returning the accumulated list of changed
    relpaths (empty when nothing changed). The rule never writes a file it does not
    report and never reports a file it did not change.
  - Implement the Refuse_Path: make no change, report an empty changed list, and
    leave the tree byte-for-byte unchanged when the owning file's use cannot be
    classified (unparseable file, or a bare `import pkg_resources` with no
    analyzable use); when a Tier-2 need has no editable build metadata and no
    `setup(...)` call to add one to (create no metadata file); or when deciding
    where to add the pin would require evaluating package code (a dynamically
    computed `install_requires`, a runtime-computed requirements filename, or a
    value behind a conditional — the static readers refuse). Never guess,
    synthesize, or partially apply a rewrite or pin.
  - _Requirements: 6.1, 6.2, 6.3, 6.4, 7.1, 7.2, 8.3, 9.1_

- [x] 8. Register r011 in the rule registry and cross-reference the spec
  - Append `"r011-pkg-resources"` to the `RULE_FILES` list in
    `engine/rules/__init__.py` so `RULES = [_load(f) for f in RULE_FILES]` loads
    it and `first_matching_rule(error_text, owner_file=None)` forwards the owning
    file to r011's two-parameter matcher via the existing `_matcher_accepts_owner`
    introspection. Do NOT otherwise edit the shared selection mechanism — r011
    depends on it, it does not re-own it. This keeps the repo's "one rule = one
    file in `engine/rules/` + one spec in `.kiro/specs/` sharing a `RULE_ID` and
    `SPEC_PATH`" boundary intact (`SPEC_PATH` from task 1.1 points at
    `.kiro/specs/r011-pkg-resources/`).
  - _Requirements: 5.5_

- [x] 9. Checkpoint - rule complete and registered
  - Ensure all tests pass, ask the user if questions arise.

- [x] 10. Set up the engine-side test module and matcher coverage
  - [x] 10.1 Create `tests/rules/test_r011_pkg_resources.py` with the test harness
    - Reuse the `tree(tmp_path, files)` helper convention from
      `tests/rules/test_r009_distutils_setup.py` (write `{relpath: text}` and
      return a `SourceTree`), resolve the rule with
      `R011 = next(r for r in RULES if r.RULE_ID == "MR-2026-011-pkg-resources")`,
      and add a smoke test asserting `RULE_ID`, `TITLE`, and `SPEC_PATH` match the
      design's identity table. Use an in-memory `SourceTree` double that records
      every `write` so test-path writes and the changed-iff-written invariant can
      be asserted. These are engine tests, not a revived package's frozen suite.
    - _Requirements: 5.1_

  - [x] 10.2 Test the matcher and file-aware gating by example
    - Assert `matches` is true for `No module named 'pkg_resources'` with a
      source owner and for the `pkg_resources.extern` submodule form (reduced to
      top-level); true for a source owner and `owner_file=None` (fallback); false
      for a test-file owner (e.g. `tests/test_x.py`); and false for unrelated
      errors (`No module named 'numpy'`, `invalid mode: 'U'`). Assert `matches` is
      callable with one and with two arguments. Via `first_matching_rule(err,
      owner)`, assert a source owner selects r011 and a test-file owner does not.
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 5.1, 5.2, 5.3, 5.4_

- [x] 11. Cover the Tier-1 rewrites by example
  - [x] 11.1 Test the metadata rewrites
    - Assert `get_distribution(X).version` → `importlib.metadata.version(X)` with
      `import importlib.metadata` added and the `pkg_resources` import removed
      (Req 2.2); a reducible single-literal `require(X)` →
      `importlib.metadata.version(X)` (Req 2.3); `iter_entry_points(group)` →
      `entry_points(group=group)` and `iter_entry_points(group, name)` → the
      name-filtered comprehension, asserting the same entry points are selected on
      Python 3.13 (Req 2.4). Cover both the qualified and direct import forms.
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.6_

  - [x] 11.2 Test the resource rewrites and the `resource_filename` caveat
    - Assert `resource_string(pkg, name)` →
      `importlib.resources.files(pkg).joinpath(name).read_bytes()` and
      `resource_stream(pkg, name)` → `…joinpath(name).open("rb")` with
      `import importlib.resources` added (Req 2.5). Assert a `resource_filename`
      use whose path must outlive a `with` scope cannot be made identical and so
      pushes the whole file to Tier 2 rather than being rewritten (Req 2.5, 3.2).
    - _Requirements: 2.5, 3.2_

  - [x] 11.3 Test import handling and byte preservation
    - Assert `importlib.metadata` / `importlib.resources` are added only when the
      matching rewrite fired and not added when already present (idempotence); the
      `pkg_resources` import is removed only when no use remains; and every byte
      outside the rewritten spans and edited import lines is identical before and
      after `apply`. Assert a file left textually unchanged is reported unchanged.
    - _Requirements: 2.1, 3.1, 3.3, 3.4, 8.1_

- [x] 12. Cover Tier 2 and the one-tier-per-file invariant by example
  - Assert a file using a non-Tier-1 member (e.g. `pkg_resources.working_set`)
    makes no source rewrite and adds `setuptools<82` to `install_requires`:
    appended to an existing list in each of `setup.py` / `setup.cfg` /
    `pyproject.toml` preserving other entries (Req 4.1), and inserted as
    `install_requires=["setuptools<82"]` into a `setup(...)` call that has none
    with every other argument intact (Req 4.5). Assert an existing `setuptools`
    entry (any specifier) leaves the file unchanged and is never duplicated or
    tightened (Req 4.2). Assert the rule applies exactly one of Tier 1 or Tier 2
    per file, never both (Req 8.3).
  - _Requirements: 4.1, 4.2, 4.4, 4.5, 8.2, 8.3_

- [x] 13. Cover the Refuse_Path, static safety, and policy edges by example
  - Assert refusal (no change, empty changed list, tree byte-for-byte unchanged)
    for: an unparseable source file; a bare unused `import pkg_resources`; a
    Tier-2 need with no editable metadata and no `setup(...)` call (no metadata
    file created); and a dynamically computed `install_requires` (code-dependent
    metadata). Assert a `setup.py` with an import-time side-effect sentinel is
    analyzed without the sentinel firing (static read only).
  - Assert the never-touch-tests edges: a tree whose only `pkg_resources` use is
    in a test file is left byte-for-byte unchanged with an empty changed list; a
    direct `src_dir.write(<test_path>, ...)` raises the guard violation; and build
    metadata is treated as non-test build source and edited through the guard.
  - _Requirements: 6.1, 6.2, 6.3, 6.4, 7.1, 7.2, 9.1, 9.2, 9.3_

- [x] 14. Final checkpoint - full suite
  - Ensure all tests pass, ask the user if questions arise.

- [x] 15. Property-based tests for the design's correctness properties
  - [x] 15.1 Property 1 — matcher claims a source-owned pkg_resources error
    - **Property 1: Matcher claims a source-owned pkg_resources error**
    - **Validates: Requirements 1.1, 1.4, 5.2**
    - Hypothesis, minimum 100 iterations. Generate `pkg_resources` error texts
      (with and without submodule tails) and source (non-test) owner paths; assert
      `matches` returns true and the submodule form reduces to top-level
      `pkg_resources` before the decision. Tag
      `# Feature: r011-pkg-resources, Property 1: Matcher claims a source-owned pkg_resources error`.

  - [x] 15.2 Property 2 — matcher declines a test-owned pkg_resources error
    - **Property 2: Matcher declines a test-owned pkg_resources error**
    - **Validates: Requirements 1.2, 5.3**
    - Hypothesis, minimum 100 iterations. Generate `pkg_resources` errors and owner
      paths across every guarded test-path shape (`tests/`, `test/`, `test_*.py`,
      `*_test.py`, `conftest.py`); assert `matches` returns false. Tag
      `# Feature: r011-pkg-resources, Property 2: Matcher declines a test-owned pkg_resources error`.

  - [x] 15.3 Property 3 — matcher declines an unrelated error
    - **Property 3: Matcher declines an unrelated error**
    - **Validates: Requirements 1.3**
    - Hypothesis, minimum 100 iterations. Generate errors whose quoted top-level is
      not `pkg_resources` (e.g. `No module named 'numpy'`, `invalid mode: 'U'`);
      assert `matches` returns false regardless of owner. Tag
      `# Feature: r011-pkg-resources, Property 3: Matcher declines an unrelated error`.

  - [x] 15.4 Property 4 — a Tier-1 rewrite leaves no pkg_resources reference behind
    - **Property 4: A Tier-1 rewrite leaves no pkg_resources reference behind**
    - **Validates: Requirements 2.1**
    - Hypothesis, minimum 100 iterations. Generate source files whose every
      `pkg_resources` use is Tier-1 (both import forms, wrapped in arbitrary
      unrelated lines); assert the result contains no `import pkg_resources`, no
      `from pkg_resources import`, and no `pkg_resources.<member>` call. Tag
      `# Feature: r011-pkg-resources, Property 4: A Tier-1 rewrite leaves no pkg_resources reference behind`.

  - [x] 15.5 Property 5 — Tier 1 adds exactly the imports its rewrites require
    - **Property 5: Tier 1 adds exactly the imports its rewrites require**
    - **Validates: Requirements 2.1, 3.3**
    - Hypothesis, minimum 100 iterations. Assert the rewritten text contains
      `import importlib.metadata` iff a metadata rewrite fired and
      `import importlib.resources` iff a resource rewrite fired, contains no stdlib
      import no rewrite uses, and that re-running `apply` adds no further import
      (idempotence). Tag
      `# Feature: r011-pkg-resources, Property 5: Tier 1 adds exactly the imports its rewrites require`.

  - [x] 15.6 Property 6 — Tier 1 preserves every byte outside the edited spans
    - **Property 6: Tier 1 preserves every byte outside the edited spans**
    - **Validates: Requirements 3.1, 8.1**
    - Hypothesis, minimum 100 iterations. For Tier-1 files, assert every byte
      outside the rewritten `pkg_resources` expressions and the edited import lines
      is identical before and after `apply`. Tag
      `# Feature: r011-pkg-resources, Property 6: Tier 1 preserves every byte outside the edited spans`.

  - [x] 15.7 Property 7 — Tier 2 adds exactly one deduped setuptools pin and never rewrites source
    - **Property 7: Tier 2 adds exactly one deduped setuptools pin and never rewrites source**
    - **Validates: Requirements 4.1, 4.2, 8.2**
    - Hypothesis, minimum 100 iterations. Generate files with at least one
      non-Tier-1 member and dependency lists with and without an existing
      `setuptools` entry; assert `apply` makes no source rewrite, adds
      `setuptools<82` exactly once, preserves every existing entry, never
      duplicates a `setuptools` already present (by name, case-insensitively,
      ignoring specifier), and changes only the dependency-list region. Tag
      `# Feature: r011-pkg-resources, Property 7: Tier 2 adds exactly one deduped setuptools pin and never rewrites source`.

  - [x] 15.8 Property 8 — exactly one tier per file
    - **Property 8: Exactly one tier per file**
    - **Validates: Requirements 8.3**
    - Hypothesis, minimum 100 iterations. For any source file, assert `apply`
      produces at most one of a Tier-1 source rewrite or a Tier-2 metadata pin —
      never both — and otherwise refuses. Tag
      `# Feature: r011-pkg-resources, Property 8: Exactly one tier per file`.

  - [x] 15.9 Property 9 — a refuse leaves the tree byte-for-byte unchanged
    - **Property 9: A refuse leaves the tree byte-for-byte unchanged**
    - **Validates: Requirements 3.2, 6.1, 6.2, 6.3, 6.4, 7.2**
    - Hypothesis, minimum 100 iterations. Generate refuse-triggering inputs
      (unparseable file, unclassifiable use, Tier-2 need with no editable metadata
      and no `setup(...)` call, code-dependent metadata); assert `apply` writes
      nothing, returns an empty changed list, and leaves every file byte-for-byte
      unchanged. Tag
      `# Feature: r011-pkg-resources, Property 9: A refuse leaves the tree byte-for-byte unchanged`.

  - [x] 15.10 Property 10 — the rule never writes a test path
    - **Property 10: The rule never writes a test path**
    - **Validates: Requirements 9.1, 9.2, 9.3**
    - Hypothesis, minimum 100 iterations. Generate trees including ones whose
      `pkg_resources` use lives in a test file; assert `apply` issues no
      `SourceTree.write` targeting a test path, every write goes through
      `SourceTree.write`, and a tree whose only use is in a test file is left
      byte-for-byte unchanged with an empty changed list. Tag
      `# Feature: r011-pkg-resources, Property 10: The rule never writes a test path`.

  - [x] 15.11 Property 11 — every reported change was written, and every write is reported
    - **Property 11: Every reported change was written, and every write is reported**
    - **Validates: Requirements 2.6, 4.4**
    - Hypothesis, minimum 100 iterations. For any input, assert each relpath in the
      returned changed list was written through `SourceTree.write` during that
      call, and each file written through `SourceTree.write` appears in the
      returned changed list. Tag
      `# Feature: r011-pkg-resources, Property 11: Every reported change was written, and every write is reported`.

- [x] 16. Final verification - run the r011 suite and the full suite
  - Run `uv run pytest tests/rules/test_r011_pkg_resources.py` and confirm it is
    green, then run `uv run pytest` to confirm the broader suite still passes with
    the new rule registered.
  - _Requirements: 5.5_

## Notes

- Tasks marked with `*` (15.1–15.11) are optional Hypothesis property tests
  implementing the eleven universal properties in the design's "Correctness
  Properties" section; the example-based unit tests (tasks 10–13) are the
  primary, required verification.
- Each task references the specific requirement sub-clauses it satisfies for
  traceability.
- `TIER1_REWRITES`, `TIER2_PIN = "setuptools<82"`, the file-aware matcher, the
  AST-first classifier, and the two-tier rewrite are taken from `design.md`;
  implementation tasks must not widen the rule's scope. Any `pkg_resources` use
  the classifier cannot map entirely to Tier 1 or to an actionable Tier-2 pin
  falls to the Refuse_Path rather than being guessed at. Known conservative edges
  recorded by the design: `resource_filename` is rewritten only when a bounded
  `with`-style consumption preserves identical semantics (else Tier 2); `require`
  reduction is limited to the single-literal "ensure present / read version"
  shape (else Tier 2); `iter_entry_points` targets the 3.13 `entry_points` API
  only; members accessed but not called force Tier 2.
- r011 is file-aware and claims the `pkg_resources` error only for package-source
  owners; a test-file-only import is out of scope and left byte-for-byte
  unchanged. The shared `first_matching_rule(error_text, owner_file=None)` /
  `_matcher_accepts_owner` selection already exists and is owned by the r010 spec;
  r011 only adds its two-parameter `matches` and the `RULE_FILES` registration and
  does not edit the selection mechanism itself (Req 5.5).
- The Tier-2 edit reuses r010's narrow, static, dedupe-aware `install_requires`
  helpers in `engine/rules/r010-missing-dependency.py` verbatim with
  `dist = "setuptools<82"` (probe order, list-literal/cfg-block/pyproject-array
  appends, the no-`install_requires` `setup(...)` insert, and the
  requirements-file / variable-chase paths where present).
- `tests/rules/` and its `tree(tmp_path, files)` helper convention are reused from
  `tests/rules/test_r009_distutils_setup.py`; these are Necromancer's OWN engine
  tests (normal code to add/update), not a revived package's frozen suite, so the
  migration policy's never-edit-tests rule does not apply to them.

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1"] },
    { "id": 1, "tasks": ["1.2", "2"] },
    { "id": 2, "tasks": ["3.1"] },
    { "id": 3, "tasks": ["3.2"] },
    { "id": 4, "tasks": ["4"] },
    { "id": 5, "tasks": ["5.1", "6.1", "6.2"] },
    { "id": 6, "tasks": ["5.2"] },
    { "id": 7, "tasks": ["5.3"] },
    { "id": 8, "tasks": ["7"] },
    { "id": 9, "tasks": ["8"] },
    { "id": 10, "tasks": ["9"] },
    { "id": 11, "tasks": ["10.1"] },
    { "id": 12, "tasks": ["10.2", "11.1", "11.2", "11.3", "12", "13"] },
    { "id": 13, "tasks": ["14"] },
    { "id": 14, "tasks": ["15.1", "15.2", "15.3", "15.4", "15.5", "15.6", "15.7", "15.8", "15.9", "15.10", "15.11"] },
    { "id": 15, "tasks": ["16"] }
  ]
}
```
