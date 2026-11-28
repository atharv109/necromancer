# Design — r011-pkg-resources

## Overview

A single-file migration rule in `engine/rules/r011-pkg-resources.py`, loaded by
`engine/rules/__init__.py` (dashed filenames are imported via `importlib.util`)
and selected by the runner via `first_matching_rule`. It exposes the standard
rule interface: `RULE_ID`, `TITLE`, `SPEC_PATH`,
`matches(error_text, owner_file=None)`, and `apply(src_dir, ctx=None)`.

Recent setuptools releases removed the bundled `pkg_resources` module. On
Python 3.13 with a modern setuptools, a package that imports `pkg_resources`
fails at import or collection time with
`ModuleNotFoundError: No module named 'pkg_resources'`. The package worked on the
author's machine because an older setuptools still shipped `pkg_resources`; the
dependency on that bundled module was never written down, so a clean Python 3.13
environment surfaces the absence.

Like r009 and r010, r011 is file-aware: `matches(error_text, owner_file=None)`. It
claims the error ONLY when the owning file is package SOURCE (non-test). A
`pkg_resources` import that lives only in a test file is out of r011's
source-rewrite scope — the migration policy forbids editing a package's tests —
so r011 makes no change there and leaves the test file byte-for-byte unchanged,
using the same test-path check r010 uses (`SourceTree.is_test` /
`engine.guard.is_test_path`) (Req 1, Req 5, Req 9).

Once r011 owns a package-source `pkg_resources` error, it analyzes how the
triggering source file uses `pkg_resources` and chooses exactly ONE of two
outcomes for that file (Req 8.3):

- **Tier 1 — rewrite to stdlib equivalents (preferred).** When EVERY
  `pkg_resources` use in the file is a member of the known, safely-rewritable set,
  the rule rewrites each use to its standard-library equivalent with identical
  runtime results, adds only the stdlib imports those rewrites require
  (`importlib.metadata`, `importlib.resources`), and removes the now-unused
  `pkg_resources` import (Req 2, Req 3).
- **Tier 2 — pin a setuptools that still ships pkg_resources (fallback).** When
  the file uses ANYTHING from `pkg_resources` outside the Tier-1 set — any other
  attribute, class, or function — the rule does NOT hand-rewrite that unknown use.
  Instead it adds the setuptools version specifier `setuptools<82` to
  `install_requires` in the package's build metadata (`setup.py`, `setup.cfg`, or
  `pyproject.toml`), reusing the narrow, static, dedupe-aware `install_requires`
  editing r010 already implements (Req 4).

Everything outside the two tiers goes to the **Refuse_Path**: when the file's
`pkg_resources` use cannot be classified, or when the Tier-2 fallback is required
but there is no editable build metadata and no `setup(...)` call to add one to,
the rule makes no change and reports no change rather than guessing (Req 6). It
reads metadata and source STATICALLY and never executes package code to decide
what to change (Req 7).

Register the rule by appending `"r011-pkg-resources"` to `RULE_FILES` in
`engine/rules/__init__.py`.

## Architecture

The rule is one leaf in the runner's error → rule → rerun loop.
`first_matching_rule` offers each error to the registered rules in `RULE_FILES`
order. When `matches` returns true, the runner calls `apply(src_dir, ctx)`, which
reads the owning source file through the `SourceTree` guard, classifies its
`pkg_resources` use as entirely Tier 1, as Tier 2, or as unclassifiable, and
performs exactly one of a per-file source rewrite (Tier 1), a build-metadata pin
(Tier 2), or nothing (Refuse). It returns the changed relative paths. The rule
holds no state between invocations; its only data is the static
`TIER1_REWRITES` table (and the single `setuptools<82` pin string).

Two collaborators carry the work:

- The **`SourceTree`** guard is the only channel for reading and writing package
  files. `SourceTree.write` raises on any test path, and the runner
  checksum-verifies every test file before a verdict, so the never-touch-tests
  policy holds structurally (Req 9).
- The **shared file-aware selection** owned by the r010 spec
  (`first_matching_rule(error_text, owner_file=None)` passing the owning file to
  matchers whose signature accepts it, and the runner setting `ctx["owner_file"]`
  / `ctx["first_error"]`) is what lets r011 see the owner and claim source-only.
  r011 **reuses** this mechanism and does NOT edit `engine/rules/__init__.py`
  independently (Req 5.5).

### Dependency on the r010-owned shared mechanism

r010 already made selection file-aware: `first_matching_rule` introspects each
rule's `matches` with `inspect.signature` and passes `owner_file` only to
two-parameter matchers, leaving the single-parameter rules untouched (see
`engine/rules/__init__.py`). The runner computes the owning file with
`owner_file_of` and carries it in `ctx["owner_file"]`, plus the first error text
in `ctx["first_error"]`. r011 is a third two-parameter matcher that slots into
this same path with no new plumbing: adding `"r011-pkg-resources"` to
`RULE_FILES` is the only registry change. This is a one-directional dependency on
the r010 spec; r011 neither redesigns nor re-owns the selection change.

## Components and Interfaces

The rule is a single module exposing the standard rule interface; the runner and
the `SourceTree` are its only collaborators.

| Symbol | Value / behavior |
|---|---|
| `RULE_ID` | `MR-2026-011-pkg-resources` |
| `TITLE` | `pkg_resources removed from setuptools -> stdlib rewrite (Tier 1) or setuptools<82 pin (Tier 2)` |
| `SPEC_PATH` | `.kiro/specs/r011-pkg-resources/` |
| `matches(error_text, owner_file=None)` | parse the quoted module from `No module named '<mod>'`; reduce to its top-level segment; true only when that segment is `pkg_resources` AND the owner is package source (non-test), with `owner_file=None` preserved as a claiming fallback |
| `apply(src_dir, ctx)` | read the owning source file; classify its `pkg_resources` use; apply exactly one of Tier 1 (source rewrite), Tier 2 (metadata pin), or Refuse (nothing); return the changed relative paths (empty when nothing changed) |

The runner passes `ctx` as a dict carrying `pristine_texts`, `sdist_root`,
`work`, `cname`, `first_error`, and `owner_file` (see `engine/runner.py`). r011
consumes `first_error` (only to confirm the `pkg_resources` module name) and
`owner_file` (the file to analyze and classify).

## Matching

`matches` captures the quoted module name out of the error text with a narrow
regex — the same `_NO_MODULE_RE = re.compile(r"No module named '([^']+)'")` shape
r009 and r010 use — then reduces the captured name to its **top-level segment**
(the first dotted component) and tests that segment for equality with
`pkg_resources`:

- `No module named 'pkg_resources'` with a **package-source** owner → **true**
  (Req 1.1).
- `No module named 'pkg_resources.extern'` → top-level `pkg_resources`; the
  submodule tail is discarded before the check, so with a source owner → **true**
  (Req 1.4).
- `No module named 'pkg_resources'` with a **test-file** owner (`is_test_path`
  true) → **false**; the test file is left unedited (Req 1.2, Req 5.3).
- An unrelated failure such as `invalid mode: 'U'`, or `No module named 'numpy'`,
  or any text whose quoted top-level is not `pkg_resources` → **false** (Req 1.3).

The **file-aware gate** mirrors r010's `distutils` handling exactly:

```
owner_file is None        -> claim  (documented fallback, Req 5.4)
is_test_path(owner)       -> decline (Req 1.2, 5.3)
otherwise (source owner)  -> claim  (Req 1.1, 5.2)
```

`owner_file` is normalized with `owner.replace("\\", "/")` before the
`is_test_path` check, consistent with the rest of the rule and with r010.
`matches` performs no file I/O and never executes code; it decides purely from the
error text and the owner path (Req 7.1).

## Static use analysis (`ast`-first, never execute code)

`apply` reads the owning source file through `src_dir.read(owner)` and classifies
its `pkg_resources` use **statically**. The classifier is the heart of the rule,
so its mechanism is pinned down here.

### Why `ast`, not regex, for classification

The classifier must answer two questions about a whole file: *which*
`pkg_resources` members are used, and whether *every* one of them is in the
Tier-1 set. A regex can find `pkg_resources.<name>(` occurrences, but it cannot
reliably tell a real call from the same text inside a string or comment, cannot
resolve the two import forms uniformly, and cannot prove the *absence* of any
unknown member (the Tier-1 precondition). The design therefore parses the file
with the standard-library `ast` module:

- `ast.parse(text)` yields a tree the rule walks with `ast.NodeVisitor`. Parsing
  is a pure, static operation — it never runs the module (Req 7.1). A file that
  does not parse (Python 2-only syntax, etc.) is treated as unclassifiable and
  sent to the Refuse_Path rather than guessed at.
- The visitor records every `pkg_resources` member reached through either import
  form (below) and the exact source span of each use, using `ast` node positions
  (`lineno`, `col_offset`, `end_lineno`, `end_col_offset`, available since Python
  3.8; the target runtime is 3.13).

**Tradeoff.** `ast` gives robust detection and a trustworthy "every use is
Tier-1" decision, which regex cannot. The cost is that the *rewrite* step still
has to edit source text (there is no faithful unparse that preserves every
unrelated byte, which Req 3.1/Req 8.1 demand). The design splits the work: `ast`
decides *what* and *where* (classification + precise spans); the rewrite replaces
only those spans in the original text and leaves every other byte untouched. This
keeps the robustness of a real parser and the byte-for-byte fidelity of a
targeted edit.

### The two import forms

The analyzer resolves both ways a file reaches `pkg_resources`:

1. **Qualified** — `import pkg_resources` (optionally `import pkg_resources as
   pr`) followed by `pkg_resources.foo(...)` (or `pr.foo(...)`). The visitor
   records the bound alias from the `import` statement and matches
   `Attribute(value=Name(alias), attr=foo)` call nodes.
2. **Direct** — `from pkg_resources import foo` (optionally `... as g`) followed
   by `foo(...)` (or `g(...)`). The visitor records each imported name (and its
   alias) and matches `Call(func=Name(foo))` nodes bound to that import.

Each recorded use is reduced to a canonical member name (`get_distribution`,
`require`, `iter_entry_points`, `resource_filename`, `resource_string`,
`resource_stream`, or the raw attribute for anything else) so the Tier decision
and the rewrite both key off the same canonical set. A `pkg_resources` member
accessed but not called (e.g. passed as a value, `pkg_resources.working_set`) is
a non-Tier-1 member and forces Tier 2 — the rule rewrites calls it knows, not
arbitrary references.

### The Tier decision

```
members = { canonical member of each pkg_resources use in the file }
if members == {} and there is still a bare `import pkg_resources`:
    # import present but unused in a way the analyzer can see -> cannot classify
    -> Refuse
elif every member in members is a key of TIER1_REWRITES
     and every such use can be adapted to an identical result (Req 3.2):
    -> Tier 1
else:
    -> Tier 2
```

The decision is per file and total: a file resolves to Tier 1, Tier 2, or Refuse,
never a mix (Req 8.3). "Can be adapted to an identical result" is the Req 3.2
guard: a Tier-1 *member* whose *specific call shape* cannot be mapped to identical
runtime results (see the `resource_filename` caveat below) is treated as
non-Tier-1 for that file, pushing the file to Tier 2 rather than applying a
lossy rewrite.

## Tier 1 — rewrite to stdlib equivalents (Req 2, Req 3)

When the file is Tier 1, the rule replaces each recorded use's source span with
its stdlib equivalent, editing the original text at the `ast`-reported spans only.
`TIER1_REWRITES` is the single source of truth for the mapping.

### The rewrite table

| `pkg_resources` use | stdlib equivalent | import added |
|---|---|---|
| `pkg_resources.get_distribution(X).version` | `importlib.metadata.version(X)` | `importlib.metadata` |
| `pkg_resources.require(X)` | `importlib.metadata.version(X)` (see note) | `importlib.metadata` |
| `pkg_resources.iter_entry_points(group)` | `importlib.metadata.entry_points(group=group)` | `importlib.metadata` |
| `pkg_resources.iter_entry_points(group, name)` | `[e for e in importlib.metadata.entry_points(group=group) if e.name == name]` | `importlib.metadata` |
| `pkg_resources.resource_string(pkg, name)` | `importlib.resources.files(pkg).joinpath(name).read_bytes()` | `importlib.resources` |
| `pkg_resources.resource_stream(pkg, name)` | `importlib.resources.files(pkg).joinpath(name).open("rb")` | `importlib.resources` |
| `pkg_resources.resource_filename(pkg, name)` | `importlib.resources` path (see caveat; refuse if not identical) | `importlib.resources` |

**`get_distribution(X).version`.** The whole attribute-access expression
`get_distribution(X).version` is the recorded span; it maps to
`importlib.metadata.version(X)`, which returns the same version string (Req 2.2).
Only the `.version` form is in Tier 1 — a bare `get_distribution(X)` used for
anything else (its `.location`, `.requires()`, etc.) is not identical to
`version(...)`, so it is a non-Tier-1 use and forces Tier 2.

**`require(...)`.** `pkg_resources.require` resolves and returns distribution
objects, verifying versions. The behavior-identical `importlib.metadata`
reduction Tier 1 handles is the common "ensure present / read version" use,
mapped to `importlib.metadata.version(X)` for a single literal requirement
argument (Req 2.3). Any `require` call whose argument list or use of the return
value cannot be reduced to an identical `importlib.metadata` result (multiple
requirements, use of the returned objects) is non-Tier-1 and forces Tier 2 rather
than a lossy rewrite (Req 3.2).

**`iter_entry_points(group[, name])`.** This is the rewrite whose return shape
changed across Python versions, so it is designed to the **Python 3.13**
`entry_points` selection API (the target runtime). On 3.13,
`importlib.metadata.entry_points(group=...)` returns a tuple-like `EntryPoints`
selection of `EntryPoint` objects (the `SelectableGroups`/dict behavior of
3.10–3.11 and the pre-3.10 dict are not targeted). `pkg_resources.iter_entry_points`
returns an iterator of entry points for a group, optionally filtered by name
(Req 2.4):

- `iter_entry_points(group)` → `importlib.metadata.entry_points(group=group)` —
  same group selection, iterable of entry-point objects.
- `iter_entry_points(group, name)` →
  `[e for e in importlib.metadata.entry_points(group=group) if e.name == name]` —
  the optional-name filter is reproduced by the comprehension, matching
  `iter_entry_points`'s name selection and yielding entry-point objects with the
  same `.name` / `.load()` behavior on 3.13.

Both forms yield objects that are iterable and expose `.name` and `.load()`, so
consuming code (`for ep in ...: ep.load()`) behaves identically.

**`resource_string` / `resource_stream`.** `resource_string(pkg, name)` returns
`bytes`; `resource_stream(pkg, name)` returns a readable binary stream. These map
to `importlib.resources.files(pkg).joinpath(name).read_bytes()` (bytes) and
`importlib.resources.files(pkg).joinpath(name).open("rb")` (a binary stream)
respectively (Req 2.5). `read_bytes()` returns `bytes` identical to
`resource_string`; `.open("rb")` returns a binary file object with the same read
behavior as `resource_stream`.

**`resource_filename(pkg, name)` — the caveat (Req 2.5, Req 3.2).**
`pkg_resources.resource_filename` returns a real filesystem path string, extracting
the resource to a temp location if the package is zipped, and that path stays
valid for the life of the process. The `importlib.resources` counterpart,
`importlib.resources.as_file(files(pkg).joinpath(name))`, is a **context
manager**: the path it yields is only guaranteed valid inside a `with` block, and
for a zipped package the extracted temp file is deleted on exit. A bare expression
substitution cannot reproduce "a path valid for the rest of the function" —
wrapping arbitrary following statements in a `with` block is not a span-local,
byte-preserving edit. So the design is explicit: `resource_filename` is rewritten
to the `importlib.resources` path form **only** when the surrounding use is itself
already a bounded `with`-style consumption whose identical semantics the span
rewrite can preserve; **otherwise the identical-result mapping cannot be
constructed and the file is pushed to Tier 2** (Req 3.2). The rule refuses the
lossy rewrite rather than silently change lifetime semantics.

### Imports added, old import removed (Req 2.1, Req 3.3)

- `importlib.metadata` is added **iff** at least one metadata rewrite
  (`get_distribution`, `require`, `iter_entry_points`) fired; `importlib.resources`
  is added **iff** at least one resource rewrite fired. An import that no rewritten
  expression uses is never added (Req 3.3).
- Imports are added **idempotently**: before inserting `import importlib.metadata`
  / `import importlib.resources`, the analyzer checks (from the parsed tree)
  whether that import is already present in any equivalent form; if so, nothing is
  added. New imports are inserted at the top of the file following the existing
  import block, so later line spans are not disturbed by an insertion above them
  (the rewrite applies span edits bottom-to-top so earlier offsets stay valid).
- The now-unused `pkg_resources` import is removed **only when no `pkg_resources`
  use remains** after the rewrites (every recorded use was replaced). The removal
  targets the exact `import pkg_resources` / `from pkg_resources import ...`
  statement span. If a `from pkg_resources import a, b` line also imports a name
  that is *not* rewritten, the line is a non-Tier-1 signal and the file is Tier 2,
  so this removal only ever runs on a line whose every imported name was rewritten
  (Req 2.1).

### Writing and reporting

When the rewritten text differs from the original, the rule writes it through the
guarded `src_dir.write(owner, new)` and records `owner` in the changed list
(Req 2.6). When the text is unchanged, nothing is written and the file is reported
unchanged (Req 3.4). Every byte outside the rewritten spans and the edited import
lines is preserved exactly (Req 3.1, Req 8.1).

## Tier 2 — pin `setuptools<82` (Req 4)

When any `pkg_resources` member in the file is outside the Tier-1 set, the rule
does not touch source. It adds the single pin `setuptools<82` to the package's
`install_requires`, reusing r010's install-requires editing verbatim.

### Why `setuptools<82`, and why it guarantees importability (Req 4.3)

setuptools **82.0.0** (released 8 Feb 2026) removed the bundled `pkg_resources`
module; the **81.x** line is the last that still ships it. The specifier
`setuptools<82` therefore admits only versions that still bundle `pkg_resources`,
so pinning it guarantees `pkg_resources` remains importable in the build/test
environment. The boundary is taken from setuptools release data rather than
guessed, and the specifier form is an upper bound (`<82`) rather than an exact pin
so the resolver may still pick the newest 81.x. This single string is the
rule's `TIER2_PIN` constant.

### Reusing r010's `install_requires` editing

The Tier-2 edit is exactly r010's narrow, static, dedupe-aware metadata editing
applied with `dist = "setuptools<82"`. The same helpers in
`engine/rules/r010-missing-dependency.py` are the model (and the intended code to
share): the metadata probe order `_METADATA_FILES = ("setup.py", "setup.cfg",
"pyproject.toml")`; the `setup.py` list-literal append
(`_SETUP_PY_INSTALL_REQUIRES_RE` + `_append_list_element`); the `setup.cfg`
indented-block append (`_append_setup_cfg_install_requires`); the
`pyproject.toml` array append (`_PYPROJECT_DEPENDENCIES_RE` + `_append_list_element`);
and the no-`install_requires` insertion
(`_insert_install_requires` / `_add_install_requires_to_setup_py`) that adds
`install_requires=["setuptools<82"]` to a `setup(...)` call that has none
(Req 4.5). All of these read statically and never execute package code (Req 7).

The r010 computed-from-requirements-file path (`_add_dependency_to_requirements_file`,
`_add_dependency_via_variable`) is equally applicable and, where present in the
shared helpers, is reused unchanged; the only r011-specific input is the pin
string and the fact that Tier 2 is reached from the classifier rather than from a
module-to-distribution table.

### Dedupe — existing `setuptools` entry (Req 4.2, design decision)

Dedupe is by distribution NAME, case-insensitively, ignoring any version
specifier or extras — r010's `_declares_distribution` / `_dist_name` semantics.
The consequence for an existing `setuptools` entry is a deliberate design choice:

> **Decision: if `setuptools` is already declared in `install_requires` in any
> form — `setuptools`, `setuptools>=X`, even `setuptools>=99` — the rule treats it
> as already present, adds nothing, and reports the file unchanged.** It does NOT
> tighten an existing entry to `<82`.

Rationale: this keeps r011 byte-for-byte consistent with r010's dedupe-by-name
contract, where a present name means "leave it alone". Rewriting an existing
specifier would be a second, scope-widening edit to a line the author wrote
deliberately, and it could contradict an intentional lower bound. The narrow,
predictable behavior — never duplicate, never rewrite an existing entry — is
preferred over silently tightening a declared dependency. (A `setuptools>=99`
that is itself incompatible with `pkg_resources` is a pre-existing contradiction
in the package's own metadata, not something r011 should quietly "fix" by
overwriting the author's pin; that case surfaces honestly as an unresolved error
rather than a surprising rewrite.)

### Writing and reporting

When the metadata edit changes the file, it is written through the guarded
`src_dir.write(rel, new)` and that relpath is recorded (Req 4.4). Only the
dependency-list region changes; every other argument, table, and line is preserved
(Req 8.2). When `setuptools` is already present (dedupe) or no file can be edited,
nothing is written.

## Refuse_Path (Req 6, Req 7)

The rule makes no change, reports no change, and leaves the source tree
byte-for-byte unchanged when:

- the owning file's `pkg_resources` use cannot be classified as entirely Tier 1 or
  as a Tier-2 case — including a file that does not parse, or an `import
  pkg_resources` with no analyzable use (Req 6.1);
- the Tier-2 fallback is required but the package has NO editable build metadata
  declaring `install_requires` AND NO `setup(...)` call to add one to — the rule
  creates no metadata file (Req 6.2);
- deciding where to add the pin would require evaluating package code — a
  dynamically computed `install_requires`, a runtime-computed requirements
  filename, or a value behind a conditional — which r010's static readers already
  refuse (Req 7.2).

In every refuse case the rule neither guesses, synthesizes, nor partially applies
a rewrite or pin (Req 6.3, Req 6.4).

## Data Models

### `TIER1_REWRITES`

The single source of truth for which `pkg_resources` uses Tier 1 handles and what
each rewrites to. Keyed by canonical member name; each entry records the target
expression template and which stdlib import the target needs. It is extended only
by adding entries.

| Key (member) | Target template | Import |
|---|---|---|
| `get_distribution(X).version` | `importlib.metadata.version(X)` | `importlib.metadata` |
| `require` | `importlib.metadata.version(X)` | `importlib.metadata` |
| `iter_entry_points` | `importlib.metadata.entry_points(group=...)` (+ name filter) | `importlib.metadata` |
| `resource_string` | `importlib.resources.files(pkg).joinpath(name).read_bytes()` | `importlib.resources` |
| `resource_stream` | `importlib.resources.files(pkg).joinpath(name).open("rb")` | `importlib.resources` |
| `resource_filename` | `importlib.resources` path (only if identical; else Tier 2) | `importlib.resources` |

### `TIER2_PIN`

The single constant `"setuptools<82"` — the version specifier whose satisfied
versions (≤ 81.x) all still bundle `pkg_resources` (Req 4.3).

### Analysis record (per file)

The classifier's in-memory result: the set of canonical members used, each use's
source span (`lineno`/`col_offset`/`end_lineno`/`end_col_offset`), the bound
`pkg_resources` aliases, and the existing-imports set. It drives the Tier decision
and the span-local rewrite and is discarded after `apply` returns.

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid
executions of a system — essentially, a formal statement about what the system
should do. Properties serve as the bridge between human-readable specifications
and machine-verifiable correctness guarantees.*

This rule is a good fit for property-based testing: its classifier and rewriter
are pure, static functions of a file's text whose behavior varies meaningfully
across a large input space (which members are used, in which import form,
surrounded by arbitrary unrelated code), and several universal invariants must
hold for *every* such input. The properties below are generated from the prework
analysis, after consolidating redundant criteria.

### Property 1: Matcher claims a source-owned pkg_resources error

*For any* error text that is `No module named 'pkg_resources'` (or a
`pkg_resources.<submodule>` form) and *any* package-source owner path (not a test
path), `matches(error_text, owner_file)` returns true; and for the submodule form
the reported name is reduced to its top-level `pkg_resources` before the decision.

**Validates: Requirements 1.1, 1.4, 5.2**

### Property 2: Matcher declines a test-owned pkg_resources error

*For any* `pkg_resources` missing-module error and *any* owner path classified as
a test path by `is_test_path` (`tests/`, `test/`, `test_*.py`, `*_test.py`,
`conftest.py`), `matches(error_text, owner_file)` returns false.

**Validates: Requirements 1.2, 5.3**

### Property 3: Matcher declines an unrelated error

*For any* error text whose quoted top-level module is not `pkg_resources` (for
example `No module named 'numpy'` or `invalid mode: 'U'`),
`matches(error_text, owner_file)` returns false regardless of owner.

**Validates: Requirements 1.3**

### Property 4: A Tier-1 rewrite leaves no pkg_resources reference behind

*For any* source file whose every `pkg_resources` use is in the Tier-1 set (in
either import form), after `apply` the resulting text contains no surviving
`pkg_resources` reference — no `import pkg_resources`, no `from pkg_resources
import`, and no `pkg_resources.<member>` call.

**Validates: Requirements 2.1**

### Property 5: Tier 1 adds exactly the imports its rewrites require

*For any* Tier-1 file, the rewritten text contains `import importlib.metadata` iff
at least one metadata rewrite fired and `import importlib.resources` iff at least
one resource rewrite fired, and contains no stdlib import that no rewritten
expression uses; re-running `apply` on the result adds no further import
(idempotence).

**Validates: Requirements 2.1, 3.3**

### Property 6: Tier 1 preserves every byte outside the edited spans

*For any* Tier-1 file, every byte outside the rewritten `pkg_resources`
expressions and the edited import lines is identical before and after `apply`.

**Validates: Requirements 3.1, 8.1**

### Property 7: Tier 2 adds exactly one deduped setuptools pin and never rewrites source

*For any* source file containing at least one `pkg_resources` member outside the
Tier-1 set, `apply` makes no source rewrite and adds `setuptools<82` to
`install_requires` exactly once, preserving every existing dependency entry and
never duplicating a `setuptools` already present (by name, case-insensitively,
ignoring any specifier); only the dependency-list region of the metadata file
changes.

**Validates: Requirements 4.1, 4.2, 8.2**

### Property 8: Exactly one tier per file

*For any* source file, `apply` produces at most one of a Tier-1 source rewrite or
a Tier-2 metadata pin for that file — never both — and otherwise refuses.

**Validates: Requirements 8.3**

### Property 9: A refuse leaves the tree byte-for-byte unchanged

*For any* input that the rule cannot classify as entirely Tier 1 or as an
actionable Tier-2 case (an unparseable file, an unclassifiable use, a Tier-2 need
with no editable metadata and no `setup(...)` call, or a metadata decision that
would require executing code), `apply` writes nothing, reports an empty changed
list, and leaves every file byte-for-byte unchanged.

**Validates: Requirements 3.2, 6.1, 6.2, 6.3, 6.4, 7.2**

### Property 10: The rule never writes a test path

*For any* source tree — including trees whose `pkg_resources` use lives in a test
file — `apply` issues no `SourceTree.write` targeting a test path, every write it
does issue goes through `SourceTree.write`, and a tree whose only `pkg_resources`
use is in a test file is left byte-for-byte unchanged with an empty changed list.

**Validates: Requirements 9.1, 9.2, 9.3**

### Property 11: Every reported change was written, and every write is reported

*For any* input, each relpath in `apply`'s returned changed list was written
through `SourceTree.write` during that call, and each file written through
`SourceTree.write` appears in the returned changed list.

**Validates: Requirements 2.6, 4.4**

## Error Handling

- **Test-owned import** — `matches` returns false for a test owner, so r011 is
  never selected for it; the test file is left unchanged (Req 1.2, Req 9.2). If
  the only `pkg_resources` use is in a test file, no package file changes.
- **Unparseable source** — a file `ast.parse` cannot read is unclassifiable: the
  Refuse_Path, no change, empty changed list (Req 6.1). The rule never falls back
  to a lossy regex rewrite on a file it cannot parse.
- **Unclassifiable use** — a `pkg_resources` member the analyzer cannot resolve to
  a Tier-1 rewrite or recognize as a Tier-2 signal, or an `import pkg_resources`
  with no analyzable use, refuses (Req 6.1, Req 6.3).
- **Non-identical Tier-1 shape** — a `resource_filename` (or `require`, or
  `iter_entry_points`) call whose identical-result mapping cannot be constructed is
  treated as non-Tier-1, pushing the file to Tier 2 rather than applying a lossy
  rewrite (Req 3.2).
- **Tier-2 with no metadata** — a Tier-2 need with no editable `install_requires`
  and no `setup(...)` call refuses and creates no metadata file (Req 6.2).
- **`setuptools` already declared** — dedupe by name: the rule adds nothing,
  rewrites nothing, and reports the file unchanged (Req 4.2).
- **Code-dependent metadata** — a dynamically computed `install_requires`, a
  runtime-computed requirements filename, or a value behind a conditional refuses;
  r011 reads metadata statically and never executes package code (Req 7.1,
  Req 7.2).
- **Guard refusal** — a write targeting a test path raises from
  `SourceTree.write`. The rule avoids this by never writing a test path (test
  owners are declined in `matches`), so the guard is the backstop, not the normal
  route.
- **Broken rule** — an exception from `matches` is swallowed by
  `first_matching_rule` so a broken rule never silently wins; an exception from
  `apply` is caught by the runner and recorded as a failed verdict.

## Testing Strategy

The rule is tested with a **dual approach**: property-based tests for the
universal invariants above, and example-based unit tests for the specific rewrite
shapes and structural edits. Tests mirror `tests/test_rules.py` and use an
in-memory `SourceTree` double that records every `write` so test-path writes and
the changed-iff-written invariant can be asserted.

### Property-based tests

- A property-based testing library for Python is used — **Hypothesis** (already a
  dev dependency and present under `.hypothesis/`); property tests are NOT
  hand-rolled.
- Each correctness property is implemented as a **single** property-based test.
- Each property test runs a **minimum of 100 iterations**.
- Each property test is tagged with a comment referencing its design property, in
  the form **Feature: r011-pkg-resources, Property {number}: {property text}**.
- Generators produce: `pkg_resources` error texts (with and without submodule
  tails); owner paths across source and every guarded test-path shape; source
  files composed of random combinations of Tier-1 uses (both import forms) wrapped
  in arbitrary unrelated lines; files mixing in at least one non-Tier-1 member (to
  drive Tier 2); dependency lists with and without an existing `setuptools` entry;
  and refuse-triggering inputs (unparseable files, bare unused `import
  pkg_resources`, Tier-2 need with no metadata, dynamically computed
  `install_requires`).
- Properties 1–3 verify the matcher; 4–6 the Tier-1 rewrite (no surviving
  reference, exact imports + idempotence, byte-preservation); 7–8 Tier 2 and the
  one-tier-per-file invariant; 9 the refuse safety invariant; 10 the never-write-a-
  test-path invariant; 11 the changed-iff-written invariant.

### Example-based unit tests

Example tests cover the specific rewrites and edges that are concrete rather than
universal:

- **Tier-1 exact targets** — `get_distribution(X).version` →
  `importlib.metadata.version(X)` (Req 2.2); a reducible `require(X)` →
  `importlib.metadata.version(X)` (Req 2.3); `iter_entry_points(group)` →
  `entry_points(group=group)` and `iter_entry_points(group, name)` → the
  name-filtered comprehension, asserting the same entry points are selected on
  Python 3.13 (Req 2.4); `resource_string` → `files(pkg).joinpath(name).read_bytes()`
  and `resource_stream` → `.open("rb")` (Req 2.5).
- **resource_filename caveat** — a `resource_filename` use that cannot be made
  identical (a plain path needed past a `with` scope) pushes the file to Tier 2
  rather than being rewritten (Req 2.5, Req 3.2).
- **Import handling** — `importlib.metadata` / `importlib.resources` added only
  when the matching rewrite fired, not added when already present, and the
  `pkg_resources` import removed only when no use remains (Req 2.1, Req 3.3).
- **Tier-2 structural edit** — a `setup(...)` call with no `install_requires` gains
  `install_requires=["setuptools<82"]` with every other argument intact (Req 4.5);
  across `setup.py` / `setup.cfg` / `pyproject.toml` the pin is appended to an
  existing list preserving other entries (Req 4.1); an existing `setuptools`
  entry leaves the file unchanged (Req 4.2).
- **Matcher signature** — `matches` is callable with one and with two arguments,
  and `matches(pkg_resources_error, None)` claims the error (fallback) (Req 5.1,
  Req 5.4).
- **Static safety** — a `setup.py` with an import-time side-effect sentinel is
  analyzed without the sentinel firing (Req 7.1); a computed `install_requires`
  refuses (Req 7.2).
- **Runner integration (1–2 examples)** — a package whose only `pkg_resources`
  use is a `get_distribution(...).version` in package source is revived by the
  Tier-1 rewrite, and a package using `pkg_resources.working_set` gains
  `setuptools<82` via Tier 2, with each package's frozen test suite left untouched.

## Known behavioral edges (recorded for tasks)

- **`resource_filename` is deliberately conservative.** Only a bounded,
  `with`-style consumption whose identical semantics the span rewrite can preserve
  is rewritten in Tier 1; every other `resource_filename` use pushes the file to
  Tier 2. This avoids silently changing path-lifetime semantics and is the one
  Tier-1 member most likely to fall through to the pin.
- **`require` reduction is partial.** Only the common single-literal-requirement
  "ensure present / read version" shape is Tier-1; multi-requirement calls or uses
  of the returned distribution objects force Tier 2.
- **`iter_entry_points` targets the 3.13 API only.** The rewrite is designed to
  `entry_points(group=...)` selection as it behaves on the target runtime; it is
  not back-compatible with the 3.9 dict or 3.10–3.11 `SelectableGroups` shapes,
  which the revival runtime (3.13) does not use.
- **Members accessed but not called force Tier 2.** The analyzer rewrites calls it
  knows; a `pkg_resources` attribute passed as a value or used outside a known call
  shape is a non-Tier-1 signal, not a rewrite target.

These edges are recorded as scope boundaries in `tasks.md`; this design documents
intended behavior and does not widen scope to force a pass.
