# Design — c001-behavior-match

## Overview

`c001-behavior-match` is a **verification capability**, not a migration rule. It
proves revival of a package that has NO runnable test suite by showing its
PUBLIC API behaves on Python 3.13 exactly as it did in its release era. There is
nothing for the engine's normal oracle (the package's own frozen tests) to run,
so the capability builds a *different* oracle: a recording of what the package's
own public functions did on the Python it shipped against (Python 3.8, with
dependencies pinned to the release date), and then — after the engine's existing
migration rules have modernized the source — replays the same calls on Python
3.13 and requires every kept call to produce the same result.

The capability has **no `RULE_ID`**, is **never** registered in
`engine/rules/__init__.RULE_FILES`, and makes **no source or test edits of its
own** (Req 9, Req 10.3). All source modernization remains the work of the
existing `r0NN` rules; c001 only measures the modernized source against the
recorded release-era behavior. Its code lives under `engine/behavior/`, its own
tests under `tests/behavior/` (Req 10.1, 10.2); those tests are Necromancer's own
code — normal code, not a revived package's frozen suite.

The pipeline has four stages plus an integrity guard, mirroring how the rest of
the engine is built:

1. **Call_Script** — generate a file of plain public-API calls with literal
   arguments only, then statically validate it (`callscript.py`, `validator.py`).
2. **Record** — run the validated script twice in a `python:3.8-slim` sandbox
   under the standard hardening, with dependencies resolved as of the release
   date, recording each call's result; drop any call whose result is not
   reproducible across the two runs (`record.py`).
3. **Replay** — after the migration rules have run, execute the SAME script in a
   `python:3.13-slim` sandbox and compare each kept call to the recording
   (`replay.py`).
4. **Verdict** — emit `revived (behavior-matched)` iff every kept call matches
   AND at least ten calls were kept; otherwise `failed`, reporting the first
   mismatch (`verdict.py`).

The **oracle-integrity** guard (`store.py`) stores each recording under
`runs/<run_id>/behavior/` beside a SHA-256 checksum and verifies that checksum
before the recording is used, mirroring `engine/guard.verify_checksums`
(Req 8). Nothing in Necromancer edits a recording after it is written.

Every stage runs untrusted package code **only** inside Docker containers under
the same hardening as `engine/sandbox.py` (uid 1000, `--memory 2g --cpus 1`,
`HOME=/tmp`, only the run's own work folder mounted); the host never executes
package code (Req 3.2, 3.6, 5.5). The capability **fails loudly** — a rejected
script, a sandbox failure, a checksum mismatch, or too few kept calls all raise
or produce an explicit `failed` verdict rather than a silent skip (Req 2.7,
Req 10.4, Req 8.4).

The two new verdict outcomes (`revived (behavior-matched)` and the matching
`failed`) and the supporting behavior events flow through the **existing**
run-event contract and `EventWriter`. Every contract change is **additive** per
`CONTRACT.md`: the schemas in `contract/`, the fixtures in
`dashboard/fixtures/`, and `tests/test_contract.py` change together, the event
`type` enum only grows, and no existing event gains a required field (Req 7).

### Design principles (project conventions)

- **Fail loudly, never silently.** A validator rejection, a sandbox non-zero
  exit, a checksum mismatch, or fewer than ten kept calls each raise or map to an
  explicit `failed` verdict with a descriptive message; nothing is guessed or
  half-recorded (Req 2.7, 8.4, 10.4).
- **Schema-validate at the boundary.** Every behavior event is written through
  `EventWriter`, which validates it against `contract/run-event.schema.json`
  before it reaches `events.jsonl`; an invalid event raises `ContractViolation`
  and is never written (Req 7.1, 7.5).
- **Untrusted package code runs only in Docker.** Record and Replay shell into
  containers via the same `_container_cmd` / `_run` helpers the rest of
  `engine/sandbox.py` uses; the host only reads and writes files (Req 3.6, 5.5).
- **The recording is a frozen oracle.** It is written once with a checksum and
  never edited, exactly as the package's tests are protected by `engine/guard.py`
  (Req 8.2).
- **Static analysis over execution for the validator.** The Call_Script is
  checked with Python's `ast` module and never executed to decide whether it is
  safe (Req 2.1).

## Architecture

### Where the capability sits in the revive flow

c001 engages at the one point in `engine/runner.py` where the baseline (and, if
the sdist had no tests, the git-tagged source re-baseline via `try_git_restart`)
establishes that the run has **no runnable test suite** — the `b_no_tests and
b_install_ok` branch that today writes a `failed` verdict with reason
`"no tests in sdist"` / `"no tests in source (git …)"`. When a run reaches that
branch and still has no tests after the git restart has been tried, c001 takes
over instead of emitting the bare `failed` (Req 11.2). A run that DOES have a
runnable suite never enters c001; its verdict stays the test-suite verdict the
loop already produces (Req 11.1).

Crucially, the engine's migration rules run **before** c001's Replay stage. The
capability's Call_Script and Record stages can run as soon as the source is
unpacked, but the comparison that decides the verdict happens only after the
`r0NN` rules have modernized the source, so c001 measures the *modernized* source
against the release-era recording (Req 5.1, Req 11.3).

```mermaid
flowchart TD
    A[runner: baseline] --> HAS{runnable test suite?}
    HAS -->|yes| LOOP[existing rule loop -> test-suite verdict]
    HAS -->|no, after git restart tried| C0[c001 engages]
    C0 --> GEN[callscript.generate -> Call_Script]
    GEN --> VAL[validator.validate_or_raise]
    VAL --> REC[record.record_oracle<br/>python:3.8-slim, x2, --exclude-newer release date]
    REC --> NDF[nondeterminism filter -> Recording Kept_Calls]
    NDF --> STORE[store.write_recording<br/>runs/run_id/behavior/ + checksum]
    STORE --> RULES[engine migration rules modernize source]
    RULES --> VER[store.load_verified_recording<br/>checksum re-verify]
    VER --> REP[replay.replay<br/>python:3.13-slim]
    REP --> JV[verdict.decide]
    JV -->|all kept match AND kept >= 10| OK["verdict: failed? no ->\nrevived (behavior-matched)"]
    JV -->|mismatch OR kept < 10| BAD["verdict: failed\n(+ first mismatch)"]
```

### Orchestration

A single orchestrator, `engine/behavior/__init__.py::run_behavior_match(package,
tree, ctx, w, run_id, pkg_info)`, drives the four stages and owns the
`EventWriter` calls (the runner stays the single caller that decides *whether* to
invoke it, keeping the event-writing discipline the runner already has). The
orchestrator:

1. generates and validates the Call_Script (raises on rejection — Req 2.7);
2. records the oracle (twice) and applies the nondeterminism filter (Req 3, 4);
3. stores the Recording with its checksum (Req 8.1);
4. lets the runner's existing rule loop modernize the source, then re-verifies
   the checksum and replays on 3.13 (Req 5, 8.3);
5. decides and writes the verdict and the supporting behavior events (Req 6, 7).

Stages are pure-data boundaries: generation yields a `CallScript`, recording
yields a `Recording`, replay yields a list of `ReplayedCall`, and the verdict is
a `BehaviorVerdict` payload. This keeps each stage independently testable in
`tests/behavior/` without Docker (the container calls are the only impure seams,
isolated in `record.py`/`replay.py` and exercised by a small number of
integration tests).

## Components and Interfaces

Code under `engine/behavior/`; tests under `tests/behavior/`.

```
engine/behavior/
  __init__.py     # run_behavior_match(...) orchestrator; the capability's public surface
  callscript.py   # CallScript generation over the public API with literal arguments
  validator.py    # AST-based static validator: accept pure-call scripts, reject loudly
  record.py       # Record stage: python:3.8-slim, x2 runs, --exclude-newer, nondeterminism filter
  replay.py       # Replay stage: python:3.13-slim after the rules, per-call comparison
  verdict.py      # Behavior_Verdict decision + payload shaping
  store.py        # Recording persistence + SHA-256 checksum write/verify (mirrors guard)
  model.py        # dataclasses: CallScript, Call, Recording, RecordedResult, ReplayedCall, BehaviorVerdict
  sandbox38.py    # ensure_record_image(): build/ensure the uv-capable python:3.8-slim image

tests/behavior/
  test_validator.py     # PBT: accept/reject properties over generated scripts (Req 2)
  test_callscript.py    # generation: public-only names, literal-only args (Req 1)
  test_record_repr.py   # PBT: stable-repr determinism + exception shaping (Req 3)
  test_compare.py       # PBT: Behavior_Match reflexivity/soundness (Req 5, 6)
  test_verdict.py       # PBT + example: verdict thresholds + first-mismatch (Req 6)
  test_store.py         # PBT: checksum round-trip + tamper rejection (Req 8)
  test_activation.py    # example: engages only when no runnable suite (Req 11)
  test_contract_behavior.py  # behavior events validate against the contract (Req 7)
  fixtures/
    run-event.local.schema.json  # local schema copy incl. the new behavior fields
```

### `engine/behavior/__init__.py` — orchestrator

```python
def run_behavior_match(package: str, tree: SourceTree, ctx: dict,
                       w: EventWriter, run_id: str, pkg_info: dict,
                       apply_rules) -> dict: ...
```

- `tree`: the live `SourceTree` over the unpacked source (read-only to c001).
- `ctx`: the runner context (`work`, `cname`, `sdist_root`, …) reused as-is.
- `w`: the runner's `EventWriter`; c001 writes every behavior event through it.
- `apply_rules`: a callback the runner supplies that runs the existing migration
  rules against `tree` and returns when the source is modernized. c001 invokes it
  **between** Record and Replay so it never reimplements the rule loop (Req 5.1,
  9.1, 11.3). Returns the verdict dict (same shape the runner already returns).

### `engine/behavior/callscript.py` — Call_Script generation (Req 1)

```python
def public_api(module_name: str) -> list[ApiTarget]: ...
def generate(tree: SourceTree, pkg_info: dict) -> CallScript: ...
```

- **Public_API discovery.** The top-level importable module name is derived from
  the sdist (the package's distribution/module name). Discovery of the callable
  public names is performed **inside the Record_Sandbox** (introspecting a
  package on the host would execute its import side effects), by importing the
  module and walking `dir(module)` for names **not** prefixed with an underscore
  that resolve to functions, classes, or bound/unbound methods of public classes.
  If the module defines `__all__`, it is honored as the public surface; otherwise
  the underscore rule is the filter (Req 1.4). The discovery probe emits a JSON
  list of `(qualname, arity, param_kinds)` back to the host; it calls nothing.
- **Literal argument synthesis.** For each target, `generate` emits one or more
  call lines using only `Literal_Argument` values — a small fixed pool of
  canonical literals per parameter position (e.g. `0`, `1`, `-1`, `""`,
  `"necro"`, `True`, `False`, `None`, `[]`, `{}`, `[1, 2, 3]`, `{"k": "v"}`).
  Arguments are **always** Python literal displays, never names, attribute
  accesses, operators, or nested calls (Req 1.2). The generator favors zero- and
  one-argument calls and simple literal combinations so that a meaningful number
  of calls are likely to execute without raising, which matters for the
  ten-kept-call floor (Req 6.1, 6.5).
- **No oracle in the script.** Each emitted line is a bare call statement —
  `pkg.func(args)` or `pkg.Class(args).method(args)` — on its own line. The
  script contains NO expected values, NO assertions, and NO comparisons on call
  results (Req 1.1, 1.3). Each line is tagged with a stable 1-based index used as
  the call's identity across Record and Replay.

The result is a `CallScript` (a frozen list of `Call` records plus the rendered
Python text). Generation never executes the rendered script; only the sandbox
stages do.

### `engine/behavior/validator.py` — static Call_Script validator (Req 2)

```python
class CallScriptRejected(RuntimeError): ...
def validate_or_raise(script_text: str, public_names: set[str]) -> None: ...
```

The validator is **AST-based**, not regex-based, and is deliberately chosen that
way: the forbidden set (result comparisons, `assert`, error-hiding `try/except`,
I/O-and-friends usage) is defined by Python *syntax and name binding*, not by
surface text. A regex cannot distinguish `==` inside a string literal from a real
comparison, cannot tell a bare call statement from a comparison whose operand is a
call, and cannot reliably find an `import os` hidden behind `from os import *`.
Parsing with `ast.parse` (which executes nothing — Req 2.1) and walking the tree
gives an exact, whitespace- and formatting-robust decision, consistent with how
`engine/modernize/analysis.py` already uses `ast` for structural facts.

`validate_or_raise` walks every node and ACCEPTS only when **every** top-level
statement is a bare `Expr` wrapping a `Call` whose callee resolves to a
Public_API name and **all** arguments are `Literal_Argument`s, and the module
contains **no** `Forbidden_Construct` (Req 2.2). Each check maps to a requirement:

| Rejected construct | AST shape | Req |
|---|---|---|
| `assert` statement | `ast.Assert` | 2.3 |
| result comparison | `ast.Compare` with any of `Eq, NotEq, Lt, LtE, Gt, GtE, Is, IsNot, In, NotIn` | 2.4 |
| error-hiding `try/except` | `ast.Try` (any `except` that catches and does not re-raise) | 2.5 |
| file I/O / network / subprocess / `time` / `random` | `ast.Import`/`ast.ImportFrom` of, or `ast.Name`/`ast.Attribute` referencing, `open`, `io`, `pathlib`, `os`, `socket`, `http`, `urllib`, `requests`, `subprocess`, `time`, `random` | 2.6 |
| non-literal argument | an argument node that is not a `Literal_Argument` (see Data Models) | 2.2 |
| statement that is not a bare public call | anything other than `Expr(Call(...))` on a public name | 2.2 |

On any violation it raises `CallScriptRejected` naming the offending construct and
the 1-based line number, and the orchestrator does **not** proceed to Record
(Req 2.7). Acceptance is all-or-nothing; there is no "skip the bad line".

### `engine/behavior/record.py` — Record stage + nondeterminism filter (Req 3, 4)

```python
def record_oracle(script: CallScript, tree: SourceTree, ctx: dict,
                  release_date: str, name: str) -> Recording: ...
```

- Runs the validated script **inside the Record_Sandbox** (`python:3.8-slim`
  under the standard hardening — uid 1000, `--memory 2g --cpus 1`, `HOME=/tmp`,
  only the run's work folder mounted) via the same `_container_cmd`/`_run`
  helpers pattern as `engine/sandbox.py` (Req 3.1, 3.2, 3.6).
- **Release-date dependency pinning.** The package and its dependencies are
  installed with `uv pip install --exclude-newer <Release_Date> <sdist>` so
  resolution is as of the release day, not today (Req 3.3). `Release_Date` is the
  sdist upload date already available from PyPI metadata via
  `source.sdist_before_date(pkg_info)` (it returns the upload time normalized to
  `YYYY-MM-DDThh:mm:ssZ`); c001 reuses it rather than re-deriving the date.
- **Per-call recording.** A small in-container driver imports the module, then
  executes each call line in index order inside an isolated `try/except` *that it
  owns* (this is the driver, not the Call_Script, so the Call_Script's own
  no-`try` rule is not violated), capturing for each call either:
  - the **stable `repr`** of the returned value (value case — Req 3.4), or
  - the **exception type name + message** when the call raised (`f"{type.__name__}:
    {message}"` — Req 3.5).
  The driver prints one JSON row per call to stdout, keyed by the call index; it
  performs no comparison and makes no verdict. All package code executes in the
  container; the host never runs it (Req 3.6).
- **Stable repr.** "Stable" means a `repr` that does not embed run-varying tokens.
  The driver computes `repr(value)` and then normalizes it by masking the two
  sources of spurious variation: object identity hex addresses
  (`<… at 0x7f…>` → `<… at 0xADDR>`) and, for `set`/`dict` whose iteration order
  can vary, a canonicalized form (sorted by element `repr`). A value whose `repr`
  cannot be computed records the exception from `repr` itself, so even that is
  deterministic. The exact normalization lives in one function,
  `stable_repr(value)`, shared verbatim by Record and Replay so the two sides are
  always compared on the same basis.
- **Nondeterminism filter (Req 4).** The script is executed **twice** in the
  Record_Sandbox (Req 4.1). For each call index, if the two `Recorded_Result`s are
  identical the call is **kept** with that result (Req 4.3); if they differ the
  call is **dropped** and excluded from the Recording (Req 4.2). The surviving
  `(index, call_text, Recorded_Result)` set is the `Recording` — the oracle
  (Req 4.4). Both runs install with the identical `--exclude-newer` pin, so any
  difference is genuine nondeterminism, not a resolution drift.

### `engine/behavior/replay.py` — Replay stage (Req 5)

```python
def replay(script: CallScript, recording: Recording, tree: SourceTree,
           ctx: dict, name: str) -> list[ReplayedCall]: ...
```

- Runs **after** the engine's migration rules have modernized the source
  (Req 5.1) — the orchestrator calls `apply_rules` first.
- Executes the **same** validated Call_Script inside the Replay_Sandbox
  (`python:3.13-slim`, the engine's normal target, under the standard hardening)
  (Req 5.2). It replays **only the Kept_Calls** (the indices present in the
  Recording), using the identical in-container driver and the identical
  `stable_repr`, so each `Replayed_Result` is produced in the same form as its
  `Recorded_Result` (Req 5.3).
- For each Kept_Call it compares `Replayed_Result` to the call's
  `Recorded_Result` and marks the call a `Behavior_Match` only when they are equal
  (Req 5.4). All package code runs in the container; the host never runs it
  (Req 5.5).

### `engine/behavior/verdict.py` — Behavior_Verdict (Req 6)

```python
def decide(recording: Recording,
           replayed: list[ReplayedCall]) -> BehaviorVerdict: ...
```

Pure decision over the Recording and the replay results:

- `kept = len(recording.kept_calls)`, `dropped = recording.dropped_count`,
  `matched = number of Kept_Calls whose Behavior_Match is true`.
- **`revived (behavior-matched)`** iff `matched == kept` **and** `kept >= 10`
  (Req 6.1). The verdict payload always reports `kept`, `matched`, and `dropped`
  (Req 6.2).
- Otherwise **`failed`** (Req 6.3). Two distinct failure reasons:
  - a mismatch (`matched < kept`): the payload names the **first** mismatching
    call (lowest index) with its `Recorded_Result` and its `Replayed_Result`
    (Req 6.4);
  - too few kept calls (`kept < 10`): `failed` regardless of whether every kept
    call matched (Req 6.5).

### `engine/behavior/store.py` — oracle integrity (Req 8)

```python
def write_recording(run_id: str, recording: Recording) -> Path: ...
def load_verified_recording(run_id: str) -> Recording: ...
class RecordingTampered(RuntimeError): ...
```

- `write_recording` serializes the Recording to
  `runs/<run_id>/behavior/recording.jsonl` (one JSON row per Kept_Call, append
  order = index order) and writes a sibling `recording.sha256` containing the
  SHA-256 of the recording bytes (Req 8.1). It is written **once** and never
  rewritten or overwritten (Req 8.2) — the directory is append-only like the rest
  of `runs/`.
- `load_verified_recording` re-reads the recording bytes, recomputes the SHA-256,
  and raises `RecordingTampered` unless it equals the stored digest, exactly
  mirroring `engine/guard.verify_checksums` (compare recomputed vs snapshot,
  raise on any difference) (Req 8.3). The orchestrator calls it immediately before
  the verdict; a mismatch means **no** `revived (behavior-matched)` verdict is
  emitted from that recording (Req 8.4).

### `engine/behavior/sandbox38.py` — the Record image (image provisioning)

```python
RECORD_IMAGE = "necro-uv38:3.8"
def ensure_record_image() -> None: ...
```

The Record stage needs a `python:3.8-slim` with `uv` available (for
`--exclude-newer` resolution). `ensure_record_image` builds it once if missing,
exactly like `sandbox.ensure_base_image` does for `necro-base:3.13`: probe with
`docker image inspect`, and on absence `docker build` a two-line Dockerfile
(`FROM python:3.8-slim` + `RUN pip install --no-cache-dir uv`) through the shared
`_build_image_if_missing` helper. The Replay stage reuses the engine's existing
`python:3.13-slim` (`IMAGE`) / `necro-base:3.13` images; no new 3.13 image is
needed.

## Data Models

### `Call` and `CallScript`

```python
@dataclass(frozen=True)
class Call:
    index: int          # 1-based identity, stable across Record and Replay
    text: str           # the single rendered call line, e.g. 'pkg.f(0, "x")'

@dataclass(frozen=True)
class CallScript:
    module_name: str    # the public top-level module the calls target
    calls: tuple[Call, ...]
    text: str           # the full rendered Python file (one call per line)
```

### `Literal_Argument` (validator predicate)

A `Literal_Argument` is an AST node that is one of: `ast.Constant` holding a
`str`/`int`/`float`/`bool`/`None` (and `complex`), or an `ast.List`/`ast.Tuple`/
`ast.Set`/`ast.Dict` display **every** element (and dict key/value) of which is
itself a `Literal_Argument`. A `Name`, `Attribute`, `BinOp`/`UnaryOp`, `Call`,
comprehension, starred, or keyword-with-non-literal node is **not** a
`Literal_Argument`. (Python negative numeric literals parse as
`UnaryOp(USub, Constant)`; the predicate treats `USub`/`UAdd` of a numeric
constant as a literal so `-1` is admitted, and nothing else.)

### `RecordedResult` / recording row

```python
@dataclass(frozen=True)
class RecordedResult:
    kind: str           # "value" | "raised"
    repr: str           # stable_repr(value)  when kind == "value"
                        # f"{ExcType}: {msg}"  when kind == "raised"
```

One recording row on disk (`runs/<run_id>/behavior/recording.jsonl`):

```jsonc
{"index": 1, "call": "pkg.slugify(\"Hello World\")", "kind": "value", "result": "'hello-world'"}
{"index": 2, "call": "pkg.parse(\"\")",             "kind": "raised", "result": "ValueError: empty input"}
```

### `Recording`

```python
@dataclass(frozen=True)
class Recording:
    module_name: str
    kept_calls: tuple[tuple[int, str, RecordedResult], ...]  # (index, call_text, result)
    dropped_count: int                                       # calls removed by the nondeterminism filter
```

### `ReplayedCall`

```python
@dataclass(frozen=True)
class ReplayedCall:
    index: int
    recorded: RecordedResult
    replayed: RecordedResult
    matched: bool        # recorded == replayed  (Behavior_Match)
```

### `BehaviorVerdict` (and the run-event payload)

```python
@dataclass(frozen=True)
class BehaviorVerdict:
    status: str                 # "revived" (schema status) / "failed"
    report_status: str          # "revived (behavior-matched)" | "failed"
    kept: int
    matched: int
    dropped: int
    first_mismatch: dict | None # {"index", "call", "recorded", "replayed"} on a mismatch failure
    reason: str
```

### Additive run-event contract change (Req 7)

The behavioral outcome flows through the existing `verdict` event plus one new
event `type`. Both changes are **additive** and land together across
`contract/run-event.schema.json`, `dashboard/fixtures/`, and
`tests/test_contract.py` (the contract is the only engine↔dashboard interface;
`CONTRACT.md` requires the three move together).

1. **`verdict` branch — three optional fields** (mirroring how `author_2to3` /
   `tests_modernized` were added):

   | Field | Type | Meaning |
   |---|---|---|
   | `behavior_matched` | boolean (default false) | true when the run was revived by behavioral equivalence (`revived (behavior-matched)`) |
   | `behavior_counts` | object `{kept, matched, dropped}` of non-negative integers | the kept / matched / dropped call counts (Req 6.2) |
   | `behavior_first_mismatch` | object `{index, call, recorded, replayed}` (all strings/int) | present only on a `failed` verdict caused by a mismatch (Req 6.4) |

   The `status` enum is unchanged: a behavior-matched revival still writes
   `status: "revived"`; the distinct human label `"revived (behavior-matched)"`
   is carried by the orchestrator's returned `report_status`, exactly as
   `"revived (tests modernized)"` is (it is not a new schema status value).

2. **New event `type` `behavior_call`** (optional, emitted per Kept_Call for
   dashboard auditability), with required extras `index` (int ≥ 1), `call`
   (string), `recorded` (string), `replayed` (string), and `matched` (boolean).
   Adding it only **grows** the `type` enum; every pre-c001 event still validates
   and no existing event gains a required field (Req 7.3).

All three verdict fields are omittable with the documented defaults, so existing
run events that lack them remain valid (Req 7.3). `EventWriter` validates each
event against the schema before writing; a payload that fails validation raises
`ContractViolation` and is not written (Req 7.1, 7.5). The append-only invariants
(`seq` from 0 by +1, strictly increasing `ts`) are preserved because every event
goes through the same `EventWriter.write` the runner already uses (Req 7.4).

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all
valid executions of a system — essentially, a formal statement about what the
system should do. Properties serve as the bridge between human-readable
specifications and machine-verifiable correctness guarantees.*

PBT applies well to c001's pure cores: the Call_Script generator and validator,
the `stable_repr` / exception shaping, the nondeterminism filter, the
recorded-vs-replayed comparison, the verdict threshold, and the store's
checksum round-trip are all pure functions over large input spaces with clear
universal invariants. The Docker Record/Replay execution, the image/hardening
wiring, the release-date pin, the orchestration ordering, and the activation
gating do not vary meaningfully with input and are covered by example,
integration, and smoke tests instead (see Testing Strategy).

After the prework the overlapping criteria were consolidated: the
nondeterminism filter (4.2, 4.3, 4.4) is one property; the verdict threshold
(6.1, 6.2, 6.3, 6.5) is one property; "same form" on replay (5.3) is the
`stable_repr` determinism property applied to both drivers plus the comparison
property, not a separate one.

### Property 1: Generated scripts are bare public calls with literal arguments only

*For any* set of Public_API targets, every statement of the generated
Call_Script is a bare call (`Expr(Call(...))`) to a selected public name whose
every argument is a `Literal_Argument`, and the script contains no expected
value, assertion, or comparison.

**Validates: Requirements 1.1, 1.2, 1.3, 1.4**

### Property 2: Generator output is always accepted by the validator

*For any* set of Public_API targets, the validator accepts the Call_Script the
generator produces for them (the generator can never emit a Forbidden_Construct
or a non-literal argument).

**Validates: Requirements 1.3, 2.2**

### Property 3: Any injected forbidden construct is rejected, loudly

*For any* valid Call_Script and *any* Forbidden_Construct — an `assert`, a
result comparison using any of the ten comparison operators, an error-hiding
`try`/`except`, or a reference (import, from-import, name, or attribute) to file
I/O, network, subprocess, `time`, or `random` — injecting that construct causes
the validator to raise `CallScriptRejected` naming the construct, and the
capability does not proceed to Record.

**Validates: Requirements 2.3, 2.4, 2.5, 2.6, 2.7**

### Property 4: Stable repr is deterministic and variation-masked

*For any* value, `stable_repr(value)` equals `stable_repr(value)` on repeated
evaluation and is invariant to object-identity hex addresses and to the
iteration order of sets and dicts, so the same value recorded and replayed
yields the same `Recorded_Result` form.

**Validates: Requirements 3.4, 5.3**

### Property 5: Exceptions are shaped as type name plus message

*For any* raised exception, its `Recorded_Result` is exactly
`f"{type(exc).__name__}: {message}"`, produced identically by the Record and
Replay drivers.

**Validates: Requirements 3.5, 5.3**

### Property 6: The nondeterminism filter keeps exactly the reproducible calls

*For any* pair of per-call result maps from the two Record_Sandbox runs, a call
is in the Recording with a given `Recorded_Result` if and only if its result is
identical in both runs; every call whose two results differ is excluded, and the
surviving set is the Recording.

**Validates: Requirements 4.1, 4.2, 4.3, 4.4**

### Property 7: A call matches iff its results are equal after normalization, or raised the same exception type

*For any* Kept_Call, its `ReplayedCall.matched` is true if and only if its
`Replayed_Result` equals its `Recorded_Result` after `compare.normalize`
(install paths, NumPy 2 scalar reprs), or both are `raised` with the same
exception type name (revised 2026-11-28; `engine/behavior/compare.py`).

**Validates: Requirements 5.4**

### Property 8: The verdict is behavior-matched exactly at the threshold

*For any* Recording and replay result set, the Behavior_Verdict is `revived
(behavior-matched)` if and only if every Kept_Call matched AND at least ten
calls were kept; otherwise it is `failed`; and in every case the payload reports
the kept, matched, and dropped counts.

**Validates: Requirements 6.1, 6.2, 6.3, 6.5**

### Property 9: A mismatch failure reports the first mismatching call

*For any* replay result set containing at least one mismatch, the `failed`
verdict's `behavior_first_mismatch` names the lowest-index non-matching call
together with its `Recorded_Result` and its `Replayed_Result`.

**Validates: Requirements 6.4**

### Property 10: Recording store round-trip and tamper detection

*For any* Recording, loading it back after storing returns an equal Recording
with a verified checksum; and *for any* single-byte mutation of the stored
recording bytes, the verified load raises `RecordingTampered` so no `revived
(behavior-matched)` verdict can rest on it.

**Validates: Requirements 8.1, 8.3, 8.4**

### Property 11: Legacy events remain valid under the extended contract

*For any* run event that carries none of the new behavior fields, it still
validates against the extended `run-event.schema.json`, and any c001 event
sequence written through `EventWriter` preserves the append-only invariants
(`seq` starting at 0 and increasing by exactly 1, strictly increasing `ts`).

**Validates: Requirements 7.3, 7.4**

## Error Handling

The capability fails loudly and emits no `revived (behavior-matched)` verdict on
any error (Req 10.4):

- **Validator rejection** (Req 2.7): `validate_or_raise` raises
  `CallScriptRejected` naming the Forbidden_Construct and the 1-based line. The
  orchestrator catches it, writes a `failed` verdict whose reason names the
  rejection, and never runs Record. A malformed script is rejected as a whole,
  never partially skipped.
- **Record_Sandbox failure** (Req 3.1, 3.6, 10.4): a non-zero container exit, a
  missing sdist, a dependency-resolution failure under `--exclude-newer`, or a
  timeout surfaces as a `SandboxError` (the same class `engine/sandbox.py` uses).
  The orchestrator writes a `failed` verdict with the container tail and stops;
  it does not fabricate a Recording.
- **Too few reproducible calls** (Req 6.5): when the nondeterminism filter leaves
  fewer than ten Kept_Calls, the verdict is `failed` regardless of matches, with
  a reason stating the kept count. This is a decided outcome, not an exception.
- **Replay_Sandbox failure** (Req 5.2, 5.5): handled like the Record failure — a
  `SandboxError` becomes a `failed` verdict with the container tail; no
  behavior-matched verdict is emitted.
- **Checksum mismatch** (Req 8.4): `store.load_verified_recording` raises
  `RecordingTampered` when the recomputed SHA-256 differs from the stored digest.
  The orchestrator lets it propagate (the run aborts without a verdict, and the
  runner's existing cleanup removes the partial run dir) rather than emitting any
  verdict from a tampered oracle.
- **Mismatch** (Req 6.3, 6.4): a normal `failed` verdict (not an exception)
  carrying `behavior_first_mismatch` with the first differing call and its two
  results.
- **Contract validation** (Req 7.1, 7.5): every behavior event is validated by
  `EventWriter` against `run-event.schema.json` before it is written; an invalid
  payload raises `ContractViolation` and nothing is appended.
- **Encoding**: every file c001 writes (the recording, the checksum) uses
  explicit `encoding="utf-8"`, consistent with the rest of the engine.

All exceptions propagate to the runner, which already cleans up a run directory
that aborts without a verdict (`revive()` in `engine/runner.py`).

## Testing Strategy

### Dual approach

- **Property tests** verify the pure invariants (Properties 1–11) across many
  generated inputs.
- **Unit / example / integration / smoke tests** cover the Docker-backed Record
  and Replay paths, the image/hardening/`--exclude-newer` wiring, the
  orchestration ordering, the activation gating, the contract change, and the
  error conditions.

### Property-based tests

- **Library:** `hypothesis` (already a dev dependency per the `t001` design). The
  pure cores are plain Python logic, so PBT is not implemented by hand.
- **Generators:**
  - *API targets* — small lists of `(qualname, arity)` with a mix of public and
    underscore-prefixed names and optional `__all__`, to drive the generator and
    discovery-filter properties (P1, P2).
  - *Valid Call_Scripts* — rendered from generated API targets, then mutated for
    the rejection property by injecting each Forbidden_Construct at a random line
    (P3).
  - *Values* — ints, floats, bools, `None`, strings (incl. non-ASCII), lists,
    tuples, sets, dicts, and objects with address-bearing default `repr`, to
    drive the `stable_repr` determinism and masking property (P4).
  - *Exceptions* — `(exception type, message)` pairs for the shaping property
    (P5).
  - *Result-map pairs* — two `{index: RecordedResult}` maps for the
    nondeterminism-filter property (P6).
  - *(recorded, replayed) pairs and replay sets* — for the comparison and verdict
    properties (P7, P8, P9), with generators that straddle the `kept == 10`
    boundary and guarantee at least one mismatch for P9.
  - *Recordings* — for the store round-trip and tamper property (P10), plus
    single-byte mutations of the serialized bytes.
  - *Legacy events* — verdict and other events without behavior fields for the
    backward-compatibility property (P11).
- **Config:** every property test runs **≥ 100 iterations**
  (`@settings(max_examples=100)` or higher).
- **Tagging:** each property test carries a comment in the form
  **Feature: c001-behavior-match, Property {N}: {property text}** and maps 1:1 to
  a property above.

| Property | Test (file) |
|---|---|
| P1 generated bare literal calls | `test_callscript.py` |
| P2 generator accepted by validator | `test_callscript.py` |
| P3 injected forbidden construct rejected | `test_validator.py` |
| P4 stable repr determinism/masking | `test_record_repr.py` |
| P5 exception shaping | `test_record_repr.py` |
| P6 nondeterminism filter | `test_record_repr.py` |
| P7 match iff equal | `test_compare.py` |
| P8 verdict threshold | `test_verdict.py` |
| P9 first-mismatch report | `test_verdict.py` |
| P10 store round-trip + tamper | `test_store.py` |
| P11 legacy events valid | `test_contract_behavior.py` |

### Example / edge / integration / smoke tests

- **EXAMPLE** — the validator does not execute the script (a script whose
  execution would raise or write a file is validated with no such effect — Req
  2.1); each rejection message names its construct and line and the orchestrator
  does not reach Record (Req 2.7); Record routes execution only through the
  container runner, never a host import (Req 3.6); Replay runs the identical
  script text (Req 5.2) and only through the container (Req 5.5); the orchestrator
  calls `apply_rules` **before** `replay` (Req 5.1, 11.3); each behavior event is
  written through `EventWriter` and c001 writes no `events.jsonl` directly (Req
  7.1); the extended schema declares the new optional verdict fields and the new
  `behavior_call` type, with a dashboard fixture and a `test_contract.py` case
  exercising them (Req 7.2); an invalid behavior event raises `ContractViolation`
  and appends nothing (Req 7.5); `write_recording` creates `recording.jsonl` and
  `recording.sha256` under `runs/<run_id>/behavior/` (Req 8.1) and never
  overwrites a stored recording (Req 8.2); c001 performs no `SourceTree.write` and
  leaves the package tree byte-for-byte unchanged apart from the rules' edits (Req
  9.1, 9.2, 9.3); no module in `engine/behavior` defines `RULE_ID` and the
  capability is absent from `engine.rules.RULE_FILES` (Req 10.3).
- **ACTIVATION (example)** — c001 is invoked exactly in the runner's no-runnable-
  suite branch (after the git restart has been tried) and not when a runnable
  suite exists (Req 11.1, 11.2).
- **EDGE_CASE** — the verdict is `failed` for every kept count in `0..9` even when
  `matched == kept` (the ten-call floor — Req 6.5); an empty public API or a
  script that produces zero executable calls yields `failed` (too few kept), not a
  crash.
- **INTEGRATION (1–2 examples)** — one representative package with no tests is run
  end to end: the Record stage resolves with `--exclude-newer <Release_Date>` in
  `python:3.8-slim`, the Replay stage runs in `python:3.13-slim`, and a known
  behavior-matched verdict is produced; a simulated container failure becomes a
  `failed` verdict (Req 10.4). Kept to a minimum because each container run is
  expensive and the execution path does not vary with random inputs.
- **SMOKE** — `ensure_record_image` targets a `python:3.8-slim`-derived image and
  the built Record/Replay commands carry the standard hardening args (`--user
  1000`, `--memory 2g`, `--cpus 1`, `HOME=/tmp`, only the work-folder mount — Req
  3.1, 3.2, 5.2); the capability modules import under `engine.behavior` and the
  tests live under `tests/behavior/` (Req 10.1, 10.2).

### Contract tests change together

Unlike the `t001` out-of-scope note, the c001 contract change is **in scope for
this capability**: `contract/run-event.schema.json`, `dashboard/fixtures/`, and
`tests/test_contract.py` are updated **together** with the new optional verdict
fields (`behavior_matched`, `behavior_counts`, `behavior_first_mismatch`) and the
new `behavior_call` event type, as `CONTRACT.md` requires. A behavior-specific
fixture (a `revived (behavior-matched)` run and a mismatch `failed` run) is added
under `dashboard/fixtures/`, and `test_contract.py` validates it and re-checks the
`seq`/`ts` invariants. The property test for backward compatibility (P11) runs
against the committed schema, so it does not depend on a local copy.
