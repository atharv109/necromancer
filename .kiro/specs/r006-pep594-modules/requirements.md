# Requirements Document

# Requirements — r006-pep594-modules

**Rule ID:** `MR-2026-006-pep594-modules`
**Spec path (as recorded in events):** `.kiro/specs/r006-pep594-modules.md`

## Introduction

PEP 594 removed a set of long-deprecated "dead battery" standard-library modules
in Python 3.13: `cgi`, `cgitb`, `imghdr`, `pipes`, `telnetlib`, `uu`, `xdrlib`,
`sndhdr`, `sunau`, `nntplib`, `mailcap`, `crypt`, `audioop`, `chunk`, `spwd`,
`nis`, `msilib`, and `ossaudiodev`. Code that imports any of these fails on
Python 3.13 with `ModuleNotFoundError`. r001 already handles the `imp` removal
specifically; this rule (r006) covers the PEP 594 removal set listed above.

For each removed module the rule prefers a direct, behavior-identical stdlib
replacement from a data-driven mapping table (for example `cgi.escape(s)` →
`html.escape(s, quote=False)`). Where no stdlib replacement exists, the rule adds
the maintained PyPI backport to the package's install requirements as a
metadata-only change (for example `legacy-cgi` for `cgi`, `standard-imghdr` for
`imghdr`). When neither a known stdlib replacement nor a known backport exists for
the detected module, the rule refuses to act rather than half-fixing. The rule
edits only the package's own source and build metadata, never tests, and only when
it can act unambiguously.

## Glossary

- **PEP594_Module**: One of the stdlib modules removed by PEP 594 and handled by
  this rule: `cgi`, `cgitb`, `imghdr`, `pipes`, `telnetlib`, `uu`, `xdrlib`,
  `sndhdr`, `sunau`, `nntplib`, `mailcap`, `crypt`, `audioop`, `chunk`, `spwd`,
  `nis`, `msilib`, `ossaudiodev`.
- **Mapping_Table**: The data-driven table keyed on the removed module (and the
  specific removed API) that records either a stdlib replacement or a PyPI backport
  requirement for each entry.
- **Stdlib_Replacement**: A direct, behavior-identical standard-library call that
  replaces a removed-module API (for example `html.escape` for `cgi.escape`).
- **Backport_Requirement**: A maintained PyPI distribution that restores a removed
  module, added to the package's install requirements (for example `legacy-cgi`,
  `standard-imghdr`).
- **Build_Metadata**: The package's install-requirements declarations in
  `setup.py`, `setup.cfg`, or `pyproject.toml`.
- **SourceTree**: The engine abstraction that enumerates package files, reports
  whether a path is a test via `is_test`, and performs guarded writes via `write`.
- **Rule**: The r006 migration rule exposing `RULE_ID`, `TITLE`, `SPEC_PATH`,
  `matches(error_text)`, and `apply(src_dir, ctx)`.

## Requirements

### Requirement 1: Match only PEP 594 removed-module errors

**User Story:** As a maintainer, I want r006 to claim only the PEP 594
removed-module errors it can handle, so that it never competes with r001 or
misfires on unrelated failures.

#### Acceptance Criteria

1. WHEN the error text is `ModuleNotFoundError: No module named '<mod>'` AND
   `<mod>` is a PEP594_Module THEN THE Rule SHALL return true from
   `matches(error_text)`.
2. WHEN the error text names the `imp` module THEN THE Rule SHALL return false
   from `matches(error_text)`.
3. IF the error text is unrelated to a PEP594_Module (for example
   `invalid mode: 'U'`) THEN THE Rule SHALL return false from
   `matches(error_text)`.

### Requirement 2: Prefer a direct stdlib replacement

**User Story:** As a maintainer, I want removed-module APIs rewritten to their
behavior-identical stdlib replacements, so that the package works on Python 3.13
without a new dependency.

#### Acceptance Criteria

1. WHEN source uses a removed-module API that has a Stdlib_Replacement in the
   Mapping_Table THEN THE Rule SHALL rewrite that API to the Stdlib_Replacement.
2. WHEN source calls `cgi.escape(s)` with no `quote` argument THEN THE Rule SHALL
   rewrite it to `html.escape(s, quote=False)`.
3. WHEN source calls `cgi.escape(s, quote=True)` THEN THE Rule SHALL rewrite it to
   `html.escape(s, quote=True)`.
4. WHERE a Stdlib_Replacement requires an import that the source lacks, THE Rule
   SHALL add the replacement module import to the rewritten source file.

### Requirement 3: Otherwise add the maintained backport to build metadata

**User Story:** As a maintainer, I want a maintained PyPI backport added to the
install requirements when no stdlib replacement exists, so that the removed module
resolves at install time without hand-editing source logic.

#### Acceptance Criteria

1. WHEN a PEP594_Module has no Stdlib_Replacement AND has a Backport_Requirement in
   the Mapping_Table THEN THE Rule SHALL add that Backport_Requirement to the
   package's install requirements in Build_Metadata.
2. WHEN the detected module is `cgi` AND the engine selects the backport path THEN
   THE Rule SHALL add the `legacy-cgi` requirement to Build_Metadata.
3. WHEN the detected module is `imghdr` AND the engine selects the backport path
   THEN THE Rule SHALL add the `standard-imghdr` requirement to Build_Metadata.
4. WHEN the Rule adds a Backport_Requirement THEN THE Rule SHALL change only
   Build_Metadata and SHALL leave the package's source modules unchanged.
5. WHEN a Backport_Requirement is already present in Build_Metadata THEN THE Rule
   SHALL leave Build_Metadata unchanged.

### Requirement 4: Refuse half-fixes

**User Story:** As a maintainer, I want the rule to decline rather than partially
fix an unknown case, so that a broken migration never wins a verdict.

#### Acceptance Criteria

1. IF the detected PEP594_Module has neither a Stdlib_Replacement nor a
   Backport_Requirement in the Mapping_Table THEN THE Rule SHALL make no change AND
   SHALL report that no file was changed.
2. IF the Rule cannot apply its mapped change unambiguously THEN THE Rule SHALL
   make no change AND SHALL report that no file was changed.

### Requirement 5: Narrow scope

**User Story:** As a maintainer, I want the rule to touch only the specific removed
APIs it maps, so that unrelated code is preserved exactly.

#### Acceptance Criteria

1. THE Rule SHALL rewrite only the removed-module APIs present in the Mapping_Table
   AND SHALL leave all other code unchanged.
2. WHEN a file's text is unchanged after the Rule runs THEN THE Rule SHALL report
   that file as unchanged.

### Requirement 6: Never touch tests (migration policy)

**User Story:** As a maintainer, I want the rule bound by the migration policy, so
that the frozen test suite remains the untouched acceptance oracle.

#### Acceptance Criteria

1. WHEN iterating source files THEN THE Rule SHALL skip any path for which
   `SourceTree.is_test` is true AND SHALL write only through `SourceTree.write`.
2. WHERE a change targets Build_Metadata (`setup.py`, `setup.cfg`, or
   `pyproject.toml`) THEN THE Rule SHALL treat that file as non-test source AND
   SHALL apply the change through `SourceTree.write`.
