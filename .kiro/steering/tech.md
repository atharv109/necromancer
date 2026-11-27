# Tech

## Stack

- **Language:** Python. Project requires `>=3.12`; the target revival runtime is
  **Python 3.13**. Code uses modern typing (`from __future__ import annotations`,
  `str | None`, `Path.is_relative_to`).
- **Packaging / build:** `setuptools>=68` (`setuptools.build_meta`), configured in
  `pyproject.toml`. Only `engine*` is packaged. Console script: `necro = engine.cli:main`.
- **Dependency / env manager:** **uv** (`uv.lock`, `.python-version`). Run everything
  through `uv run`.
- **Runtime dependency:** `jsonschema>=4.23` (validates run events against the contract).
- **Dev dependencies:** `pytest>=8.3`, `jsonschema>=4.23`.
- **Sandbox:** **Docker** is required. All candidate package code is downloaded,
  built, and run inside throwaway containers (`python:3.13-slim`, plus derived
  `necro-base:3.13`, `necro-git:3.13`, and `python:3.12-slim` for 2to3) — never on
  the host. Containers run as uid 1000, `--memory 2g --cpus 1`, `HOME=/tmp`, with only
  the run's own work folder mounted.

## Common commands

Run from the repo root.

```bash
# Install / sync the environment
uv sync

# Run the full test suite (testpaths = ["tests"])
uv run pytest

# Run a single test file
uv run pytest tests/test_contract.py

# Revive one package (baseline -> rule loop -> verdict)
uv run necro revive <package-name>

# Probe candidates: full container run -> probe/results.jsonl
python probe/probe.py

# Re-parse saved probe logs without re-running containers
python probe/probe.py --from-logs
```

## Conventions

- **Fail loudly, never silently.** The engine crashes with a clear message rather than
  guessing or half-fixing; a broken migration rule is skipped, not allowed to win.
- **Schema-validate at the boundary.** Every run event is validated against
  `contract/run-event.schema.json` before being written; invalid events raise
  `ContractViolation`.
- **Regex-driven parsing** of pytest and pip output; keep patterns narrow and tested.
- Module docstrings state intent and scope; migration rules document explicitly what
  they may and may not do, and refuse to widen scope to force a pass.
- Write files with explicit `encoding="utf-8"`.
