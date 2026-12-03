# Necromancer

Kiroween 2026 hackathon project: **revives abandoned Python packages** until their
own original test suite passes on **Python 3.13** — without ever editing the tests.

## How it works

- `probe/` — measures each candidate package's current 3.13 status inside a throwaway
  Docker container (`python:3.13-slim`), never on the host. Writes `probe/results.jsonl`.
- `engine/` — the revive loop (fix source, rerun the package's own tests, repeat).
- `dashboard/` — live view of revive runs.

## Who built it

Atharv Mittal, solo, for the Kiroween 2026 hackathon. Kiro (specs, steering and
hooks in `.kiro/`) was used throughout; the commit history shows which rules it built.

## Stack

- **Engine:** Python 3.12+, managed with `uv`; `pytest`, `hypothesis` and `jsonschema` for tests and the run-event contract (`CONTRACT.md`, `contract/`).
- **Sandbox:** Docker. Every package's tests run in throwaway containers, never on the host.
- **Kiro:** spec-driven rules (`.kiro/specs`), steering (`.kiro/steering`) and hooks that block writes to test files (`.kiro/hooks`).
- **Site:** React 19, TypeScript, Vite, GSAP and Lenis, deployed on Cloudflare Pages with Pages Functions; the "Ask the ghost" box uses Workers AI.

## Run it

Engine (needs Docker running and [uv](https://docs.astral.sh/uv/)):

```sh
uv sync
uv run necro revive <package>     # one revive attempt; prints verdict, rules applied, tests before -> after
uv run pytest                     # the engine's own tests
```

Site:

```sh
cd dashboard
npm install
npm run dev                       # local dev server
npm run build && npm run preview  # production build
```

Live: https://necromancer-dashboard.pages.dev

## Ground rules

See `.kiro/steering/migration-policy.md` — the one policy that governs everything:

- Never modify a package's tests.
- Fix only source.
- One migration rule per change.
- A package counts as **revived** only if its original tests pass unchanged.

Every verdict was produced by engine tree 01d5171c, with tiers assigned by report.py 31046ec954 and imported by import-data.mjs 393e28610c
