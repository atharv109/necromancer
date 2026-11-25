# r005-collections-abc

**Rule ID:** MR-2026-005-collections-abc
**Error trigger:** `module 'collections' has no attribute '<ABC>'` (PEP 594
removed the ABC aliases from `collections` root in Python 3.10).

## What it may do (source only, never tests)
- Rewrite `collections.<Moved>` -> `collections.abc.<Moved>` for the moved
  set: Hashable, Sized, Callable, Iterable, Iterator, Reversible, Container,
  ByteString, Mapping, MutableMapping, MutableSequence, MutableSet, Sequence,
  Set, MappingView, KeysView, ItemsView, ValuesView. `collections.abc.X`
  is left untouched (lookbehind).
- Rewrite `from collections import <names>` -> `from collections.abc import
  <names>` only when EVERY named import was moved.

## What it must not do
- Touch test files; rewrite any other `collections.*` attribute; rewrite
  import lines that mix moved and non-moved names.
