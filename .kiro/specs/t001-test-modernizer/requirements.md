# Requirements Document

**Spec:** t001-test-modernizer
**Spec path (as recorded in events):** `.kiro/specs/t001-test-modernizer/`
**Code location:** `engine/modernize/`
**Test location:** `tests/modernize/`

## Introduction

Necromancer's binding migration policy freezes a revived package's test suite as
the acceptance oracle: the r0NN source-only rules never touch test files, and the
write guard in `engine/guard.py` refuses writes to them. Some packages, though,
are blocked not by their source but by their own tests — a test module calls a
removed `unittest` alias, uses Python 2 print syntax, imports from a relocated
module, or opens a file in the removed `'U'` mode. These runs end `blocked`
because no source-only rule can reach the broken code.

The Test Modernizer is a separate, tightly bounded tier that is the only
mechanism allowed to change a revived package's test files, and only when the run
is blocked specifically because the break lives inside a test file. It applies
only four fixed, deterministic transform categories — unittest alias renames, a
named subset of 2to3 fixers run inside a Docker container, moved-import renames,
and `open` `'U'`-mode removal — and nothing else. Every transform is a pure
rename or syntax normalization that preserves what each test asserts.

A verifier is the trust boundary. Before any modernization is accepted, the
verifier re-applies the same transforms to the pristine (unedited) test files and
requires byte-identical output, confirms the number of test functions and of
assert calls is unchanged, and confirms every literal expected value in an
assertion is unchanged. If any check fails, the modernization is rejected and the
run stays blocked — the tier never forces a pass. Packages revived through this
tier are reported as "revived (tests modernized)", never as plain "revived", and
the verdict records `tests_modernized=true` with the list of transforms applied.

Consistent with project conventions, the tier fails loudly rather than guessing,
writes files with explicit `encoding="utf-8"`, and runs all untrusted package
code only inside containers.

## Glossary

- **Modernizer**: The Test Modernizer tier implemented under `engine/modernize/`
  that applies the fixed transform set to a package's test files and reports the
  outcome.
- **Engine**: The Necromancer revive loop that invokes the Modernizer when a run
  is blocked by a break inside a test file.
- **Blocked_By_Test**: The run condition in which the revive loop has ended with
  no further source-only rule available AND the first unresolved error's file is
  a test file (a path for which `SourceTree.is_test` is true).
- **Test_File**: A file in the package source tree for which `SourceTree.is_test`
  is true (`tests/`, `test/`, `test_*.py`, `*_test.py`, `conftest.py`).
- **Pristine_Test_File**: A Test_File in its original, unmodified byte content as
  resolved from the package source, before any Modernizer transform is applied.
- **Transform**: One of the four permitted transform categories: Alias_Rename,
  Two_To_Three, Moved_Import, and Open_Mode.
- **Transform_Set**: The exact, closed set of four Transform categories the
  Modernizer may apply; no transform outside this set is permitted.
- **Alias_Rename**: The transform that renames removed `unittest.TestCase` method
  aliases to their exact modern equivalents per the Alias_Table.
- **Alias_Table**: The single source of truth mapping each supported unittest
  alias to its modern one-to-one equivalent.
- **Two_To_Three**: The transform that applies only the named 2to3 fixer subset
  (`print`, `except`, `raise`, `ne`, `numliterals`, `unicode`, `has_key`, `dict`)
  by running the standard converter inside a `python:3.12-slim` Docker container.
- **Fixer_Subset**: The exact, closed set of eight 2to3 fixer names named for the
  Two_To_Three transform.
- **Moved_Import**: The transform that rewrites relocated imports:
  `flask.ext.X` to `flask_X`, and `collections.<ABC>` to `collections.abc.<ABC>`.
- **Open_Mode**: The transform that rewrites `open(..., 'U')` and
  `open(..., 'rU')` file modes to `'r'`.
- **Verifier**: The trust-boundary component that re-applies the Transform_Set to
  the Pristine_Test_File set and runs the byte-identity, count-invariance, and
  expected-literal-invariance checks before any modernization is accepted.
- **Test_Function_Count**: The number of test functions (functions and methods
  whose names identify them as tests) across the modernized Test_File set.
- **Assert_Call_Count**: The number of assertion calls (unittest `assert*`/`fail*`
  methods and bare `assert` statements) across the modernized Test_File set.
- **Expected_Literal**: A literal value that appears as an argument to an
  assertion call and represents an expected value compared by that assertion.
- **Transforms_Applied**: The list of Transform categories that actually changed
  at least one Test_File during a modernization.
- **Verdict**: The run's final `verdict` event, which for this tier carries
  `tests_modernized=true` and the Transforms_Applied list.

## Requirements

### Requirement 1: Activate only when blocked by a test-file break

**User Story:** As the Engine, I want the Modernizer to run only when a run is
blocked specifically because the break is inside a test file, so that test files
are never touched in any other situation.

#### Acceptance Criteria

1. WHEN the revive loop reaches the Blocked_By_Test condition, THE Modernizer
   SHALL be eligible to run against the package's Test_File set.
2. IF the run is not in the Blocked_By_Test condition, THEN THE Modernizer SHALL
   make no change to any Test_File.
3. WHERE the first unresolved error's file is a non-test source file, THE
   Modernizer SHALL make no change and SHALL defer to the source-only rules.
4. THE Modernizer SHALL write only to files for which `SourceTree.is_test` is
   true.

### Requirement 2: Permit only the four transform categories

**User Story:** As the policy owner, I want the Modernizer to apply only the four
named transform categories, so that no unlisted edit can ever reach a test file.

#### Acceptance Criteria

1. THE Transform_Set SHALL contain exactly the four categories Alias_Rename,
   Two_To_Three, Moved_Import, and Open_Mode, and no others.
2. WHEN the Modernizer changes a Test_File, THE Modernizer SHALL attribute every
   change to exactly one category in the Transform_Set.
3. IF a required fix falls outside the Transform_Set, THEN THE Modernizer SHALL
   make no change for that fix and SHALL leave the run blocked.
4. THE Modernizer SHALL NOT change an Expected_Literal, and SHALL NOT delete,
   skip, or loosen any test or assertion.

### Requirement 3: Unittest alias renames

**User Story:** As a maintainer of a revived package, I want removed unittest
aliases in test files renamed to their modern equivalents, so that the tests run
on Python 3.13 without changing what they assert.

#### Acceptance Criteria

1. THE Alias_Table SHALL map each supported alias to its exact modern equivalent
   as follows: `assertEquals` to `assertEqual`, `assertNotEquals` to
   `assertNotEqual`, `assertAlmostEquals` to `assertAlmostEqual`,
   `assertNotAlmostEquals` to `assertNotAlmostEqual`, `failUnless` to
   `assertTrue`, `failIf` to `assertFalse`, `failUnlessEqual` to `assertEqual`,
   `failIfEqual` to `assertNotEqual`, `failUnlessRaises` to `assertRaises`,
   `failUnlessAlmostEqual` to `assertAlmostEqual`, `failIfAlmostEqual` to
   `assertNotAlmostEqual`, `assert_` to `assertTrue`, `assertRegexpMatches` to
   `assertRegex`,
   `assertNotRegexpMatches` to `assertNotRegex`, and `assertRaisesRegexp` to
   `assertRaisesRegex`.
2. WHEN the Alias_Rename transform runs, THE Modernizer SHALL rename only the
   alias method names in the Alias_Table and SHALL leave every argument to the
   call unchanged.
3. THE Alias_Rename transform SHALL preserve the Assert_Call_Count across the
   changed Test_File set.

### Requirement 4: Python 2 syntax via a named 2to3 fixer subset in a container

**User Story:** As a maintainer of a revived package, I want Python 2 syntax in
test files converted using only a named 2to3 fixer subset run in a sandbox, so
that the tests parse on Python 3.13 without running untrusted code on the host.

#### Acceptance Criteria

1. THE Fixer_Subset SHALL contain exactly the eight fixer names `print`,
   `except`, `raise`, `ne`, `numliterals`, `unicode`, `has_key`, and `dict`, and
   no others.
2. WHEN the Two_To_Three transform runs, THE Modernizer SHALL invoke the standard
   2to3 converter restricted to the Fixer_Subset inside a `python:3.12-slim`
   Docker container.
3. THE Modernizer SHALL run the Two_To_Three transform inside a Docker container
   and SHALL NOT run the converter on the host.
4. IF a fixer name outside the Fixer_Subset is requested, THEN THE Modernizer
   SHALL reject the request and SHALL make no change.

### Requirement 5: Moved-import and open-mode renames

**User Story:** As a maintainer of a revived package, I want relocated imports and
the removed `open` `'U'` mode in test files rewritten to their current forms, so
that the tests import and open files correctly on Python 3.13.

#### Acceptance Criteria

1. WHEN the Moved_Import transform runs, THE Modernizer SHALL rewrite `flask.ext.X`
   references to `flask_X` and `collections.<ABC>` references to
   `collections.abc.<ABC>`.
2. WHEN the Open_Mode transform runs, THE Modernizer SHALL rewrite `open` calls
   using mode `'U'` or `'rU'` to mode `'r'` and SHALL leave the remaining
   arguments unchanged.
3. THE Moved_Import and Open_Mode transforms SHALL change only import targets and
   file-mode strings respectively, and SHALL leave every Expected_Literal
   unchanged.

### Requirement 6: Verifier re-application yields byte-identical results

**User Story:** As the policy owner, I want the Verifier to re-apply the same
transforms to the pristine test files and require byte-identical output, so that a
modernization is trusted only when it is fully reproducible from the original.

#### Acceptance Criteria

1. WHEN a modernization is produced, THE Verifier SHALL re-apply the
   Transforms_Applied to the Pristine_Test_File set.
2. IF any re-applied Test_File is not byte-for-byte identical to the
   corresponding modernized Test_File, THEN THE Verifier SHALL reject the
   modernization.
3. WHEN every re-applied Test_File is byte-for-byte identical to the
   corresponding modernized Test_File, THE Verifier SHALL record the byte-identity
   check as passed.

### Requirement 7: Verifier confirms test and assert counts are unchanged

**User Story:** As the policy owner, I want the Verifier to confirm the modernized
tests contain the same number of test functions and assert calls as the pristine
tests, so that no test or assertion is added or removed.

#### Acceptance Criteria

1. THE Verifier SHALL compute the Test_Function_Count and the Assert_Call_Count
   for the Pristine_Test_File set and for the modernized Test_File set.
2. IF the modernized Test_Function_Count differs from the pristine
   Test_Function_Count, THEN THE Verifier SHALL reject the modernization.
3. IF the modernized Assert_Call_Count differs from the pristine
   Assert_Call_Count, THEN THE Verifier SHALL reject the modernization.
4. WHEN both counts match the pristine counts, THE Verifier SHALL record the
   count-invariance check as passed.

### Requirement 8: Verifier confirms expected literals are unchanged

**User Story:** As the policy owner, I want the Verifier to confirm every literal
expected value in an assertion is unchanged, so that modernization can never alter
what a test checks for.

#### Acceptance Criteria

1. THE Verifier SHALL collect the multiset of Expected_Literal values in the
   Pristine_Test_File set and in the modernized Test_File set.
2. IF the modernized Expected_Literal multiset differs from the pristine
   Expected_Literal multiset, THEN THE Verifier SHALL reject the modernization.
3. WHEN the modernized Expected_Literal multiset equals the pristine multiset, THE
   Verifier SHALL record the expected-literal-invariance check as passed.

### Requirement 9: Reject on any failed check and stay blocked

**User Story:** As the Engine, I want a failed verifier check to reject the whole
modernization and keep the run blocked, so that a questionable test edit is never
forced into a pass.

#### Acceptance Criteria

1. IF the byte-identity check, the count-invariance check, or the
   expected-literal-invariance check fails, THEN THE Modernizer SHALL discard the
   modernized Test_File set and SHALL restore the Pristine_Test_File set.
2. WHEN the Verifier rejects a modernization, THE Modernizer SHALL leave the run's
   status blocked and SHALL NOT emit `tests_modernized=true`.
3. WHEN the Verifier rejects a modernization, THE Modernizer SHALL record a reason
   that names the failed check.

### Requirement 10: Verdict records tests_modernized and transforms applied

**User Story:** As the Engine, I want the verdict to record that tests were
modernized and which transforms were used, so that the package is reported as
"revived (tests modernized)" and the run record is auditable.

#### Acceptance Criteria

1. WHEN the Verifier accepts a modernization and the package's tests then pass on
   Python 3.13, THE Modernizer SHALL set `tests_modernized` to true in the
   Verdict.
2. WHEN `tests_modernized` is true, THE Modernizer SHALL record the
   Transforms_Applied list in the Verdict.
3. WHEN `tests_modernized` is true, THE Modernizer SHALL report the package status
   as "revived (tests modernized)" and SHALL NOT report it as plain "revived".
4. WHERE no Transform changed any Test_File, THE Modernizer SHALL leave
   `tests_modernized` false and SHALL record an empty Transforms_Applied list.

### Requirement 11: Idempotence of transforms

**User Story:** As the Engine, I want each transform to be idempotent, so that
applying the transform set twice yields the same result as applying it once.

#### Acceptance Criteria

1. WHEN any Transform is applied to a Test_File a second time, THE Modernizer
   SHALL produce output byte-for-byte identical to the output of the first
   application.
2. WHEN the full Transform_Set is applied to an already-modernized Test_File set,
   THE Modernizer SHALL report an empty Transforms_Applied list.

### Requirement 12: Fail loudly, never silently

**User Story:** As the policy owner, I want the Modernizer to fail loudly when it
cannot operate correctly, so that the Engine never ships a silent or partial test
edit.

#### Acceptance Criteria

1. IF the Pristine_Test_File set cannot be resolved, THEN THE Modernizer SHALL
   raise an error with a descriptive message and SHALL make no change.
2. IF the `python:3.12-slim` container required by the Two_To_Three transform
   cannot run, THEN THE Modernizer SHALL raise an error with a descriptive message
   and SHALL make no change.
3. WHEN the Modernizer writes a modernized Test_File, THE Modernizer SHALL write
   it with explicit `encoding="utf-8"`.
4. WHERE the Verdict carries modernization fields, THE Modernizer SHALL validate
   those fields against the run-event contract before the event is written.
