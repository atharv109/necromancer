# Design — r009-distutils-setup
## Overview
A single-file migration rule in `engine/rules/r009-distutils-setup.py`, loaded by
`engine/rules/__init__.py` (dashed filenames are imported via `importlib.util`)
and selected by the runner via `first_matching_rule`. It exposes the standard
rule interface: `RULE_ID`, `TITLE`, `SPEC_PATH`, `matches(error_text,
owner_file=None)`, and `apply(src_dir, ctx=None)`.
PEP 632 removed the `distutils` standard-library package in Python 3.12, and it
remains absent in Python 3.13. A package whose `setup.py` imports from
`distutils` fails at build time with `No module named 'distutils'`, or — when a
specific submodule is imported — with a submodule form such as
`No module named 'distutils.core'`. setuptools ships drop-in, behavior-identical
re-exports for the common `setup.py` entry points (`setup`, `Extension`), so a
package that fails only because `distutils` is gone can be revived by rewriting
those imports to their setuptools equivalents.
The rule rewrites ONLY the mapped `from distutils … import …` statements in the
package's own `setup.py` at the source root. The supported, behavior-identical
rewrites are exactly:
- **`from distutils.core import setup`** → `from setuptools import setup`
- **`from distutils.core import setup, Extension`** →
  `from setuptools import setup, Extension` (the imported-name list and its
  ordering are preserved exactly)
- **`from distutils.extension import Extension`** →
  `from setuptools import Extension`
These are source rewrites of `setup.py` because a `distutils` import failure
surfaces at build time: `setup.py` runs before any requirement is installed, so
a declared requirement cannot fix it — but setuptools is already present in every
modern build environment, so rewriting the package's own `setup.py` imports to
the setuptools re-exports — and nothing else — is the correct fix.
Everything outside the mapped `setup.py` import forms goes to the Refuse_Path:
the rule makes no change and reports no file changed rather than guessing. A
`distutils` import in any file other than `setup.py`, and any `setup.py` use of
`distutils` in a form the mapping does not cover (for example `import distutils`,
`from distutils import core`, `from distutils.command.build_ext import
build_ext`, or a `distutils.core.setup(...)` call-site usage), is left
byte-for-byte unchanged.
Register the rule by appending `"r009-distutils-setup"` to `RULE_FILES` in
`engine/rules/__init__.py`.
## Architecture
The rule is one leaf in the runner's error → rule → rerun loop.
`first_matching_rule` offers each error to the registered rules in `RULE_FILES`
order. When `matches` returns true, the runner calls `apply(src_dir, ctx)`, which
performs a bounded, data-driven rewrite over the package's own `setup.py` and
returns the changed relative paths. All file access flows through the
`SourceTree` guard; the rule holds no state between invocations.
Because a `No module named 'distutils'` error can be owned by `setup.py` (build
time) or by package source (runtime), selection is made **file-aware** so r009 and
r010 never compete on the same error. The runner computes the owning file
(`owner_file_of`) and passes it into `first_matching_rule(error_text,
owner_file=None)`, which forwards it only to matchers whose signature accepts a
second parameter. r009's `matches` uses the owner to claim the `distutils` error
only for `setup.py`; r010's claims it only for package source. The shared
selection change is owned by the r010 spec (it drives r010's test-branch
reachability); r009 depends on it and does not edit `engine/rules/__init__.py`
itself.
## Components and Interfaces
The rule is a single module exposing the standard rule interface; the runner and
the `SourceTree` are its only collaborators.
| Symbol | Value / behavior |
|---|---|
| `RULE_ID` | `MR-2026-009-distutils-setup` |
| `TITLE` | `distutils removed in Python 3.12 (PEP 632) -> setuptools equivalents in setup.py` |
| `SPEC_PATH` | `.kiro/specs/r009-distutils-setup/` |
| `matches(error_text, owner_file=None)` | parse the quoted module from `No module named '<mod>'`; true when `<mod>` is `distutils` or starts with `distutils.` AND (the owning file is `setup.py` at the source root, OR the owner is unknown — the documented fallback) |
| `apply(src_dir, ctx)` | rewrite mapped `distutils` imports in `setup.py`; returns the list of changed relative paths (`["setup.py"]` or empty) — unchanged by the split |
## Matching
`matches` captures the quoted module name out of the error text with a regex such
as `No module named '([^']+)'`, then tests the captured name against the
`distutils` package: a candidate `distutils` error when the name is exactly
`distutils` or starts with the prefix `distutils.`.
- `No module named 'distutils'` → candidate (Req 1.1).
- A submodule form such as `No module named 'distutils.core'` or
  `No module named 'distutils.extension'` → candidate (Req 1.2).
- An unrelated failure such as `invalid mode: 'U'`, or `No module named 'imp'`,
  or any error with no quoted `distutils` module → **false** (Req 1.3).
A candidate `distutils` error is then gated on the **owning file** so r009 and
r010 split it (Req 6). The runner passes the owning file through the file-aware
`matches(error_text, owner_file=None)`:
- owner is `setup.py` at the source root → **true**; r009 owns the build-time
  import it rewrites in place (Req 6.2).
- owner is package source (not `setup.py`) or a test file → **false**; r009
  declines so r010 adds `setuptools` to `install_requires` for the source case, or
  r010's test-dependency branch handles a test file (Req 6.3).
- owner is unknown (`owner_file` is None) → **true**, preserving today's behavior
  as a documented fallback so nothing regresses when the runner cannot determine
  the owner (Req 6.4).
Matching is otherwise independent of *which* submodule failed: `matches` only
decides that this is a missing-`distutils` build error owned by `setup.py` and
claims it, so the rule is selected. `apply` then decides what it can actually
rewrite — a submodule the `IMPORT_MAP` does not cover still matches (the rule is
selected) yet refuses to change anything. Prefix-matching on `distutils` (rather
than enumerating submodules in `matches`) keeps the matcher simple and keeps the
"match, then let `apply` refuse" split consistent with the refuse policy. The
second `owner_file` parameter is optional and additive: it only narrows the
`distutils` claim and does not change `apply`.
## Transformation (the `IMPORT_MAP`, `setup.py` only)
`apply` edits only the package's own `setup.py` at the source root:
1. Resolve `setup.py` via `src_dir.exists("setup.py")`. If it is absent, refuse:
   make no change and return an empty changed list (Req 3, Error Handling).
2. `src_dir.read("setup.py")` the current text.
3. Apply the fixed, data-driven import rewrites in `IMPORT_MAP` — one
   regex/replacement per mapped Distutils_Import_Form — each matched on its own
   line, whitespace-tolerant but narrow, preserving the imported-name list and
   its ordering exactly:
   - `from distutils.core import setup` → `from setuptools import setup`
     (Req 2.1).
   - `from distutils.core import setup, Extension` →
     `from setuptools import setup, Extension`, preserving the name list and
     order (Req 2.2).
   - `from distutils.extension import Extension` →
     `from setuptools import Extension` (Req 2.3).
   The patterns are line-anchored (`^…$` with `re.M`) and tolerate surrounding
   whitespace, but only these exact imported-name shapes match: a trailing alias
   (`as ...`), an extra imported name, or a reordered/extra-whitespace name list
   beyond what the pattern allows does not match and falls through to the refuse
   path (Req 3.2). The two-name `distutils.core` form must be handled so the
   single-name `setup` pattern does not mis-rewrite it: the longer, more-specific
   `setup, Extension` form is applied before the bare `setup` form (or its name
   list is anchored so the bare pattern cannot match a two-name line). This
   mirrors how r006 orders its `quote=True` pattern before its no-quote pattern.
4. If the resulting text differs from the original, write it back through the
   guarded `src_dir.write("setup.py", new)` and record `"setup.py"` in the
   changed list (Req 2.4). Otherwise report `setup.py` as unchanged (Req 4.2).
5. The rule never iterates or rewrites any file other than `setup.py`. It still
   honors the migration policy: it skips any `is_test` path and writes only
   through `SourceTree.write` (Req 5).
`apply` returns the list of changed relative paths — `["setup.py"]` when a
mapped import was rewritten, empty when nothing changed. The file-aware split is
entirely in `matches`; `apply` is unchanged by it.
## Data Models
### `IMPORT_MAP`
The `IMPORT_MAP` is the rule's single data model and single source of truth for
what it may rewrite: an ordered table of
(Distutils_Import_Form → Setuptools_Equivalent) regex/replacement pairs. It is
the analog of r006's `Mapping_Table`.
| Order | Distutils_Import_Form (pattern) | Setuptools_Equivalent (replacement) |
|---|---|---|
| 1 | `from distutils.core import setup, Extension` | `from setuptools import setup, Extension` |
| 2 | `from distutils.core import setup` | `from setuptools import setup` |
| 3 | `from distutils.extension import Extension` | `from setuptools import Extension` |
Ordering matters: the two-name `distutils.core` form (row 1) is listed and
applied before the single-name form (row 2) so the single-name pattern cannot
mis-rewrite a two-name line. Each pattern is line-anchored and preserves the
imported-name list and order; a form absent from this table is not rewritten and
falls through to the Refuse_Path.
## Policy enforcement
The rule reads and writes only via `SourceTree`. `SourceTree.write` raises on any
test path, and the runner checksum-verifies all test files before emitting a
verdict. `setup.py` is non-test build source, so the guarded `SourceTree.write`
applies to it directly (Req 5.2); the rule additionally skips `is_test` paths and
never iterates any file other than `setup.py` (Req 5.1).
The rule refuses rather than half-fixes (Req 3). The refusal is structural, not a
separate branch:
- A `distutils` import or usage in **any file other than `setup.py`** is never
  iterated — the rule only ever touches `setup.py` — so that file is left
  byte-for-byte unchanged and no change is reported (Req 3.1). With the file-aware
  matcher, r009 no longer even claims such an error (the owner is not `setup.py`),
  so r010 handles it; the structural refusal remains the backstop.
- A `setup.py` `distutils` form **not in the `IMPORT_MAP`** simply does not match
  any pattern, so `setup.py` is left byte-for-byte unchanged with an empty changed
  list (Req 3.2, Req 3.3). Enumerated refuse cases from Req 3: `import distutils`,
  `from distutils import core`, `from distutils.command.build_ext import
  build_ext`, and a `distutils.core.setup(...)` call-site usage.
## Error Handling
- **Missing `setup.py`** — the refuse path: `src_dir.exists("setup.py")` is
  false, so no read or write occurs and `apply` returns an empty changed list.
  The runner treats an empty result as "rule made no progress".
- **Unmapped import form** — a `distutils` form not in the `IMPORT_MAP` matches no
  pattern; `setup.py` is left byte-for-byte unchanged and `apply` returns empty
  (Req 3.2, Req 3.3).
- **Guard refusal** — a write that targets a test path raises from
  `SourceTree.write`. This is not reachable here because the rule writes only
  `setup.py` (non-test build source), but the guard remains the backstop.
- **Broken rule** — a rule that raised from `matches` would be caught by
  `first_matching_rule` rather than silently winning a verdict.
## Testing Strategy
PBT does not apply to this rule, so there is no Correctness Properties section.
The rule is a small, data-driven string transformer whose behavior is enumerated
by the `IMPORT_MAP`; its correctness is "for these specific known inputs, produce
these specific known rewrites", which is example-shaped rather than a universal
property over a large input space. This matches the sibling rule specs (r001,
r005, r006), which are verified the same way.
Testing is therefore example-based, mirroring `tests/test_rules.py`:
- **Matching** — assert `matches` is true for `No module named 'distutils'`,
  `No module named 'distutils.core'`, and `No module named 'distutils.extension'`,
  and false for `No module named 'imp'` and `invalid mode: 'U'` (Req 1).
- **File-aware split** — assert `matches("No module named 'distutils'",
  owner_file="setup.py")` is true (r009's side), `owner_file="src/pkg.py"` is false
  (r010's side), `owner_file="tests/test_x.py"` is false (test file → r010's
  test-dependency branch), and that no `owner_file` preserves the pre-split claim
  (the documented fallback) (Req 6).
- **Import rewrites** — assert each of the three mapped forms produces its exact
  setuptools line: `from distutils.core import setup` →
  `from setuptools import setup`; `from distutils.core import setup, Extension` →
  `from setuptools import setup, Extension` with the name order preserved; and
  `from distutils.extension import Extension` → `from setuptools import Extension`.
  Assert only `setup.py` is changed (Req 2).
- **Refusal** — assert `import distutils`, `from distutils import core`, a
  `distutils.core.setup(...)` call-site usage, and a `distutils` import in a
  non-`setup.py` file each yield an empty changed list and byte-identical files
  (Req 3).
- **Scope and policy** — assert unrelated `setup.py` lines are preserved,
  unchanged files are reported unchanged, test paths are skipped, and all writes
  go through `SourceTree.write` (Req 4, Req 5).
- **End-to-end anchor** — the **money** example package, whose `setup.py` imports
  from `distutils`, is revived by this rule (the `setup.py` side of the split),
  with `money`'s `src/money/money.py` `distutils` import handled by r010; `money`'s
  own frozen test suite is left untouched as the acceptance oracle.
## Known behavioral edges (as implemented)
- **Only the three exact imported-name shapes are rewritten.** Other `distutils`
  entry points — commands, `build_ext` subclassing, other submodules, aliased
  imports, or longer name lists — are deliberately left to refuse rather than
  guess (Req 3.2).
- **`matches` returning true does not guarantee `apply` changes a file.** A
  missing-submodule error (e.g. `distutils.command`) still matches so the rule is
  selected, yet `apply` finds no mapped import form and refuses, leaving the
  changed list empty.
- **Only `setup.py` at the source root is edited.** A `distutils` import anywhere
  else in the package is out of scope by design; the rule never iterates or
  rewrites any other file (Req 3.1).
- **The `distutils` claim is split with r010 via the file-aware matcher.** r009
  claims the error only when the owning file is `setup.py`; r010 claims it when the
  owner is package source (adding `setuptools` to `install_requires`), and a
  test-file owner goes to r010's test-dependency branch. The split is enforced in
  BOTH matchers through `matches(error_text, owner_file=None)` so registry order is
  irrelevant (Req 6). When the owner is unknown, r009 preserves the pre-split claim
  as a documented fallback so nothing regresses (Req 6.4). The shared
  `first_matching_rule`/runner change is owned by the r010 spec; r009 depends on it
  and does not edit `engine/rules/__init__.py` itself, and `apply` is unchanged by
  the split.
These edges are recorded as gaps in `tasks.md`; this design documents current
intended behavior and does not widen scope to force a pass.
