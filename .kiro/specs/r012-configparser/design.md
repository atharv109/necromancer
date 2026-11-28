# Design — r012-configparser

## Overview

A single-file migration rule in `engine/rules/r012-configparser.py`, loaded by
`engine/rules/__init__.py` (dashed filenames are imported via `importlib.util`)
and selected by the runner via `first_matching_rule`. It exposes the standard
rule interface: `RULE_ID`, `TITLE`, `SPEC_PATH`, `matches(error_text,
owner_file=None)`, and `apply(src_dir, ctx=None)`.

Python 3.12 removed two long-deprecated `configparser` aliases, and both remain
absent in Python 3.13:

- **`configparser.SafeConfigParser`** — an exact alias of
  `configparser.ConfigParser` since Python 3.2, removed in 3.12.
- **`RawConfigParser.readfp()`** — an exact alias of `read_file()`, removed in
  3.12.

A package whose non-test source (including `setup.py`) still uses either alias
fails on Python 3.13. `SafeConfigParser` surfaces as an `AttributeError` when
used as a qualified attribute (`module 'configparser' has no attribute
'SafeConfigParser'`) or as an `ImportError` when imported by name (`cannot
import name 'SafeConfigParser' from 'configparser'`); `readfp` surfaces as an
`AttributeError` on its receiver (`'ConfigParser' object has no attribute
'readfp'`). Because each removed name was an *exact* alias of its surviving
counterpart, rewriting each to its modern name is behavior-identical: the
meaning of the source is unchanged.

The rule rewrites ONLY the exact mapped alias forms recorded in `ALIAS_MAP`, and
only in the package's own non-test source files (including `setup.py`). The
supported, behavior-identical rewrites are exactly:

- **`configparser.SafeConfigParser`** (qualified attribute usage) →
  `configparser.ConfigParser` (Req 2).
- **`from configparser import SafeConfigParser`** →
  `from configparser import ConfigParser`, in all of its forms: the bare import,
  the aliased import (`... import SafeConfigParser as CP` →
  `... import ConfigParser as CP`, alias preserved), and `SafeConfigParser`
  within a multi-name import list (only that name is replaced; every other
  imported name and the list order are preserved) (Req 3).
- **`.readfp(`** (method call on any receiver) → `.read_file(` (Req 4).

This design addresses each requirement as follows: Req 1 is the error-text
matcher; Req 2–4 are the three `ALIAS_MAP` transforms; Req 5 is the exact-alias
rename guarantee enforced by narrow, anchored patterns; Req 6 and Req 7 are the
Refuse_Path (an unmapped form matches no pattern and is left byte-for-byte
unchanged); Req 8 is the policy enforcement through `SourceTree`; and Req 9 is
the file-aware matcher plus registry integration.

Everything outside the mapped alias forms goes to the Refuse_Path: the rule
makes no change and reports no file changed rather than guessing. An
already-correct `configparser.ConfigParser` or `read_file`, and any other
`configparser` usage the mapping does not cover, is left byte-for-byte unchanged
(Req 6). The rule refuses rather than half-fixes and never widens scope to force
a pass.

Register the rule by appending `"r012-configparser"` to `RULE_FILES` in
`engine/rules/__init__.py` (Req 9.5).

## Architecture

The rule is one leaf in the runner's error → rule → rerun loop.
`first_matching_rule` offers each error to the registered rules in `RULE_FILES`
order. When `matches` returns true, the runner calls `apply(src_dir, ctx)`, which
performs a bounded, data-driven rewrite over the package's own non-test source
files and returns the changed relative paths. All file access flows through the
`SourceTree` guard; the rule holds no state between invocations.

Unlike r009 (which edits only `setup.py`), r012 iterates every non-test source
file via `SourceTree.relpaths`, because a `SafeConfigParser`/`readfp` usage can
live in any module. Each file is read, the ordered `ALIAS_MAP` substitutions are
applied, and the file is written back through the guard only when its text
actually changed. Test paths are skipped so the frozen acceptance oracle is never
touched (Req 8).

The `SafeConfigParser`/`readfp` error can be owned by `setup.py` (build time) or
by package source (runtime), and in either case r012 is the correct owner — there
is no sibling rule splitting this error the way r009/r010 split `distutils`. The
file-aware matcher still uses the same shape as r009/r010 (`matches(error_text,
owner_file=None)`) for one reason: to decline a test-file owner so a
`SafeConfigParser`/`readfp` usage that appears only inside a frozen test never
selects r012 (Req 9.3). The runner computes the owning file (`owner_file_of`) and
passes it into the shared `first_matching_rule(error_text, owner_file=None)`,
which forwards it only to matchers whose signature accepts a second parameter
(`_matcher_accepts_owner`). This keeps the change additive and backward
compatible: the existing single-argument rules are untouched (Req 9.1).

```mermaid
flowchart TD
    E[error text + owner_file] --> F[first_matching_rule]
    F -->|RULE_FILES order| M["r012.matches(error_text, owner_file)"]
    M -->|not a SafeConfigParser/readfp error| X[return False]
    M -->|owner is a test file| X
    M -->|owner is non-test source, or owner unknown| T[return True]
    T --> A["r012.apply(src_dir)"]
    A --> I["for each non-test .py via SourceTree.relpaths"]
    I --> S["apply ALIAS_MAP substitutions"]
    S -->|text changed| W["SourceTree.write -> record relpath"]
    S -->|unchanged| U[leave byte-for-byte, report nothing]
```

## Components and Interfaces

The rule is a single module exposing the standard rule interface; the runner and
the `SourceTree` are its only collaborators.

| Symbol | Value / behavior |
|---|---|
| `RULE_ID` | `MR-2026-012-configparser` |
| `TITLE` | `configparser.SafeConfigParser / RawConfigParser.readfp removed in Python 3.12 -> ConfigParser / read_file` |
| `SPEC_PATH` | `.kiro/specs/r012-configparser/` |
| `matches(error_text, owner_file=None)` | true when the error text is a `SafeConfigParser` `AttributeError`/`ImportError` or a `readfp` `AttributeError` AND (the owner is non-test source, including `setup.py`, OR the owner is unknown — the documented fallback); false for a test-file owner or an unrelated error |
| `apply(src_dir, ctx)` | iterate non-test source files, apply the ordered `ALIAS_MAP` substitutions per file, write changed files through the guard, and return the list of changed relative paths |

## Matching

`matches` first decides whether the error text is one of the three
removed-alias errors, using narrow regexes that mirror r009's matcher style:

- a `SafeConfigParser` `AttributeError` such as `module 'configparser' has no
  attribute 'SafeConfigParser'` → candidate (Req 1.1);
- a `SafeConfigParser` `ImportError` such as `cannot import name
  'SafeConfigParser' from 'configparser'` → candidate (Req 1.2);
- a `readfp` `AttributeError` such as `'ConfigParser' object has no attribute
  'readfp'` → candidate (Req 1.3);
- any unrelated failure such as `invalid mode: 'U'` or `No module named 'imp'`,
  or any error with no `SafeConfigParser`/`readfp` signal → **false** (Req 1.4).

The matcher detects the alias name by word boundary so it is not fooled by a
longer identifier. It looks for the exact tokens `SafeConfigParser` and `readfp`
as whole words (for `readfp`, the `has no attribute 'readfp'` shape), so a name
that merely contains those letters is not claimed.

A candidate error is then gated on the **owning file** (Req 9). The runner passes
the owning file through the file-aware `matches(error_text, owner_file=None)`:

- `owner_file` is None → **true**, preserving the pre-split behavior as a
  documented fallback so nothing regresses when the owner cannot be determined
  (Req 9.4);
- the owner is a **test file** (`is_test_path` / `SourceTree.is_test` true) →
  **false**, so a `SafeConfigParser`/`readfp` usage that appears only inside a
  frozen test never selects r012 and the test stays untouched (Req 9.3);
- otherwise the owner is **non-test source**, including `setup.py` at the source
  root → **true**; r012 owns the rewrite (Req 9.2).

The owner path is normalized to forward slashes before the checks so the test
classification is platform-independent. The second `owner_file` parameter is
optional and additive: it only narrows the claim (declining a test-file owner)
and does not change `apply`. Matching is otherwise independent of *which* alias
failed and of which file holds it: `matches` only decides that this is a
removed-alias error r012 may own; `apply` then decides what it can actually
rewrite. A candidate error whose source form the `ALIAS_MAP` does not cover still
matches (the rule is selected) yet refuses to change anything, keeping the
"match, then let `apply` refuse" split consistent with the refuse policy
(Req 6).

## Transformation (the `ALIAS_MAP`, non-test source only)

`apply` edits every non-test source file in the tree:

1. Enumerate candidate files via `src_dir.relpaths(".py")`. For each relpath,
   skip it when `src_dir.is_test(rel)` is true (Req 8.1). `setup.py` at the
   source root is non-test build source and is included (Req 8.2).
2. `src_dir.read(rel)` the current text.
3. Apply the fixed, data-driven rewrites in `ALIAS_MAP` — one
   regex/replacement per mapped alias form — in order. Each pattern is narrow and
   whitespace-tolerant but matches only the exact alias shape it names:
   - **From-import, aliased / multi-name forms first.** The
     `from configparser import ... SafeConfigParser ...` patterns are applied
     before the bare qualified-attribute pattern, and within the from-import
     family the alias-preserving (`as X`) and multi-name-list patterns are
     ordered before the single-name form, mirroring how r009 orders its two-name
     `distutils.core` pattern before its single-name `setup` pattern. This
     prevents a bare pattern from mis-rewriting a longer form (Req 3.2, 3.3).
   - **`configparser.SafeConfigParser` → `configparser.ConfigParser`**
     (qualified attribute, whitespace-tolerant around the dot, word-boundary
     anchored so it never touches `configparser.SafeConfigParserFoo`) (Req 2.1,
     2.2).
   - **`.readfp(` → `.read_file(`** (method call on any receiver; the token
     `.readfp(` is matched with a word boundary before `readfp` so an identifier
     that merely ends in `readfp` such as `.myreadfp(` is never touched; the
     receiver expression and the call arguments are left byte-for-byte
     unchanged) (Req 4.1, 4.2).
4. **Bare-name call-site rewrite after an unaliased from-import (the key
   subtlety).** When a file contains `from configparser import SafeConfigParser`
   *unaliased*, the from-import rewrite binds the new name `ConfigParser`, which
   leaves any bare `SafeConfigParser(...)` call-site in that same file referring
   to a name that is now unbound. To keep the rewrite behavior-identical, in a
   file that imported the name **unaliased**, `apply` also rewrites bare
   `SafeConfigParser` name usages to `ConfigParser` in that file (word-boundary
   anchored, not preceded by a dot — so this never touches the qualified
   `configparser.SafeConfigParser` form, which rule row 2 already handles). When
   the file imported it **aliased** (`... as X`), the local name `X` is unchanged
   by the import rewrite and no call-site rewrite is needed or performed — the
   name `SafeConfigParser` does not appear as a free name in that file.

   The two worked examples:

   ```python
   # unaliased import -> bare call-site is also rewritten
   from configparser import SafeConfigParser
   cfg = SafeConfigParser()
   # becomes:
   from configparser import ConfigParser
   cfg = ConfigParser()
   ```

   ```python
   # aliased import -> local name X is unchanged; NO call-site rewrite
   from configparser import SafeConfigParser as CP
   cfg = CP()
   # becomes:
   from configparser import ConfigParser as CP
   cfg = CP()
   ```

   This bare-name call-site rewrite is applied **only** when the same file
   contains an unaliased `from configparser import SafeConfigParser` (so the name
   is genuinely unbound after the import rewrite). A bare `SafeConfigParser` in a
   file that did *not* import it unaliased from `configparser` (for example a file
   that only uses the qualified `configparser.SafeConfigParser`, or an unrelated
   identifier that happens to be spelled `SafeConfigParser`) is ambiguous and
   stays on the Refuse_Path — the rule does not rewrite a free name it cannot
   prove was the removed alias.
5. If the resulting text differs from the original, write it back through the
   guarded `src_dir.write(rel, new)` and record `rel` in the changed list
   (Req 5.2, 7.1). Otherwise the file is reported as unchanged — no write
   (Req 7.2).

`apply` accumulates and returns the list of changed relative paths — one entry
per file it rewrote, empty when nothing changed. The file-aware narrowing lives
entirely in `matches`; `apply` is unchanged by it.

## Data Models

### `ALIAS_MAP`

The `ALIAS_MAP` is the rule's single data model and single source of truth for
what it may rewrite: an ordered table of (Mapped_Form pattern →
modern-equivalent replacement) regex/replacement pairs. It is the analog of
r009's `IMPORT_MAP`.

| Order | Mapped_Form (pattern) | Modern equivalent (replacement) |
|---|---|---|
| 1 | `from configparser import ... SafeConfigParser ...` within a multi-name list | same list with `SafeConfigParser` → `ConfigParser`, every other name and the order preserved |
| 2 | `from configparser import SafeConfigParser as X` | `from configparser import ConfigParser as X` (alias `X` preserved) |
| 3 | `from configparser import SafeConfigParser` (bare) | `from configparser import ConfigParser` |
| 4 | `configparser.SafeConfigParser` (qualified attribute) | `configparser.ConfigParser` |
| 5 | `.readfp(` (method call on any receiver) | `.read_file(` |

A sixth, conditional transform — bare `SafeConfigParser` name → `ConfigParser` —
is applied per file only when that file matched row 3 (the unaliased from-import),
as described in step 4 above; it is not an unconditional table row because it is
sound only in a file that imported the name unaliased.

Ordering matters: the multi-name and aliased from-import forms (rows 1–2) are
listed and applied before the bare from-import form (row 3) so the bare pattern
can never mis-rewrite a longer import line; the from-import family (rows 1–3) is
applied before the qualified-attribute form (row 4) so the two never overlap;
and the bare-name call-site rewrite (step 4) is applied last, after the
from-import rewrite has established that the file imported the name unaliased.
Each pattern is word-boundary anchored and preserves the surrounding source; a
form absent from this table (and not the conditional bare-name case) is not
rewritten and falls through to the Refuse_Path.

## Policy enforcement

The rule reads and writes only via `SourceTree`. `SourceTree.write` raises on any
test path, and the runner checksum-verifies all test files before emitting a
verdict. `apply` additionally skips any `is_test` path while iterating, so a test
file is never even read for rewriting (Req 8.1). `setup.py` is non-test build
source, so the guarded `SourceTree.write` applies to it directly like any other
source file (Req 8.2).

The rule refuses rather than half-fixes (Req 6). The refusal is structural, not a
separate branch:

- A `configparser` usage **not in the `ALIAS_MAP`** — an already-correct
  `configparser.ConfigParser` or `read_file`, or any other `configparser` usage
  the table does not cover — simply matches no pattern, so the file's text is
  left byte-for-byte unchanged and it is reported as unchanged (Req 6.1, 6.2).
- No special-case branch is added that guesses at an unmapped form; an unmapped
  form matches no rewrite and falls through to the Refuse_Path (Req 6.3). Adding
  such a branch would be the half-fix the policy forbids.
- A bare free name `SafeConfigParser` in a file that did not import it unaliased
  from `configparser` is ambiguous and is left unchanged (see Transformation
  step 4).

## Error Handling

- **No matching alias in any file** — every non-test file matches no `ALIAS_MAP`
  pattern, so no write occurs and `apply` returns an empty changed list. The
  runner treats an empty result as "rule made no progress".
- **Unmapped `configparser` form** — a `configparser` usage not in the
  `ALIAS_MAP` matches no pattern; the file is left byte-for-byte unchanged and is
  not added to the changed list (Req 6.1, 6.2, 6.3).
- **Ambiguous bare name** — a bare `SafeConfigParser` free name in a file that
  did not import it unaliased is left unchanged rather than guessed at.
- **Guard refusal** — a write that targets a test path raises from
  `SourceTree.write`. This is not reachable in normal flow because `apply` skips
  `is_test` paths while iterating, but the guard remains the backstop.
- **Broken rule** — a rule that raised from `matches` would be caught by
  `first_matching_rule` rather than silently winning a verdict.

## Testing Strategy

PBT applies in a narrow, high-value way to this rule, so this design includes a
short Correctness Properties section below for the two universal properties that
hold (idempotence and the never-touch-tests invariant). The bulk of the rule,
however, is a small, data-driven string transformer whose behavior is enumerated
by the `ALIAS_MAP`: its core correctness is "for these specific known inputs,
produce these specific known rewrites", which is example-shaped rather than a
universal property over a large input space. This matches the sibling rule specs
(r001, r005, r006, r009), which are verified primarily by example.

Testing is therefore mostly example-based, in a new
`tests/rules/test_r012_configparser.py` that mirrors
`tests/rules/test_r009_distutils_setup.py` (the shared `tree(tmp_path, files)`
helper that writes `{relpath: text}` files and returns a `SourceTree`, and the
registry lookup `R012 = next(r for r in RULES if r.RULE_ID ==
"MR-2026-012-configparser")`):

- **Matching** — assert `matches` is true for the `SafeConfigParser`
  `AttributeError`, the `SafeConfigParser` `ImportError`, and the `readfp`
  `AttributeError`, and false for `invalid mode: 'U'` and `No module named
  'imp'` (Req 1).
- **File-aware gating** — assert `matches(error, owner_file="src/pkg.py")` is
  true (non-test source), `owner_file="setup.py"` is true (build source),
  `owner_file="tests/test_x.py"` is false (test file untouched), and that no
  `owner_file` preserves the claim as the documented fallback (Req 9.1–9.4).
  Also assert, via `first_matching_rule(error, owner)`, that a non-test owner
  selects r012 and a test-file owner does not select r012 (Req 9.5).
- **Qualified attribute rewrite** — `configparser.SafeConfigParser` →
  `configparser.ConfigParser`, with every other token on the line preserved, and
  a negative check that `configparser.SafeConfigParserFoo` is left unchanged
  (Req 2).
- **From-import rewrites** — the bare form, the aliased form
  (`... as CP` → `... as CP`, alias preserved), and the multi-name-list form
  (only `SafeConfigParser` replaced, other names and order preserved) (Req 3).
- **Bare-name call-site rewrite** — an unaliased
  `from configparser import SafeConfigParser` plus a bare `SafeConfigParser()`
  call-site: both the import and the call-site are rewritten to `ConfigParser`;
  and the aliased case `... as CP` with a `CP()` call-site: only the import name
  is rewritten and the `CP()` call-site is left unchanged (Transformation step 4).
- **readfp rewrite** — `.readfp(` → `.read_file(` on a non-trivial receiver, with
  the receiver and arguments preserved, and a negative check that `.myreadfp(` is
  left unchanged (Req 4).
- **Refuse_Path** — already-correct `configparser.ConfigParser` / `read_file`
  code, an unmapped `configparser` usage, and an ambiguous bare `SafeConfigParser`
  free name in a file that did not import it unaliased each yield an empty changed
  list and byte-identical files (Req 6).
- **Scope and policy** — unrelated lines are preserved, unchanged files are
  reported unchanged, test paths are skipped while sibling source is rewritten,
  a direct write to a test path raises `GuardViolation`, and `setup.py` is
  rewritten as build source (Req 7, Req 8).

**Property tests** (minimum 100 iterations each, using the project's existing
`hypothesis` dependency, tagged with the design property they implement):

- Property 1 (idempotence): generate source containing a random mix of mapped and
  unmapped `configparser` forms; assert applying the rule twice equals applying
  it once.
- Property 2 (tests never modified): generate a tree with random test files that
  contain mapped alias forms; assert `apply` never adds a test path to the changed
  list and leaves every test file byte-for-byte unchanged.

Each property test is tagged `# Feature: r012-configparser, Property N: <text>`
and references its design property below.

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid
executions of a system — essentially, a formal statement about what the system
should do. Properties serve as the bridge between human-readable specifications
and machine-verifiable correctness guarantees.*

The prework classified the acceptance criteria: Req 1 (matching), Req 2.1–4.1
(individual rewrites), Req 3 (from-import forms), Req 6 (refuse), and Req 9
(file-aware gating) are each EXAMPLE/EDGE_CASE shaped — they assert a specific
known input produces a specific known output, best covered by the example tests
above. Two universal properties hold across a large input space and are worth a
property test: idempotence over arbitrary source (Req 5, Req 7 — a rename to an
exact equivalent is stable under re-application), and the never-touch-tests
invariant (Req 8 — no generated test file is ever modified).

### Property 1: Rewriting is idempotent

*For any* source file text, applying the rule's `ALIAS_MAP` transforms twice
produces the same result as applying them once (the modern names
`ConfigParser` / `read_file` contain no further mapped alias, so a second pass
changes nothing).

**Validates: Requirements 5.1, 5.2, 7.2**

### Property 2: Test files are never modified

*For any* source tree, after `apply` runs, every file for which
`SourceTree.is_test` is true is byte-for-byte identical to its original content
and never appears in the returned changed list.

**Validates: Requirements 8.1**

## Registry integration

r012 plugs into the existing selection machinery without changing it:

- **Registration (Req 9.5).** Append `"r012-configparser"` to the `RULE_FILES`
  list in `engine/rules/__init__.py`. The registry loads each dashed filename via
  `importlib.util` into `RULES`, so the new rule is picked up with no other
  change.
- **Shared selection.** `first_matching_rule(error_text, owner_file=None)` offers
  each error to the rules in `RULE_FILES` order and returns the first whose
  `matches` is true. Because r012's `matches` takes a second parameter,
  `_matcher_accepts_owner` (which introspects the signature) forwards the owning
  file to it; the seven single-argument rules keep receiving only `error_text`.
  This is the same additive, backward-compatible integration point r009 and r010
  use, so r012 needs no change to `first_matching_rule` itself (Req 9.1).
- **No competition with other rules.** The `SafeConfigParser`/`readfp` errors are
  distinct from every other rule's error signal, so registry order does not
  create a conflict; the only owner-aware narrowing is declining a test-file
  owner (Req 9.3).

## Known behavioral edges (as implemented)

- **Only the exact mapped alias forms are rewritten.** Other `configparser`
  usages — a `RawConfigParser`/`ConfigParser` subclass defining its own `readfp`,
  a reassigned alias, or any form outside the `ALIAS_MAP` — are deliberately left
  to refuse rather than guess (Req 6).
- **`matches` returning true does not guarantee `apply` changes a file.** A
  removed-alias error still selects the rule, yet if the only occurrence is in a
  form the `ALIAS_MAP` does not cover (or an ambiguous bare name), `apply` finds
  nothing to rewrite and returns an empty changed list.
- **The bare-name call-site rewrite is conditional and local.** It fires only in a
  file that imported `SafeConfigParser` unaliased from `configparser`, keeping the
  rewrite behavior-identical; an aliased import leaves the local name untouched,
  and an unexplained free name stays on the Refuse_Path.
- **The file-aware matcher only declines test-file owners.** r012 owns the error
  for all non-test source (including `setup.py`); there is no sibling rule
  splitting this error. When the owner is unknown, r012 preserves the claim as a
  documented fallback so nothing regresses (Req 9.4).

These edges are recorded as gaps in `tasks.md`; this design documents current
intended behavior and does not widen scope to force a pass.
