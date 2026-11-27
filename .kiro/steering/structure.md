# Structure

```
.
├── engine/              # the revive loop (the only packaged code)
│   ├── cli.py           # `necro` entry point: `necro revive <pkg>`
│   ├── runner.py        # baseline -> (error -> rule -> tests_run)* -> verdict
│   ├── sandbox.py       # Docker: sdist extract, test runs, git clone, 2to3
│   ├── source.py        # PyPI metadata + git/sdist source resolution
│   ├── guard.py         # test-protection: SourceTree write guard + checksums
│   ├── events.py        # EventWriter: schema-validated append-only run events
│   └── rules/           # one file per migration rule (loaded via importlib)
│       ├── __init__.py  # RULE_FILES registry + first_matching_rule()
│       └── rNNN-*.py    # e.g. r001-imp-to-importlib, r002-open-u-mode, ...
├── probe/               # Python 3.13 status measurement (pre-revive triage)
│   ├── probe.py         # runs each candidate in a container -> results.jsonl
│   ├── candidates.txt   # package list, one per line (# comments allowed)
│   ├── results.jsonl    # one JSON row per probed package
│   ├── logs/            # full per-package container output
│   └── work/            # per-package scratch mounted into containers
├── dashboard/           # live view of revive runs (reads run files only)
│   └── fixtures/        # fake-but-realistic runs + packages.json for rendering
├── contract/            # JSON Schemas (draft 2020-12) — the engine<->dashboard interface
│   ├── run-event.schema.json
│   └── packages.schema.json
├── runs/                # output: runs/<run_id>/events.jsonl (append-only) + packages.json
├── tests/               # pytest suite (NOT the revived packages' tests)
│   ├── test_contract.py        # fixtures validate against schemas; seq/ts invariants
│   ├── test_guard.py           # test-protection guard
│   ├── test_rules.py / _sweep  # migration-rule behavior
│   └── test_source_resolution.py
├── .kiro/
│   ├── steering/        # always-on guidance (incl. binding migration-policy.md)
│   └── specs/           # rNNN-*.md — one spec per migration rule
├── CONTRACT.md          # human-readable run-event format (read before touching contract)
├── pyproject.toml
└── uv.lock
```

## Key boundaries

- **Contract is the only interface** between `engine/` and `dashboard/`. To change the
  run-event format, change the schemas in `contract/`, the fixtures in
  `dashboard/fixtures/`, and `tests/test_contract.py` together (see `CONTRACT.md`).
  Format changes should be **additive**; validators must accept events without new fields.
- **`runs/` is append-only.** Events are never rewritten or reordered once written;
  `seq` starts at 0 and increases by 1, `ts` strictly increases within a run.
- **Migration rule = one file in `engine/rules/` + one spec in `.kiro/specs/`.** Both
  share a `RULE_ID` (e.g. `MR-2026-001-imp-to-importlib`) and a `spec_path`. Register the
  file in `engine/rules/__init__.RULE_FILES`. A rule exposes `RULE_ID`, `TITLE`,
  `SPEC_PATH`, `matches(error_text)`, and `apply(src_dir, ctx)`.
- **Never touch test files** of a package being revived. The guard in `engine/guard.py`
  refuses writes to `tests/`, `test/`, `test_*.py`, `*_test.py`, and `conftest.py`, and
  checksum-verifies them unchanged before any verdict.
- **The host never runs untrusted package code.** Download, build, and test only inside
  Docker containers (`engine/sandbox.py`, `probe/probe.py`).
```
