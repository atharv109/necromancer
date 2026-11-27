# Requirements Document
# Requirements — r009-distutils-setup
**Rule ID:** `MR-2026-009-distutils-setup`
**Spec path (as recorded in events):** `.kiro/specs/r009-distutils-setup.md`
## Introduction
PEP 632 removed the `distutils` standard-library package in Python 3.12, and it
remains absent in Python 3.13. A package whose `setup.py` imports from
`distutils` fails at build time with
`ModuleNotFoundError: No module named 'distutils'` — or, when a specific
submodule is imported, with a submodule form such as
`No module named 'distutils.core'` or `No module named 'distutils.extension'`.
setuptools provides drop-in, behavior-identical re-exports for the common
`setup.py` entry points (`setup`, `Extension`), so a package that fails only
because `distutils` is gone can be revived by rewriting those imports to their
setuptools equivalents.
This rule (r009) rewrites ONLY the import statements in the package's own
`setup.py` at the source root. The supported, behavior-identical rewrites are
exactly:
- **`from distutils.core import setup`** → `from setuptools import setup`
- **`from distutils.core import setup, Extension`** →
  `from setuptools import setup, Extension` (the imported-name list and its
  ordering are preserved exactly)
- **`from distutils.extension import Extension`** →
  `from setuptools import Extension`
setuptools re-exports `setup` and `Extension`, so each rewrite is
behavior-identical to the original import. The change is applied only to
`setup.py`.
A build-time import failure is cleared by rewriting `setup.py` itself, not by
adding a declared requirement: `setup.py` runs before any requirement is
installed, so the import must resolve from a package that is already present.
setuptools is already present in every modern build environment, which is why a
source rewrite of `setup.py` — and nothing else — is the correct fix.
Everything outside the mapped `setup.py` import forms goes to the Refuse_Path:
the rule makes no change and reports no file changed rather than guessing. A
`distutils` import in any file other than `setup.py`, and any `setup.py` use of
`distutils` in a form the mapping does not cover (for example `import distutils`,
`from distutils import core`, `from distutils.command.build_ext import
build_ext`, or a `distutils.core.setup(...)` call-site usage), is left
byte-for-byte unchanged. The rule edits only the package's own `setup.py`, never
tests, and only when it can act unambiguously.
A `No module named 'distutils'` error can be raised either by `setup.py` at build
time or by package SOURCE at runtime. r009 owns the `setup.py` case (a build-time
import it rewrites in place); r010 owns the package-source case (it adds
`setuptools` to `install_requires`). To keep the two rules from competing on the
same error — and to make the outcome the same regardless of registry order — r009
claims the `distutils` error only when the owning file is `setup.py`, via a
file-aware matcher that receives the owning file from the runner (Requirement 6).
The example package **money** is a concrete package whose `setup.py` imports from
`distutils` and is revived by this rule; `money`'s `src/money/money.py` imports
`from distutils.version import StrictVersion`, which r010 handles by adding
setuptools to `install_requires`. `money`'s own frozen test suite remains the
untouched acceptance oracle.
## Glossary
- **Distutils_Import_Form**: One of the specific supported `from distutils … import
  …` statements in `setup.py` that this rule rewrites: `from distutils.core import
  setup`, `from distutils.core import setup, Extension`, and
  `from distutils.extension import Extension`.
- **Setuptools_Equivalent**: The setuptools re-export that a Distutils_Import_Form
  is rewritten to — `from setuptools import setup`, `from setuptools import setup,
  Extension`, and `from setuptools import Extension` respectively — preserving the
  imported-name list and its order.
- **Setup_Py**: The package's own `setup.py` at the source root. It is the only
  file this rule edits.
- **Owning_File**: The package file whose import triggered the `distutils`
  `ModuleNotFoundError`, as computed by the runner (`owner_file_of`) and passed to
  the matcher. r009 claims the error only when the Owning_File is Setup_Py.
- **File_Aware_Matcher**: The two-parameter `matches(error_text, owner_file=None)`
  form by which the runner passes the Owning_File so r009 (Setup_Py) and r010
  (package source) split the `distutils` error. The second parameter is optional and
  additive; when it is absent the rule preserves its pre-split behavior.
- **Refuse_Path**: The structural no-change outcome the rule takes for any
  `distutils` usage outside the mapped set — a `distutils` import in a file other
  than Setup_Py, or a Setup_Py `distutils` form not in the mapping — leaving the
  file byte-for-byte unchanged and reporting no change.
- **SourceTree**: The engine abstraction that enumerates package files via
  `relpaths`, reports whether a path is a test via `is_test`, reads via `read`,
  checks existence via `exists`, and performs guarded writes via `write`.
- **Rule**: The r009 migration rule exposing `RULE_ID`, `TITLE`, `SPEC_PATH`,
  `matches(error_text, owner_file=None)`, and `apply(src_dir, ctx)`.
## Requirements
### Requirement 1: Match only the distutils-missing build error
**User Story:** As a maintainer, I want r009 to claim only the `distutils`
removed-module build error, so that it never competes with other rules or
misfires on unrelated failures.
#### Acceptance Criteria
1. WHEN the error text is `ModuleNotFoundError: No module named 'distutils'` THEN
   THE Rule SHALL return true from `matches(error_text)`.
2. WHEN the error text names a `distutils` submodule (for example
   `No module named 'distutils.core'` or `No module named 'distutils.extension'`)
   THEN THE Rule SHALL return true from `matches(error_text)`.
3. IF the error text is unrelated to a missing `distutils` module (for example
   `invalid mode: 'U'` or `No module named 'imp'`) THEN THE Rule SHALL return
   false from `matches(error_text)`.
### Requirement 2: Rewrite distutils imports in setup.py to setuptools equivalents
**User Story:** As a maintainer, I want the mapped `distutils` import statements in
`setup.py` rewritten to their setuptools re-exports, so that the package builds on
Python 3.13 without adding a new dependency and without changing build behavior.
#### Acceptance Criteria
1. WHEN Setup_Py contains `from distutils.core import setup` THEN THE Rule SHALL
   rewrite that line to `from setuptools import setup`.
2. WHEN Setup_Py contains `from distutils.core import setup, Extension` THEN THE
   Rule SHALL rewrite that line to `from setuptools import setup, Extension`,
   preserving the imported-name list and its order.
3. WHEN Setup_Py contains `from distutils.extension import Extension` THEN THE Rule
   SHALL rewrite that line to `from setuptools import Extension`.
4. WHEN the Rule rewrites a Distutils_Import_Form THEN THE Rule SHALL apply the
   change only to Setup_Py AND SHALL leave every other file unchanged.
### Requirement 3: Refuse anything outside the mapped setup.py import forms
**User Story:** As a maintainer, I want the rule to decline rather than partially
fix an unmapped `distutils` usage, so that a broken migration never wins a verdict.
#### Acceptance Criteria
1. IF a `distutils` import or usage appears in any file other than Setup_Py THEN
   THE Rule SHALL take the Refuse_Path, make no change, AND report that no file was
   changed.
2. IF Setup_Py uses `distutils` in a form not in the set of Distutils_Import_Forms
   (for example `import distutils`, `from distutils import core`,
   `from distutils.command.build_ext import build_ext`, or a
   `distutils.core.setup(...)` call-site usage) THEN THE Rule SHALL take the
   Refuse_Path, make no change, AND report that no file was changed.
3. WHEN the Rule cannot apply its mapped change unambiguously THEN THE Rule SHALL
   leave the target file byte-for-byte unchanged.
### Requirement 4: Narrow scope
**User Story:** As a maintainer, I want the rule to touch only the mapped import
lines in `setup.py`, so that unrelated code is preserved exactly.
#### Acceptance Criteria
1. THE Rule SHALL rewrite only the Distutils_Import_Form lines present in Setup_Py
   AND SHALL leave all other lines in Setup_Py unchanged.
2. WHEN a file's text is unchanged after the Rule runs THEN THE Rule SHALL report
   that file as unchanged.
### Requirement 5: Never touch tests (migration policy)
**User Story:** As a maintainer, I want the rule bound by the migration policy, so
that the frozen test suite remains the untouched acceptance oracle.
#### Acceptance Criteria
1. WHEN iterating source files THEN THE Rule SHALL skip any path for which
   `SourceTree.is_test` is true AND SHALL write only through `SourceTree.write`.
2. WHERE the change targets Setup_Py THEN THE Rule SHALL treat Setup_Py as non-test
   build source AND SHALL apply the change through `SourceTree.write`.
### Requirement 6: File-aware matcher — claim distutils only for setup.py
**User Story:** As a maintainer, I want r009 to claim the `distutils` error only
when the owning file is `setup.py`, so that it never competes with r010 (which owns
the package-source case) regardless of the order the rules are registered in.
#### Acceptance Criteria
1. THE Rule SHALL expose `matches(error_text, owner_file=None)` so the runner can
   pass the Owning_File; the second parameter SHALL be optional and additive, and
   SHALL not change which errors r009 claims apart from the `distutils` split below.
2. WHEN the error is a `distutils` missing-module error AND the Owning_File is
   `setup.py` at the source root THEN THE Rule SHALL return true from `matches`.
3. IF the error is a `distutils` missing-module error AND the Owning_File is package
   source (not `setup.py`) or a test file THEN THE Rule SHALL return false from
   `matches`, leaving the package-source case to r010 and a test file to r010's
   test-dependency branch.
4. WHERE the Owning_File is unknown (`owner_file` is None) THEN THE Rule SHALL
   preserve today's behavior and still claim the `distutils` error, as a documented
   fallback so nothing regresses when the owner cannot be determined.
5. THE Rule SHALL rely on the shared selection change
   (`first_matching_rule(error_text, owner_file=None)` passing the Owning_File to
   file-aware matchers, and the runner passing `owner`) that is owned by the r010
   spec; r009 references it as a dependency and does not edit
   `engine/rules/__init__.py` independently. `apply()` is unchanged (it still edits
   only Setup_Py).
