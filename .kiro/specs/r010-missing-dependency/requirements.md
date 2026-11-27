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
| `distutils`           | `setuptools`      |
The rule edits only the package's own build metadata, never tests, and only when
the missing module is a key in this table. It fails loudly and refuses rather than
half-fix an unknown module.
The `distutils` entry is a special case shared with r009. On Python 3.12+ the
standard-library `distutils` is gone (PEP 632) but setuptools still provides it,
so a `No module named 'distutils'` error is cleared by making setuptools
available. r009 owns that error when the importing file is `setup.py` (a build-time
import it rewrites in place); r010 owns it when **package source** imports
`distutils` at runtime, by adding `setuptools` to `install_requires`. A
file-aware matcher keeps the two rules from competing on the same error regardless
of registry order (see Requirement 8).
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
  `simplejson`→`simplejson`, `lxml`→`lxml`, `requests`→`requests`, and
  `distutils`→`setuptools` (setuptools provides distutils on Python 3.12+).
- **Importing_File**: The package file whose import triggered the
  `ModuleNotFoundError`. The rule classifies it as package source or test via
  `SourceTree.is_test`.
- **Install_Requires**: The declared runtime-dependency list in the package's build
  metadata (`install_requires` in `setup.py` or `setup.cfg`, or
  `project.dependencies` / equivalent in `pyproject.toml`). The rule adds a mapped
  distribution here only when the Importing_File is package source.
- **Requirements_File**: A plain-text requirements file (for example
  `requirements.txt`) referenced BY A LITERAL FILENAME from the setup metadata to
  compute `install_requires` at build time (for example
  `install_requires = open('requirements.txt').read().splitlines()` or a
  `read('requirements.txt')` helper). When `install_requires` is computed from such
  a file, the mapped distribution is appended to the referenced file instead of to
  an inline list.
- **Test_Dependency**: A distribution installed into the test environment ONLY —
  never added to Install_Requires and never written into any package file —
  recorded in the run events as a test-only dependency distinct from
  Install_Requires. The rule uses this outcome when the Importing_File is a test
  file.
- **Refuse_Path**: The structural no-change outcome the rule takes when the
  Missing_Module's top-level name is not a key in the Module_To_Distribution_Table —
  the rule makes no change, reports no change, and never infers a distribution name.
- **File_Aware_Matcher**: The two-parameter `matches(error_text, owner_file=None)`
  form by which the runner passes the owning file of the first error so r009 and
  r010 split the `distutils` error between `setup.py` (r009) and package source
  (r010). The second parameter is optional and additive; the eight non-`distutils`
  entries match purely by table membership, as before.
- **SourceTree**: The engine abstraction that enumerates package files via
  `relpaths`, reports whether a path is a test via `is_test`, reads via `read`,
  checks existence via `exists`, and performs guarded writes via `write`.
- **Rule**: The r010 migration rule exposing `RULE_ID`, `TITLE`, `SPEC_PATH`,
  `matches(error_text, owner_file=None)`, and `apply(src_dir, ctx)`.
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
1. THE Rule SHALL define the Module_To_Distribution_Table with these entries:
   `mock`→`mock`, `six`→`six`, `nose`→`pynose`, `yaml`→`PyYAML`,
   `dateutil`→`python-dateutil`, `simplejson`→`simplejson`, `lxml`→`lxml`,
   `requests`→`requests`, AND `distutils`→`setuptools`.
2. THE Rule SHALL treat the Module_To_Distribution_Table as the single source of
   truth for both table membership AND the mapped distribution name.
3. WHEN a top-level module is a key in the Module_To_Distribution_Table THEN THE
   Rule SHALL use the table's mapped distribution name rather than the import name.
4. WHERE a new module-to-distribution mapping is needed THEN THE Rule SHALL support
   it through the addition of an entry to the Module_To_Distribution_Table.
5. WHEN package source raises `No module named 'distutils'` THEN THE Rule SHALL use
   the `distutils`→`setuptools` entry to add `setuptools` to Install_Requires,
   because setuptools provides distutils on Python 3.12+; this entry fires only on
   the package-source side of the split with r009 (Requirement 8).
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
### Requirement 5: Refuse anything outside the explicit table or readable statically
**User Story:** As a maintainer, I want the rule to decline an unknown missing
module, or any metadata it would have to EXECUTE package code to understand, rather
than guess, so that a broken migration never wins a verdict.
#### Acceptance Criteria
1. IF the Missing_Module's top-level name is not a key in the
   Module_To_Distribution_Table THEN THE Rule SHALL take the Refuse_Path, make no
   change, AND report that no file was changed.
2. WHEN the Rule takes the Refuse_Path THEN THE Rule SHALL NOT infer, synthesize, or
   guess a distribution name for the Missing_Module.
3. WHEN the Rule cannot determine the mapped distribution unambiguously from the
   Module_To_Distribution_Table THEN THE Rule SHALL leave the source tree
   byte-for-byte unchanged.
4. THE Rule SHALL read the package's build metadata STATICALLY and SHALL NEVER
   execute package code to decide what to change.
5. IF deciding where to add the distribution would require evaluating package code
   (for example an `install_requires` built by a function call whose result cannot
   be read statically, a requirements filename computed at runtime, or a value
   placed behind a conditional) THEN THE Rule SHALL take the Refuse_Path, make no
   change, AND report that no file was changed.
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
   Install_Requires in the located build-metadata file (or to the referenced
   Requirements_File, or as a newly inserted `install_requires` keyword argument)
   AND SHALL leave all other lines in that file unchanged.
2. WHEN a file's text is unchanged after the Rule runs THEN THE Rule SHALL report
   that file as unchanged.
3. WHEN the Rule resolves a test-file import through a Test_Dependency THEN THE Rule
   SHALL report that no package file was changed.
### Requirement 8: File-aware matcher — split the distutils error with r009
**User Story:** As a maintainer, I want r009 and r010 to never compete on the same
`No module named 'distutils'` error, so that the outcome is the same regardless of
the order the rules are registered in.
#### Acceptance Criteria
1. THE Rule SHALL expose `matches(error_text, owner_file=None)` so the runner can
   pass the owning file of the first error; the second parameter SHALL be optional
   and additive, and the eight non-`distutils` entries SHALL match purely by table
   membership as before.
2. WHEN the error is a `distutils` missing-module error AND the owning file is
   package SOURCE (SourceTree.is_test false AND not `setup.py` at the source root)
   THEN THE Rule SHALL return true from `matches`.
3. IF the error is a `distutils` missing-module error AND the owning file is
   `setup.py` at the source root, OR is a test file, THEN THE Rule SHALL return
   false from `matches` for its `distutils` entry, leaving `setup.py` to r009 and a
   test file to the test-dependency branch.
4. WHERE the owning file is unknown (`owner_file` is None) THEN THE Rule SHALL
   preserve the pre-split behavior for the `distutils` entry, as a documented
   fallback so nothing regresses when the owner cannot be determined.
5. THE shared selection change (`first_matching_rule(error_text, owner_file=None)`
   passing the owning file only to matchers whose signature accepts it, and the
   runner passing `owner`) is owned by this spec (see tasks). r009 references it as
   a dependency and does not edit `engine/rules/__init__.py` independently.
### Requirement 9: Install_Requires computed from a requirements file
**User Story:** As a maintainer, I want an undeclared source dependency added to the
requirements file that `install_requires` is computed from, so that packages which
read their requirements from a file are revived instead of refused.
#### Acceptance Criteria
1. WHEN the setup metadata computes Install_Requires from a Requirements_File named
   by a literal filename (for example
   `install_requires = open('requirements.txt').read().splitlines()` or a
   `read('requirements.txt')` pattern) AND that filename exists in the source tree
   THEN THE Rule SHALL append the mapped distribution to that Requirements_File
   rather than take the Refuse_Path.
2. WHEN the Rule appends the mapped distribution to a Requirements_File THEN THE
   Rule SHALL write it as one requirement per line, SHALL not duplicate a
   distribution already present (by name, case-insensitively, ignoring any version
   specifier), SHALL write through `SourceTree.write`, AND SHALL report that
   Requirements_File as changed.
3. IF the referenced requirements filename is not a literal (for example it is
   computed at runtime or assembled from variables) OR the named file does not exist
   in the source tree THEN THE Rule SHALL take the Refuse_Path, make no change, AND
   report that no file was changed.
4. WHEN `install_requires` is assigned a bare variable name (for example
   `install_requires=requirements`) THEN THE Rule SHALL follow that variable to its
   module-level assignment in `setup.py` and:
   1. IF the variable's assignment is an inline `[ ... ]` list literal THEN THE Rule
      SHALL append the mapped distribution to THAT list literal (deduped by name,
      preserving every other line) AND report `setup.py` as changed.
   2. IF the variable's value is computed (possibly through one further variable hop,
      for example `requirements = filter(..., packages)` where `packages` reads a
      requirements file) from a Requirements_File named by a LITERAL filename that
      exists in the source tree THEN THE Rule SHALL append the mapped distribution to
      that Requirements_File (deduped, one per line) AND report that file as changed.
   3. OTHERWISE (the variable resolves to neither a locatable list literal nor a
      reachable literal Requirements_File) THE Rule SHALL take the Refuse_Path, make
      no change, AND report that no file was changed. The variable chase is bounded
      and reads metadata statically; it never executes package code.
### Requirement 10: setup() with no install_requires gets one added
**User Story:** As a maintainer, I want a `setup.py` that calls `setup(...)` without
an `install_requires` to gain one carrying the mapped distribution, so that a source
dependency is declared instead of refused.
#### Acceptance Criteria
1. WHEN the Importing_File is package source AND `setup.py` contains a `setup(...)`
   call with NO `install_requires` keyword argument THEN THE Rule SHALL insert a new
   `install_requires=["<dist>"]` keyword argument into that `setup(...)` call,
   leaving every other argument and line unchanged.
2. WHEN the Rule inserts a new `install_requires` keyword argument THEN THE Rule
   SHALL write the edited `setup.py` through `SourceTree.write` AND report `setup.py`
   as changed.
3. IF the package has NO setup metadata file at all (no `setup.py`, `setup.cfg`, or
   `pyproject.toml`) THEN THE Rule SHALL take the Refuse_Path, make no change, AND
   SHALL NOT create any metadata file.
### Requirement 11: The runner reaches the test-dependency branch end-to-end
**User Story:** As a maintainer, I want the runner to consult r010 for a test-file
`ModuleNotFoundError` before the test modernizer, so that a missing test-only
dependency is installed into the test environment and recorded, not sent straight
to a blocked verdict.
#### Acceptance Criteria
1. WHEN a run would be Blocked_By_Test because a TEST file raises
   `ModuleNotFoundError` for a module whose top-level is a key in the
   Module_To_Distribution_Table THEN THE Runner SHALL consult r010 BEFORE the test
   modernizer.
2. WHEN r010 claims that test-file error (test-file owner, mapped module) THEN THE
   Runner SHALL install the mapped distribution into the TEST ENVIRONMENT ONLY via
   the existing `ctx` test-dependencies channel and its drain, rerun the suite, AND
   NOT edit the test file.
3. WHEN the Runner installs a Test_Dependency THEN THE Runner SHALL emit a
   `test_dependency` run event carrying `module`, `distribution`, `rule_id`, and
   `test_file`, as already defined in the contract.
4. IF r010 does not claim the test-file error THEN THE Runner SHALL fall through to
   the test modernizer exactly as today.
5. WHEN, after installing a Test_Dependency and reruning the suite, the first
   unresolved error is STILL a test-file `ModuleNotFoundError` whose top-level is a
   mapped module THEN THE Runner SHALL install the next mapped distribution into the
   test environment and rerun again, repeating until the suite passes, the error is
   no longer a mapped test-file import, or no new distribution is requested. Each
   installed distribution emits its own `test_dependency` event. (This revives a
   package missing several undeclared test-only dependencies, e.g. `pynose` then
   `mock`.)
6. WHEN, after installing a Test_Dependency and reruning the suite, the first
   unresolved error has moved OUT of the test files into PACKAGE SOURCE (the error's
   owning file is not a test file) THEN THE Runner SHALL return to the normal rule
   loop so a source rule (such as r010's `install_requires` path) can clear it,
   rather than running the test modernizer or emitting a blocked verdict. The error
   is recorded as a `rule_applied` when a source rule changes a file, exactly as a
   first-iteration source error would be.
