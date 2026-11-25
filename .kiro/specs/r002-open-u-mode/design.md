# Design — r002-open-u-mode

## Overview

Single-file rule `engine/rules/r002-open-u-mode.py` implementing the standard
interface (`RULE_ID`, `TITLE`, `SPEC_PATH`, `matches`, `apply`).

| Symbol | Value |
|---|---|
| `RULE_ID` | `MR-2026-002-open-u-mode` |
| `TITLE` | `open(U) / open(rU) -> open(r)` |
| `SPEC_PATH` | `.kiro/specs/r002-open-u-mode.md` |

## Matching

`matches` searches the error text with
`invalid mode[: ]+['"]?U['"]?|invalid mode[: ]+['"]?rU`, covering both `'U'` and
`'rU'` phrasings of the `ValueError`.

## Transformation

Line-oriented, preserving line endings via `splitlines(keepends=True)`:

1. For each non-test source `.py` file, read its lines.
2. A line is a candidate only if it contains `open(`, `codecs.open(`, or
   `io.open(`.
3. On a candidate line, apply two regex substitutions:
   - `_U_RE` = `(['"])U\1` → `\1r\1` (a quoted `U` → quoted `r`)
   - `_RU_RE` = `(['"])rU\1` → `\1r\1`
4. If any line changed, join the lines and write the file back through
   `SourceTree.write`; record the path.

The backslash-1 backreference in the mode regexes is assembled from `BS = chr(92)`
to keep the literal readable.

## Policy enforcement

Test files are skipped via `src_dir.is_test`; all writes go through the guarded
`SourceTree.write`; the runner checksum-verifies tests before any verdict.

## Scope boundaries (as implemented)

- Only the mode literal inside an `open`-family call on a single line is touched.
- The candidate check is a substring test for `open(`, so a `reopen(` or
  `myopen(` call on the same line would also make the line a candidate; the
  regex still only rewrites a standalone quoted `U` / `rU` token, so unrelated
  strings on a genuine open line are the only exposure. See `tasks.md`.
