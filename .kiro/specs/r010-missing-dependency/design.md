# Design — r010-missing-dependency

## Overview

A single-file migration rule in `engine/rules/r010-missing-dependency.py`, loaded
by `engine/rules/__init__.py` (dashed filenames are imported via
`importlib.util`) and selected by the runner via `first_matching_rule`. It
exposes the standard rule interface: `RULE_ID`, `TITLE`, `SPEC_PATH`,
`matches(error_text)`, and `apply(src_dir, ctx=None)`.

Abandoned packages frequently import a third-party module they never declared as
a dependency: the module happened to be installed on the author's machine, so the
missing declaration was never noticed. In a clean Python 3.13 build or test
environment the undeclared import surfaces as
`ModuleNotFoundError: No module named '<top-level-module>'` at import or
collection time.

This rule clears such a failure only when the missing top-level module is a key in
an explicit, hardcoded table that maps an import name to a PyPI distribution name.
The import name and the distribution name are not always the same — `yaml` is
published as `PyYAML`, `dateutil` as `python-dateutil`, and `nose` is revived
through `pynose` — and that relationship cannot be inferred safely, so it is
carried by the table and never guessed (Req 2). Any missing module that is not a
key in the table goes to the Refuse_Path: the rule makes no change and reports no
change rather than inventing a distribution name (Req 5).

The fix the rule applies depends on which file triggered the import, classified
via `SourceTree.is_test` (the same classifier the guard and every sibling rule
use):

- When the importing file is **package source** (non-test), the missing
  dependency is a real runtime requirement, so the rule adds the mapped
  distribution to `install_requires` in the package's build metadata — `setup.py`,
  `setup.cfg`, or `pyproject.toml`, whichever declares it — preserving the existing
  entries and never duplicating one that is already present (Req 3).
- When the importing file is a **test file**, the dependency is a test-only need,
  not a runtime dependency. The migration policy forbids editing test files, and
  adding a test-only need to `install_requires` would misstate the package's real
  dependencies. The rule instead installs the distribution into the test
  environment only and records it in the run events as a Test_Dependency, distinct
  from `install_requires`; the test file and every package file are left
  byte-for-byte unchanged (Req 4).

Everything outside the table goes to the Refuse_Path: an unmapped top-level module
is left untouched with no change reported, and no distribution name is synthesized
(Req 5).

Register the rule by appending `"r010-missing-dependency"` to `RULE_FILES` in
`engine/rules/__init__.py`.

## Architecture

The rule is one leaf in the runner's error → rule → rerun loop.
`first_matching_rule` offers each error to the registered rules in `RULE_FILES`
order. When `matches` returns true, the runner calls `apply(src_dir, ctx)`, which
reads the package's build metadata through the `SourceTree` guard, decides between
the source-edit path and the test-environment path from the importing file's
classification, and returns the changed relative paths. The rule holds no state
between invocations; its only data is the static `MODULE_TO_DIST` table.

Two collaborators carry the two outcomes:

- The **`SourceTree`** guard is the only channel for reading and writing package
  files. The source-edit path writes build metadata through it; the guard refuses
  any write to a test path.
- The **test-environment install** and its **Test_Dependency run event** are
  carried through `ctx` and the engine's event writer rather than by editing any
  file. This is the one part of the rule that needs engine plumbing that does not
  exist today; the intended interface is described under Transformation and flagged
  as an assumption in Known behavioral edges.

## Components and Interfaces

The rule is a single module exposing the standard rule interface; the runner, the
`SourceTree`, and the test-environment/run-event plumbing are its collaborators.

| Symbol | Value / behavior |
|---|---|
| `RULE_ID` | `MR-2026-010-missing-dependency` |
| `TITLE` | `undeclared third-party import (ModuleNotFoundError) -> mapped PyPI distribution in install_requires, or a test-only env install` |
| `SPEC_PATH` | `.kiro/specs/r010-missing-dependency/` |
| `matches(error_text)` | parse the quoted module from `No module named '<mod>'`; take its top-level (first dotted) segment; true only when that segment is a key in `MODULE_TO_DIST` |
| `apply(src_dir, ctx)` | resolve the mapped distribution; classify the importing file via `SourceTree.is_test`; add the distribution to `install_requires` (source) or request a Test_Dependency env install (test); return the changed relative paths (empty when nothing changed) |

The runner already passes `ctx` as a dict carrying `pristine_texts`,
`sdist_root`, `work`, and `cname` (see `engine/runner.py`). The source-edit path
needs none of these beyond `src_dir`; the test-environment path consumes the
test-install hook on `ctx` described below.

## Matching

`matches` captures the quoted module name out of the error text with a regex such
as `No module named '([^']+)'` — the same shape r009 uses — then reduces the
captured name to its **top-level segment** (the first dotted component) and tests
that segment for membership in `MODULE_TO_DIST`:

- `No module named 'yaml'` → top-level `yaml`, a table key → **true** (Req 1.1).
- `No module named 'dateutil.parser'` → top-level `dateutil`, a table key →
  **true**; the submodule tail is discarded before the lookup (Req 1.2).
- `No module named 'nose'`, `'yaml'`, `'dateutil'` → **true** even though the
  mapped distribution name (`pynose`, `PyYAML`, `python-dateutil`) differs from the
  import name; the differing name is supplied by the table, not by `matches`
  (Req 1.3).
- `No module named 'numpy'` → top-level `numpy`, not a table key → **false**
  (Req 1.4).
- An unrelated failure such as `invalid mode: 'U'`, or any text that does not
  parse to a quoted module whose top-level is a table key → **false** (Req 1.5).

Membership, not pattern shape, is the whole matching decision: the rule claims a
missing-module error only when it already knows the distribution that fixes it.
This differs from r009, which prefix-matches `distutils` in `matches` and lets
`apply` refuse unmapped forms. Here the table is consulted in `matches` itself, so
for r010 a `matches` of true already guarantees the distribution is known; the
remaining refusal possibilities in `apply` concern missing build metadata on the
source path, not an unknown distribution.

## Transformation (`MODULE_TO_DIST`, source metadata vs test environment)

`apply` resolves the mapped distribution, then branches on the importing file.

### Resolving the missing module and its distribution

1. Re-parse the quoted module from the current `first_error` (the runner passes the
   same error text that `matches` saw), reduce it to its top-level segment, and
   look the segment up in `MODULE_TO_DIST` to get the mapped distribution name.
   Membership is guaranteed because `matches` already required it; a top-level
   segment absent from the table is the Refuse_Path (Req 5) and `apply` returns an
   empty changed list without touching anything.

### Determining the importing file

2. Identify the file whose import triggered the `ModuleNotFoundError` and classify
   it with `src_dir.is_test(rel)`. The runner already computes the owning file of
   the first error (`owner_file_of` in `engine/runner.py`) and, per the loop
   semantics, only reaches a source-only rule when that owner is a **non-test**
   file — a break owned by a test file is routed to the Blocked_By_Test / test
   modernizer path before any rule runs. So on the source path the rule can treat
   the import as a package-source import. For the test-only path the rule still
   needs the owning test path to record it; how that path reaches the rule is an
   assumption flagged in Known behavioral edges.

### Source import → add to `install_requires` (Req 3)

3. When the importing file is package source, locate the build-metadata file that
   declares `install_requires` and add the mapped distribution to it, preserving
   every existing entry (Req 3.1, 3.2). The rule probes the metadata files in a
   fixed order and edits the first one that declares the list:

   - **`setup.py`** — an `install_requires=[ ... ]` keyword argument to
     `setup(...)`. The rule narrowly locates the `install_requires` list literal
     and appends a `"<dist>"` element, leaving surrounding arguments and the rest
     of the file unchanged. This mirrors the narrow, line/region-anchored editing
     r003 uses on `setup.py` (it rewrites only the `version=` region and leaves
     every other line intact).
   - **`setup.cfg`** — an `install_requires =` entry under `[options]`, one
     requirement per indented line. The rule appends a new indented
     `<dist>` line to that block.
   - **`pyproject.toml`** — the dependency array (`project.dependencies` in PEP 621
     metadata, or a tool-specific equivalent such as a Poetry dependency table).
     The rule appends a `"<dist>"` element to the array.

   Only the dependency list is touched; all other lines in the chosen file are
   left exactly as they were (Req 7.1).
4. **Dedupe:** if the mapped distribution is already present in the dependency list
   (by distribution name, case-insensitively, ignoring any version specifier),
   the rule leaves the file byte-for-byte unchanged and reports no file changed
   (Req 3.3, Req 7.2).
5. When an entry is added, the rule writes the edited file through the guarded
   `src_dir.write(rel, new)` and records that relative path in the changed list
   (Req 3.4). Because the runner reads the pre-edit text and the written text to
   build the `rule_applied` diff, the edit must be a real text change for the write
   to be reported.

### Test import → Test_Dependency, no file edit (Req 4)

6. When the importing file is a test file, the rule makes **no file edit at all**.
   It instead requests that the mapped distribution be installed into the test
   environment only, and that the install be recorded in the run events as a
   test-only dependency distinct from `install_requires`:
   - The rule signals the need through `ctx` — e.g. appending the mapped
     distribution to a `ctx["test_dependencies"]` list (or calling a
     `ctx["install_test_dependency"](dist)` hook) that the runner drains when it
     next builds the test image, so the package's frozen test suite can import the
     module. The exact field/hook name is an assumption; see Known behavioral
     edges.
   - The runner records the installed distribution as a Test_Dependency in the run
     events, distinct from `install_requires` (Req 4.3). The current run-event
     schema has a closed `type` enum and `unevaluatedProperties: false`, so this
     recording requires an **additive contract change** (a new event type, or a
     `test_dependencies` field on an existing event) made together across
     `contract/run-event.schema.json`, `dashboard/fixtures/`, and
     `tests/test_contract.py`, exactly as `CONTRACT.md` requires. Until that
     lands the recording cannot be emitted; this dependency is flagged in Known
     behavioral edges.
   - The rule adds the distribution to neither `install_requires` nor any package
     file, and leaves the test file byte-for-byte unchanged (Req 4.2, Req 4.4,
     Req 6.2).
7. `apply` returns an **empty changed list** on the test path: no package file was
   changed (Req 7.3). The test-environment effect is carried by `ctx`/run events,
   not by the `apply` return value or any `SourceTree.write`.

## Data Models

### `MODULE_TO_DIST`

`MODULE_TO_DIST` is the rule's single data model and single source of truth for
both which missing modules it handles and the distribution each maps to (Req 2.2).
It is a plain mapping from a top-level import name to a PyPI distribution name,
extended only by adding entries (Req 2.4). It is the analog of r006's
`Mapping_Table` and r009's `IMPORT_MAP`.

| Top-level import name (key) | PyPI distribution (value) |
|---|---|
| `mock` | `mock` |
| `six` | `six` |
| `nose` | `pynose` |
| `yaml` | `PyYAML` |
| `dateutil` | `python-dateutil` |
| `simplejson` | `simplejson` |
| `lxml` | `lxml` |
| `requests` | `requests` |

The table has exactly these eight starting entries (Req 2.1). For `yaml`,
`dateutil`, and `nose` the value deliberately differs from the key; the rule
always uses the value, never the key, as the distribution to install or declare
(Req 2.3). A top-level module that is not a key is handled by the Refuse_Path and
is never given a synthesized distribution name (Req 5.2).

## Policy enforcement

The rule reads and writes package files only through `SourceTree`.
`SourceTree.write` raises `GuardViolation` on any test path, and the runner
checksum-verifies every test file before emitting a verdict, so the policy holds
structurally:

- On the **source path**, the rule writes only build metadata (`setup.py`,
  `setup.cfg`, or `pyproject.toml`), which is non-test build source, through the
  guarded `SourceTree.write` (Req 6.3). It never iterates into or writes a test
  path (Req 6.1).
- On the **test path**, the rule performs no file write at all. The dependency is
  satisfied by a test-environment install and recorded as a Test_Dependency; the
  test file and all build metadata are untouched (Req 6.2, Req 4.2, Req 4.4). This
  is the sanctioned way to satisfy a test-only import without editing the frozen
  test suite.

The refusal (Req 5) is structural: an unmapped top-level module is rejected in
`matches`, so `apply` is never entered for it; and if `apply` is reached but no
build metadata declares `install_requires` on the source path, it returns an empty
changed list rather than creating or guessing one.

## Error Handling

- **Unmapped missing module** — the top-level segment is not a `MODULE_TO_DIST`
  key. `matches` returns false, so the rule is not selected; no change, no inferred
  distribution name, source tree byte-for-byte unchanged (Req 5.1–5.3).
- **No declared `install_requires` on the source path** — none of `setup.py`,
  `setup.cfg`, or `pyproject.toml` exists or declares a dependency list the rule
  can edit. `apply` makes no change and returns an empty changed list; the runner
  treats an empty result as "rule made no progress" and records a failed verdict
  rather than letting a half-fix win.
- **Distribution already present (source path)** — the dependency list already
  contains the mapped distribution; the rule leaves the file unchanged and reports
  no change (Req 3.3, Req 7.2).
- **Guard refusal** — a write targeting a test path raises from
  `SourceTree.write`. The rule never writes a test path (the test-import case is
  environment-only), so the guard is the backstop, not the normal route.
- **Test-environment plumbing absent** — if the `ctx` test-install hook or the
  additive contract field for recording a Test_Dependency is not yet present, the
  test-import case cannot be satisfied end-to-end; this is a known dependency
  flagged below rather than a silent half-fix.
- **Broken rule** — an exception from `matches` is swallowed by
  `first_matching_rule` so a broken rule never silently wins; an exception from
  `apply` is caught by the runner and recorded as a failed verdict.

## Testing Strategy

PBT does not apply to this rule, so there is no Correctness Properties section.
The rule is a small, data-driven transformer whose behavior is enumerated by
`MODULE_TO_DIST` and by two fixed outcomes (edit `install_requires` vs request a
test-env install). Its correctness is "for these specific known inputs, produce
these specific known outcomes" — example-shaped rather than a universal property
over a large input space — which matches the sibling rule specs (r001, r003, r005,
r006, r009), verified the same example-based way.

Testing is example-based, mirroring `tests/test_rules.py`:

- **Matching** — assert `matches` is true for `No module named 'yaml'`,
  `No module named 'dateutil.parser'` (top-level extraction), and
  `No module named 'nose'` (differing distribution name), and false for
  `No module named 'numpy'` (unmapped) and `invalid mode: 'U'` (unrelated)
  (Req 1).
- **Table** — assert `MODULE_TO_DIST` contains exactly the eight entries with the
  three differing-name mappings (`nose`→`pynose`, `yaml`→`PyYAML`,
  `dateutil`→`python-dateutil`) and that `apply` uses the value, not the key, as
  the distribution (Req 2).
- **Source import → install_requires** — across the three metadata formats
  (`setup.py` list literal, `setup.cfg` `[options]` block, `pyproject.toml`
  dependency array), assert the mapped distribution is appended, every existing
  entry is preserved, only the dependency list region changes, and the edited file
  is reported as changed via `SourceTree.write`. Assert the dedupe case leaves the
  file byte-for-byte unchanged and reports no change (Req 3, Req 7.1, Req 7.2).
- **Test import → Test_Dependency** — with a fake `ctx` that captures the
  test-install request, assert a test-file import records the mapped distribution
  as a test-only dependency, writes to no package file (empty changed list), adds
  nothing to `install_requires`, and leaves the test file byte-for-byte unchanged
  (Req 4, Req 6.2, Req 7.3). If the recording path depends on the additive
  contract field, assert against the engine-side request captured in `ctx` and gate
  the run-event assertion on the contract support, mirroring how the runner gates
  the modernize fields today.
- **Refusal** — assert an unmapped top-level module yields `matches` false and, if
  `apply` is forced, an empty changed list with byte-identical files and no
  synthesized distribution name (Req 5).
- **Scope and policy** — assert unrelated metadata lines are preserved, unchanged
  files are reported unchanged, test paths are never written, and all package-file
  writes go through `SourceTree.write` (Req 6, Req 7).
- **End-to-end anchor** — a package with an undeclared source-level dependency
  (its import maps to a `MODULE_TO_DIST` entry) is revived by this rule adding the
  mapped distribution to `install_requires`, with its own frozen test suite left
  untouched as the acceptance oracle; and a package whose only undeclared import is
  in a test file is revived by the test-environment install with no file edited.

## Known behavioral edges (as implemented)

- **`matches` true guarantees a known distribution, but not that `apply` changes a
  file.** On the source path, if no build-metadata file declares an editable
  `install_requires`, or the distribution is already present, `apply` returns an
  empty changed list and the rule makes no progress. On the test path, `apply`
  always returns an empty changed list because the effect is a test-environment
  install, not a file edit.
- **Supported vs refused metadata formats.** The source path edits the dependency
  list in `setup.py` (an `install_requires=[...]` literal), `setup.cfg` (an
  `install_requires =` block under `[options]`), or `pyproject.toml` (the
  dependency array), whichever declares it first. Metadata that declares its
  dependencies in a form the rule cannot narrowly locate (for example a dynamically
  computed `install_requires`, or a requirements list assembled in code) is
  refused: no change, empty changed list.
- **How the importing file is determined — assumption.** The runner computes the
  owning file of the first error (`owner_file_of`) and routes a test-owned break to
  the Blocked_By_Test / test modernizer path before any source-only rule runs, so
  on the source path the rule can assume a package-source import. For the test path
  to record the specific owning test file, that path must be made available to the
  rule (via `ctx`); the exact mechanism is an assumption to be confirmed against the
  runner's loop, not invented here.
- **Test-environment install + run-event recording — assumption / additive
  contract gap.** `apply(src_dir, ctx)` today returns only changed relpaths, `ctx`
  is a plain dict with no test-install channel, and the run-event schema's `type`
  enum is closed with `unevaluatedProperties: false`. Satisfying Req 4 end-to-end
  therefore needs (a) a `ctx` hook or field by which the rule requests a test-env
  install the sandbox performs when building the test image, and (b) an **additive**
  contract change recording the Test_Dependency distinctly from `install_requires`,
  made together across `contract/run-event.schema.json`, `dashboard/fixtures/`, and
  `tests/test_contract.py` per `CONTRACT.md`. The rule's engine-visible behavior
  (requesting the install, recording the dependency) is designed to the intended
  interface; the precise field names are flagged here as assumptions rather than
  asserted as existing.
- **Dedupe is by distribution name, case-insensitively.** A dependency already
  listed with a version specifier (e.g. `PyYAML>=5`) counts as present, so the rule
  does not add a duplicate; it reports no change (Req 3.3).

These edges are recorded as gaps in `tasks.md`; this design documents current
intended behavior and does not widen scope to force a pass.
