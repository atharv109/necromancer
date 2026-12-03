# Necromancer

Kiroween 2026 hackathon project: **revives abandoned Python packages** until their
own original test suite passes on **Python 3.13** — without ever editing the tests.

## How it works

- `probe/` — measures each candidate package's current 3.13 status inside a throwaway
  Docker container (`python:3.13-slim`), never on the host. Writes `probe/results.jsonl`.
- `engine/` — the revive loop (fix source, rerun the package's own tests, repeat).
- `dashboard/` — live view of revive runs.

## Ground rules

See `.kiro/steering/migration-policy.md` — the one policy that governs everything:

- Never modify a package's tests.
- Fix only source.
- One migration rule per change.
- A package counts as **revived** only if its original tests pass unchanged.

Every verdict was produced by engine tree 01d5171c, with tiers assigned by report.py 31046ec954 and imported by import-data.mjs 97ee3e026e
