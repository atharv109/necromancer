# Requirements Document
# Requirements — r011-pkg-resources
**Rule ID:** `MR-2026-011-pkg-resources`
**Spec path (as recorded in events):** `.kiro/specs/r011-pkg-resources.md`
## Introduction
Recent setuptools releases have removed the bundled `pkg_resources` module. On
Python 3.13 with a modern setuptools, a package that imports `pkg_resources`
fails at import or collection time with
`ModuleNotFoundError: No module named 'pkg_resources'`. The package worked on the
author's machine because an older setuptools still shipped `pkg_resources`; the
dependency on that bundled module was never written down anywhere, so a clean
Python 3.13 build or test environment surfaces the absence.

This rule (r011) clears that failure. Like r009 and r010 it is file-aware:
`matches(error_text, owner_file=None)`. It claims the error ONLY when the owning
file is PACKAGE SOURCE (non-test). A `pkg_resources` import that lives only in a
test file is out of r011's source-rewrite scope — the migration policy forbids
editing a package's tests, so r011 makes no change there and leaves the test file
byte-for-byte unchanged, consistent with the test-path check r010 uses
(`SourceTree.is_test` / `engine/guard.is_test_path`).

Once r011 owns a package-source `pkg_resources` error, it analyzes how the
triggering source file uses `pkg_resources` and chooses exactly ONE of two
outcomes:

- **Tier 1 — rewrite to stdlib equivalents (preferred).** When EVERY
  `pkg_resources` use in the file is one of the known, safely-rewritable forms,
  the rule rewrites each use to its standard-library equivalent with identical
  runtime results, adds the necessary stdlib imports (`importlib.metadata`,
  `importlib.resources`), and removes the now-unused `pkg_resources` import.
- **Tier 2 — pin a setuptools that still ships pkg_resources (fallback).** When
  the file uses ANYTHING from `pkg_resources` that is not in the Tier-1 rewrite
  set — any other attribute, class, or function — the rule does NOT hand-rewrite
  that unknown use. Instead it adds a setuptools version specifier that still
  bundles `pkg_resources` to `install_requires` in the package's build metadata
  (`setup.py`, `setup.cfg`, or `pyproject.toml`), reusing the same narrow,
  static, dedupe-aware `install_requires` editing approach r010 uses.

The known, behavior-identical Tier-1 rewrites are exactly:

| `pkg_resources` use                              | stdlib equivalent                                   |
| ------------------------------------------------ | --------------------------------------------------- |
| `pkg_resources.get_distribution(X).version`      | `importlib.metadata.version(X)`                     |
| `pkg_resources.require(...)`                      | `importlib.metadata` equivalent                     |
| `pkg_resources.iter_entry_points(group[, name])` | `importlib.metadata.entry_points(...)` equivalent   |
| `pkg_resources.resource_filename(pkg, name)`      | `importlib.resources` equivalent                    |
| `pkg_resources.resource_string(pkg, name)`        | `importlib.resources` equivalent (bytes)            |
| `pkg_resources.resource_stream(pkg, name)`        | `importlib.resources` equivalent (binary stream)    |

Two of these rewrites are not one-to-one at the API level and must be adapted so
their runtime results match the original byte-for-byte:
`iter_entry_points` and the `importlib.metadata.entry_points(...)` it maps to
differ in return shape and in how selection by group (and optional name) works
across Python versions; and the `resource_*` helpers return different types
(`resource_filename` a path, `resource_string` bytes, `resource_stream` a binary
stream) than their `importlib.resources` counterparts. r011 must preserve
identical results in each case or refuse the Tier-1 rewrite for that file.

Everything outside the two tiers goes to the **Refuse_Path**: when the file's
`pkg_resources` use cannot be classified, or when the Tier-2 fallback is required
but there is no editable build metadata and no `setup(...)` call to add one to,
the rule makes no change and reports no change rather than guessing. It fails
loudly and refuses rather than half-fix; it never widens scope to force a pass.

**Open point for the design/implementation phase.** The exact setuptools version
boundary — the last setuptools release that still ships `pkg_resources`, used to
form a specifier like `setuptools<X` — MUST be determined from current setuptools
release information during design, not hardcoded by guess here. The specifier
form itself (for example `setuptools<X` versus a pinned range) is a design
decision; the binding acceptance criterion is that the pinned specifier
guarantees `pkg_resources` remains importable (Requirement 4).
## Glossary
- **Pkg_Resources_Error**: The import/collection failure reported as
  `ModuleNotFoundError: No module named 'pkg_resources'` on Python 3.13 with a
  setuptools that no longer bundles `pkg_resources`. r011 claims this error only
  when its Owning_File is package source.
- **Owning_File**: The package file whose import triggered the Pkg_Resources_Error,
  as computed by the runner (`owner_file_of`) and passed to the matcher. r011
  claims the error only when the Owning_File is package SOURCE (non-test).
- **File_Aware_Matcher**: The two-parameter `matches(error_text, owner_file=None)`
  form by which the runner passes the Owning_File. The second parameter is optional
  and additive; when it is absent the rule preserves its documented fallback
  behavior (Requirement 5).
- **Tier_1_Rewrite_Set**: The explicit, hardcoded set of known
  `pkg_resources` uses r011 can rewrite to a behavior-identical standard-library
  equivalent: `get_distribution(X).version` → `importlib.metadata.version(X)`;
  `require(...)` → `importlib.metadata` equivalent;
  `iter_entry_points(group[, name])` → `importlib.metadata.entry_points(...)`
  equivalent; and `resource_filename` / `resource_string` / `resource_stream` →
  the corresponding `importlib.resources` equivalents. It is the single source of
  truth for which uses Tier 1 handles and is extended only by adding entries.
- **Stdlib_Equivalent**: The standard-library expression a Tier-1 use is rewritten
  to, producing identical runtime results — including the same return type and
  value shape — as the original `pkg_resources` call.
- **Tier_2_Pin**: The setuptools version specifier that still bundles
  `pkg_resources` (for example `setuptools<X`, with `X` the first release that
  removed it), added to Install_Requires when the file uses any `pkg_resources`
  member outside the Tier_1_Rewrite_Set.
- **Install_Requires**: The declared runtime-dependency list in the package's build
  metadata (`install_requires` in `setup.py` or `setup.cfg`, or
  `project.dependencies` / equivalent in `pyproject.toml`). The rule adds the
  Tier_2_Pin here, reusing the narrow, static, dedupe-aware editing approach r010
  uses, only on the Tier-2 path.
- **Refuse_Path**: The structural no-change outcome the rule takes when the file's
  `pkg_resources` use cannot be classified, or when the Tier-2 fallback is required
  but there is no editable build metadata and no `setup(...)` call to add one to —
  the rule makes no change, reports no change, and never guesses.
- **SourceTree**: The engine abstraction that enumerates package files via
  `relpaths`, reports whether a path is a test via `is_test`, reads via `read`,
  checks existence via `exists`, and performs guarded writes via `write`.
- **Rule**: The r011 migration rule exposing `RULE_ID`, `TITLE`, `SPEC_PATH`,
  `matches(error_text, owner_file=None)`, and `apply(src_dir, ctx)`.
## Requirements
### Requirement 1: Match only the pkg_resources-missing error on a source owner
**User Story:** As a maintainer, I want r011 to claim only the `pkg_resources`
removed-module error when the owning file is package source, so that it never
misfires on an unrelated failure and never acts on a test-file import.
#### Acceptance Criteria
1. WHEN the error text is `ModuleNotFoundError: No module named 'pkg_resources'`
   AND the Owning_File is package source (`SourceTree.is_test` false) THEN THE Rule
   SHALL return true from `matches(error_text, owner_file)`.
2. IF the error text is `No module named 'pkg_resources'` AND the Owning_File is a
   test file (`SourceTree.is_test` true) THEN THE Rule SHALL return false from
   `matches(error_text, owner_file)`.
3. IF the error text is unrelated to a missing `pkg_resources` module (for example
   `invalid mode: 'U'` or `No module named 'numpy'`) THEN THE Rule SHALL return
   false from `matches(error_text, owner_file)`.
4. WHEN the error text names a `pkg_resources` submodule (for example
   `No module named 'pkg_resources.extern'`) AND the Owning_File is package source
   THEN THE Rule SHALL reduce the reported name to its top-level segment
   `pkg_resources` AND return true from `matches(error_text, owner_file)`.
### Requirement 2: Tier 1 — rewrite known uses to stdlib equivalents
**User Story:** As a maintainer, I want every known, safely-rewritable
`pkg_resources` use in the triggering source file rewritten to its standard-library
equivalent, so that the package runs on Python 3.13 without pinning an old
setuptools and without changing runtime behavior.
#### Acceptance Criteria
1. WHEN EVERY `pkg_resources` use in the Owning_File is a member of the
   Tier_1_Rewrite_Set THEN THE Rule SHALL rewrite each use to its Stdlib_Equivalent,
   add the required stdlib imports (`importlib.metadata`, `importlib.resources`, as
   used), AND remove the now-unused `pkg_resources` import.
2. WHEN the Rule rewrites `pkg_resources.get_distribution(X).version` THEN THE Rule
   SHALL rewrite it to `importlib.metadata.version(X)`.
3. WHEN the Rule rewrites `pkg_resources.require(...)` THEN THE Rule SHALL rewrite it
   to the `importlib.metadata` equivalent that produces identical runtime results.
4. WHEN the Rule rewrites `pkg_resources.iter_entry_points(group[, name])` THEN THE
   Rule SHALL rewrite it to the `importlib.metadata.entry_points(...)` equivalent AND
   SHALL adapt the call so that selection by `group` (and optional `name`) AND the
   returned entry-point results are identical to the original across the targeted
   Python version.
5. WHEN the Rule rewrites `pkg_resources.resource_filename(pkg, name)`,
   `pkg_resources.resource_string(pkg, name)`, or
   `pkg_resources.resource_stream(pkg, name)` THEN THE Rule SHALL rewrite each to its
   `importlib.resources` equivalent AND SHALL adapt the result so that the return
   type and value are identical to the original — a filesystem path for
   `resource_filename`, `bytes` for `resource_string`, and a binary stream for
   `resource_stream`.
6. WHEN the Rule applies a Tier-1 rewrite THEN THE Rule SHALL write the edited source
   file through `SourceTree.write` AND report that file as changed.
### Requirement 3: Tier 1 preserves identical runtime results and all other bytes
**User Story:** As a maintainer, I want a Tier-1 rewrite to change only the
`pkg_resources` expressions and imports it replaces, so that behavior is identical
and unrelated code is preserved exactly.
#### Acceptance Criteria
1. WHEN the Rule applies a Tier-1 rewrite THEN THE Rule SHALL preserve every byte of
   the Owning_File outside the rewritten expressions and the edited import lines.
2. IF a Tier-1 rewrite cannot be adapted to produce results identical to the
   original `pkg_resources` call (for example an `iter_entry_points` or `resource_*`
   use whose identical-result mapping cannot be constructed) THEN THE Rule SHALL NOT
   apply that Tier-1 rewrite to the file.
3. WHEN the Rule adds a stdlib import for a Tier-1 rewrite THEN THE Rule SHALL add
   only the import(s) the rewritten expressions require AND SHALL NOT add an import
   that no rewritten expression uses.
4. WHEN a file's text is unchanged after the Rule runs THEN THE Rule SHALL report
   that file as unchanged.
### Requirement 4: Tier 2 — pin a setuptools that still ships pkg_resources
**User Story:** As a maintainer, I want a file that uses any `pkg_resources` member
outside the Tier-1 set resolved by pinning a setuptools that still bundles
`pkg_resources`, so that the package runs on Python 3.13 without hand-rewriting an
unknown use.
#### Acceptance Criteria
1. WHEN the Owning_File uses ANY `pkg_resources` member that is not in the
   Tier_1_Rewrite_Set (any other attribute, class, or function) THEN THE Rule SHALL
   NOT hand-rewrite that use AND SHALL instead add the Tier_2_Pin to Install_Requires
   in the package's build metadata.
2. WHEN the Rule adds the Tier_2_Pin to Install_Requires THEN THE Rule SHALL preserve
   every existing Install_Requires entry unchanged AND SHALL NOT duplicate a
   `setuptools` entry already present (matched by distribution name,
   case-insensitively, ignoring any version specifier).
3. THE Tier_2_Pin SHALL be a setuptools version specifier whose satisfied versions
   all still bundle `pkg_resources`, so that pinning it guarantees `pkg_resources`
   remains importable; the exact boundary version and specifier form are determined
   during design from current setuptools release information and are not hardcoded by
   guess in this document.
4. WHEN the Rule adds the Tier_2_Pin THEN THE Rule SHALL write the edited
   build-metadata file through `SourceTree.write` AND report that file as changed.
5. WHEN `setup.py` contains a `setup(...)` call with NO `install_requires` keyword
   argument THEN THE Rule SHALL insert a new `install_requires=["<setuptools-pin>"]`
   keyword argument into that `setup(...)` call, leaving every other argument and
   line unchanged.
### Requirement 5: File-aware matcher — claim pkg_resources only for source
**User Story:** As a maintainer, I want r011 to claim the `pkg_resources` error only
when the owning file is package source, so that it never acts on a test-file import
regardless of the order the rules are registered in.
#### Acceptance Criteria
1. THE Rule SHALL expose `matches(error_text, owner_file=None)` so the runner can
   pass the Owning_File; the second parameter SHALL be optional and additive.
2. WHEN the error is a `pkg_resources` missing-module error AND the Owning_File is
   package source (`SourceTree.is_test` false) THEN THE Rule SHALL return true from
   `matches`.
3. IF the error is a `pkg_resources` missing-module error AND the Owning_File is a
   test file (`SourceTree.is_test` true) THEN THE Rule SHALL return false from
   `matches`, leaving the test file unedited.
4. WHERE the Owning_File is unknown (`owner_file` is None) THEN THE Rule SHALL
   preserve a documented fallback behavior for the `pkg_resources` error so that
   nothing regresses when the owner cannot be determined.
5. THE Rule SHALL rely on the shared selection change
   (`first_matching_rule(error_text, owner_file=None)` passing the Owning_File to
   file-aware matchers, and the runner passing `owner`) owned by the r010 spec; r011
   references it as a dependency and does not edit `engine/rules/__init__.py`
   independently.
### Requirement 6: Refuse anything that cannot be classified or located
**User Story:** As a maintainer, I want the rule to decline rather than partially
fix a `pkg_resources` use it cannot classify, or a Tier-2 fallback it cannot locate
build metadata for, so that a broken migration never wins a verdict.
#### Acceptance Criteria
1. IF the Owning_File's `pkg_resources` use cannot be classified as entirely Tier 1
   or as a Tier-2 case THEN THE Rule SHALL take the Refuse_Path, make no change, AND
   report that no file was changed.
2. IF the Tier-2 fallback is required but the package has NO editable build metadata
   declaring Install_Requires AND NO `setup(...)` call to add one to THEN THE Rule
   SHALL take the Refuse_Path, make no change, AND SHALL NOT create any metadata
   file.
3. WHEN the Rule takes the Refuse_Path THEN THE Rule SHALL NOT guess, synthesize, or
   partially apply a rewrite or pin.
4. WHEN the Rule cannot act unambiguously THEN THE Rule SHALL leave the source tree
   byte-for-byte unchanged.
### Requirement 7: Read metadata statically — never execute package code
**User Story:** As a maintainer, I want the rule to read build metadata statically,
so that reviving a package never runs untrusted package code.
#### Acceptance Criteria
1. THE Rule SHALL read the package's build metadata STATICALLY AND SHALL NEVER
   execute package code to decide what to change.
2. IF deciding where to add the Tier_2_Pin would require evaluating package code (for
   example an `install_requires` built by a function call whose result cannot be read
   statically, or a value placed behind a conditional) THEN THE Rule SHALL take the
   Refuse_Path, make no change, AND report that no file was changed.
### Requirement 8: Narrow scope
**User Story:** As a maintainer, I want the rule to change only the
`pkg_resources` uses and imports (Tier 1) or only the Install_Requires setuptools
pin (Tier 2), so that unrelated code and metadata are preserved exactly.
#### Acceptance Criteria
1. WHEN the Rule takes the Tier-1 path THEN THE Rule SHALL limit its edits to the
   `pkg_resources` expressions, the removed `pkg_resources` import, and the added
   stdlib imports in the Owning_File AND SHALL leave all other lines unchanged.
2. WHEN the Rule takes the Tier-2 path THEN THE Rule SHALL limit its edit to adding
   the Tier_2_Pin to Install_Requires (or to the inserted `install_requires` keyword
   argument) in the located build-metadata file AND SHALL leave all other lines in
   that file unchanged.
3. WHEN the Rule resolves a package-source error THEN THE Rule SHALL apply exactly
   ONE of Tier 1 or Tier 2 for that file, never both.
### Requirement 9: Never touch tests (migration policy)
**User Story:** As a maintainer, I want the rule bound by the migration policy, so
that the frozen test suite remains the untouched acceptance oracle.
#### Acceptance Criteria
1. WHEN iterating source files THEN THE Rule SHALL skip any path for which
   `SourceTree.is_test` is true AND SHALL write only through `SourceTree.write`.
2. IF the `pkg_resources` import lives only in a test file THEN THE Rule SHALL treat
   that case as out of its source-rewrite scope, make no change to the test file, AND
   report that no package file was changed.
3. WHERE the change targets build metadata THEN THE Rule SHALL treat that metadata as
   non-test build source AND SHALL apply the change through `SourceTree.write`.
