# Design — r006-pep594-modules

## Overview

A single-file migration rule in `engine/rules/r006-pep594-modules.py`, loaded by
`engine/rules/__init__.py` (dashed filenames are imported via `importlib.util`)
and selected by the runner via `first_matching_rule`. It exposes the standard
rule interface: `RULE_ID`, `TITLE`, `SPEC_PATH`, `matches(error_text)`, and
`apply(src_dir, ctx=None)`.

The rule covers the "dead battery" standard-library modules removed in Python
3.13 by PEP 594 (`cgi`, `cgitb`, `imghdr`, `pipes`, `telnetlib`, `uu`, `xdrlib`,
`sndhdr`, `sunau`, `nntplib`, `mailcap`, `crypt`, `audioop`, `chunk`, `spwd`,
`nis`, `msilib`, `ossaudiodev`). The `imp` removal is owned by r001 and is
deliberately excluded here. For each covered module a data-driven mapping table
records either a behavior-identical stdlib replacement or a maintained PyPI
backport; the rule acts only when the table tells it how, and refuses otherwise.

The `cgi.escape` stdlib replacement is a source rewrite, not a backport, and
covers two source forms:

- **Call-site form** (`import cgi` + `cgi.escape(...)`): the call is rewritten in
  place to `html.escape(...)` with the `quote` argument preserved, adding
  `import html` when the source lacks it.
- **Import form** (`from cgi import escape`): the import line is replaced by the
  Escape_Shim — a module-level `from html import escape as _html_escape` import
  plus `def escape(s, quote=False): return _html_escape(s, quote=quote)` — which
  keeps the `escape` name bound and reproduces `cgi.escape`'s `quote=False`
  default.

Both are source rewrites because a `cgi` import failure surfaces at build time:
setup.py frequently imports the package while installing it, and the import must
resolve before `install_requires` is applied — so a declared requirement cannot
fix it, but rewriting the package's own source can.

Register the rule by appending `"r006-pep594-modules"` to `RULE_FILES` in
`engine/rules/__init__.py`.

## Architecture

The rule is one leaf in the runner's error → rule → rerun loop. `first_matching_rule`
offers each error to the registered rules in `RULE_FILES` order; r001 is consulted
before r006, so the `imp` removal never reaches this rule. When `matches` returns
true, the runner calls `apply(src_dir, ctx)`, which performs a bounded,
data-driven rewrite over the package's own `.py` files and build metadata and
returns the changed relative paths. All file access flows through the `SourceTree`
guard; the rule holds no state between invocations.

## Components and Interfaces

The rule is a single module exposing the standard rule interface; the runner and
the `SourceTree` are its only collaborators.

| Symbol | Value / behavior |
|---|---|
| `RULE_ID` | `MR-2026-006-pep594-modules` |
| `TITLE` | `PEP 594 removed stdlib modules -> stdlib replacement or backport requirement` |
| `SPEC_PATH` | `.kiro/specs/r006-pep594-modules/` |
| `matches(error_text)` | parse the quoted module from `No module named '<mod>'`; true only when `<mod>` is in `PEP594_MODULES` |
| `apply(src_dir, ctx)` | returns the list of changed relative paths |

## Matching

`matches` captures the quoted module name out of the error text with a regex such
as `No module named '([^']+)'`, then membership-tests the captured name against
the `PEP594_MODULES` set.

- A captured name in `PEP594_MODULES` (e.g. `cgi`, `imghdr`) → **true** (Req 1.1).
- `imp` is not in `PEP594_MODULES`, so an `imp` error → **false**, leaving that
  removal to r001 and avoiding any competition (Req 1.2).
- Any error with no quoted module in the set, or an unrelated failure such as
  `invalid mode: 'U'`, → **false** (Req 1.3).

Set-membership (rather than a loose substring search) keeps the rule from firing
on modules it has no mapping for and keeps ordering with r001 unambiguous.

## Transformation (per source `.py`, skipping test files)

`apply` iterates `src_dir.relpaths(".py")`. For each relative path:

1. Skip the path when `src_dir.is_test(rel)` is true (Req 6.1).
2. `src_dir.read(rel)` the current text.
3. If the text does not reference the detected removed module, leave it unchanged
   and move on (Req 5.1).
4. Look up the module (and the specific API, where the table keys on it) in the
   `Mapping_Table`:
   - **Stdlib replacement entry** — replace the mapped API with its
     `Stdlib_Replacement` (Req 2.1). The worked `cgi.escape` entry covers two
     source forms, applied independently per file:
     - *Call-site form:* `cgi.escape(s)` with no `quote` argument →
       `html.escape(s, quote=False)` (Req 2.2); `cgi.escape(s, quote=True)` →
       `html.escape(s, quote=True)` (Req 2.3). When this rewrite fires and the
       source lacks `import html`, add it (Req 2.4).
     - *Import form:* a `from cgi import escape` line is replaced by the
       Escape_Shim (Req 2.5) — the import `from html import escape as
       _html_escape` and the wrapper
       `def escape(s, quote=False): return _html_escape(s, quote=quote)`. The shim
       defaults `quote` to `False` to match `cgi.escape`, forwards the caller's
       `quote` through to `_html_escape`, and leaves the `escape` name bound at
       module scope so existing `escape(...)` call sites resolve unchanged
       (Req 2.6). The `from cgi import escape` line is replaced rather than left
       in place, so nothing still imports from `cgi`.

     A file may use either form; both are recognized, and a file is rewritten if
     either applies.

     *Dead `import cgi` removal* (Req 2.7/2.8): after the call-site rewrite, if a
     bare `import cgi` statement is present and the `cgi` name no longer appears
     anywhere in the file once that import line is removed (no surviving
     `cgi.<attr>` access, no bare `cgi` reference), the `import cgi` line is
     removed. The check is: drop the import line, then test the remaining text
     with a word-bounded `\bcgi\b` — if it does not match, the import was dead and
     stays removed; if it matches, the module is still used, the import is kept,
     and the module falls to the backport path. This covers both a file whose only
     `cgi.<attr>` use was `cgi.escape(...)` (now rewritten to `html.escape`) and a
     file that imports `cgi` but never references it (a dead import, e.g. htmlmin
     `main.py` line 28). Only the bare single-module `import cgi` form is removed;
     an aliased (`import cgi as c`) or multi-module import is left for the refuse
     path.
   - **Backport entry** — do not touch this source module; the change happens in
     build metadata only (see "Backport path" below, Req 3.4). Because the dead
     `import cgi` removal above runs first and writes the source file, the backport
     path's "does the package still import this module?" check sees no `import
     cgi`/`from cgi` and correctly adds no backport for a file whose cgi use was
     entirely `cgi.escape`.
5. If the resulting text differs from the original, write it back through the
   guarded `src_dir.write(rel, content)` and record `rel` in the changed list;
   otherwise report the file as unchanged (Req 5.2).

`apply` returns the list of changed relative paths (empty when nothing changed).

### Backport path (metadata-only, Req 3)

When the `Mapping_Table` entry is a `Backport_Requirement` rather than a
`Stdlib_Replacement`, the rule changes only `Build_Metadata` and leaves every
source module untouched:

1. Locate the metadata file among `setup.py`, `setup.cfg`, and `pyproject.toml`
   via `src_dir.exists(rel)`.
2. Read it, and if the `Backport_Requirement` is already in the install
   requirements, leave the file unchanged (no-op, Req 3.5).
3. Otherwise add the `Backport_Requirement` to the install-requirements list and
   write the file back through `src_dir.write` (Req 3.1). Metadata is treated as
   non-test source, so the same guarded write path applies (Req 6.2).
4. Record the metadata relpath in the changed list; leave all source modules
   unchanged (Req 3.4).

Worked cases: `cgi` → add `legacy-cgi` (Req 3.2); `imghdr` → add
`standard-imghdr` (Req 3.3).

## Data Models

### `PEP594_MODULES`

A frozen set of the module names this rule covers: `cgi`, `cgitb`, `imghdr`,
`pipes`, `telnetlib`, `uu`, `xdrlib`, `sndhdr`, `sunau`, `nntplib`, `mailcap`,
`crypt`, `audioop`, `chunk`, `spwd`, `nis`, `msilib`, `ossaudiodev`. `imp` is
deliberately absent. `matches` membership-tests the captured module name against
this set.

### `Mapping_Table`

The mapping table described below is the rule's second data model: a table keyed
by removed module (and, where relevant, the specific API) whose values are tagged
as either a `Stdlib_Replacement` or a `Backport_Requirement`.

## Mapping table (`Mapping_Table`)

The mapping table is the single source of truth for what this rule may do. It is
keyed by removed module — and, where a replacement targets a specific call, by
the specific API — and each entry records **either** a `Stdlib_Replacement`
**or** a `Backport_Requirement`, never both. A module with no entry, or an entry
that records neither, means the rule refuses to act (see "Policy enforcement").

Concrete shape (worked examples):

| Key | Kind | Replacement / requirement | Import added | Notes |
|---|---|---|---|---|
| `cgi.escape` (call-site: `import cgi` + `cgi.escape(...)`) | `Stdlib_Replacement` | `html.escape(..., quote=...)` | `import html` when absent | in-place call rewrite; `quote=False` default, `quote=True` preserved (Req 2.2/2.3/2.4) |
| `cgi.escape` (import: `from cgi import escape`) | `Stdlib_Replacement` | Escape_Shim (`from html import escape as _html_escape` + `def escape(s, quote=False): return _html_escape(s, quote=quote)`) | `from html import escape as _html_escape` | replaces the `from cgi import escape` line; `quote=False` default matches `cgi.escape`; `escape` name kept bound (Req 2.5/2.6) |
| `cgi` (module) | `Backport_Requirement` | `legacy-cgi` | — | metadata-only (Req 3.2) |
| `imghdr` | `Backport_Requirement` | `standard-imghdr` | — | metadata-only (Req 3.3) |

Entries for the remaining `PEP594_MODULES` members are added to this table as
their stdlib replacement or maintained backport is pinned down; until an entry
exists, the module falls through to the refuse path.

## Policy enforcement

The rule reads and writes only via `SourceTree`. `SourceTree.write` raises on any
test path, and the runner checksum-verifies all test files before emitting a
verdict. The rule additionally calls `src_dir.is_test` to skip tests while
iterating source files (Req 6.1). `Build_Metadata` files are treated as non-test
source and edited through the same guarded `SourceTree.write` (Req 6.2).

The rule refuses rather than half-fixes (Req 4):

- A detected `PEP594_MODULES` member with neither a `Stdlib_Replacement` nor a
  `Backport_Requirement` in the `Mapping_Table` → no change, empty changed-files
  list (Req 4.1).
- Any case the rule cannot apply unambiguously → no change, empty changed-files
  list (Req 4.2).

## Error Handling

- **Unknown or unmapped module** — the refuse path: no write, empty changed-files
  list (Req 4.1). The runner treats an empty result as "rule made no progress".
- **Ambiguous application** — any call shape or metadata format the rule cannot
  amend unambiguously is left untouched; `apply` returns without recording it
  (Req 4.2).
- **Guard refusal** — a write that targets a test path raises from
  `SourceTree.write`; the rule avoids this by skipping `is_test` paths, and a
  broken rule that raised would be caught by `first_matching_rule` rather than
  silently winning a verdict.

## Testing Strategy

PBT does not apply to this rule, so there is no Correctness Properties section.
The rule is a small, data-driven string transformer whose behavior is enumerated
by the `Mapping_Table`; its correctness is "for these specific known inputs,
produce these specific known rewrites", which is example-shaped rather than a
universal property over a large input space. This matches the sibling rule specs
(r001, r005), which are verified the same way.

Testing is therefore example-based, mirroring `tests/test_rules.py`:

- **Matching** — assert `matches` is true for each `PEP594_MODULES` error, false
  for `imp`, and false for an unrelated error such as `invalid mode: 'U'`
  (Req 1).
- **Stdlib rewrite (call-site form)** — assert `cgi.escape(s)` →
  `html.escape(s, quote=False)` and `cgi.escape(s, quote=True)` →
  `html.escape(s, quote=True)`, and that `import html` is added when absent
  (Req 2.1-2.4).
- **Stdlib rewrite (import form)** — assert `from cgi import escape` is replaced by
  the Escape_Shim (the `from html import escape as _html_escape` import and the
  `def escape(s, quote=False): return _html_escape(s, quote=quote)` wrapper), that
  the `from cgi` import no longer appears, that the `escape` name stays bound, and
  that the shim defaults `quote` to `False` and forwards a passed `quote` value
  (Req 2.5-2.6).
- **Backport metadata** — assert `cgi` adds `legacy-cgi` and `imghdr` adds
  `standard-imghdr` to build metadata, source is untouched, and a second run is a
  no-op (Req 3).
- **Refusal** — assert an unmapped module and an ambiguous case both return an
  empty changed-files list (Req 4).
- **Scope and policy** — assert unrelated code is preserved, unchanged files are
  reported unchanged, test paths are skipped, and all writes go through
  `SourceTree.write` (Req 5, Req 6).

## Known behavioral edges (as implemented)

- **Per-format metadata editing is not fully pinned down.** The exact mechanism
  for inserting a `Backport_Requirement` differs across `setup.py` (a Python
  `install_requires=[...]` literal), `setup.cfg` (an `[options] install_requires`
  INI list), and `pyproject.toml` (`[project].dependencies` or a build-backend
  table). The design fixes the behavior (add the requirement if absent, no-op if
  present, metadata-only) but leaves the concrete per-format editor as an open
  item; a format the editor cannot amend unambiguously falls under the refuse
  path (Req 4.2).
- **Mapping-table coverage is intentionally partial.** Only modules/APIs with an
  entry are acted on; every other `PEP594_MODULES` member matches (so the rule is
  selected) yet refuses to change anything until its entry is added. `matches`
  returning true does not guarantee `apply` will change a file.
- **Stdlib rewrites target the mapped APIs only.** The worked `cgi.escape` entry
  covers two forms: the call-site form (`import cgi` + `cgi.escape(s)` /
  `cgi.escape(s, quote=True)`) and the import form (`from cgi import escape`,
  replaced by the Escape_Shim). Call shapes beyond these (e.g. `quote` passed
  positionally or via a variable, or `escape` aliased on import) are not covered
  and should refuse rather than guess.

These edges are recorded as gaps in `tasks.md`; this design documents current
intended behavior and does not widen scope to force a pass.
