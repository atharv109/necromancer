# Requirements Document
# Requirements — c001-behavior-match
**Capability ID:** `c001-behavior-match`
**Spec path (as recorded in events):** `.kiro/specs/c001-behavior-match.md`

## Introduction

Some abandoned Python packages have NO runnable test suite: the author shipped
no tests, or the tests cannot be collected or discovered at all. The engine's
normal revive loop depends on the package's own frozen tests as the acceptance
oracle, so for these packages it can only report `failed` ("no tests in
source"). There is nothing to run, and therefore nothing to prove revival
against.

This capability (c001) proves revival of such a package WITHOUT a test suite, by
BEHAVIORAL EQUIVALENCE to the package's own release era. Instead of running the
author's tests, it exercises the package's public API with a generated script of
plain calls, records what each call did on the package's ORIGINAL Python
(Python 3.8) with dependencies pinned to the release date, then — after the
engine's migration rules have modernized the source — replays the same calls on
Python 3.13 and checks that every kept call produced the same result. The
recording from the release era is the oracle; a package is revived only when its
modern behavior matches that recorded behavior.

c001 is NOT a migration rule. It has no `RULE_ID`, it is never registered in
`engine/rules/__init__.RULE_FILES`, and it makes NO source edits of its own. It
is a verification capability whose code lives in `engine/behavior/` with tests in
`tests/behavior/` (Necromancer's own tests, which are normal code). It plugs into
the existing revive flow AFTER the engine's migration rules have run: the rules
modernize the source exactly as they do today, and c001 then verifies the
modernized source behaves as the release-era package did.

The capability has four stages — Call_Script (generation and validation),
Record (the oracle), Replay, and Verdict — plus an oracle-integrity rule that
protects recordings the same way `engine/guard.py` protects a package's tests.

Every stage runs untrusted package code ONLY inside Docker containers, under the
same hardening conventions as `engine/sandbox.py` (uid 1000, `--memory 2g
--cpus 1`, `HOME=/tmp`, only the run's own work folder mounted); the host never
runs package code. The capability fails loudly rather than guessing or silently
skipping, and every event it emits is schema-validated against the run-event
contract before being written to the append-only `runs/<run_id>/events.jsonl`.

The two new verdict outcomes (`revived (behavior-matched)` and the matching
`failed`) and the new behavior events flow through the EXISTING run-event
contract and `EventWriter`. The contract change is ADDITIVE, consistent with
`CONTRACT.md`: validators must still accept events without the new fields, the
event `type` enum only grows, and no existing event gains a required field.

## Glossary

- **Public_API**: The names a package exposes for callers — the public functions,
  classes, and methods reachable from the package's importable top-level module
  (names not prefixed with an underscore). The Call_Script calls only these.
- **Call_Script**: A generated Python file of plain calls to the Public_API. Each
  line is a single call of a public function or method using LITERAL arguments
  only (string, number, boolean, `None`, and literal list/tuple/dict/set of such
  literals). It contains NO expected values, NO assertions, NO result
  comparisons, and performs no I/O of its own.
- **Literal_Argument**: An argument that is a Python literal — a string, numeric,
  boolean, or `None` constant, or a list/tuple/dict/set display whose every
  element is itself a Literal_Argument. A name reference, attribute access,
  operator expression, or nested call is NOT a Literal_Argument.
- **Call_Script_Validator**: The static checker that accepts a Call_Script only
  when every line is a bare public call with Literal_Arguments and the script
  contains none of the forbidden constructs; otherwise it rejects the script
  loudly. It never executes the script.
- **Forbidden_Construct**: Any of: an `assert` statement; a result comparison
  (`==`, `!=`, `<`, `<=`, `>`, `>=`, `is`, `is not`, `in`, `not in`) used on a
  call result; a `try`/`except` that swallows or hides an error; or any use of
  file I/O, network, subprocess, `time`, or `random`. Presence of any
  Forbidden_Construct makes the script rejected.
- **Record_Sandbox**: The `python:3.8-slim` Docker container, under the standard
  hardening, in which the validated Call_Script is executed to build the oracle.
- **Replay_Sandbox**: The `python:3.13-slim` Docker container (the same Python the
  rest of the engine targets), under the standard hardening, in which the same
  Call_Script is executed after the migration rules have been applied.
- **Release_Date**: The upload date of the package release being revived, taken
  from the PyPI metadata the engine already resolves. It is the date used to pin
  the Record_Sandbox's dependency resolution.
- **Excluded_Newer_Resolution**: Dependency resolution performed with
  `uv --exclude-newer <Release_Date>`, so the package and its dependencies are
  resolved AS OF the Release_Date rather than to today's latest versions.
- **Recorded_Result**: For one call, either a stable `repr` of the value the call
  returned, or — when the call raised — the exception type name together with the
  exception message. It is the per-call unit of the oracle.
- **Nondeterminism_Filter**: The rule that runs the Call_Script TWICE in the
  Record_Sandbox and DROPS any call whose Recorded_Result differs between the two
  runs, so only reproducible calls survive into the oracle.
- **Recording**: The surviving set of `(call, Recorded_Result)` entries after the
  Nondeterminism_Filter — the oracle. It is stored under
  `runs/<run_id>/behavior/` with a checksum and is never edited by anything in
  Necromancer.
- **Kept_Call**: A call that survived the Nondeterminism_Filter and is therefore
  present in the Recording with a Recorded_Result.
- **Dropped_Call**: A call removed by the Nondeterminism_Filter because its
  Recorded_Result differed between the two Record_Sandbox runs.
- **Replayed_Result**: The Recorded_Result form (stable `repr`, or exception type
  plus message) produced for a Kept_Call when the Call_Script runs in the
  Replay_Sandbox.
- **Behavior_Match**: The condition that a Kept_Call's Replayed_Result equals its
  Recorded_Result.
- **Behavior_Verdict**: The outcome of the capability: `revived
  (behavior-matched)` when every Kept_Call matches and at least ten calls were
  kept, otherwise `failed`.
- **Checksum**: The SHA-256 digest of a stored Recording, written beside it and
  verified before the Recording is used for a Behavior_Verdict, mirroring the
  guard/checksum pattern in `engine/guard.py`.
- **Behavior_Match_Capability**: The c001 capability as a whole — its code under
  `engine/behavior/`, exposing the Call_Script generation and validation, the
  Record, Replay, and Verdict stages, and the oracle-integrity checks.

## Requirements

### Requirement 1: Generate a call script over the public API

**User Story:** As a maintainer, I want a script of plain public-API calls
generated for a package that has no tests, so that there is something to exercise
the package with for behavioral comparison.

#### Acceptance Criteria

1. WHEN the Behavior_Match_Capability generates a Call_Script for a package THEN
   THE Behavior_Match_Capability SHALL emit a Python file in which every line is a
   single call to a Public_API function or method.
2. WHEN the Behavior_Match_Capability emits a call THEN THE
   Behavior_Match_Capability SHALL use only Literal_Arguments as that call's
   arguments.
3. THE Behavior_Match_Capability SHALL emit a Call_Script that contains no
   expected values, no assertions, and no comparisons on call results.
4. WHEN the Behavior_Match_Capability selects names to call THEN THE
   Behavior_Match_Capability SHALL restrict the selection to names reachable from
   the package's importable top-level module that are not prefixed with an
   underscore.

### Requirement 2: Statically validate the call script

**User Story:** As a maintainer, I want every call script statically validated
before it is ever run, so that the oracle is built only from pure calls and a
malformed or unsafe script is rejected loudly rather than silently skipped.

#### Acceptance Criteria

1. WHEN the Call_Script_Validator checks a Call_Script THEN THE
   Call_Script_Validator SHALL analyze the script statically AND SHALL NOT execute
   the script.
2. WHEN every statement in a Call_Script is a bare call to a Public_API name whose
   arguments are all Literal_Arguments AND the script contains no
   Forbidden_Construct THEN THE Call_Script_Validator SHALL accept the Call_Script.
3. IF a Call_Script contains an `assert` statement THEN THE Call_Script_Validator
   SHALL reject the Call_Script.
4. IF a Call_Script contains a result comparison operator (`==`, `!=`, `<`, `<=`,
   `>`, `>=`, `is`, `is not`, `in`, or `not in`) THEN THE Call_Script_Validator
   SHALL reject the Call_Script.
5. IF a Call_Script contains a `try`/`except` construct that swallows or hides an
   error THEN THE Call_Script_Validator SHALL reject the Call_Script.
6. IF a Call_Script references file I/O, network access, subprocess execution, the
   `time` module, or the `random` module THEN THE Call_Script_Validator SHALL
   reject the Call_Script.
7. WHEN the Call_Script_Validator rejects a Call_Script THEN THE
   Call_Script_Validator SHALL fail loudly by raising an error that names the
   Forbidden_Construct or the offending line AND SHALL NOT proceed to the Record
   stage.

### Requirement 3: Record the oracle on the release-era Python

**User Story:** As a maintainer, I want each call's release-era behavior recorded
on Python 3.8 with release-date dependencies, so that there is a faithful oracle
of how the package behaved when it was alive.

#### Acceptance Criteria

1. WHEN the Behavior_Match_Capability records the oracle THEN THE
   Behavior_Match_Capability SHALL execute the validated Call_Script inside the
   Record_Sandbox running `python:3.8-slim`.
2. WHEN the Behavior_Match_Capability runs the Record_Sandbox THEN THE
   Behavior_Match_Capability SHALL apply the same container hardening as
   `engine/sandbox.py`: user id 1000, `--memory 2g`, `--cpus 1`, `HOME=/tmp`, and
   only the run's own work folder mounted.
3. THE Behavior_Match_Capability SHALL resolve the package and its dependencies
   for the Record_Sandbox using Excluded_Newer_Resolution pinned to the
   Release_Date.
4. WHEN a call returns a value THEN THE Behavior_Match_Capability SHALL record that
   call's Recorded_Result as a stable `repr` of the returned value.
5. WHEN a call raises THEN THE Behavior_Match_Capability SHALL record that call's
   Recorded_Result as the raised exception's type name together with the exception
   message.
6. THE Behavior_Match_Capability SHALL execute all package code for the Record
   stage inside the Record_Sandbox container AND SHALL NOT execute package code on
   the host.

### Requirement 4: Filter nondeterministic calls out of the oracle

**User Story:** As a maintainer, I want calls whose results are not reproducible
dropped from the oracle, so that behavioral comparison is not defeated by
nondeterministic output.

#### Acceptance Criteria

1. WHEN the Behavior_Match_Capability records the oracle THEN THE
   Behavior_Match_Capability SHALL execute the Call_Script twice in the
   Record_Sandbox.
2. IF a call's Recorded_Result differs between the two Record_Sandbox runs THEN
   THE Behavior_Match_Capability SHALL drop that call as a Dropped_Call AND SHALL
   exclude it from the Recording.
3. WHEN a call's Recorded_Result is identical across both Record_Sandbox runs THEN
   THE Behavior_Match_Capability SHALL keep that call as a Kept_Call in the
   Recording with that Recorded_Result.
4. WHEN the Nondeterminism_Filter completes THEN THE Behavior_Match_Capability
   SHALL treat the surviving Kept_Calls and their Recorded_Results as the
   Recording, which is the oracle.

### Requirement 5: Replay on Python 3.13 after the migration rules

**User Story:** As a maintainer, I want the same calls replayed on Python 3.13
against the modernized source, so that modern behavior is measured against the
recorded release-era behavior.

#### Acceptance Criteria

1. THE Behavior_Match_Capability SHALL run the Replay stage AFTER the engine's
   migration rules have been applied to the package source.
2. WHEN the Behavior_Match_Capability replays THEN THE Behavior_Match_Capability
   SHALL execute the SAME validated Call_Script inside the Replay_Sandbox running
   `python:3.13-slim` under the standard container hardening.
3. WHEN the Behavior_Match_Capability replays a Kept_Call THEN THE
   Behavior_Match_Capability SHALL produce that call's Replayed_Result in the same
   form as its Recorded_Result (a stable `repr`, or an exception type name with
   message).
4. WHEN the Behavior_Match_Capability has a Recorded_Result and a Replayed_Result
   for a Kept_Call THEN THE Behavior_Match_Capability SHALL compare the two AND
   SHALL mark the call as a Behavior_Match only when they are equal after
   normalizing install paths (`/tmp/venv` vs `/tmp/.local` site-packages) and
   NumPy 2 scalar reprs (`np.float64(x)` -> `x`), OR when both raised the same
   exception type (the message may differ). (Revised 2026-11-28 by the project
   lead: CPython rewords builtin errors between 3.8 and 3.13.)
5. THE Behavior_Match_Capability SHALL execute all package code for the Replay
   stage inside the Replay_Sandbox container AND SHALL NOT execute package code on
   the host.

### Requirement 6: Emit the behavioral verdict

**User Story:** As a maintainer, I want a clear behavior-matched verdict that
reports how many calls were kept, matched, and dropped, so that a revival by
behavioral equivalence is as auditable as a revival by tests.

#### Acceptance Criteria

1. WHEN every Kept_Call is a Behavior_Match AND at least ten calls were kept THEN
   THE Behavior_Match_Capability SHALL emit the Behavior_Verdict `revived
   (behavior-matched)`.
2. WHEN the Behavior_Match_Capability emits a Behavior_Verdict THEN THE
   Behavior_Match_Capability SHALL report the count of calls kept, the count of
   calls matched, and the count of calls dropped.
3. IF at least one Kept_Call is not a Behavior_Match, OR fewer than ten calls were
   kept, THEN THE Behavior_Match_Capability SHALL emit the Behavior_Verdict
   `failed`.
4. WHEN the Behavior_Verdict is `failed` because of a mismatch THEN THE
   Behavior_Match_Capability SHALL report the FIRST mismatching call together with
   its Recorded_Result and its Replayed_Result.
5. WHEN fewer than ten calls were kept THEN THE Behavior_Match_Capability SHALL
   emit the Behavior_Verdict `failed` regardless of whether every Kept_Call
   matched.

### Requirement 7: Carry the new outcomes through the run-event contract

**User Story:** As a maintainer, I want the behavioral verdict and its supporting
events to flow through the existing run-event contract and EventWriter, so that
the dashboard reads them without a breaking format change.

#### Acceptance Criteria

1. THE Behavior_Match_Capability SHALL write every behavior event through the
   existing `EventWriter` so that each event is schema-validated against the
   run-event contract before being written.
2. WHEN the Behavior_Match_Capability extends the run-event contract to carry the
   behavioral verdict and its kept/matched/dropped counts and first-mismatch
   detail THEN THE change SHALL be additive: the schemas in `contract/`, the
   fixtures in `dashboard/fixtures/`, and `tests/test_contract.py` SHALL be
   changed together as `CONTRACT.md` requires.
3. WHEN the contract is extended for this capability THEN existing run events that
   lack the new behavior fields SHALL remain valid against the schema.
4. WHEN the Behavior_Match_Capability appends events to
   `runs/<run_id>/events.jsonl` THEN THE events SHALL preserve the append-only
   invariants: `seq` starts at 0 and increases by exactly 1, and `ts` strictly
   increases within the run.
5. IF an event the Behavior_Match_Capability constructs fails schema validation at
   the boundary THEN THE Behavior_Match_Capability SHALL fail loudly AND SHALL NOT
   write the invalid event.

### Requirement 8: Protect the recording as the oracle (integrity)

**User Story:** As a maintainer, I want the recording treated as an untouchable
oracle with a verified checksum, so that a behavior-matched verdict cannot rest on
a recording that was altered after it was made.

#### Acceptance Criteria

1. WHEN the Behavior_Match_Capability stores a Recording THEN THE
   Behavior_Match_Capability SHALL store it under `runs/<run_id>/behavior/`
   together with a Checksum of the Recording.
2. THE Behavior_Match_Capability SHALL NOT edit, rewrite, or overwrite a stored
   Recording after it is written.
3. WHEN the Behavior_Match_Capability is about to use a Recording for a
   Behavior_Verdict THEN THE Behavior_Match_Capability SHALL recompute the
   Recording's Checksum AND SHALL verify it equals the stored Checksum before the
   Recording is used, mirroring the checksum verification in `engine/guard.py`.
4. IF the recomputed Checksum does not equal the stored Checksum THEN THE
   Behavior_Match_Capability SHALL fail loudly AND SHALL NOT emit a
   `revived (behavior-matched)` verdict from that Recording.

### Requirement 9: Make no source or test edits (policy)

**User Story:** As a maintainer, I want this capability bound by the migration
policy, so that verification never becomes a disguised edit of the package.

#### Acceptance Criteria

1. THE Behavior_Match_Capability SHALL make no edits to the package source; all
   source modernization SHALL remain the work of the engine's existing migration
   rules.
2. THE Behavior_Match_Capability SHALL make no edits to the package's test files,
   fixtures, or any package file.
3. WHERE the package source must change for behavior to match THEN THE
   Behavior_Match_Capability SHALL rely solely on the engine's migration rules
   applied before the Replay stage AND SHALL NOT perform the change itself.

### Requirement 10: Placement and fail-loudly convention

**User Story:** As a maintainer, I want the capability to live where the structure
rules say and to fail loudly like the rest of the engine, so that it is
consistent with the codebase.

#### Acceptance Criteria

1. THE Behavior_Match_Capability's implementation SHALL reside under
   `engine/behavior/`.
2. THE Behavior_Match_Capability's own tests SHALL reside under `tests/behavior/`.
3. THE Behavior_Match_Capability SHALL NOT define a `RULE_ID` AND SHALL NOT be
   registered in `engine/rules/__init__.RULE_FILES`.
4. WHEN the Behavior_Match_Capability encounters an error it cannot handle THEN THE
   Behavior_Match_Capability SHALL fail loudly with a clear message AND SHALL NOT
   silently skip the failure or emit a `revived (behavior-matched)` verdict.

### Requirement 11: Engage only when there is no runnable test suite

**User Story:** As a maintainer, I want behavioral matching used only for packages
that have no runnable tests, so that packages with a usable test suite are still
revived by their own frozen tests.

#### Acceptance Criteria

1. WHEN a revive run has a runnable test suite THEN THE Behavior_Match_Capability
   SHALL NOT replace the test-suite verdict with a Behavior_Verdict.
2. WHERE a revive run has no runnable test suite THEN THE Behavior_Match_Capability
   SHALL perform the Call_Script, Record, Replay, and Verdict stages for that run.
3. THE Behavior_Match_Capability SHALL run its Replay stage only after the engine's
   migration rules have run for that revive run.
