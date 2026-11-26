# Design — t001-test-modernizer

## Overview

The Test Modernizer is a tightly bounded tier that is the only mechanism in
Necromancer permitted to change a revived package's **test** files, and only
when a run has ended `blocked` *specifically because* the first unresolved
error lives inside a test file (the `Blocked_By_Test` condition). Everywhere
else, the frozen-oracle policy holds: the `r0NN` source-only rules never touch
tests, and `engine/guard.py` refuses writes to them.

The tier applies exactly four deterministic transform categories and nothing
else:

1. **Alias_Rename** — rename the 15 removed `unittest.TestCase` method aliases
   to their modern equivalents (the same table as source rule `r008`).
2. **Two_To_Three** — convert Python 2 syntax using only a named eight-fixer
   subset of the stock `2to3` converter, run inside a `python:3.12-slim` Docker
   container (never on the host).
3. **Moved_Import** — rewrite `flask.ext.X` → `flask_X` and
   `collections.<ABC>` → `collections.abc.<ABC>`.
4. **Open_Mode** — rewrite `open(..., 'U')` / `open(..., 'rU')` → `open(..., 'r')`.

Every transform is a pure rename or syntax normalization. None of them may
change what a test asserts.

The **Verifier** is the trust boundary. Before any modernization is accepted it
independently re-applies the same transforms to the *pristine* (unedited) test
files and requires three things: byte-identical output, an unchanged count of
test functions and assert calls, and an unchanged multiset of literal expected
values in assertions. If any check fails, the modernized files are discarded,
the pristine files are restored, and the run stays `blocked` — the tier never
forces a pass.

A package revived through this tier is reported as **"revived (tests
modernized)"**, never plain "revived", and its verdict records
`tests_modernized=true` together with `modernize_transforms` (the list of
categories that actually changed a file).

### Design principles (project conventions)

- **Fail loudly, never silently.** Missing pristine source, an unrunnable 2to3
  container, or a requested fixer outside the subset all raise with a
  descriptive message; nothing is half-fixed or guessed.
- **Explicit `encoding="utf-8"`** on every file write, and `newline=""` to
  preserve byte-exact line endings (matching `SourceTree.write`).
- **Untrusted package code runs only in Docker.** The `2to3` conversion shells
  into a container via `engine/sandbox.py`; the host never executes the
  converter or any package code.
- **Never change an expected value; never delete, skip, or loosen a test or
  assertion.** This is enforced by the Verifier, not left to convention.

### External dependency (owned by Claude Code — OUT OF SCOPE here)

The verdict fields this tier emits — `tests_modernized` (boolean) and
`modernize_transforms` (array of category names) — are **not yet** defined in
`contract/run-event.schema.json`, the dashboard fixtures, or
`tests/test_contract.py`. Per the user's direction, those contract / schema /
fixture / `test_contract.py` changes are a **separate work item owned by Claude
Code** and are explicitly out of scope for the `engine/modernize/`
implementation.

Implications for this design:

- `engine/modernize/` **emits** these fields through the existing
  `EventWriter.write("verdict", ...)` path. It does **not** edit the schema,
  the fixtures, or `test_contract.py`.
- Until Claude Code lands the additive schema change, an emitted verdict
  carrying `tests_modernized` will fail `EventWriter`'s boundary validation
  (`run-event.schema.json` uses `unevaluatedProperties: false`). That is the
  intended coupling: the engine side is ready, and the run becomes writable the
  moment the contract is extended. The design follows the repo's additive rule
  (changes "must accept events without new fields") so the extension is
  backward compatible.
- `engine/modernize/` is written and unit-tested against a **local schema copy
  fixture** that includes the two fields, so our own tests do not depend on
  Claude Code's change having landed. This fixture lives under
  `tests/modernize/` and is never used by the runtime writer.

## Architecture

### Where the tier sits

```mermaid
flowchart TD
    A[runner: baseline] --> B{rule loop}
    B -->|all pass| REV[verdict: revived]
    B -->|no rule / no progress| FAIL[verdict: failed]
    B -->|first error owner is a test file| BT{Blocked_By_Test}
    BT -->|Modernizer tier| M[engine/modernize]
    M -->|accepted and tests pass| REVM["verdict: revived (tests modernized)<br/>tests_modernized=true"]
    M -->|rejected by Verifier| BLK["verdict: blocked<br/>(unchanged behavior)"]
    M -->|no transform matched| BLK
```

Today the runner reaches the `blocked` branch when
`is_test_path(owner)` is true and writes a `blocked` verdict directly (see
`engine/runner.py`, the `while rules_used < MAX_RULES:` loop). The Modernizer
tier inserts **between** detecting `Blocked_By_Test` and writing that `blocked`
verdict: the runner hands the `SourceTree`, the pristine test texts, and the
run context to `modernize.try_modernize(...)`, which returns either an
acceptance (so the runner re-runs the suite and may then emit the modernized
verdict) or a rejection (so the runner falls through to the existing `blocked`
verdict, unchanged).

### Module layout

Code under `engine/modernize/`; tests under `tests/modernize/`.

```
engine/modernize/
  __init__.py        # tier entry point: try_modernize(tree, ctx) -> ModernizeResult
  transforms.py      # the four transform categories + the closed Transform_Set registry
  alias_table.py     # the 15-entry Alias_Table (single source of truth, shared with r008)
  twoto3.py          # Fixer_Subset + container runner (shells into python:3.12-slim)
  verifier.py        # re-apply + byte-identity, count-invariance, literal-invariance checks
  analysis.py        # AST helpers: test-fn count, assert-call count, expected-literal multiset

tests/modernize/
  test_transforms.py       # per-transform correctness + idempotence (property-based)
  test_verifier.py         # re-application determinism, invariance, rejection (property-based)
  test_analysis.py         # counting + literal extraction (property + example)
  test_activation.py       # runner wiring / activation gating (example)
  test_twoto3.py           # fixer-subset guard (edge) + container integration (1-2 examples)
  fixtures/
    run-event.local.schema.json   # schema copy incl. tests_modernized + modernize_transforms
```

### Data flow of one modernization attempt

```mermaid
flowchart TD
    P[Pristine_Test_File set<br/>from ctx pristine texts] --> T1[apply Transform_Set once]
    T1 --> MOD[Modernized test files<br/>+ Transforms_Applied]
    P --> V1[Verifier: re-apply Transforms_Applied<br/>to pristine independently]
    MOD --> C1{byte-identical<br/>to re-application?}
    V1 --> C1
    P --> C2{test-fn count ==<br/>assert-call count ==?}
    MOD --> C2
    P --> C3{expected-literal<br/>multiset ==?}
    MOD --> C3
    C1 -->|no| REJ[reject: restore pristine,<br/>name failed check, stay blocked]
    C2 -->|no| REJ
    C3 -->|no| REJ
    C1 & C2 & C3 -->|all yes| ACC[accept: write modernized files,<br/>record modernize_transforms]
    ACC --> RUN[runner re-runs suite in container]
    RUN -->|pass| VER["verdict: revived (tests modernized)"]
    RUN -->|still failing| BLK2[verdict: blocked]
```

## Components and Interfaces

### `engine/modernize/__init__.py` — tier entry point

```python
def try_modernize(tree: SourceTree, ctx: dict) -> ModernizeResult: ...
```

- `tree`: the live `SourceTree` over the package's unpacked source.
- `ctx`: the runner context dict, which already carries `pristine_texts`
  (`{rel: text}` for every `.py`), `sdist_root`, `work`, and `cname`. The tier
  reads the pristine **test** texts from `ctx["pristine_texts"]` filtered by
  `tree.is_test(rel)`; it never reads a test file off disk after rules have run
  (so a source rule cannot have contaminated the oracle).
- Returns a `ModernizeResult` (below). The tier **does not** write the verdict
  event itself; it returns data and lets the runner own the `EventWriter` call,
  keeping the single-writer discipline the runner already has.

Responsibilities:

1. Collect `pristine_tests = {rel: text for rel, text in ctx["pristine_texts"]
   if tree.is_test(rel)}`. If this set cannot be resolved (missing / empty when
   a test break was reported), raise `ModernizeError` (Req 12.1).
2. Apply the full `Transform_Set` once to produce `modernized` and the ordered
   `transforms_applied` list (only categories that changed ≥1 file).
3. Run the Verifier against `(pristine_tests, modernized, transforms_applied)`.
4. On acceptance, write each modernized test file through a dedicated
   test-writing path (see "Policy note on writing tests" below) and return
   `ModernizeResult(accepted=True, transforms_applied=..., checks=...)`.
5. On rejection, restore the pristine bytes for any file already touched and
   return `ModernizeResult(accepted=False, reason=<names failed check>,
   transforms_applied=[], checks=...)` (Req 9).

### `engine/modernize/transforms.py` — the four categories

A closed registry models `Transform_Set`:

```python
class Transform(Protocol):
    name: str                      # one of the four category names
    def apply(self, text: str) -> str: ...   # pure, deterministic, idempotent

TRANSFORM_SET: tuple[Transform, ...] = (
    AliasRename(), TwoToThree(), MovedImport(), OpenMode(),
)
TRANSFORM_NAMES = frozenset(t.name for t in TRANSFORM_SET)
# == {"alias_rename", "two_to_three", "moved_import", "open_mode"}  (Req 2.1)
```

`apply_all(pristine_tests)` applies every transform to every test file in a
fixed order and returns `(modernized_texts, transforms_applied)` where
`transforms_applied` is the subset of category names whose application changed
at least one file (Req 2.2, Req 10.4). Non-matching input is returned verbatim,
which is what makes the whole set a no-op on already-modern files (Req 2.3,
Req 11.2).

The three text-only transforms reuse the proven mechanics of the existing
source rules so behavior stays consistent:

- **AliasRename** — reads the mapping from `alias_table.py` and renames only the
  method-name token in `assert*`/`fail*` call sites, leaving arguments
  byte-identical (Req 3.2). Implemented as a word-boundary regex over the alias
  names (`\b<alias>\b` restricted to attribute/call position), mirroring `r008`.
- **MovedImport** — the two forms from `r005`/`r007`:
  `from flask.ext.X import Y` → `from flask_X import Y`, `import flask.ext.X` →
  `import flask_X` (alias preserved), and `collections.<ABC>` →
  `collections.abc.<ABC>` plus `from collections import <moved…>` →
  `from collections.abc import <moved…>` when every named import moved
  (Req 5.1).
- **OpenMode** — the `r002` mechanics: on lines containing `open(` /
  `codecs.open(` / `io.open(`, rewrite the `'U'` or `'rU'` mode literal to
  `'r'`, leaving the remaining arguments untouched (Req 5.2, Req 5.3).

**TwoToThree** delegates to `twoto3.py` (below); it is the only transform that
leaves the host.

### `engine/modernize/alias_table.py` — Alias_Table (shared with r008)

The single source of truth for Req 3.1. A plain dict, 15 entries, matching the
`r008` source rule exactly so a test and non-test file are modernized
identically:

```python
ALIAS_TABLE = {
    "assertEquals":          "assertEqual",
    "assertNotEquals":       "assertNotEqual",
    "assertAlmostEquals":    "assertAlmostEqual",
    "assertNotAlmostEquals": "assertNotAlmostEqual",
    "failUnless":            "assertTrue",
    "failIf":                "assertFalse",
    "failUnlessEqual":       "assertEqual",
    "failIfEqual":           "assertNotEqual",
    "failUnlessRaises":      "assertRaises",
    "failUnlessAlmostEqual": "assertAlmostEqual",
    "failIfAlmostEqual":     "assertNotAlmostEqual",
    "assert_":               "assertTrue",
    "assertRegexpMatches":   "assertRegex",
    "assertNotRegexpMatches": "assertNotRegex",
    "assertRaisesRegexp":    "assertRaisesRegex",
}
```

Longer alias names are substituted before shorter ones that are prefixes (e.g.
`assertNotAlmostEquals` before `assertAlmostEquals`, `assertNotEquals` before
`assertEquals`) so a prefix rename cannot corrupt a longer alias.

### `engine/modernize/twoto3.py` — Two_To_Three transform

```python
FIXER_SUBSET = ("print", "except", "raise", "ne",
                "numliterals", "unicode", "has_key", "dict")   # Req 4.1

def run_2to3_subset(test_dir: Path, name: str) -> None: ...
```

- `FIXER_SUBSET` is the exact closed set of eight fixer names (Req 4.1). A
  helper `_validate_fixers(requested)` raises `ModernizeError` if any requested
  name is outside the subset (Req 4.4); the public path never requests others.
- `run_2to3_subset` shells into a `python:3.12-slim` container using the
  existing sandbox conventions (uid 1000, `--memory 2g --cpus 1`, `HOME=/tmp`,
  only the work folder mounted). It invokes
  `python -m lib2to3 -w -n --no-diffs` with `-f <fixer>` repeated for each name
  in `FIXER_SUBSET` and nothing else — a restricted variant of the existing
  `TWOTO3_SCRIPT`/`run_2to3_over` in `engine/sandbox.py` (Req 4.2, Req 4.3). The
  host never runs the converter.
- A new `sandbox.run_2to3_fixers(src_dir, fixers, name)` is added alongside the
  existing `run_2to3_over` so the container invocation stays in one place; it
  reuses `TWOTO3_IMAGE`, `_container_cmd`, and `_run`. If the container cannot
  run, the sandbox raises `SandboxError`, which the tier surfaces as
  `ModernizeError` with a descriptive message and no file change (Req 12.2).

Because `2to3` rewrites files in place inside the mounted directory, the tier
runs it against a **scratch copy** of just the pristine test files, then reads
the converted bytes back — it never points `2to3` at the live source tree, so
source files are untouched and the before/after comparison is clean.

### `engine/modernize/analysis.py` — AST-based counting and literal extraction

All three Verifier invariants need structural facts about test modules. These
are computed with the standard-library `ast` module (pure parsing on the host —
`ast.parse` executes nothing), so counts are robust to formatting and whitespace
rather than regex-fragile:

```python
def test_function_count(texts: dict[str, str]) -> int: ...
def assert_call_count(texts: dict[str, str]) -> int: ...
def expected_literals(texts: dict[str, str]) -> collections.Counter: ...
```

- **`test_function_count`** — parse each module; count `FunctionDef` /
  `AsyncFunctionDef` whose name starts with `test` (including methods inside
  `TestCase` subclasses). This is the `Test_Function_Count` (Req 7.1).
- **`assert_call_count`** — count both bare `assert` statements (`ast.Assert`
  nodes) and `unittest` assertion calls: `ast.Call` whose function is an
  attribute access `self.<name>` (or any receiver) where `<name>` starts with
  `assert` or `fail`. This is the `Assert_Call_Count` (Req 7.1). Alias renames
  change the *name* token but not whether the node is an assertion call, so the
  count is invariant under Alias_Rename (Req 3.3).
- **`expected_literals`** — for every assertion call, collect the literal-valued
  arguments (`ast.Constant`, and the elements of literal `ast.List`/`Tuple`/
  `Set`/`Dict` arguments) into a multiset (`Counter`). These are the
  `Expected_Literal` values a test checks against (Req 8.1). None of the four
  transforms touch assertion arguments, so this multiset is invariant under a
  legitimate modernization.

If a module cannot be parsed (e.g. Python 2 syntax before Two_To_Three has run),
`analysis.py` parses the **post-transform** text for both the modernized set and
the Verifier's independent re-application, so both sides are compared on the
same, parseable basis. Pristine counts are taken after the same deterministic
conversion the Verifier itself performs, which is exactly what "the transforms
preserve counts" means.

### `engine/modernize/verifier.py` — the trust boundary

```python
@dataclass(frozen=True)
class VerifierResult:
    accepted: bool
    byte_identity_ok: bool
    counts_ok: bool
    literals_ok: bool
    failed_check: str | None       # "byte_identity" | "counts" | "literals" | None

def verify(pristine: dict[str, str],
           modernized: dict[str, str],
           transforms_applied: list[str]) -> VerifierResult: ...
```

Steps (Req 6, 7, 8):

1. **Re-apply independently.** Apply the `transforms_applied` categories to the
   pristine texts from scratch, producing `reapplied` (Req 6.1).
2. **Byte-identity.** For every rel, require `reapplied[rel] == modernized[rel]`
   byte-for-byte; any mismatch → `failed_check="byte_identity"` (Req 6.2, 6.3).
3. **Count-invariance.** Require
   `test_function_count(pristine) == test_function_count(modernized)` **and**
   `assert_call_count(pristine) == assert_call_count(modernized)`; any mismatch
   → `failed_check="counts"` (Req 7.2, 7.3, 7.4).
4. **Expected-literal invariance.** Require
   `expected_literals(pristine) == expected_literals(modernized)` as multisets;
   mismatch → `failed_check="literals"` (Req 8.2, 8.3).
5. Accept only when all three pass (Req 6.3, 7.4, 8.3). The Verifier is pure and
   performs no writes; the entry point owns restore/accept side effects.

### Policy note on writing tests

`SourceTree.write` refuses every test path by design, and that guard must not be
weakened. The Modernizer therefore does **not** route through `SourceTree.write`.
Instead `engine/modernize/__init__.py` writes accepted modernized test files
directly to disk under `tree.root`, with:

- path confinement identical to the guard's (`resolve()` + `is_relative_to`),
- writes restricted to paths where `tree.is_test(rel)` is **true** — the inverse
  of the source guard, and the only place in the codebase allowed to do so
  (Req 1.4),
- `encoding="utf-8", newline=""` on every write (Req 12.3).

This keeps the frozen-oracle guard strict for all `r0NN` rules while giving the
modernizer tier its single, audited, test-only write path. The runner's
pre-verdict `verify_checksums` is **not** run after an accepted modernization
(the tier is the sanctioned exception); the Verifier's three checks are the
equivalent, stronger guarantee.

## Data Models

### `ModernizeResult`

```python
@dataclass(frozen=True)
class ModernizeResult:
    accepted: bool
    transforms_applied: list[str]      # subset of TRANSFORM_NAMES, in fixed order
    reason: str | None                 # names the failed check when rejected
    checks: VerifierResult | None
```

### Verdict fields emitted into the run event (external contract — Claude Code)

When a modernization is accepted and the suite then passes, the runner writes a
`verdict` event extended with two fields:

| Field | Type | Meaning |
|---|---|---|
| `tests_modernized` | boolean | `true` when tests were modernized and then passed; defaults `false` (Req 10.1, 10.4) |
| `modernize_transforms` | array of string | the `Transforms_Applied` list; each item ∈ the four category names; empty when nothing changed (Req 10.2, 10.4) |

The reported package status string is **"revived (tests modernized)"** (Req
10.3), distinct from plain "revived". These two fields must be added to
`contract/run-event.schema.json` (verdict branch), the dashboard fixtures, and
`tests/test_contract.py` **by Claude Code** before a real run can write them;
see the External Dependency note in the Overview.

### `Alias_Table`, `Fixer_Subset`, `Transform_Set`

Fixed, closed collections defined above (Req 2.1, 3.1, 4.1). They are module
constants, not configuration — the tier cannot be widened at runtime.

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all
valid executions of a system — essentially, a formal statement about what the
system should do. Properties serve as the bridge between human-readable
specifications and machine-verifiable correctness guarantees.*

PBT applies well here: the transforms and the Verifier are pure functions over
text and small structured values, with a large input space (arbitrary Python
test modules) and clear universal invariants. The `2to3` container path and the
runner activation wiring are covered by example and integration tests instead
(see Testing Strategy).

### Property 1: Transform idempotence

*For any* test file text and *any* transform in the Transform_Set, applying that
transform twice produces output byte-for-byte identical to applying it once; and
applying the full Transform_Set to an already-modernized test set changes
nothing and yields an empty `Transforms_Applied` list.

**Validates: Requirements 2.3, 10.4, 11.1, 11.2**

### Property 2: Verifier re-application determinism (byte-identity)

*For any* pristine test-file set, the files produced by the Modernizer's own
application of the Transform_Set are byte-for-byte identical to the files
produced by the Verifier independently re-applying the same
`Transforms_Applied` to the pristine set, so the byte-identity check passes.

**Validates: Requirements 6.1, 6.3**

### Property 3: Test-function and assert-call count invariance

*For any* pristine test-file set, a legitimate modernization preserves both the
`Test_Function_Count` and the `Assert_Call_Count` across the whole set.

**Validates: Requirements 3.3, 7.1, 7.4**

### Property 4: Expected-literal multiset invariance

*For any* pristine test-file set, a legitimate modernization produces a
modernized set whose multiset of `Expected_Literal` values equals the pristine
multiset exactly.

**Validates: Requirements 2.4, 5.3, 8.1, 8.3**

### Property 5: Rejection and restoration on any violated invariant

*For any* candidate modernization that fails the byte-identity, count-invariance,
or expected-literal-invariance check, the Modernizer discards the modernized
files, restores every test file to its pristine bytes, leaves the run `blocked`,
and does not set `tests_modernized=true`.

**Validates: Requirements 6.2, 7.2, 7.3, 8.2, 9.1, 9.2**

### Property 6: Write-set containment

*For any* source tree, every path the Modernizer writes is a path for which
`tree.is_test` is true; and when the run is not in the `Blocked_By_Test`
condition (or no transform matches), the Modernizer leaves every test file
byte-for-byte unchanged.

**Validates: Requirements 1.2, 1.3, 1.4**

### Property 7: Alias rename preserves arguments

*For any* assertion call using an alias in the Alias_Table with arbitrary
arguments, the Alias_Rename transform replaces only the method-name token with
its modern equivalent and leaves the argument text byte-for-byte unchanged.

**Validates: Requirements 3.2**

### Property 8: Moved-import rewrite correctness

*For any* test file, the Moved_Import transform rewrites exactly the
`flask.ext.X` forms to `flask_X` and the `collections.<ABC>` forms to
`collections.abc.<ABC>`, and leaves every other token unchanged.

**Validates: Requirements 5.1**

### Property 9: Open-mode rewrite correctness

*For any* `open` / `codecs.open` / `io.open` call using mode `'U'` or `'rU'`
with arbitrary remaining arguments, the Open_Mode transform rewrites the mode to
`'r'` and leaves the remaining arguments byte-for-byte unchanged.

**Validates: Requirements 5.2**

### Property 10: Transform attribution

*For any* modernization, `Transforms_Applied` is a subset of the four
Transform_Set category names, and a category appears in the list if and only if
its application changed at least one test file.

**Validates: Requirements 2.2**

## Error Handling

The tier fails loudly and makes no partial change on any error (Req 12):

- **Unresolvable pristine tests** (Req 12.1): if the pristine test set is empty
  or missing while a test-file break was reported, `try_modernize` raises
  `ModernizeError("pristine test files could not be resolved: ...")` before any
  transform runs. No file is written.
- **2to3 container cannot run** (Req 12.2): `sandbox.run_2to3_fixers` raises
  `SandboxError`; the tier wraps it as `ModernizeError` with the container's
  tail output and makes no change.
- **Fixer outside the subset** (Req 4.4): `twoto3._validate_fixers` raises
  `ModernizeError`; the public path only ever requests `FIXER_SUBSET`, so this
  guards against future misuse.
- **Verifier rejection** (Req 9): not an exception but a normal rejected
  `ModernizeResult`. Any test file already written is restored to its pristine
  bytes, the reason names the failed check (`"byte_identity"`, `"counts"`, or
  `"literals"`) (Req 9.3), and the runner emits the pre-existing `blocked`
  verdict.
- **Encoding** (Req 12.3): every write uses `encoding="utf-8", newline=""`.
- **Contract validation** (Req 12.4): the verdict (with `tests_modernized` /
  `modernize_transforms`) is validated by `EventWriter` against
  `run-event.schema.json` before it is written; an invalid payload raises
  `ContractViolation`. The schema extension that makes these fields valid is the
  Claude Code dependency noted in the Overview.

All exceptions propagate to the runner, which already cleans up a partial run
directory when a run aborts without a verdict (`revive()` in `runner.py`).

## Testing Strategy

### Dual approach

- **Property tests** verify the universal invariants (Properties 1–10) across
  many generated Python test modules.
- **Unit / example / integration tests** cover fixed tables, the Docker-backed
  `2to3` path, activation wiring, and error conditions.

### Property-based tests

- **Library:** `hypothesis` (added to dev dependencies alongside `pytest`). The
  tier is pure Python text/AST logic, so do not implement PBT by hand.
- **Generators:** build small Python test modules from a grammar of
  `unittest.TestCase` classes and `test_*` methods, emitting assertion calls
  whose names are drawn from the Alias_Table and its modern targets, with
  randomized literal arguments (ints, floats, strings incl. non-ASCII, lists,
  dicts), plus optional `flask.ext.X` / `collections.<ABC>` imports and
  `open(..., 'U'/'rU')` calls. Keep generated modules parseable by Python 3.13
  for the AST-based invariants; drive the Two_To_Three-specific property with a
  separate generator of the eight py2 syntax forms converted via the container
  path (run as integration, see below).
- **Config:** every property test runs **≥ 100 iterations**
  (`@settings(max_examples=100)` or higher).
- **Tagging:** each property test carries a comment in the form
  **Feature: t001-test-modernizer, Property {N}: {property text}** and maps 1:1
  to a property above.

| Property | Test (file) |
|---|---|
| P1 idempotence | `test_transforms.py` |
| P2 re-application byte-identity | `test_verifier.py` |
| P3 count invariance | `test_verifier.py` |
| P4 expected-literal invariance | `test_verifier.py` |
| P5 rejection + restoration | `test_verifier.py` |
| P6 write-set containment | `test_activation.py` |
| P7 alias rename preserves args | `test_transforms.py` |
| P8 moved-import rewrite | `test_transforms.py` |
| P9 open-mode rewrite | `test_transforms.py` |
| P10 transform attribution | `test_transforms.py` |

For P5, generators also produce **tampered** candidates (inject a byte into one
file, drop an assertion, change one literal) to drive each rejection branch, and
the test asserts the on-disk files are restored to pristine byte-for-byte.

### Example / edge / integration / smoke tests

- **EXAMPLE** — `Transform_Set` equals the four categories (Req 2.1);
  `Alias_Table` has all 15 exact mappings (Req 3.1); `Fixer_Subset` equals the
  eight names (Req 4.1); accepted-and-passing sets `tests_modernized=true` and
  records `modernize_transforms` (Req 10.1, 10.2); reported status is "revived
  (tests modernized)" (Req 10.3); rejection reason names the failed check (Req
  9.3); writes are UTF-8 round-trippable with non-ASCII content (Req 12.3); an
  invalid verdict payload is rejected by the `EventWriter` validator built from
  the **local schema copy** fixture (Req 12.4).
- **ACTIVATION (example)** — the runner invokes the tier exactly in the
  `Blocked_By_Test` condition and not otherwise (Req 1.1, 1.2, 1.3); a non-test
  owner file defers to source rules.
- **EDGE_CASE** — requesting a fixer outside `FIXER_SUBSET` raises and changes
  nothing (Req 4.4); an unresolvable pristine set raises (Req 12.1).
- **INTEGRATION (1–2 examples)** — one representative Python 2 test snippet is
  converted by the container path and only the subset fixers are passed
  (Req 4.2); a simulated container failure raises `ModernizeError` with no file
  change (Req 12.2). These run against Docker and are kept to a minimum because
  each container run is expensive and `2to3`'s behavior does not vary across
  random inputs.
- **SMOKE** — the built command targets `python:3.12-slim` and no host
  `lib2to3` invocation path exists (Req 4.3).

### Contract tests are out of scope

`tests/test_contract.py` and the schema/fixtures are **not** modified by this
work item (Claude Code owns the additive `tests_modernized` /
`modernize_transforms` change). Our tests validate verdict payloads against the
local schema copy under `tests/modernize/fixtures/` so they pass independently
of when that external change lands.
