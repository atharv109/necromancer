# Design — r003-pep440-version

## Overview

Single-file rule `engine/rules/r003-pep440-version.py` with the standard
interface.

| Symbol | Value |
|---|---|
| `RULE_ID` | `MR-2026-003-pep440-version` |
| `TITLE` | `non-PEP440 setup version -> nearest plain PEP 440 version` |
| `SPEC_PATH` | `.kiro/specs/r003-pep440-version.md` |

## Matching

`matches` searches for `Invalid version`, `InvalidVersion`, or
`metadata-generation-failed`.

## Transformation

For each of `setup.py`, then `setup.cfg` (first that exists and applies):

1. Find the `version=` assignment with `version\s*=\s*([^,\n)]+)` and capture the
   right-hand value up to the next comma, newline, or `)`.
2. If the captured value's first character is a quote (`'` or `"`), treat it as a
   string literal already and skip (Requirement 4.1).
3. Collect candidate literals with `_VER_LIT` =
   `(['"])(\d+(?:\.\d+){1,3}(?:[._-]?[a-zA-Z0-9]+)*)\1` over the whole file.
4. If no in-file candidate exists, scan non-test `__init__.py` source files for
   `__version__\s*=\s*['"]([0-9](?:[0-9._+-]*[0-9])?)['"]` and take the first
   match (Requirement 3).
5. If still no candidate, make no change (Requirement 4.2).
6. Otherwise substitute `version="<best>"` (the first candidate) in place of the
   captured expression and write the file back; return `[setup_rel]`.

## Policy enforcement

The `__version__` scan skips `src_dir.is_test` paths; writes go through the
guarded `SourceTree.write`.

## Notes on the implementation (current behavior, unchanged by this spec)

- `_INITIALIZER_RE` is defined but unused.
- The `__version__` lookup is written as
  `im = _re.search if False else re.search(...)`; the `if False` branch is dead
  code and the live branch is a normal `re.search`.
- The `version=` capture regex stops at the first comma, so it assumes the
  `version=` argument contains no comma inside its expression.
- For `setup.cfg`, versions are typically written unquoted
  (`version = 1.2.3`); step 2 only skips when the value starts with a quote, and
  `_VER_LIT` only matches quoted literals, so an unquoted cfg version is neither
  recognized as "already valid" nor found as a candidate. See `tasks.md`.
