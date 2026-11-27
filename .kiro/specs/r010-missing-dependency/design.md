# Design — r010-missing-dependency
## Overview
A single-file migration rule in `engine/rules/r010-missing-dependency.py`, loaded
by `engine/rules/__init__.py` (dashed filenames are imported via
`importlib.util`) and selected by the runner via `first_matching_rule`. It
exposes the standard rule interface: `RULE_ID`, `TITLE`, `SPEC_PATH`,
`matches(error_text, owner_file=None)`, and `apply(src_dir, ctx=None)`.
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
  entries and never duplicating one that is already present (Req 3). When
  `install_requires` is computed from a requirements file named by a literal
  filename that exists, the distribution is appended to that file instead (Req 9);
  when `setup.py` calls `setup(...)` with no `install_requires` at all, a new
  `install_requires=["<dist>"]` keyword argument is inserted (Req 10).
- When the importing file is a **test file**, the dependency is a test-only need,
  not a runtime dependency. The migration policy forbids editing test files, and
  adding a test-only need to `install_requires` would misstate the package's real
  dependencies. The rule instead installs the distribution into the test
  environment only and records it in the run events as a Test_Dependency, distinct
  from `install_requires`; the test file and every package file are left
  byte-for-byte unchanged (Req 4).
Everything outside the table goes to the Refuse_Path: an unmapped top-level module
is left untouched with no change reported, and no distribution name is synthesized
(Req 5). The rule reads metadata STATICALLY; it never executes package code to
decide what to change, and it refuses any metadata whose meaning it would have to
evaluate code to learn (Req 5.4, 5.5).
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
  files. The source-edit path writes build metadata (or the referenced
  requirements file) through it; the guard refuses any write to a test path.
- The **test-environment install** and its **Test_Dependency run event** are
  carried through `ctx` and the engine's event writer rather than by editing any
  file. The runner already owns a `ctx["test_dependencies"]` list and drains it
  into `sandbox.run_tests(..., test_dependencies=...)` (see Runner flow below).
## Runner flow — reaching the source and test branches
The runner (`engine/runner.py`) computes the owning file of the first error with
`owner_file_of` and classifies it with `is_test_path`. Two ordering facts shape
how r010 is reached, and the first of them is a change this spec requires:

1. **Test-owned break — consult r010 before the test modernizer (Req 11).** Today
   the runner's Blocked_By_Test branch runs the test modernizer directly when the
   owner is a test file, so r010 is never offered a test-file
   `ModuleNotFoundError`. The runner is changed so that, before calling
   `modernize.try_modernize`, it consults r010 for the first error: it offers the
   error to the file-aware matcher with the test-file owner, and if r010 claims it
   (test-file owner, module whose top-level is a `MODULE_TO_DIST` key), the runner
   takes the test-dependency route instead of the modernizer:
   - it calls `apply`, which appends the mapped distribution to
     `ctx["test_dependencies"]` and edits no file;
   - it drains that list into `sandbox.run_tests(..., test_dependencies=...)` so
     the distribution is installed into the throwaway test container ONLY, and
     reruns the frozen suite;
   - it emits a `test_dependency` run event carrying `module`, `distribution`,
     `rule_id`, and `test_file` (the event is already defined in the contract; the
     runner now actually emits it);
   - the test file is NEVER edited.
   Only if r010 does not claim the test-file error does the modernizer run as
   today (Req 11.4). The modernizer and the test-dependency route are disjoint: a
   missing test-only dependency is an install, not a test rewrite.

   *Several test dependencies in one run (Req 11.5).* The test-dependency route is
   a loop, not a single install. A run may be missing more than one undeclared
   test-only dependency — each surfaces only after the previous one is installed
   and collection advances (talon needs `pynose`, then `mock`). After each install
   and rerun the runner recomputes the first error: while it is still a test-file
   missing-module error r010 maps, the runner installs the next mapped distribution
   and reruns again. Each installed distribution emits its own `test_dependency`
   event. The loop stops when the suite passes (revived), when r010 no longer
   claims the error, when no new distribution is requested, or when an install
   fails. Only the owner of a TEST-file error drives an install; the loop never
   applies a rule for a non-test owner (that is case 3).

   *Error moves into package source (Req 11.6).* After a test-env install the next
   unresolved error may no longer live in a test file but in PACKAGE SOURCE — for
   example installing a test dependency lets collection reach a package module that
   itself imports an undeclared `six` (street-address:
   `streetaddress/streetaddress.py`). A source-owned error is not Blocked_By_Test:
   a source rule can clear it. So when the post-install first error's owner is not a
   test file, the runner returns to the normal rule loop (case 2) rather than
   running the modernizer or emitting blocked. r010's source `install_requires`
   path then adds the distribution and the runner records a `rule_applied`, exactly
   as a first-iteration source error would.
2. **Source-owned break.** For a non-test owner the runner proceeds to
   `first_matching_rule` as before, sets `ctx["first_error"]` and
   `ctx["owner_file"]`, and the matched rule runs. On the source path r010 edits
   build metadata (or the referenced requirements file) and returns the changed
   relpaths, which the runner records in a `rule_applied` event.

`first_matching_rule` is extended to `first_matching_rule(error_text,
owner_file=None)` and the runner passes `owner`; see the shared mechanism below.
## Shared file-aware matcher (r009 / r010 split)
r009 and r010 both react to `No module named 'distutils'`. To keep them from
competing — and to make registry order irrelevant — selection is made file-aware,
additively:
- `first_matching_rule(error_text, owner_file=None)` in
  `engine/rules/__init__.py` passes the owning file ONLY to matchers whose
  signature accepts a second parameter. It introspects with `inspect.signature`
  (or calls with the extra argument and falls back on `TypeError`). The other
  seven rules keep `matches(error_text)` unchanged and unaffected — the change is
  backward compatible and additive.
- The runner already computes `owner` (`owner_file_of`) and sets
  `ctx["owner_file"]`; it passes `owner` into `first_matching_rule`.
- `r009.matches(error_text, owner_file=None)` returns true for a `distutils`
  missing-module error only when the owning file is `setup.py` (basename match at
  the source root). When `owner_file` is None/unknown it preserves today's
  behavior (still claims it) as a documented fallback so nothing regresses when the
  owner cannot be determined. r009's `apply()` is unchanged (edits only
  `setup.py`).
- `r010.matches(error_text, owner_file=None)`, for its `distutils`→`setuptools`
  entry specifically, returns true only when the owning file is package SOURCE —
  not `setup.py` and not a test file (via `SourceTree.is_test` /
  `is_test_path` semantics). For r010's other table entries (`yaml`, `six`, …)
  matching is unchanged (membership in `MODULE_TO_DIST`). The split is enforced in
  BOTH matchers so ordering does not matter (Req 8).
**Worked example — the `money` package.** `money`'s `setup.py` does
`from distutils... import ...`; r009 rewrites that import in `setup.py`. `money`'s
`src/money/money.py` does `from distutils.version import StrictVersion`; the owner
is package source, so r010 claims the error for its `distutils`→`setuptools` entry
and adds `setuptools` to `install_requires`. Neither rule touches the file the
other owns, whichever order the registry lists them in.
Ownership of the shared change: `first_matching_rule(error_text,
owner_file=None)` and the runner passing `owner` are owned by THIS spec (r010
drives the test-branch reachability). r009 references the shared change as a
dependency and does not edit `engine/rules/__init__.py` independently.
## Components and Interfaces
The rule is a single module exposing the standard rule interface; the runner, the
`SourceTree`, and the test-environment/run-event plumbing are its collaborators.
| Symbol | Value / behavior |
|---|---|
| `RULE_ID` | `MR-2026-010-missing-dependency` |
| `TITLE` | `undeclared third-party import (ModuleNotFoundError) -> mapped PyPI distribution in install_requires, or a test-only env install` |
| `SPEC_PATH` | `.kiro/specs/r010-missing-dependency/` |
| `matches(error_text, owner_file=None)` | parse the quoted module from `No module named '<mod>'`; take its top-level (first dotted) segment; true when that segment is a key in `MODULE_TO_DIST` — with the `distutils` entry gated to a package-source owner per the shared split |
| `apply(src_dir, ctx)` | resolve the mapped distribution; classify the importing file via `SourceTree.is_test`; add the distribution to `install_requires` (inline list, referenced requirements file, or a newly inserted keyword argument) on the source path, or request a Test_Dependency env install (test); return the changed relative paths (empty when nothing changed) |
The runner passes `ctx` as a dict carrying `pristine_texts`, `sdist_root`,
`work`, `cname`, `first_error`, `owner_file`, and the `test_dependencies` list
(see `engine/runner.py`). The source-edit path consumes `first_error` and
`owner_file`; the test-environment path consumes `test_dependencies`.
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
The **`distutils` entry is file-aware** (Req 8). When the top-level segment is
`distutils`, membership alone is not enough: the owner must be package source for
r010 to claim it.
- owner is package source (not `setup.py`, `SourceTree.is_test` false) →
  **true** (Req 8.2);
- owner is `setup.py` at the source root → **false** (leave it to r009, Req 8.3);
- owner is a test file → **false** on the source path; the test-dependency branch
  handles it (Req 8.3);
- owner unknown (`owner_file` is None) → preserve the pre-split behavior and
  **claim** the `distutils` entry, the documented fallback (Req 8.4).
For every non-`distutils` key, membership is the whole decision as before; the
optional `owner_file` parameter does not change those entries (Req 8.1).
## Transformation (`MODULE_TO_DIST`, source metadata vs test environment)
`apply` resolves the mapped distribution, then branches on the importing file.
### Resolving the missing module and its distribution
1. Re-parse the quoted module from the current `first_error` (the runner passes the
   same error text that `matches` saw via `ctx["first_error"]`), reduce it to its
   top-level segment, and look the segment up in `MODULE_TO_DIST` to get the mapped
   distribution name. A top-level segment absent from the table is the Refuse_Path
   (Req 5) and `apply` returns an empty changed list without touching anything.
### Determining the importing file
2. Read the owning file from `ctx["owner_file"]` (the runner computes it with
   `owner_file_of`) and classify it with `src_dir.is_test(rel)`. On the source
   path the owner is a non-test file; on the test path the owner is the test file
   whose import failed, used to record the Test_Dependency.
### Source import → add to `install_requires` (Req 3, 9, 10)
3. When the importing file is package source, locate how the package declares its
   dependencies and add the mapped distribution, preserving everything else. The
   rule probes the metadata files in a fixed order and edits the first it can
   locate narrowly:
   - **`setup.py`** — an `install_requires=[ ... ]` keyword argument to
     `setup(...)`. The rule narrowly locates the `install_requires` list literal
     and appends a `"<dist>"` element, leaving surrounding arguments and the rest
     of the file unchanged. This mirrors the narrow, region-anchored editing r003
     uses on `setup.py`.
   - **`setup.cfg`** — an `install_requires =` entry under `[options]`, one
     requirement per indented line. The rule appends a new indented `<dist>` line.
   - **`pyproject.toml`** — the dependency array (`project.dependencies` in PEP 621
     metadata, or a tool-specific equivalent). The rule appends a `"<dist>"`
     element to the array.
   Only the dependency list is touched; all other lines are left exactly as they
   were (Req 7.1).
4. **Computed from a requirements file (Req 9).** When `setup.py` computes
   `install_requires` from a requirements file named by a LITERAL filename (for
   example `install_requires = open('requirements.txt').read().splitlines()` or a
   `read('requirements.txt')` helper) and that file exists in the source tree, the
   rule appends the mapped distribution to that referenced requirements file, one
   requirement per line, deduped by distribution name (case-insensitively, ignoring
   any version specifier), through the guarded `SourceTree.write`, and reports that
   requirements file as the changed path. The scope is narrow: the filename must be
   a literal string argument and the file must exist. If the filename is not a
   literal (computed at runtime, assembled from variables), or the named file does
   not exist, the rule refuses (Req 9.3, Req 5.5) — it never executes the code to
   learn the filename.
4a. **`install_requires=<variable>` (Req 9.4).** When `install_requires` is assigned
   a bare variable name rather than an inline literal or inline call (for example
   `install_requires=requirements`), the rule follows the variable to its
   module-level assignment in `setup.py` via a static locator (`<name> = <RHS>`):
   - *RHS is a `[ ... ]` list literal* (pytoshop's `requirements = [...]`): append
     the mapped distribution to THAT list literal with the same formatter the inline
     `install_requires=[...]` case uses, dedupe by name, write `setup.py`, report it
     changed.
   - *RHS is computed* (polyglot's `requirements = filter(..., packages)` where
     `packages = set(open('requirements.txt').read().splitlines())`): scan the RHS
     for a literal requirements filename named by an
     `open`/`read`/`parse_requirements`/`Path` call; when the RHS instead references
     another bare module-level variable, follow that one hop further (bounded to two
     hops total so a chain cannot loop). If a literal requirements filename is
     reachable and the file exists, append there as in case 4; otherwise refuse.
   - *Neither* a locatable list literal nor a reachable literal requirements file ->
     refuse (Req 9.4.3). The variable shape is tried before the inline
     requirements-file scan because the RHS, not the inline expression, is where the
     list or filename lives. All reads are static; no package code is executed.
5. **No `install_requires` at all (Req 10).** When `setup.py` contains a
   `setup(...)` call with no `install_requires` keyword argument, the rule inserts a
   new `install_requires=["<dist>"]` keyword argument into that call, leaving every
   other argument and line unchanged, writes through `SourceTree.write`, and reports
   `setup.py` as changed. This supersedes, for the `setup.py` case specifically, the
   earlier "refuse when no `install_requires` is declared" rule on the source path:
   a `setup.py` with a `setup()` call but no `install_requires` now gets one added.
   A package with NO metadata file at all (no `setup.py`, `setup.cfg`, or
   `pyproject.toml`) still refuses and creates nothing (Req 10.3).
6. **Dedupe:** if the mapped distribution is already present in the chosen target
   (inline list, requirements file, or the kwarg about to be inserted), by
   distribution name (case-insensitively, ignoring any version specifier), the rule
   leaves the file byte-for-byte unchanged and reports no file changed (Req 3.3,
   Req 7.2).
7. When an entry is added, the rule writes the edited file through the guarded
   `src_dir.write(rel, new)` and records that relative path in the changed list
   (Req 3.4, 9.2, 10.2). Because the runner reads the pre-edit text and the
   written text to build the `rule_applied` diff, the edit must be a real text
   change for the write to be reported.
### Test import → Test_Dependency, no file edit (Req 4)
8. When the importing file is a test file, the rule makes **no file edit at all**.
   It instead appends the mapped distribution to `ctx["test_dependencies"]`, the
   list the runner drains into `sandbox.run_tests(..., test_dependencies=...)` when
   it next builds the test image, so the package's frozen test suite can import the
   module. The runner then emits the `test_dependency` run event recording the
   installed distribution distinct from `install_requires` (Req 4.3, Req 11.3),
   carrying `module`, `distribution`, `rule_id`, and `test_file`. The rule adds the
   distribution to neither `install_requires` nor any package file, and leaves the
   test file byte-for-byte unchanged (Req 4.2, Req 4.4, Req 6.2).
9. `apply` returns an **empty changed list** on the test path: no package file was
   changed (Req 7.3). The test-environment effect is carried by
   `ctx["test_dependencies"]` and the `test_dependency` run event, not by the
   `apply` return value or any `SourceTree.write`.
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
| `distutils` | `setuptools` |
For `yaml`, `dateutil`, and `nose` the value deliberately differs from the key;
the rule always uses the value, never the key, as the distribution to install or
declare (Req 2.3). The `distutils`→`setuptools` entry is the shared-split entry:
setuptools provides distutils on Python 3.12+, and r010 adds it to
`install_requires` only when the owning file is package source (Req 2.5, Req 8). A
top-level module that is not a key is handled by the Refuse_Path and is never given
a synthesized distribution name (Req 5.2).
## Policy enforcement
The rule reads and writes package files only through `SourceTree`.
`SourceTree.write` raises `GuardViolation` on any test path, and the runner
checksum-verifies every test file before emitting a verdict, so the policy holds
structurally:
- On the **source path**, the rule writes only build metadata (`setup.py`,
  `setup.cfg`, `pyproject.toml`) or a referenced requirements file, which are
  non-test build source, through the guarded `SourceTree.write` (Req 6.3). It never
  iterates into or writes a test path (Req 6.1).
- On the **test path**, the rule performs no file write at all. The dependency is
  satisfied by a test-environment install and recorded as a Test_Dependency; the
  test file and all build metadata are untouched (Req 6.2, Req 4.2, Req 4.4). This
  is the sanctioned way to satisfy a test-only import without editing the frozen
  test suite.
The refusal (Req 5) is structural: an unmapped top-level module is rejected in
`matches`, so `apply` is never entered for it; the `distutils` entry is rejected
in `matches` for a `setup.py` or test owner (r009 / the test branch handle those);
and if `apply` is reached but nothing can be edited statically on the source path
(no metadata file at all, a dynamically computed value, a non-literal or missing
requirements filename), it returns an empty changed list rather than creating or
guessing one.
## Error Handling
- **Unmapped missing module** — the top-level segment is not a `MODULE_TO_DIST`
  key. `matches` returns false, so the rule is not selected; no change, no inferred
  distribution name, source tree byte-for-byte unchanged (Req 5.1–5.3).
- **No metadata file at all on the source path** — none of `setup.py`,
  `setup.cfg`, or `pyproject.toml` exists. `apply` makes no change, creates no
  file, and returns an empty changed list; the runner treats an empty result as
  "rule made no progress" (Req 10.3). The rule never auto-creates a `setup.py`.
- **A `setup.py` with a `setup()` call but no `install_requires`** — handled, not
  refused: the rule inserts a new `install_requires=["<dist>"]` keyword argument
  into the call (Req 10.1). This is the behavior that supersedes the old
  "refuse when no `install_requires` declared" on the source path for the
  `setup.py` case.
- **`install_requires` computed from a requirements file** — handled when the
  filename is a literal that exists: the distribution is appended to that file
  (Req 9.1–9.2). Refused when the filename is not a literal or the file does not
  exist (Req 9.3).
- **Value the rule would have to execute code to read** — a dynamically computed
  `install_requires`, a requirements filename built at runtime, or a value behind a
  conditional. The rule reads metadata statically and refuses rather than evaluate
  package code (Req 5.4, 5.5): no change, empty changed list.
- **Distribution already present (source path)** — the target already contains the
  mapped distribution; the rule leaves the file unchanged and reports no change
  (Req 3.3, Req 7.2).
- **Guard refusal** — a write targeting a test path raises from
  `SourceTree.write`. The rule never writes a test path (the test-import case is
  environment-only), so the guard is the backstop, not the normal route.
- **Broken rule** — an exception from `matches` is swallowed by
  `first_matching_rule` so a broken rule never silently wins; an exception from
  `apply` is caught by the runner and recorded as a failed verdict.
## Testing Strategy
PBT does not apply to this rule, so there is no Correctness Properties section.
The rule is a small, data-driven transformer whose behavior is enumerated by
`MODULE_TO_DIST` and by the fixed outcomes (edit an inline list, edit a referenced
requirements file, insert a new `install_requires`, or request a test-env install).
Its correctness is "for these specific known inputs, produce these specific known
outcomes" — example-shaped rather than a universal property — which matches the
sibling rule specs (r001, r003, r005, r006, r009), verified the same way.
Testing is example-based, mirroring `tests/test_rules.py`:
- **Matching** — assert `matches` is true for `No module named 'yaml'`,
  `No module named 'dateutil.parser'` (top-level extraction), and
  `No module named 'nose'` (differing distribution name), and false for
  `No module named 'numpy'` (unmapped) and `invalid mode: 'U'` (unrelated)
  (Req 1). For the `distutils` entry, assert `matches(..., owner_file="src/pkg.py")`
  is true (package source), `matches(..., owner_file="setup.py")` is false
  (r009's side), `matches(..., owner_file="tests/test_x.py")` is false on the
  source path, and `matches(...)` with no owner preserves the pre-split claim
  (Req 8).
- **Table** — assert `MODULE_TO_DIST` contains the nine entries including
  `distutils`→`setuptools` and the three differing-name mappings, and that `apply`
  uses the value, not the key, as the distribution (Req 2).
- **Source import → install_requires** — across the three metadata formats, assert
  the mapped distribution is appended, every existing entry is preserved, only the
  dependency list region changes, and the edited file is reported as changed via
  `SourceTree.write`. Assert the dedupe case leaves the file byte-for-byte
  unchanged and reports no change (Req 3, Req 7.1, Req 7.2).
- **Computed-from-requirements-file** — assert that a `setup.py` whose
  `install_requires` reads a literal `requirements.txt` that exists gets the
  distribution appended to `requirements.txt` (one per line, deduped), reported as
  changed; and that a non-literal filename or a missing file refuses with an empty
  changed list (Req 9).
- **No install_requires** — assert a `setup.py` with a `setup()` call and no
  `install_requires` gains `install_requires=["<dist>"]` with every other argument
  intact, reported as changed; and that a package with no metadata file at all
  refuses and creates nothing (Req 10).
- **Static-only refusal** — assert a dynamically computed `install_requires`, a
  runtime-computed requirements filename, and a conditional value each refuse with
  an empty changed list and byte-identical files; no package code is executed
  (Req 5.4, 5.5).
- **Test import → Test_Dependency** — with a fake `ctx` that captures the
  `test_dependencies` request, assert a test-file import records the mapped
  distribution as a test-only dependency, writes to no package file (empty changed
  list), adds nothing to `install_requires`, and leaves the test file byte-for-byte
  unchanged (Req 4, Req 6.2, Req 7.3).
- **Runner flow (end-to-end)** — a runner-level test asserts that a test-file
  `ModuleNotFoundError` for a mapped module is routed to r010 BEFORE the modernizer,
  installs the distribution into the test environment via the drain, emits a
  `test_dependency` event with `module`, `distribution`, `rule_id`, and
  `test_file`, leaves the test file unchanged, and that a non-claimed test error
  still falls through to the modernizer (Req 11).
- **Refusal** — assert an unmapped top-level module yields `matches` false and, if
  `apply` is forced, an empty changed list with byte-identical files and no
  synthesized distribution name (Req 5).
- **Scope and policy** — assert unrelated metadata lines are preserved, unchanged
  files are reported unchanged, test paths are never written, and all package-file
  writes go through `SourceTree.write` (Req 6, Req 7).
- **End-to-end anchor** — the `money` package: r009 fixes the `distutils` import in
  `setup.py`, and r010 adds `setuptools` to `install_requires` for
  `src/money/money.py`'s `from distutils.version import StrictVersion`, with
  `money`'s own frozen test suite left untouched as the acceptance oracle.
## Known behavioral edges (as implemented)
- **`matches` true guarantees a known distribution, but not that `apply` changes a
  file.** On the source path, if no metadata file exists, no editable dependency
  declaration can be located statically, or the distribution is already present,
  `apply` returns an empty changed list and the rule makes no progress. On the test
  path, `apply` always returns an empty changed list because the effect is a
  test-environment install, not a file edit.
- **No metadata file at all still refuses; a `setup()` call without
  `install_requires` now gets one.** A package with no `setup.py`, `setup.cfg`, or
  `pyproject.toml` refuses and the rule never creates a metadata file (Req 10.3).
  But a `setup.py` that calls `setup(...)` without an `install_requires` keyword
  argument is handled by inserting one (Req 10.1) — this supersedes the earlier
  "refuse when no `install_requires` declared" wording on the source path for the
  `setup.py` case.
- **Supported vs refused metadata forms.** The source path edits an inline
  dependency list (`setup.py` `install_requires=[...]`, `setup.cfg`
  `install_requires =` block, or `pyproject.toml` dependency array), appends to a
  requirements file referenced by a literal filename that exists, or inserts a new
  `install_requires` keyword argument into a `setup()` call. Metadata whose meaning
  the rule would have to EVALUATE package code to learn — a dynamically computed
  `install_requires`, a requirements filename computed at runtime, or a value behind
  a conditional — is refused: the rule reads metadata statically and never executes
  package code (Req 5.4, 5.5).
- **The `distutils` entry is split with r009, enforced in both matchers.** On a
  `No module named 'distutils'` error, r009 claims a `setup.py` owner and r010
  claims a package-source owner; a test-file owner goes to the test-dependency
  branch. The split is enforced in BOTH matchers via the file-aware
  `matches(error_text, owner_file=None)` so registry order is irrelevant (Req 8).
  When the owner is unknown, r010 (and r009) preserve the pre-split claim as a
  documented fallback (Req 8.4).
- **The test branch is reachable end-to-end.** The runner consults r010 before the
  test modernizer for a test-owned `ModuleNotFoundError`; when r010 claims it the
  runner installs the distribution into the test environment via the
  `ctx["test_dependencies"]` drain, emits the `test_dependency` event (defined in
  the contract, now emitted by the runner), and reruns the suite without editing
  the test file (Req 11).
- **Dedupe is by distribution name, case-insensitively.** A dependency already
  listed with a version specifier (e.g. `PyYAML>=5`) counts as present, so the rule
  does not add a duplicate; it reports no change (Req 3.3).
These edges are recorded in `tasks.md`; this design documents current intended
behavior and does not widen scope to force a pass.
