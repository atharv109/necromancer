# Implementation Plan: c001-behavior-match

## Overview

This plan builds the behavioral-equivalence revival verifier under
`engine/behavior/` with tests under `tests/behavior/`, following the module
layout in `design.md`. c001 is a verification CAPABILITY, not a migration rule:
it defines no `RULE_ID`, is never registered in `engine/rules/__init__.RULE_FILES`,
and makes NO edits to any package source or test file — all source modernization
stays the work of the existing `r0NN` rules, which the orchestrator invokes
between Record and Replay (Req 9, Req 10.3).

Work proceeds bottom-up so each step builds on the previous one: the frozen data
models and the shared `stable_repr`/exception shaping first (both drivers compare
on the same basis), then the AST-based Call_Script validator and the generator,
then the Docker-backed Record stage (with the nondeterminism filter) and the
Replay stage, then the pure verdict decision and the oracle-integrity store, then
the additive run-event contract change (schema + fixtures + `tests/test_contract.py`
together, per `CONTRACT.md`), and finally the `engine/behavior/__init__.py`
orchestrator and the runner integration that engages c001 only in the
no-runnable-test-suite branch. The design's Correctness Properties (P1–P11) are
implemented as `hypothesis` property tests placed next to the code they check and
tagged exactly as the design specifies; the Docker Record/Replay paths, the
hardening/`--exclude-newer` wiring, the orchestration ordering, and the activation
gating are covered by example, integration, and smoke tests.

The design document uses concrete Python, so no implementation-language choice is
needed. Every file c001 writes uses explicit `encoding="utf-8"`, and all untrusted
package code runs ONLY inside Docker containers under the same hardening as
`engine/sandbox.py`.

## Tasks

- [x] 1. Set up the behavior package skeleton and data models
  - Create `engine/behavior/__init__.py`, `model.py`, `callscript.py`,
    `validator.py`, `record.py`, `replay.py`, `verdict.py`, `store.py`, and
    `sandbox38.py` as a package, each with `from __future__ import annotations`
    and a module docstring stating its intent and scope; none defines a `RULE_ID`.
  - In `model.py` define the frozen dataclasses from the design: `Call`
    (`index`, `text`), `CallScript` (`module_name`, `calls`, `text`),
    `RecordedResult` (`kind` in `{"value","raised"}`, `repr`), `Recording`
    (`module_name`, `kept_calls`, `dropped_count`), `ReplayedCall` (`index`,
    `recorded`, `replayed`, `matched`), and `BehaviorVerdict` (`status`,
    `report_status`, `kept`, `matched`, `dropped`, `first_mismatch`, `reason`).
  - Create `tests/behavior/__init__.py` and a `tests/behavior/fixtures/` folder
    (placeholder for the local schema copy added in task 9).
  - _Requirements: 10.1, 10.2, 10.3_

- [x] 2. Implement the shared stable_repr and exception shaping
  - [x] 2.1 Implement `stable_repr(value)` and the recorded-result shaping
    - In `record.py` (imported by both drivers) implement `stable_repr(value)`:
      compute `repr(value)`, mask object-identity hex addresses
      (`<… at 0x7f…>` → `<… at 0xADDR>`), and canonicalize `set`/`dict` whose
      iteration order can vary (sort by element `repr`); if `repr` itself raises,
      record the exception from `repr` deterministically. This one function is the
      single basis both Record and Replay compare on.
    - Implement a helper that builds a `RecordedResult`: `kind="value"` carrying
      `stable_repr(value)` for a returned value, and `kind="raised"` carrying
      exactly `f"{type(exc).__name__}: {message}"` for a raised exception.
    - _Requirements: 3.4, 3.5, 5.3_

  - [x] 2.2 Write property tests for stable_repr determinism and exception shaping
    - **Feature: c001-behavior-match, Property 4: Stable repr is deterministic and variation-masked**
    - **Validates: Requirements 3.4, 5.3**
    - **Feature: c001-behavior-match, Property 5: Exceptions are shaped as type name plus message**
    - **Validates: Requirements 3.5, 5.3**
    - Generators: ints, floats, bools, `None`, strings (incl. non-ASCII), lists,
      tuples, sets, dicts, and objects with address-bearing default `repr`; and
      `(exception type, message)` pairs. Use `@settings(max_examples=100)`.
    - _Requirements: 3.4, 3.5, 5.3_

- [x] 3. Implement the AST-based Call_Script validator
  - [x] 3.1 Implement the `Literal_Argument` predicate and `validate_or_raise`
    - In `validator.py` define `CallScriptRejected(RuntimeError)` and the
      `Literal_Argument` predicate over AST nodes: `ast.Constant` holding
      `str`/`int`/`float`/`bool`/`None`/`complex`, `UnaryOp(USub|UAdd, numeric
      Constant)` (so `-1` is admitted), and `List`/`Tuple`/`Set`/`Dict` displays
      whose every element (and dict key/value) is itself a `Literal_Argument`;
      `Name`, `Attribute`, `BinOp`, `Call`, comprehension, starred, and
      non-literal keyword nodes are NOT literals.
    - Implement `validate_or_raise(script_text, public_names)`: parse with
      `ast.parse` (executing nothing), and ACCEPT only when every top-level
      statement is a bare `Expr(Call(...))` whose callee resolves to a Public_API
      name and all arguments are `Literal_Argument`s, and the module contains no
      Forbidden_Construct. On any violation raise `CallScriptRejected` naming the
      offending construct and the 1-based line number.
    - _Requirements: 2.1, 2.2, 2.7_

  - [x] 3.2 Implement the Forbidden_Construct detectors
    - Reject `ast.Assert` (Req 2.3); reject `ast.Compare` using any of
      `Eq, NotEq, Lt, LtE, Gt, GtE, Is, IsNot, In, NotIn` (Req 2.4); reject an
      error-hiding `ast.Try` (any `except` that catches and does not re-raise)
      (Req 2.5); reject any `Import`/`ImportFrom` of, or `Name`/`Attribute`
      referencing, file I/O / network / subprocess / `time` / `random`
      (`open`, `io`, `pathlib`, `os`, `socket`, `http`, `urllib`, `requests`,
      `subprocess`, `time`, `random`) (Req 2.6). Acceptance is all-or-nothing —
      there is no "skip the bad line".
    - _Requirements: 2.3, 2.4, 2.5, 2.6, 2.7_

  - [x] 3.3 Write property tests for the validator
    - **Feature: c001-behavior-match, Property 3: Any injected forbidden construct is rejected, loudly**
    - **Validates: Requirements 2.3, 2.4, 2.5, 2.6, 2.7**
    - Generator: valid Call_Scripts, each mutated by injecting one
      Forbidden_Construct (assert / each of the ten comparison operators /
      error-hiding try-except / a reference to each forbidden module) at a random
      line; assert `CallScriptRejected` is raised naming the construct.
    - EXAMPLE: a script whose execution would raise or write a file validates with
      no such effect, proving the validator never executes the script (Req 2.1).
    - Use `@settings(max_examples=100)`.
    - _Requirements: 2.1, 2.3, 2.4, 2.5, 2.6, 2.7_

- [x] 4. Implement Call_Script generation over the public API
  - [x] 4.1 Implement `public_api` discovery and `generate`
    - In `callscript.py` implement `public_api(module_name)` returning the callable
      public targets (`qualname`, arity, param kinds). Discovery runs INSIDE the
      Record_Sandbox via a JSON-emitting probe that imports the module and walks
      `dir(module)` for names not prefixed with an underscore resolving to
      functions, classes, or methods of public classes; honor `__all__` when the
      module defines it, otherwise apply the underscore rule. The probe calls
      nothing and only emits `(qualname, arity, param_kinds)` back to the host
      (introspecting on the host would run import side effects).
    - Implement `generate(tree, pkg_info)` producing a `CallScript`: derive the
      top-level importable module name from the sdist, then for each target emit
      one or more bare call lines using ONLY `Literal_Argument` values from a fixed
      canonical pool (e.g. `0`, `1`, `-1`, `""`, `"necro"`, `True`, `False`,
      `None`, `[]`, `{}`, `[1, 2, 3]`, `{"k": "v"}`), never names/attributes/
      operators/nested calls. Favor zero- and one-argument calls so a meaningful
      number of calls execute without raising (the ten-kept-call floor). Each line
      is `pkg.func(args)` or `pkg.Class(args).method(args)` on its own line with a
      stable 1-based index; the script contains no expected values, assertions, or
      comparisons. Never execute the rendered script.
    - _Requirements: 1.1, 1.2, 1.3, 1.4_

  - [x] 4.2 Write property tests for the generator
    - **Feature: c001-behavior-match, Property 1: Generated scripts are bare public calls with literal arguments only**
    - **Validates: Requirements 1.1, 1.2, 1.3, 1.4**
    - **Feature: c001-behavior-match, Property 2: Generator output is always accepted by the validator**
    - **Validates: Requirements 1.3, 2.2**
    - Generator: small lists of `(qualname, arity)` mixing public and
      underscore-prefixed names, with and without `__all__`; assert every emitted
      statement is a bare `Expr(Call(...))` on a selected public name with
      literal-only arguments, that underscore-prefixed names are never selected,
      and that `validator.validate_or_raise` accepts the generated script. Use
      `@settings(max_examples=100)`.
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 2.2_

- [x] 5. Provision the Record image and implement the Record stage
  - [x] 5.1 Implement `sandbox38.ensure_record_image`
    - In `sandbox38.py` define `RECORD_IMAGE = "necro-uv38:3.8"` and
      `ensure_record_image()` that builds it once if missing, mirroring
      `sandbox.ensure_base_image`: probe with `docker image inspect` and on absence
      `docker build` a two-line Dockerfile (`FROM python:3.8-slim` +
      `RUN pip install --no-cache-dir uv`) through the shared
      `_build_image_if_missing` helper. The Replay stage reuses the engine's
      existing `python:3.13-slim` image; no new 3.13 image is built here.
    - _Requirements: 3.1, 3.2_

  - [x] 5.2 Implement `record_oracle` with the in-container driver
    - In `record.py` implement `record_oracle(script, tree, ctx, release_date,
      name)` running the validated script INSIDE the Record_Sandbox
      (`python:3.8-slim` via the task 5.1 image) under the standard hardening
      (uid 1000, `--memory 2g --cpus 1`, `HOME=/tmp`, only the run's work folder
      mounted), using the same `_container_cmd`/`_run` pattern as
      `engine/sandbox.py`. Install the package with
      `uv pip install --exclude-newer <release_date> <sdist>` so resolution is as
      of the Release_Date; reuse `source.sdist_before_date(pkg_info)` for the date
      rather than re-deriving it. A small in-container driver imports the module
      and executes each call line in index order inside a `try/except` the DRIVER
      owns (not the Call_Script), recording per call either `stable_repr(value)`
      (value case) or the type-name-plus-message shape (raised case), and prints
      one JSON row per call keyed by index. The driver makes no comparison and no
      verdict; all package code runs in the container, never on the host.
    - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5, 3.6_

  - [x] 5.3 Implement the nondeterminism filter
    - Run the script TWICE in the Record_Sandbox (identical `--exclude-newer`
      pin both times). For each call index, keep the call with its
      `Recorded_Result` iff the two runs produced identical results, drop it
      otherwise; assemble the surviving `(index, call_text, RecordedResult)` set
      and the `dropped_count` into a `Recording`.
    - _Requirements: 4.1, 4.2, 4.3, 4.4_

  - [x] 5.4 Write property test for the nondeterminism filter
    - **Feature: c001-behavior-match, Property 6: The nondeterminism filter keeps exactly the reproducible calls**
    - **Validates: Requirements 4.1, 4.2, 4.3, 4.4**
    - Generator: pairs of `{index: RecordedResult}` maps from two runs; assert a
      call is in the Recording with a result iff its two results are identical and
      every differing call is excluded. Use `@settings(max_examples=100)`.
    - _Requirements: 4.1, 4.2, 4.3, 4.4_

  - [x] 5.5 Write smoke tests for the Record container wiring
    - SMOKE: `ensure_record_image` targets a `python:3.8-slim`-derived image and
      the built Record command carries the standard hardening args (`--user 1000`,
      `--memory 2g`, `--cpus 1`, `HOME=/tmp`, only the work-folder mount) and the
      `--exclude-newer <Release_Date>` pin (Req 3.1, 3.2, 3.3).
    - EXAMPLE: Record routes execution only through the container runner, never a
      host import (Req 3.6).
    - _Requirements: 3.1, 3.2, 3.3, 3.6_

- [x] 6. Implement the Replay stage
  - [x] 6.1 Implement `replay`
    - In `replay.py` implement `replay(script, recording, tree, ctx, name)` that
      executes the SAME validated Call_Script inside the Replay_Sandbox
      (`python:3.13-slim`, the engine's normal target, under the standard
      hardening) using the identical in-container driver and the identical
      `stable_repr` from `record.py`. Replay ONLY the Kept_Calls (the indices in
      the Recording); for each produce a `Replayed_Result` in the same form as its
      `Recorded_Result`, compare the two, and set `ReplayedCall.matched` true iff
      they are equal. Return the list of `ReplayedCall`. All package code runs in
      the container; the host never runs it. (The orchestrator guarantees the
      migration rules have already modernized the source before this is called.)
    - _Requirements: 5.2, 5.3, 5.4, 5.5_

  - [x] 6.2 Write property test for the match decision and Replay wiring
    - **Feature: c001-behavior-match, Property 7: A call matches iff its recorded and replayed results are equal**
    - **Validates: Requirements 5.4**
    - Generator: `(recorded, replayed)` RecordedResult pairs; assert `matched` is
      true iff they are equal. Use `@settings(max_examples=100)`.
    - SMOKE/EXAMPLE: the Replay command targets `python:3.13-slim` under the
      standard hardening and runs the identical script text only through the
      container, never a host import (Req 5.2, 5.5).
    - _Requirements: 5.2, 5.3, 5.4, 5.5_

- [x] 7. Implement the Behavior_Verdict decision
  - [x] 7.1 Implement `verdict.decide`
    - In `verdict.py` implement `decide(recording, replayed) -> BehaviorVerdict`:
      `kept = len(recording.kept_calls)`, `dropped = recording.dropped_count`,
      `matched = count of Kept_Calls whose matched is true`. Emit
      `revived (behavior-matched)` (schema `status="revived"`,
      `report_status="revived (behavior-matched)"`) iff `matched == kept` AND
      `kept >= 10`; otherwise `failed`. Always report `kept`, `matched`, and
      `dropped`. On a mismatch failure (`matched < kept`) set `first_mismatch` to
      the lowest-index non-matching call with its `Recorded_Result` and
      `Replayed_Result`; on a too-few-kept failure (`kept < 10`) emit `failed`
      regardless of matches with a reason stating the kept count.
    - _Requirements: 6.1, 6.2, 6.3, 6.4, 6.5_

  - [x] 7.2 Write property + edge tests for the verdict
    - **Feature: c001-behavior-match, Property 8: The verdict is behavior-matched exactly at the threshold**
    - **Validates: Requirements 6.1, 6.2, 6.3, 6.5**
    - **Feature: c001-behavior-match, Property 9: A mismatch failure reports the first mismatching call**
    - **Validates: Requirements 6.4**
    - Generators straddle the `kept == 10` boundary and guarantee at least one
      mismatch for P9; EDGE: `failed` for every kept count in `0..9` even when
      `matched == kept`. Use `@settings(max_examples=100)`.
    - _Requirements: 6.1, 6.2, 6.3, 6.4, 6.5_

- [x] 8. Implement the oracle-integrity store
  - [x] 8.1 Implement `write_recording` and `load_verified_recording`
    - In `store.py` define `RecordingTampered(RuntimeError)`,
      `write_recording(run_id, recording)` serializing the Recording to
      `runs/<run_id>/behavior/recording.jsonl` (one JSON row per Kept_Call in index
      order, `encoding="utf-8"`) and a sibling `recording.sha256` with the SHA-256
      of the recording bytes, written once and never overwritten; and
      `load_verified_recording(run_id)` which re-reads the bytes, recomputes the
      SHA-256, and raises `RecordingTampered` unless it equals the stored digest —
      mirroring `engine/guard.verify_checksums`. A mismatch means no
      `revived (behavior-matched)` verdict may rest on that recording.
    - _Requirements: 8.1, 8.2, 8.3, 8.4_

  - [x] 8.2 Write property test for the store round-trip and tamper detection
    - **Feature: c001-behavior-match, Property 10: Recording store round-trip and tamper detection**
    - **Validates: Requirements 8.1, 8.3, 8.4**
    - Generator: Recordings, plus single-byte mutations of the serialized bytes;
      assert load-after-store returns an equal Recording and that any single-byte
      mutation makes the verified load raise `RecordingTampered`. EXAMPLE:
      `write_recording` creates both files under `runs/<run_id>/behavior/` and
      never overwrites a stored recording (Req 8.2). Use `@settings(max_examples=100)`.
    - _Requirements: 8.1, 8.2, 8.3, 8.4_

- [x] 9. Checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [x] 10. Extend the run-event contract additively (schema + fixtures + tests)
  - [x] 10.1 Add the behavior fields and event type, with fixtures and contract test
    - In `contract/run-event.schema.json`, add to the `verdict` branch three
      OPTIONAL fields: `behavior_matched` (boolean, default false),
      `behavior_counts` (object `{kept, matched, dropped}` of non-negative
      integers), and `behavior_first_mismatch` (object
      `{index, call, recorded, replayed}`). Leave the `status` enum unchanged
      (behavior-matched revival still writes `status="revived"`; the human label is
      carried by `report_status`). Add the new event `type` `behavior_call` with
      required extras `index` (int ≥ 1), `call`, `recorded`, `replayed` (strings)
      and `matched` (boolean) — the `type` enum only grows and no existing event
      gains a required field.
    - Add a behavior-specific fixture under `dashboard/fixtures/` (a
      `revived (behavior-matched)` run and a mismatch `failed` run) plus the
      supporting `packages.json`, and update `tests/test_contract.py` to validate
      it and re-check the `seq`/`ts` invariants. Update the three together per
      `CONTRACT.md`; the change MUST be additive so events lacking the new fields
      stay valid.
    - Also place a local schema copy `run-event.local.schema.json` under
      `tests/behavior/fixtures/` (incl. the new fields) so this capability's own
      tests can validate payloads independently.
    - _Requirements: 7.1, 7.2, 7.3, 7.4, 7.5_

  - [x] 10.2 Write property test for backward-compatible events
    - **Feature: c001-behavior-match, Property 11: Legacy events remain valid under the extended contract**
    - **Validates: Requirements 7.3, 7.4**
    - Generator: verdict and other events carrying none of the new behavior
      fields; assert each validates against the extended
      `contract/run-event.schema.json` (the committed schema), and that a c001
      event sequence written through `EventWriter` preserves the append-only
      invariants (`seq` from 0 by +1, strictly increasing `ts`). Use
      `@settings(max_examples=100)`.
    - _Requirements: 7.3, 7.4_

- [x] 11. Implement the orchestrator and emit behavior events
  - [x] 11.1 Implement `run_behavior_match`
    - In `engine/behavior/__init__.py` implement
      `run_behavior_match(package, tree, ctx, w, run_id, pkg_info, apply_rules) ->
      dict` driving the four stages and owning the `EventWriter` calls: generate
      and validate the Call_Script (catch `CallScriptRejected` → write a `failed`
      verdict naming the rejection, never run Record — Req 2.7); call
      `ensure_record_image`, record the oracle twice and apply the nondeterminism
      filter; `store.write_recording`; invoke the `apply_rules` callback so the
      existing migration rules modernize the source (c001 never reimplements the
      rule loop and makes no edits itself — Req 9); `store.load_verified_recording`
      (re-verify checksum), then `replay`, then `verdict.decide`. Write every
      behavior event through `w` (the runner's `EventWriter`): one `behavior_call`
      per Kept_Call and the final `verdict` carrying `behavior_matched`,
      `behavior_counts`, and (on a mismatch) `behavior_first_mismatch`, returning
      the verdict dict with `report_status`. Fail loudly on any SandboxError or
      `RecordingTampered` (no `revived (behavior-matched)` verdict on error).
    - _Requirements: 5.1, 6.2, 7.1, 7.5, 8.3, 8.4, 9.1, 9.3, 10.4, 11.3_

  - [x] 11.2 Write example tests for orchestration ordering and policy
    - EXAMPLE: the orchestrator calls `apply_rules` BEFORE `replay`
      (Req 5.1, 11.3); each behavior event is written through `EventWriter` and
      c001 writes no `events.jsonl` directly (Req 7.1); an invalid behavior event
      raises `ContractViolation` and appends nothing (Req 7.5); c001 performs no
      `SourceTree.write` and leaves the package tree byte-for-byte unchanged apart
      from the rules' edits (Req 9.1, 9.2, 9.3); no module in `engine/behavior`
      defines `RULE_ID` and the capability is absent from `engine.rules.RULE_FILES`
      (Req 10.3); a simulated container failure becomes a `failed` verdict and a
      checksum mismatch propagates with no behavior-matched verdict (Req 10.4).
    - _Requirements: 5.1, 7.1, 7.5, 9.1, 9.2, 9.3, 10.3, 10.4, 11.3_

- [x] 12. Wire the capability into the runner (activation gating)
  - [x] 12.1 Engage c001 in the no-runnable-suite branch
    - In `engine/runner.py`, at the `b_no_tests and b_install_ok` branch that today
      emits a `failed` verdict with reason `"no tests in sdist"` /
      `"no tests in source (git …)"` AFTER `try_git_restart` has been tried, call
      `run_behavior_match(...)` instead of emitting the bare `failed`, passing an
      `apply_rules` callback that runs the existing migration-rule loop against the
      tree. A run that DOES have a runnable suite never enters c001; its verdict
      stays the test-suite verdict the loop already produces. c001 must never
      replace a test-suite verdict with a Behavior_Verdict.
    - _Requirements: 11.1, 11.2, 11.3_

  - [x] 12.2 Write activation tests
    - ACTIVATION (example): c001 is invoked exactly in the runner's
      no-runnable-suite branch (after the git restart has been tried) and NOT when
      a runnable suite exists; the test-suite verdict is never replaced
      (Req 11.1, 11.2, 11.3).
    - _Requirements: 11.1, 11.2, 11.3_

- [x] 13. Final checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

## Notes

- Tasks marked with `*` are optional (test-related) and can be skipped for a
  faster MVP; core implementation tasks are never optional.
- Each task references the specific requirement sub-clauses it satisfies for
  traceability.
- Property tests (P1–P11) validate the pure cores — the generator, the validator,
  `stable_repr`/exception shaping, the nondeterminism filter, the match decision,
  the verdict threshold, the store checksum round-trip, and backward-compatible
  events — and are tagged `Feature: c001-behavior-match, Property {N}: …` next to
  the code they check. Example, edge, integration, and smoke tests cover the
  Docker-backed Record/Replay paths, the hardening/`--exclude-newer` wiring, the
  orchestration ordering, the activation gating, and the contract change.
- c001 makes NO package source or test edits: all source modernization is the
  work of the existing migration rules, invoked via the `apply_rules` callback
  between Record and Replay (Req 9). The capability defines no `RULE_ID` and is
  never registered in `engine/rules/__init__.RULE_FILES` (Req 10.3).
- The contract change in task 10 is additive and lands together across
  `contract/run-event.schema.json`, `dashboard/fixtures/`, and
  `tests/test_contract.py`, per `CONTRACT.md` — the contract is the only
  engine↔dashboard interface.
- All tests are Necromancer's OWN tests under `tests/behavior/` (normal code), not
  a revived package's frozen suite, so the migration policy's "never edit tests"
  rule does not apply to them.
- The Record/Replay integration tests require Docker and are kept minimal because
  each container run is expensive and the execution path does not vary with random
  inputs.

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1"] },
    { "id": 1, "tasks": ["2.1"] },
    { "id": 2, "tasks": ["2.2", "3.1"] },
    { "id": 3, "tasks": ["3.2"] },
    { "id": 4, "tasks": ["3.3", "4.1"] },
    { "id": 5, "tasks": ["4.2", "5.1"] },
    { "id": 6, "tasks": ["5.2"] },
    { "id": 7, "tasks": ["5.3"] },
    { "id": 8, "tasks": ["5.4", "5.5", "6.1"] },
    { "id": 9, "tasks": ["6.2", "7.1"] },
    { "id": 10, "tasks": ["7.2", "8.1"] },
    { "id": 11, "tasks": ["8.2"] },
    { "id": 12, "tasks": ["9"] },
    { "id": 13, "tasks": ["10.1"] },
    { "id": 14, "tasks": ["10.2", "11.1"] },
    { "id": 15, "tasks": ["11.2", "12.1"] },
    { "id": 16, "tasks": ["12.2"] },
    { "id": 17, "tasks": ["13"] }
  ]
}
```
