# Requirements Document
# Requirements — r012-configparser
**Rule ID:** `MR-2026-012-configparser`
**Spec path (as recorded in events):** `.kiro/specs/r012-configparser.md`
## Introduction
Python 3.12 removed two long-standing deprecated `configparser` aliases, and
both remain absent in Python 3.13:
- **`configparser.SafeConfigParser`** — an alias of `configparser.ConfigParser`
  since Python 3.2, removed in 3.12.
- **`RawConfigParser.readfp()`** — an alias of `read_file()`, removed in 3.12.
A package whose NON-TEST source (including `setup.py`) still uses either alias
fails on Python 3.13. `SafeConfigParser` surfaces as an `AttributeError` when
used as a qualified attribute (for example
`module 'configparser' has no attribute 'SafeConfigParser'`) or as an
`ImportError` when imported by name (for example
`cannot import name 'SafeConfigParser' from 'configparser'`); `readfp` surfaces
as an `AttributeError` on its receiver (for example
`'ConfigParser' object has no attribute 'readfp'`). Because `SafeConfigParser`
was an exact alias of `ConfigParser` and `readfp` was an exact alias of
`read_file`, rewriting each to its modern name is behavior-identical: the
meaning of the source is unchanged byte-for-byte in intent.
This rule (r012) rewrites ONLY the exact mapped alias forms in NON-TEST source,
including `setup.py`. The supported, behavior-identical rewrites are exactly:
- **`configparser.SafeConfigParser`** (qualified attribute usage) →
  `configparser.ConfigParser`
- **`from configparser import SafeConfigParser`** →
  `from configparser import ConfigParser`, preserving any alias and the
  imported-name list and its order — covering the bare form
  (`from configparser import SafeConfigParser`), the aliased form
  (`from configparser import SafeConfigParser as CP` →
  `from configparser import ConfigParser as CP`), and `SafeConfigParser`
  appearing in a multi-name import list (the mapped name is replaced in place
  and every other imported name and the list order are preserved).
- **`.readfp(`** (method call on any receiver) → `.read_file(`
Everything outside those exact mapped alias forms goes to the Refuse_Path: the
rule makes no change and reports no file changed rather than guessing. An
already-correct `ConfigParser` or `read_file`, and any other `configparser`
usage the mapping does not cover, is left byte-for-byte unchanged. The rule
edits only the package's own NON-TEST source, never tests, and only when it can
act unambiguously. This follows the project convention of failing loudly rather
than half-fixing: a form the table does not cover is refused, not guessed at.
The `SafeConfigParser`/`readfp` errors can be raised from package source or from
`setup.py`. r012 uses a File_Aware_Matcher of the same shape as r009/r010:
`matches(error_text, owner_file=None)` receives the owning file from the runner
so the claim can be narrowed. The second parameter is optional and additive;
when the owner is unknown the rule preserves its pre-split behavior and still
claims the error (Requirement 9).
## Glossary
- **SafeConfigParser_Alias**: The removed `SafeConfigParser` alias of
  `ConfigParser`, in either the qualified-attribute form
  (`configparser.SafeConfigParser`) or the imported-name form
  (`from configparser import SafeConfigParser`, with or without an `as` alias,
  alone or within a multi-name import list).
- **ReadFp_Alias**: The removed `readfp()` method alias of `read_file()`, used as
  a method call on any receiver (`.readfp(`).
- **Mapped_Form**: One of the exact alias forms this rule rewrites —
  `configparser.SafeConfigParser` → `configparser.ConfigParser`, the
  `from configparser import SafeConfigParser` forms →
  `from configparser import ConfigParser` (preserving any alias and the
  imported-name list order), and `.readfp(` → `.read_file(`.
- **Owning_File**: The package file whose usage triggered the
  `SafeConfigParser`/`readfp` error, as computed by the runner (`owner_file_of`)
  and passed to the matcher.
- **File_Aware_Matcher**: The two-parameter `matches(error_text, owner_file=None)`
  form by which the runner passes the Owning_File. The second parameter is
  optional and additive; when it is absent the rule preserves its pre-split
  behavior.
- **Refuse_Path**: The structural no-change outcome the rule takes for any
  `configparser` usage outside the set of Mapped_Forms — leaving the file
  byte-for-byte unchanged and reporting no change.
- **SourceTree**: The engine abstraction that enumerates package files via
  `relpaths`, reports whether a path is a test via `is_test`, reads via `read`,
  checks existence via `exists`, and performs guarded writes via `write`.
- **Rule**: The r012 migration rule exposing `RULE_ID`, `TITLE`, `SPEC_PATH`,
  `matches(error_text, owner_file=None)`, and `apply(src_dir, ctx)`.
## Requirements
### Requirement 1: Match only the SafeConfigParser/readfp removed-alias errors
**User Story:** As a maintainer, I want r012 to claim only the `SafeConfigParser`
and `readfp` removed-alias errors, so that it never competes with other rules or
misfires on unrelated failures.
#### Acceptance Criteria
1. WHEN the error text is an `AttributeError` for the missing `SafeConfigParser`
   attribute (for example `module 'configparser' has no attribute
   'SafeConfigParser'`) THEN THE Rule SHALL return true from
   `matches(error_text)`.
2. WHEN the error text is an `ImportError` for `SafeConfigParser` from
   `configparser` (for example `cannot import name 'SafeConfigParser' from
   'configparser'`) THEN THE Rule SHALL return true from `matches(error_text)`.
3. WHEN the error text is an `AttributeError` for the missing `readfp` attribute
   (for example `'ConfigParser' object has no attribute 'readfp'`) THEN THE Rule
   SHALL return true from `matches(error_text)`.
4. IF the error text is unrelated to the removed `SafeConfigParser` or `readfp`
   aliases (for example `invalid mode: 'U'` or `No module named 'imp'`) THEN THE
   Rule SHALL return false from `matches(error_text)`.
### Requirement 2: Rewrite the qualified SafeConfigParser attribute form
**User Story:** As a maintainer, I want the qualified
`configparser.SafeConfigParser` attribute usage rewritten to
`configparser.ConfigParser`, so that the package runs on Python 3.13 without
changing behavior.
#### Acceptance Criteria
1. WHEN a NON-TEST source file contains `configparser.SafeConfigParser` THEN THE
   Rule SHALL rewrite that usage to `configparser.ConfigParser`.
2. WHEN the Rule rewrites a `configparser.SafeConfigParser` usage THEN THE Rule
   SHALL leave every other token on the line byte-for-byte unchanged.
### Requirement 3: Rewrite the from-import SafeConfigParser forms
**User Story:** As a maintainer, I want the
`from configparser import SafeConfigParser` forms rewritten to
`from configparser import ConfigParser`, so that imported-name references resolve
on Python 3.13 while any alias and the import order are preserved.
#### Acceptance Criteria
1. WHEN a NON-TEST source file contains `from configparser import
   SafeConfigParser` THEN THE Rule SHALL rewrite that line to
   `from configparser import ConfigParser`.
2. WHEN a NON-TEST source file contains `from configparser import
   SafeConfigParser as CP` THEN THE Rule SHALL rewrite that line to
   `from configparser import ConfigParser as CP`, preserving the local alias
   name.
3. WHEN `SafeConfigParser` appears within a multi-name import list from
   `configparser` THEN THE Rule SHALL replace only the `SafeConfigParser` name
   with `ConfigParser` AND SHALL preserve every other imported name and the list
   order.
### Requirement 4: Rewrite the readfp method-call alias
**User Story:** As a maintainer, I want `.readfp(` method calls rewritten to
`.read_file(`, so that configuration reads work on Python 3.13 without changing
behavior.
#### Acceptance Criteria
1. WHEN a NON-TEST source file contains a `.readfp(` method call on any receiver
   THEN THE Rule SHALL rewrite that call to `.read_file(`.
2. WHEN the Rule rewrites a `.readfp(` call THEN THE Rule SHALL leave the receiver
   expression and the call arguments byte-for-byte unchanged.
### Requirement 5: Behavior-identical, exact-alias-only guarantee
**User Story:** As a maintainer, I want every rewrite restricted to the exact
removed aliases, so that each change is behavior-identical to the original
source.
#### Acceptance Criteria
1. THE Rule SHALL rewrite only the Mapped_Forms (`configparser.SafeConfigParser`,
   the `from configparser import SafeConfigParser` forms, and `.readfp(`) AND
   SHALL treat each rewrite as a rename to its exact modern equivalent.
2. WHERE a Mapped_Form is rewritten THEN THE Rule SHALL preserve the surrounding
   source so the rewritten file differs from the original only in the mapped
   tokens.
### Requirement 6: Refuse anything outside the mapped alias forms
**User Story:** As a maintainer, I want the rule to decline rather than partially
fix an unmapped `configparser` usage, so that a broken migration never wins a
verdict.
#### Acceptance Criteria
1. IF a source file uses `configparser` in a form not in the set of Mapped_Forms
   (for example an already-correct `configparser.ConfigParser` or `read_file`, or
   any other unrelated `configparser` usage) THEN THE Rule SHALL take the
   Refuse_Path, make no change, AND report that no file was changed.
2. WHEN the Rule cannot apply a mapped change unambiguously THEN THE Rule SHALL
   leave the target file byte-for-byte unchanged.
3. THE Rule SHALL NOT add any special-case branch that guesses at an unmapped
   form; an unmapped form SHALL match no rewrite and fall through to the
   Refuse_Path.
### Requirement 7: Narrow scope
**User Story:** As a maintainer, I want the rule to touch only the mapped alias
occurrences, so that unrelated code is preserved exactly.
#### Acceptance Criteria
1. THE Rule SHALL rewrite only the Mapped_Form occurrences present in a NON-TEST
   source file AND SHALL leave all other lines in that file unchanged.
2. WHEN a file's text is unchanged after the Rule runs THEN THE Rule SHALL report
   that file as unchanged.
### Requirement 8: Never touch tests (migration policy)
**User Story:** As a maintainer, I want the rule bound by the migration policy, so
that the frozen test suite remains the untouched acceptance oracle.
#### Acceptance Criteria
1. WHEN iterating source files THEN THE Rule SHALL skip any path for which
   `SourceTree.is_test` is true AND SHALL write only through `SourceTree.write`.
2. WHERE the change targets `setup.py` THEN THE Rule SHALL treat `setup.py` as
   non-test build source AND SHALL apply the change through `SourceTree.write`.
### Requirement 9: File-aware matcher and registry integration
**User Story:** As a maintainer, I want r012 to expose a file-aware matcher and be
registered in the rule registry, so that it receives the owning file and takes
part in rule selection without disturbing the existing rules.
#### Acceptance Criteria
1. THE Rule SHALL expose `matches(error_text, owner_file=None)` so the runner can
   pass the Owning_File; the second parameter SHALL be optional and additive, and
   SHALL not change which errors r012 claims apart from the owner-aware narrowing
   below.
2. WHEN the error is a `SafeConfigParser`/`readfp` removed-alias error AND the
   Owning_File is a NON-TEST source file (including `setup.py`) THEN THE Rule
   SHALL return true from `matches`.
3. IF the error is a `SafeConfigParser`/`readfp` removed-alias error AND the
   Owning_File is a test file (`is_test_path` / `SourceTree.is_test` is true) THEN
   THE Rule SHALL return false from `matches`, leaving the test file untouched.
4. WHERE the Owning_File is unknown (`owner_file` is None) THEN THE Rule SHALL
   preserve its pre-split behavior and still claim the `SafeConfigParser`/`readfp`
   error, as a documented fallback so nothing regresses when the owner cannot be
   determined.
5. THE Rule SHALL be registered in `engine/rules/__init__.RULE_FILES` as
   `r012-configparser` so that `first_matching_rule(error_text, owner_file=None)`
   includes the Rule in selection and passes the Owning_File to the
   File_Aware_Matcher.
