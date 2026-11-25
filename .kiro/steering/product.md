# Product

**Necromancer** (package name `necromancer`) is a Kiroween 2026 hackathon project
that **revives abandoned Python packages** so their own original test suite passes
on **Python 3.13** — without ever editing the tests.

## What it does

- **Probe** (`probe/`): measures each candidate package's current status on Python
  3.13 and classifies it (`fixable` / `env` / `already_works` / `no_tests`).
- **Engine** (`engine/`): the revive loop — baseline the package's tests, find the
  first error, apply one migration rule to the source, rerun the tests, repeat; then
  emit a verdict (`revived` / `partial` / `failed` / `blocked`).
- **Dashboard** (`dashboard/`): a live view of revive runs, reading only the run
  event files.

## The binding ground rules (see `.kiro/steering/migration-policy.md`)

1. **Never modify a package's tests.** The original suite is the frozen acceptance
   oracle.
2. **Fix only source** (or build metadata), never tests, fixtures, or replacement tests.
3. **One migration rule per change.**
4. A package counts as **revived** only if its original, unedited tests all pass on
   Python 3.13.

These rules are enforced in code (`engine/guard.py`), not just by convention.
