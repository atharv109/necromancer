# Run event format

This is the only interface between the revive engine and the dashboard.
Change it only by changing the JSON Schemas in `contract/`, the fixtures in
`dashboard/fixtures/`, and `tests/test_contract.py` together.

## Files

- `runs/<run_id>/events.jsonl` — one revive run; one JSON object per line,
  **append-only** (events are never rewritten or reordered once written).
- `runs/packages.json` — a JSON array listing every known package.

The dashboard reads **only** these files. Live streaming will be added later by
tailing `events.jsonl`; this format must not change when that happens.

## Event envelope (every event, all types)

| field | type | meaning |
|---|---|---|
| `ts` | string | ISO 8601 UTC timestamp ending in `Z` (e.g. `2026-11-25T03:15:07Z`); **increases** across the file |
| `run_id` | string | matches the directory name `runs/<run_id>/` |
| `seq` | integer | position in the run: starts at `0`, increases by exactly 1 |
| `pkg` | string | the package this run revives |
| `type` | string | one of the event types below |

## Event types and their extra fields

```jsonc
run_started  {version, python: "3.13"}
baseline     {install_ok, collected, passed, failed, errors, first_error}
error_found  {kind: "build"|"import"|"test", message, file, line}
rule_applied {rule_id, title, spec_path, files, diff}
tests_run    {collected, passed, failed, errors, duration_s, output_tail}
test_dependency {distribution, module, rule_id, test_file?}
verdict      {status: "revived"|"partial"|"failed"|"blocked"|"already_works", reason, before, after,
              author_2to3?, tests_modernized?, modernize_transforms?, restored_to_era?, error_tail?,
              tier?}
```

- `spec_path` points at the migration rule's spec under `.kiro/specs/`.
- `diff` is unified-diff text; `files` lists the source files it touched
  (never test files — see `.kiro/steering/migration-policy.md`).
- `output_tail` is the last lines of pytest output (capped at 40).
- `test_dependency` records a PyPI `distribution` installed into the **test
  environment only** to satisfy a `module` imported by a **test file**
  (`test_file`, left byte-for-byte unchanged). It is distinct from
  `install_requires`: no package file is written, so a test-only dependency
  produces a `test_dependency` event and **no** `rule_applied` event. The
  `distribution` may differ from the import `module` (e.g. `yaml` → `PyYAML`).
  `rule_id` names the rule that requested the install
  (`MR-2026-010-missing-dependency`). See `.kiro/specs/r010-missing-dependency/`.
- `before` / `after` on `verdict` are `{passed, failed, errors}` counters.
- `revived`: the package's **original, unedited** tests all pass.
- `blocked`: a policy stops the run (e.g. the break is inside a test file).
- `partial`: progress was made but not everything passes; `failed`: no revival
  after the applied rules.
- `tests_modernized: true` + `modernize_transforms` (subset of
  `alias_rename`, `two_to_three`, `moved_import`, `open_mode`): the test
  modernizer (t001) transformed the tests, a verifier re-applied the same
  transforms to the pristine tests byte-for-byte, and the modernized suite
  passes; reported as "revived (tests modernized)". Omittable fields default
  to false/empty; events without them stay valid.

## Machine-readable contract

- `contract/run-event.schema.json` — JSON Schema (draft 2020-12), one event.
- `contract/packages.schema.json` — JSON Schema for `packages.json`
  (entries: `name`, `version`, `category` (probe category:
  `fixable`/`env`/`already_works`/`no_tests`), `status`
  (`dead`/`reviving`/`revived`/`failed`/`blocked`/`already_works`), `latest_run_id`
  (`null` until a run exists)).

## Fixtures

`dashboard/fixtures/` holds fake-but-realistic data the dashboard can render
without the engine: a `revived` run, a `failed` run, a `blocked` run, and a
`packages.json`. Timestamps inside each run span about 40 seconds so replay
mode has something to play. `tests/test_contract.py` validates every fixture
against the schemas and checks the `seq` / `ts` invariants
(`uv run pytest` from the repo root).

## Additive fields (sweep round)

- `run_started` may carry `source: {kind: "sdist"|"git", url, ref}` — where the
  package's source came from: the PyPI sdist (`ref` = its PyPI version) or a
  git checkout from the project's GitHub repo, pinned to a tag matching the
  release (`ref` = the exact tag; the engine never guesses at a commit). When
  the engine starts from the sdist and later switches to the repo (sdist has
  no tests), it appends a second `run_started` carrying the git `source`; it
  is a restart marker, and the run re-baselines there.
- `source` may carry an optional `note` (e.g. `"verified against sdist"`): set
  when `ref` names a commit sha chosen by matching the repo's newest commit at
  or before the sdist release date whose non-test files equal the sdist byte
  for byte (CRLF→LF normalized; `setup.cfg` compared as parsed INI with the
  auto-stamped `[egg_info]` section dropped).
  It may also be `"sdist missing <relpath>; present at tag <ref>"` when an
  install-time `FileNotFoundError` names a file omitted from the sdist but
  present in the release-tag checkout, causing the run to restart there.
- `tests_run` and `baseline` may carry `runner: "pytest"|"unittest"` (default
  "pytest"): which test runner produced the counts. When pytest collects 0 tests
  (exit 5), the sandbox retries the author's own suite with
  `python -m unittest discover` (patterns `test*.py` then `*test*.py`) from the
  source root; test files are never modified by this.
- `tests_run` and `baseline` may carry `runner_flags: string[]` (defaults to
  empty when absent): extra pytest flags the sandbox retried with. When pytest
  fails with `import file mismatch` (the same test module found in the source
  tree and in the installed package), the sandbox re-runs once with
  `--import-mode=importlib` and records it here. This changes how tests are
  discovered, never the tests themselves.
- `tests_run` and `baseline` may carry `failing_ids: string[]` (defaults to
  empty when absent): IDs of failing/erroring tests, pytest node IDs from the
  short test summary (the sandbox runs pytest with `-rfE`), or unittest
  `module.Class.method`.
- `verdict` may carry `restored_to_era: bool`, only on `failed`/`partial`
  verdicts of a run given an era baseline (`necro revive <pkg> --era <json>`):
  true when no test fails now that did not already fail on Python 3.8 in the
  package's release era (engine/restore.py). A separate tier: `status` is
  unchanged. Absent when no era baseline was given.
- `verdict` carries `tier` (string, added 2026-11-28; engine/tiers.py): the
  report tier, `status` unchanged. A brought-back tier (`revived`,
  `revived (tests modernized)`, `revived (behavior-matched)`, `restored to era`)
  requires at least one applied rule (`rule_applied`, or r010's
  `test_dependency`) or test transform, and, given an era baseline, a 3.13
  baseline that did not already match the era run. Otherwise `alive (matches
  era)`, `alive (behavior-verified)` (c001, no rule applied) or `alive (no rule
  applied)`. Runs written earlier have no `tier`; `probe/funnel/report.py`
  writes their audited tiers to `runs/tiers.json` for the dashboard.
- `verdict` may carry `error_tail: string[]` (at most 20): the last output
  lines, when no error line could be extracted for the `reason`.
- `verdict` may carry `author_2to3: bool` (defaults to false when absent;
  true when the run's revival chain included the r004-author-2to3 rule).
  Additive: validators must accept events without these fields.
- A new event `type` `test_dependency` (r010-missing-dependency) records a
  distribution installed into the test environment only, distinct from
  `install_requires`. Required extras: `distribution`, `module`, `rule_id`;
  optional `test_file`. Additive: the `type` enum only grew, so every pre-r010
  event still validates and no existing event gained a required field.

## Additive fields (c001 behavior-match)

For a package with **no runnable tests anywhere** (sdist and tagged git
source), the engine can judge revival by behavior instead
(`.kiro/specs/c001-behavior-match/`): a Call_Script of 20-50 bare public-API
calls with literal arguments only (no assertions, comparisons, comments or
expected values; `necro revive <pkg> --calls FILE`) is recorded twice on
python:3.8-slim with release-date dependencies, calls whose two recordings
differ are dropped, the existing rules modernize the source, and the kept
calls are replayed on 3.13.

- A new event `type` `behavior_call {index, call, recorded, replayed, matched}`:
  one per kept call; `recorded`/`replayed` are the stable repr of the return
  value, or `ExcType: message` when the call raised.
- `verdict` may carry `behavior_matched: bool` (true = "revived
  (behavior-matched)": every kept call matched and at least 10 were kept; the
  schema `status` stays `revived`), `behavior_calls_kept`,
  `behavior_calls_matched`, `behavior_calls_dropped` (ints), and on a mismatch
  `behavior_first_mismatch {index, call, recorded, replayed}`.
  Additive: all omittable; events without them stay valid.
