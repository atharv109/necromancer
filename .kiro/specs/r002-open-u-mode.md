# r002-open-u-mode

**Rule ID:** MR-2026-002-open-u-mode
**Error trigger:** `ValueError: invalid mode: 'U'` (and 'rU').
The universal-newline mode flag was removed in Python 3.11: 'r' is
equivalent.

## What it may do (source only, never tests)
- Inside an `open(...)` / `io.open(...)` / `codecs.open(...)` call on a single
  line, replace a `'U'` or `'rU'` mode literal with `'r'`.
- Only lines that actually contain an `open(` call are considered; a stray
  `'U'` string elsewhere must stay untouched.

## What it must not do
- Touch test files; change any non-open string literal; claim a change when
  no open() line was rewritten.
