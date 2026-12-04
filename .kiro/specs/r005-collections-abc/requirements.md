# Requirements — r005-collections-abc

**Rule ID:** `MR-2026-005-collections-abc`
**Spec path (as recorded in events):** `.kiro/specs/r005-collections-abc.md`

## Introduction

Python 3.10 removed the ABC aliases from the `collections` root (bpo-37324); they
are available only under `collections.abc`. Code using `collections.MutableMapping`
or `from collections import Mapping` fails on Python 3.13. This rule rewrites the
moved names to their `collections.abc` location in the package's own source,
never in tests, and only when it can do so unambiguously.

## Requirements

### Requirement 1 — Match only moved-ABC errors

#### Acceptance criteria
1. WHEN the error text is `module 'collections' has no attribute '<name>'` or
   `cannot import name '<name>' from 'collections'` THEN `matches()` SHALL return
   true.
2. WHEN the error is unrelated (e.g. `invalid mode: 'U'`) THEN `matches()` SHALL
   return false.

### Requirement 2 — Rewrite attribute uses of moved ABCs

**User story:** As a maintainer, I want `collections.<Moved>` rewritten to
`collections.abc.<Moved>` so the ABCs resolve on 3.10+.

#### Acceptance criteria
1. WHEN source uses `collections.<Moved>` for a name in the moved set THEN the
   rule SHALL rewrite it to `collections.abc.<Moved>`.
2. WHEN source already uses `collections.abc.<Moved>` THEN it SHALL be left
   unchanged (negative lookbehind).
3. WHEN a different module is referenced (e.g. `othercollections.MutableMapping`)
   THEN it SHALL be left unchanged (word boundary).

### Requirement 3 — Rewrite fully-moved import lines only

**User story:** As a maintainer, I want `from collections import <moved>` rewritten
only when every imported name moved, so mixed imports are never broken.

#### Acceptance criteria
1. WHEN a line is `from collections import <names>` AND every name is in the moved
   set THEN the rule SHALL rewrite it to `from collections.abc import <names>`.
2. WHEN a line imports a mix of moved and non-moved names (e.g. `Mapping, abc`)
   THEN the line SHALL be left unchanged.

### Requirement 4 — Narrow scope

#### Acceptance criteria
1. The rule SHALL rewrite no `collections.*` attribute outside the moved set.
2. WHEN a file's text is unchanged after both substitutions THEN the rule SHALL
   NOT report it as changed.

### Requirement 5 — Never touch tests (migration policy)

#### Acceptance criteria
1. WHEN iterating source files THEN the rule SHALL skip any path for which
   `SourceTree.is_test` is true, and SHALL write only through `SourceTree.write`.
