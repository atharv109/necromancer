# Requirements — r003-pep440-version

**Rule ID:** `MR-2026-003-pep440-version`
**Spec path (as recorded in events):** `.kiro/specs/r003-pep440-version.md`

## Introduction

Legacy setuptools tolerated a non-string `version=` argument (e.g. a version
object whose `__str__` produced the number). Modern setuptools rejects this with
`Invalid version:` / `InvalidVersion` / `metadata-generation-failed`. This rule
substitutes a plain PEP 440 string literal for the non-string `version=`
expression in `setup.py` / `setup.cfg`, drawing the number only from values
already present in the package's own source — never inventing one and never
reading from tests.

## Requirements

### Requirement 1 — Match only version-validity build errors

#### Acceptance criteria
1. WHEN the error text contains `Invalid version`, `InvalidVersion`, or
   `metadata-generation-failed` THEN `matches()` SHALL return true.
2. WHEN the error is unrelated THEN `matches()` SHALL return false.

### Requirement 2 — Replace a non-string `version=` with a present literal

**User story:** As a maintainer, I want the computed/object `version=` replaced
with a valid PEP 440 string so the build metadata is accepted.

#### Acceptance criteria
1. WHEN `setup.py` (or `setup.cfg`) has `version=<expr>` where `<expr>` is not a
   string literal AND a quoted PEP 440 version literal exists elsewhere in that
   file THEN the rule SHALL rewrite the argument to `version="<that literal>"`.
2. WHEN the rule rewrites the file THEN it SHALL return that file's relative path.

### Requirement 3 — Fall back to the package's own `__version__`

**User story:** As a maintainer, I want the version resolved from the package's
source module when the setup file has no literal, so a valid number is still used.

#### Acceptance criteria
1. WHEN no quoted PEP 440 literal exists in `setup.py` / `setup.cfg` THEN the rule
   SHALL search the package's non-test `__init__.py` files for a
   `__version__ = "<pep440>"` declaration and use the first match.
2. The rule SHALL NOT read a version from any test file.

### Requirement 4 — Refuse when no valid version exists, and no-op on string versions

**User story:** As the policy owner, I want the rule to never invent a version and
to stay out of the way when the version is already a string.

#### Acceptance criteria
1. WHEN `version=` is already a string literal THEN the rule SHALL make no change
   (the failure has another cause).
2. WHEN no PEP 440 literal is found anywhere eligible THEN the rule SHALL make no
   change and SHALL NOT invent a version number.

### Requirement 5 — Never touch tests (migration policy)

#### Acceptance criteria
1. The rule SHALL skip test files when scanning for `__version__` and SHALL write
   only to `setup.py` / `setup.cfg` through `SourceTree.write`.
