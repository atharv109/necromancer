# Requirements Document

**Spec:** r008-unittest-aliases
**Rule ID:** `MR-2026-008-unittest-aliases`
**Spec path (as recorded in events):** `.kiro/specs/r008-unittest-aliases/`

## Introduction

Python 3.12 removed the deprecated `unittest.TestCase` method aliases that long
pre-date `assertEqual` (e.g. `assertEquals`, `failUnless`, `assert_`,
`assertRegexpMatches`). Old test suites still call these aliases, so on Python
3.13 the suite fails at call time with an `AttributeError` of the form
`'<X>' object has no attribute '<alias>'` (e.g. metaphone, phonetics, which call
`assertEquals`).

Because the migration policy forbids editing the package's tests, this rule does
not rewrite the alias calls. Instead it adds a small, guarded compatibility shim
to the package's own top-level `__init__.py`. At import time the shim restores
each missing `TestCase` alias by pointing it at the exact modern one-to-one
equivalent, and only when that attribute is currently missing — so it never
overwrites a method the package or the standard library already defines. The shim
is idempotent: importing it more than once, or re-running the engine, is safe.

Scope is intentionally narrow. The rule supports only the fifteen aliases that
have an identical modern replacement. It deliberately excludes aliases with no
one-to-one equivalent (notably `assertDictContainsSubset`), because restoring
those would require reimplementing removed behavior, which is out of scope and
risks a half-fix. A situation the rule cannot handle cleanly is skipped, not
forced to pass.

## Glossary

- **Rule**: The r008 migration rule (`MR-2026-008-unittest-aliases`), a single
  file in `engine/rules/` that exposes `RULE_ID`, `TITLE`, `SPEC_PATH`,
  `matches(error_text)`, and `apply(src_dir, ctx)`.
- **Engine**: The Necromancer revive loop that calls `matches()` and `apply()`.
- **SourceTree**: The guarded source-tree handle passed to `apply()` as
  `src_dir`, providing `read`, `write`, `exists`, `relpaths`, and `is_test`;
  `write` enforces the test-protection guard in `engine/guard.py`.
- **Alias**: A removed `unittest.TestCase` method name that this rule supports
  (one of the fifteen names in the Alias_Table).
- **Alias_Table**: The single source of truth mapping each supported alias name
  to its exact modern one-to-one `TestCase` method equivalent.
- **Modern_Equivalent**: The current `unittest.TestCase` method an alias maps to
  (e.g. `assertEqual` for `assertEquals`).
- **Shim**: The guarded compatibility block the rule adds to the package's
  top-level `__init__.py` that, at import time, sets each missing `TestCase`
  alias to its Modern_Equivalent.
- **Top_Level_Init**: The package's own top-level `__init__.py` source file.
- **Supported_Alias_Set**: The exact set of fifteen alias names the rule claims;
  no name outside this set is matched or shimmed.

## Requirements

### Requirement 1: Match only supported unittest-alias errors

**User Story:** As the Engine, I want the Rule to claim an error only when it is a
removed `unittest` alias failure for a supported alias, so that the Rule is never
tried against unrelated errors in the same census family.

#### Acceptance Criteria

1. WHEN the error text matches the form `'<X>' object has no attribute '<alias>'`
   AND `<alias>` is a member of the Supported_Alias_Set, THEN THE Rule SHALL
   return true from `matches()`.
2. IF the error text matches the `object has no attribute` form BUT the attribute
   name is not a member of the Supported_Alias_Set (for example
   `assertDictContainsSubset`), THEN THE Rule SHALL return false from `matches()`.
3. IF the error text is any other failure, for example a
   `No module named 'flask.ext'` error or an `invalid mode: 'U'` error, THEN THE
   Rule SHALL return false from `matches()`.

### Requirement 2: Supported alias set (exact one-to-one only)

**User Story:** As the policy owner, I want the Rule to support only aliases that
have an identical modern replacement, so that the Rule never introduces behavior
it cannot faithfully preserve.

#### Acceptance Criteria

1. THE Alias_Table SHALL map each supported alias to its exact modern equivalent
   as follows: `assertEquals` to `assertEqual`, `assertNotEquals` to
   `assertNotEqual`, `assertAlmostEquals` to `assertAlmostEqual`,
   `assertNotAlmostEquals` to `assertNotAlmostEqual`, `failUnless` to
   `assertTrue`, `failIf` to `assertFalse`, `failUnlessEqual` to `assertEqual`,
   `failIfEqual` to `assertNotEqual`, `failUnlessRaises` to `assertRaises`,
   `failUnlessAlmostEqual` to `assertAlmostEqual`, `failIfAlmostEqual` to
   `assertNotAlmostEqual`, `assert_` to `assertTrue`, `assertRegexpMatches` to
   `assertRegex`, `assertNotRegexpMatches` to `assertNotRegex`, and
   `assertRaisesRegexp` to `assertRaisesRegex`.
2. THE Supported_Alias_Set SHALL contain exactly the fifteen alias names named in
   acceptance criterion 1 and no others.
3. THE Rule SHALL exclude any alias that lacks an identical modern method, and
   THE Rule SHALL exclude `assertDictContainsSubset` specifically.

### Requirement 3: Add a guarded shim to the package top-level `__init__.py`

**User Story:** As a maintainer of a revived package, I want a guarded alias shim
added to the package's own top-level `__init__.py` so the removed aliases resolve
at import time without the tests being edited.

#### Acceptance Criteria

1. WHEN the Rule applies a fix, THEN THE Rule SHALL add the Shim to the
   Top_Level_Init source file.
2. THE Shim SHALL, at import time, set each alias in the Alias_Table on
   `unittest.TestCase` to the attribute named by its Modern_Equivalent.
3. THE Shim SHALL set an alias only WHEN that alias is currently missing from
   `unittest.TestCase`, so that an attribute already defined by the package or
   the standard library is preserved.
4. THE Shim SHALL be marked with a comment that names Necromancer and the rule
   identifier r008.

### Requirement 4: Idempotent and safe to re-run

**User Story:** As the Engine, I want the Shim to be idempotent so that importing
the package more than once, or re-running the Rule, is safe and never clobbers an
existing method.

#### Acceptance Criteria

1. WHEN the Top_Level_Init already contains the r008 Shim, THEN THE Rule SHALL
   leave that file byte-for-byte unchanged on a subsequent apply.
2. WHILE the Shim runs at package import time, THE Shim SHALL set each alias only
   when the alias is missing, so that repeated imports produce the same result as
   a single import.

### Requirement 5: Report changed files

**User Story:** As the Engine, I want the Rule to report every file it changes so
the run record matches the other rules' return contract.

#### Acceptance Criteria

1. WHEN the Rule changes the Top_Level_Init, THEN THE Rule SHALL return that
   file's relative path in its changed-files list.
2. WHEN the Rule makes no change, THEN THE Rule SHALL return an empty
   changed-files list.

### Requirement 6: Refuse to half-fix / fail loudly

**User Story:** As the policy owner, I want the Rule to make no change when it
cannot apply the Shim cleanly, so the Engine never ships a partial or guessed fix.

#### Acceptance Criteria

1. IF the Rule cannot locate the package's Top_Level_Init source file, THEN THE
   Rule SHALL make no change and SHALL return an empty changed-files list.
2. THE Rule SHALL restore only the aliases in the Alias_Table and SHALL NOT add
   any alias outside the Supported_Alias_Set.
3. IF the situation is malformed such that the Shim cannot be added
   unambiguously, THEN THE Rule SHALL skip the change rather than force a pass.

### Requirement 7: Never touch tests (migration policy)

**User Story:** As the policy owner, I want the Rule to leave every test file
unmodified so the frozen acceptance oracle is never changed, even when that leaves
the run blocked.

#### Acceptance Criteria

1. WHEN selecting the file to amend, THE Rule SHALL write only to the package's
   Top_Level_Init source file and SHALL NOT write to any path for which
   `SourceTree.is_test` is true (`tests/`, `test/`, `test_*.py`, `*_test.py`,
   `conftest.py`).
2. THE Rule SHALL write only through `SourceTree.write`, which enforces the guard
   in `engine/guard.py`.
3. THE Rule SHALL write the amended file content with explicit
   `encoding="utf-8"`.

### Requirement 8: Rule registration and contract

**User Story:** As the Engine, I want the Rule registered and shaped like the
other rules so it loads and runs in the revive loop.

#### Acceptance Criteria

1. THE Rule SHALL expose `RULE_ID` equal to `MR-2026-008-unittest-aliases`,
   `TITLE`, and `SPEC_PATH` equal to `.kiro/specs/r008-unittest-aliases/`.
2. THE Rule SHALL expose `matches(error_text)` and `apply(src_dir, ctx)` matching
   the engine's rule contract.
3. THE Rule file `r008-unittest-aliases` SHALL be registered in
   `engine/rules/__init__.RULE_FILES`.
