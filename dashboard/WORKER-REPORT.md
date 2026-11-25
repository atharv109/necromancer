# WORKER-REPORT.md — Track B, Necromancer dashboard (Kiroween 2026)

## Build result

- **`npm run build` passes with zero type errors** (`tsc -b && vite build`, Vite 7 + React 19 +
  TypeScript 5.9, strict mode).
- Verified against the production build served by `vite preview` (screenshot script starts it
  via Vite's JS API), not the dev server.

## Screenshots (Playwright, exactly 1920×1080, deviceScaleFactor 1)

| file | route | note |
|---|---|---|
| `dashboard/screenshots/graveyard.png` | `/` | tombstones styled per status; legend inside the 60px safe area |
| `dashboard/screenshots/pathtools-replay.png` | `/pkg/pathtools?replay=2026-11-25-pathtools&speed=2` | taken after `waitForSelector('[data-replay-state="complete"]')` — i.e. after the ~20s replay finished (run spans 40s at 1×) |
| `dashboard/screenshots/flask-cache.png` | `/pkg/Flask-Cache` | final blocked state |

Screenshots are reproducible with `npm run shots` (requires `npx playwright install
chromium` once).

## What was built

- `/` graveyard: one tombstone per `packages.json` entry (name + version), styled by status:
  dead = plain grey stone; **reviving** = pulsing ember; **revived** = the one green
  (`#37d67e`); **failed** = cracked stone + the one red (`#e5484d`); **blocked** = grey stone
  with a **padlock icon** and dashed border, visibly distinct from failed. Click opens the
  package page; when `latest_run_id` exists the link carries
  `?replay=<run_id>&speed=2` per the brief.
- `/pkg/<name>`: four panes in order (I error_found kind/message/file:line → II rule applied
  title + spec_path, with one chip per `rule_applied` event in a strip across the top → III
  syntax-highlighted unified diff (Prism, python) with a test-output pane showing
  `tests_run` output_tail + big passed / failed+errors counters). Chip selection picks which
  rule/diff/tests triplet the panes show (matters for `unittest2`, which has two rules).
- Replay `?replay=<run_id>&speed=1|2`: events play in `ts` order on a virtual clock so panes
  fill in; badge strip shows the data source + speed + event clock + progress ember; on
  fixture data it says **"Fixture data, not a real run"**. Panes rise from the soil as each
  event reveals (`data-replay-state` goes playing → complete, used by the screenshot script).
- Data access is exactly two fetches through the SINGLE switch
  `dashboard/src/data.ts: DATA_DIR = './fixtures'` (one exported const) — switching to real
  `runs/` is a one-line edit. A 25-line Vite plugin (`vite.config.ts`) serves
  `dashboard/fixtures/` at `./fixtures` in dev and copies it to `dist/fixtures` on build, so
  the same const works in both.
- Recording rules honored: fixed 1920×1080 design, everything ≥ 20px, nothing important
  within 60px of any viewport edge (outer frame padding 64px), dark Halloween theme (deep
  violet-black + pumpkin `#e8863a`), exactly one green and one red token in the entire
  system (diff add/del lines reuse those same tokens with alpha).
- Fonts self-hosted via `@fontsource` (Pirata One / Space Grotesk / JetBrains Mono), so the
  recorded screen never depends on network font loading. Diffs/logs ≥ 20px mono.

## Deviations

- `<base href="/">` was added to `index.html` so the exact required string
  `DATA_DIR = './fixtures'` (relative) resolves from the root on `/pkg/<name>` client-side
  routes; without it a router path like `/pkg/pathtools` would resolve the relative fetch to
  `/pkg/fixtures/…`.
- The brief's pane order lists error → rule → diff → tests; those panes read in order in a
  2×2 grid (error and rule in the top row, diff and tests in the bottom row), with the
  rule-choice chips strip across the top as specified.
- `scripts/screenshot.mjs` uses `vite`'s JS API (`preview()`) instead of spawning
  `npx.cmd` — Node ≥ 18.20 rejects `.cmd` spawns without a shell (EINVAL on Windows).
- `scripts/screenshot.mjs` polls `http://localhost:<port>` (not `127.0.0.1`) because on this
  machine Vite's preview binds IPv6 `::1` only.
- Diff rendering injects Prism-highlighted HTML via `dangerouslySetInnerHTML`; the input is
  either `Prism.highlight()` output (which escapes HTML) or the same line text through a
  local `esc()` — no untrusted HTML reaches the DOM.

## Outside critic

A blind critic (fresh subagent; screenshots only, no code/design docs) scored the build
before the final polish pass: Creativity ~7.8, Design ~6.8, Usability ~6.0, Content ~6.8,
and ranked three fixes, all applied:

1. **Blackletter ligatures illegible at small sizes** ("pathtools" read "paftools") — stone
   names now bold Space Grotesk; Pirata One is restricted to display sizes ≥ 38px (title,
   package heading, verdict words, pane numerals).
2. **Graveyard composed like a spreadsheet** — stones are now scattered on the hill with
   per-position offsets, scaled by status (revived largest, cracked failed stone tilted
   −2°, dead stones smaller and quieter), and the dead-stone sea sits lower in the frame.
3. **Truncation + dead ends** — the rule chip no longer ellipsizes (wraps instead); empty
   panes say "no rules applied" / "no diff in this ledger" upright and one grey tier
   lighter; the whole muted tier was lifted (#9088a6 → #9b93b0) for video compression; the
   crack was moved off the stone's center so "REVIVAL FAILED" survives, and status plates
   got an 88% opaque backing.

Consciously not applied (would violate the brief or the data): replacing the four-pane
package layout with a collapsed band for blocked runs (brief mandates exactly four panes in
order); a human-relative timestamp instead of the contract's ISO `ts` field; a replay scrub
affordance (not requested); and the "fixable" category chip coexisting with a "blocked"
verdict — both are verbatim fields from `packages.json`.


## Git

Committed on the `dashboard` branch of the worktree only; nothing outside `dashboard/`
touched (contract schemas were read, never modified). Pushed with
`git push -u origin dashboard`.
