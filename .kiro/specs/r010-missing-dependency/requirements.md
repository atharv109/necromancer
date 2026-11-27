# Requirements Document

# Requirements — r010-missing-dependency

**Rule ID:** `MR-2026-010-missing-dependency`
**Spec path (as recorded in events):** `.kiro/specs/r010-missing-dependency.md`

## Introduction

Abandoned Python packages frequently import third-party modules they never
declared as dependencies. The package worked on the author's machine because the
module happened to be installed, but the declaration was never written into the
package's build metadata. On Python 3.13 — in a clean build or test environment —
the undeclared import surfaces at import or collection time as
`ModuleNotFoundError: No module named '<top-level-module>'`.

This rule (r010) clears such a failure only when the missing top-level module maps
to a KNOWN PyPI distribution in an EXPLICIT, hardcoded table. The import name and
the distribution name are not always the same: `yaml` is published as `PyYAML`,
`dateutil` as `python-dateutil`, and `nose` is revived through `pynose`. Because
that relationship cannot be inferred safely, it is carried by the table, never
guessed. Any missing module that is not a key in the table goes to the
Refuse_Path: the rule makes no change and reports no change rather than inventing a
distribution name.

The fix depends on which file triggered the import. The rule determines whether the
importing file is package source or a test file using `SourceTree.is_test`,
consistent with the other rules and with `engine/guard.py`:

- When the importing file is **package source** (non-test), the missing dependency
  belongs in the package's declared dependencies. The rule adds the mapped
  distribution to `install_requires` in the package's build metadata (`setup.py`,
  `setup.cfg`, or `pyproject.toml`, whichever declares `install_requires`),
  preserving existing entries and never duplicating one that is already present.
- When the importing file is a **test file**, the dependency is a test-only need,
  not a runtime dependency of the package. The migration policy forbids editing
  test files, and adding a test-only need to `install_requires` would misstate the
  package's real dependencies. Instead the rule installs the distribution into the
  TEST ENVIRONMENT ONLY and records it in the run events as a Test_Dependency,
  distinct from `install_requires`. The test file is left byte-for-byte unchanged.

The explicit import-module → PyPI-distribution mapping the rule starts with is:

| Top-level import name | PyPI distribution |
| --------------------- | ----------------- |
| `mock`                | `mock`            |
| `six`                 | `six`             |
| `nose`                | `pynose`          |
| `yaml`                | `PyYAML`          |
| `dateutil`            | `python-dateutil` |
| `simplejson`          | `simplejson`      |
| `lxml`                | `lxml`            |
| `requests`            | `requests`        |

The rule edits only the package's own build metadata, never tests, and only when
the missing module is a key in this table. It fails loudly and refuses rather than
half-fix an unknown module.

## Glossary

- **Missing_Module**: The module reported absent by a `ModuleNotFoundError` /
  `No module named '<mod>'` error. Its top-level name is the first dotted segment of
  the reported name (for example the top-level name of `dateutil.parser` is
  `dateutil`).
- **Module_To_Distribution_Table**: The explicit, hardcoded mapping from a
  top-level import name to a PyPI distribution name. It is the single source of
  truth for which missing modules this rule handles and what distribution each maps
  to; it is extended only by adding entries. Starting entries: `mock`→`mock`,
  `six`→`six`, `nose`→`pynose`, `yaml`→`PyYAML`, `dateutil`→`python-dateutil`,
  `simplejson`→`simplejson`, `lxml`→`lxml`, `requests`→`requests`.
- **Importing_File**: The package file whose import triggered the
  `ModuleNotFoundError`. The rule classifies it as package source or test via
  `SourceTree.is_test`.
- **Install_Requires**: The declared runtime-dependency list in the package's build
  metadata (`install_requires` in `setup.py` or `setup.cfg`, or
  `project.dependencies` / equivalent in `pyproject.toml`). The rule adds a mapped
  distribution here only when the Importing_File is package source.
- **Test_Dependency**: A distribution installed into the test environment ONLY —
  never added to Install_Requires and never written into any package file —
  recorded in the run events as a test-only dependency distinct from
  Install_Requires. The rule uses this outcome when the Importing_File is a test
  file.
- **Refuse_Path**: The structural no-change outcome the rule takes when the
  Missing_Module's top-level name is not a key in the Module_To_Distribution_Table —
  the rule makes no change, reports no change, and never infers a distribution name.
- **SourceTree**: The engine abstraction that enumerates package files via
  `relpaths`, reports whether a path is a test via `is_test`, reads via `read`,
  checks existence via `exists`, and performs guarded writes via `write`.
- **Rule**: The r010 migration rule exposing `RULE_ID`, `TITLE`, `SPEC_PATH`,
  `matches(error_text)`, and `apply(src_dir, ctx)`.

## Requirements

### Requirement 1: Match only mapped missing-module errors

**User Story:** As a maintainer, I want r010 to claim only a `ModuleNotFoundError`
whose top-level module is in the explicit table, so that it never misfires on an
unknown module or an unrelated failure.

#### Acceptance Criteria

1. WHEN the error text is a `ModuleNotFoundError` / `No module named '<mod>'` AND
   the top-level segment of `<mod>` is a key in the Module_To_Distribution_Table
   THEN THE Rule SHALL return true from `matches(error_text)`.
2. WHEN the error text is `No module named 'dateutil.parser'` THEN THE Rule SHALL
   extract the top-level module `dateutil`, find it in the
   Module_To_Distribution_Table, AND return true from `matches(error_text)`.
3. WHEN the error text names `yaml`, `dateutil`, or `nose` as the missing top-level
   module THEN THE Rule SHALL return true from `matches(error_text)` even though the
   mapped distribution name (`PyYAML`, `python-dateutil`, `pynose`) differs from the
   import name.
4. IF the error text is a `ModuleNotFoundError` whose top-level module is not a key
   in the Module_To_Distribution_Table (for example `No module named 'numpy'`) THEN
   THE Rule SHALL return false from `matches(error_text)`.
5. IF the error text is unrelated to a missing module (for example `invalid mode:
   'U'` or `No module named` text that does not parse to a known top-level key) THEN
   THE Rule SHALL return false from `matches(error_text)`.

### Requirement 2: The explicit module-to-distribution table

**User Story:** As a maintainer, I want the import-to-distribution mapping held in
one explicit table, so that differing names are correct by declaration and the rule
is extensible without changing its logic.

#### Acceptance Criteria

1. THE Rule SHALL define the Module_To_Distribution_Table with exactly these
   starting entries: `mock`→`mock`, `six`→`six`, `nose`→`pynose`, `yaml`→`PyYAML`,
   `dateutil`→`python-dateutil`, `simplejson`→`simplejson`, `lxml`→`lxml`, AND
   `requests`→`requests`.
2. THE Rule SHALL treat the Module_To_Distribution_Table as the single source of
   truth for both table membership AND the mapped distribution name.
3. WHEN a top-level module is a key in the Module_To_Distribution_Table THEN THE
   Rule SHALL use the table's mapped distribution name rather than the import name.
4. WHERE a new module-to-distribution mapping is needed THEN THE Rule SHALL support
   it through the addition of an entry to the Module_To_Distribution_Table.

### Requirement 3: Source-file imports add the distribution to install_requires

**User Story:** As a maintainer, I want an undeclared dependency imported by package
source added to the package's declared dependencies, so that the package installs
and builds with its real requirements on Python 3.13.

#### Acceptance Criteria

1. WHEN the Importing_File is package source (SourceTree.is_test is false) THEN THE
   Rule SHALL locate the package's build metadata that declares Install_Requires
   (`setup.py`, `setup.cfg`, or `pyproject.toml`) AND add the mapped distribution to
   Install_Requires.
2. WHEN adding the mapped distribution to Install_Requires THEN THE Rule SHALL
   preserve every existing Install_Requires entry unchanged.
3. IF the mapped distribution is already present in Install_Requires THEN THE Rule
   SHALL leave Install_Requires unchanged AND report that no file was changed.
4. WHEN the Rule adds the mapped distribution to Install_Requires THEN THE Rule
   SHALL write the edited build-metadata file through `SourceTree.write` AND report
   that file as changed.

### Requirement 4: Test-file imports install into the test environment only

**User Story:** As a maintainer, I want a dependency imported only by a test file
installed into the test environment and recorded as a test-only dependency, so that
the frozen test suite runs without editing any test file or misstating the
package's runtime dependencies.

#### Acceptance Criteria

1. WHEN the Importing_File is a test file (SourceTree.is_test is true) THEN THE Rule
   SHALL install the mapped distribution into the test environment as a
   Test_Dependency.
2. WHEN the Rule installs a Test_Dependency THEN THE Rule SHALL NOT add the mapped
   distribution to Install_Requires AND SHALL NOT write to any package file.
3. WHEN the Rule installs a Test_Dependency THEN THE Rule SHALL record the mapped
   distribution in the run events as a test-only dependency, distinct from
   Install_Requires.
4. WHEN the Importing_File is a test file THEN THE Rule SHALL leave that test file
   byte-for-byte unchanged.

### Requirement 5: Refuse anything outside the explicit table

**User Story:** As a maintainer, I want the rule to decline an unknown missing
module rather than guess a distribution name, so that a broken migration never wins
a verdict.

#### Acceptance Criteria

1. IF the Missing_Module's top-level name is not a key in the
   Module_To_Distribution_Table THEN THE Rule SHALL take the Refuse_Path, make no
   change, AND report that no file was changed.
2. WHEN the Rule takes the Refuse_Path THEN THE Rule SHALL NOT infer, synthesize, or
   guess a distribution name for the Missing_Module.
3. WHEN the Rule cannot determine the mapped distribution unambiguously from the
   Module_To_Distribution_Table THEN THE Rule SHALL leave the source tree
   byte-for-byte unchanged.

### Requirement 6: Never touch tests (migration policy)

**User Story:** As a maintainer, I want the rule bound by the migration policy, so
that the frozen test suite remains the untouched acceptance oracle.

#### Acceptance Criteria

1. WHEN iterating source files THEN THE Rule SHALL skip any path for which
   `SourceTree.is_test` is true AND SHALL write only through `SourceTree.write`.
2. WHEN the fix is required for a test-file import THEN THE Rule SHALL resolve it by
   installing a Test_Dependency into the test environment AND SHALL NOT write to any
   test file or build metadata.
3. WHERE the change targets build metadata THEN THE Rule SHALL treat that metadata
   as non-test build source AND SHALL apply the change through `SourceTree.write`.

### Requirement 7: Narrow scope

**User Story:** As a maintainer, I want the rule to change only the mapped
Install_Requires entry or the test environment, so that unrelated code and metadata
are preserved exactly.

#### Acceptance Criteria

1. THE Rule SHALL limit its source edit to adding the mapped distribution to
   Install_Requires in the located build-metadata file AND SHALL leave all other
   lines in that file unchanged.
2. WHEN a file's text is unchanged after the Rule runs THEN THE Rule SHALL report
   that file as unchanged.
3. WHEN the Rule resolves a test-file import through a Test_Dependency THEN THE Rule
   SHALL report that no package file was changed.
