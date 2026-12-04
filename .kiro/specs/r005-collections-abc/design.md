# Design — r005-collections-abc

## Overview

Single-file rule `engine/rules/r005-collections-abc.py` with the standard
interface.

| Symbol | Value |
|---|---|
| `RULE_ID` | `MR-2026-005-collections-abc` |
| `TITLE` | `ABCs moved off collections -> collections.abc` |
| `SPEC_PATH` | `.kiro/specs/r005-collections-abc.md` |

## Background

Python 3.10 removed the ABC aliases from the `collections` root (bpo-37324); they
now live only in `collections.abc`. Code using `collections.MutableMapping` (etc.)
raises `AttributeError`, and `from collections import Mapping` raises
`ImportError`.

## The moved set (`_MOVED`)

`Hashable, Sized, Callable, Iterable, Iterator, Reversible, Container,
ByteString, Mapping, MutableMapping, MutableSequence, MutableSet, Sequence, Set,
MappingView, KeysView, ItemsView, ValuesView`.

## Matching

`matches` searches for `module 'collections' has no attribute '<name>'` or
`cannot import name '<name>' from 'collections'`.

## Transformation (per non-test source `.py` containing `collections`)

1. **Attribute uses:** `attr_re` =
   `(?<!abc\.)\bcollections\.(<moved names>)\b` → `collections.abc.\1`. The
   negative lookbehind `(?<!abc\.)` leaves `collections.abc.X` untouched; the
   word boundary keeps `othercollections.X` untouched.
2. **Import lines:** `import_re` = `^from collections import ([A-Za-z_, ]+)$`
   (multiline). `fix_import_line` rewrites to `from collections.abc import …`
   **only when every** comma-separated name is in `_MOVED`; a line mixing moved
   and non-moved names (e.g. `Mapping, abc`) is left unchanged.
3. If the text changed, write back through `SourceTree.write`; record the path.

## Policy enforcement

Test files are skipped via `src_dir.is_test`; writes go through the guarded
`SourceTree.write`; the runner checksum-verifies tests before any verdict.

## Scope boundaries (as implemented)

- Only the exact moved names are rewritten; any other `collections.*` attribute
  is left alone.
- The import regex matches a single-line `from collections import a, b` form with
  names drawn from `[A-Za-z_, ]`. Parenthesized/multiline imports, trailing
  comments, and `as` aliases are not matched. See `tasks.md`.
