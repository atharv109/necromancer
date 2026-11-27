# DASH-WORKER-REPORT.md — dashboard on real run data (branch `dashboard`)

## Build + verification result

- `npm run build` — zero TypeScript errors (`tsc -b && vite build`), final rebuild
  after all edits.
- `npm run shots` — four PNGs at 1920×1080 (deviceScaleFactor 1) in
  `dashboard/screenshots/`, eyeballed:
  - `graveyard-real.png` — `/`: grouped stones with header counts over all 212
    packages; phonetics sits green in "revived (tests modernized) · 1".
  - `scoreboard-real.png` — `/score`: headline "212 abandoned PyPI packages tested
    on Python 3.13", bars (failed 190, blocked 15, ALIVE 6, revived 1), revived
    table phonetics 1 → 19 linking to `/pkg/phonetics`.
  - `detail-real.png` — `/pkg/metaphone`: real failed→blocked run (3 events),
    badge "Replay of real run, 2026-11-26, 1×".
  - `detail-real-modernize.png` — `/pkg/phonetics`: fifth pane "Tests modernized"
    with the verifier framing "byte-identical re-application: pass", transforms
    "alias rename, 2to3", and the reconstructed test diff.
- Dev server verified too: `vite` dev + curl → 200 for `/runs/packages.json`,
  `/runs/<id>/events.jsonl`, `/runs/<id>/modernize.diff`.

## What was built (the five changes)

1. **Real data**: `src/data.ts DATA_DIR = '../runs'`; the fetches are
   `${DATA_DIR}/packages.json` and `${DATA_DIR}/<runId>/events.jsonl` (see
   judgment call C2 — the brief's URL shapes double-counted the `runs/`
   segment). `vite.config.ts` replaces the old fixtures plugin with a
   `runsPlugin`: dev middleware serves `../runs` at `/runs/**` (incl. the
   on-demand modernize diff); on `build` it copies `packages.json` + every
   run's `events.jsonl` + computed `modernize.diff` into `dist/runs/`
   (277 runs, ~0.4 MB — `work/` trees deliberately not copied). Badges:
   playing a run live shows **"Real run"**; finished playback and the
   final-state ledger show **"Replay of real run, <date>, <speed>×"**
   (judgment call C4). Missing `events.jsonl` degrades to a friendly error
   stage on detail pages and to a null verdict on graveyard/scoreboard.
2. **Grouped graveyard**: 212 stones grouped with header counts —
   `revived (tests modernized)`, `revived`, `partial`, `failed`, `blocked`,
   `already works` (six packages render as **ALIVE** cards, not tombstones),
   plus `no_tests` as a collapsed `<details>` group (currently 0 packages in
   the data, so the group is omitted — the code path is live). Status =
   packages.json joined with the latest verdict event (`loadVerdicts()` in
   data.ts); a failed verdict fetch falls back to the packages.json status.
   Stones compacted (~148px, auto-fill grid), no per-node animation; existing
   visual language kept (same tokens, cracked/padlocked variants, legend).
3. **Fifth pane**: `Pane numeral="V" title="Tests modernized"` when the
   verdict has `tests_modernized === true`; shows the verifier chip
   "byte-identical re-application: pass", the transforms (human names: alias
   rename, 2to3, moved import, open() mode), and the reconstructed test diff
   via the existing `DiffView`; without a diff it shows
   "no recorded diff for this run". Diff reconstructed at serve/build time by
   `scripts/modernize-diff.mjs`: pristine tree `runs/<id>/work/pristine_src`
   (or reconstructed cache) vs `runs/<id>/work/src` — test files only
   (path contains `test` or under a `tests/` dir; stale `build/` artifacts
   excluded), real LCS unified diff, hunk grouping like diff(1), 400-line cap.
4. **/score**: headline "<N> abandoned PyPI packages tested on Python 3.13"
   with N = packages.json length (212), one bar per outcome group (same
   grouping incl. ALIVE), revived table (before.passed → after.passed,
   biggest after-count first, rows link to `/pkg/<name>`). Route `/score` in
   App.tsx; graveyard header links to it.
5. **Recording rules**: all pages/components keep text ≥ 20px; safe margin =
   the `.stage` 64px padding; screenshots exactly 1920×1080.

## Judgment calls

- **C1 — the brief's example package was mislabeled.** The only real
  `tests_modernized` run is **phonetics** (`2026-11-26-195016-phonetics`,
  transforms `alias_rename`+`two_to_three`, 1→19 passed), not "metaphone";
  the real metaphone run is a 3-event blocked run. `/pkg/metaphone` is still
  captured (`detail-real.png`); the fifth-pane verification target is
  `/pkg/phonetics` (`detail-real-modernize.png`).
- **C2 — the brief's fetch shapes were wrong by one path segment.** The
  promised "`${DATA_DIR}/runs/<id>/events.jsonl` works with
  `DATA_DIR='../runs'`" produced `/runs/runs/<id>/…` — the original data.ts
  templates already append `runs/` (they were written for
  `fixtures/runs/<id>/`). With `DATA_DIR='../runs'` the correct fetches are
  `${DATA_DIR}/packages.json` and `${DATA_DIR}/<id>/events.jsonl`
  (engine layout: `runs/packages.json`, `runs/<run_id>/events.jsonl`).
  Caught via a Playwright network probe; the graveyard initially "worked" only
  because packages.json statuses mostly mirror verdicts, but the
  tests-modernized join was silently broken until fixed.
- **C3 — pristine tests are NOT reconstructable from `runs/` for the only
  modernized run.** No `work/` dirs exist in this worktree; in the main
  kiroween checkout the phonetics `work/` has no `pristine_src` either, and
  `build/lib` + `_modernize2to3` copies are all post-transform (identical
  md5). Since the fifth pane would otherwise never show a real diff, I
  reconstructed the pristine test files from the PyPI sdist whose URL the
  engine itself recorded in `run_started.source.url`, and copied the
  post-transform tests from the surviving engine work dir (read-only) into
  dashboard-owned cache `dashboard/data/modernize/<run_id>/{pristine_src,src}/`.
  The diff generator prefers real `work/` trees when present and falls back
  to this cache; other runs keep the brief's "no recorded diff" fallback.
- **C4 — badge mapping.** "shown live (sequential playback)" → the
  `?replay=…&speed=N` playback while running: "Real run". After playback
  finishes — and for the default final-state ledger (a replay at 1×) —
  "Replay of real run, <date>, <speed>×" with the date from `run_started.ts`.
- **C5 — groups with zero members are omitted** (e.g. `partial`, `no_tests`
  today) instead of rendering empty headers; the grouping code handles the
  full contract enum (`dead`/`reviving` fallbacks included).
- **C6 — scoreboard `outcomeOf` initially mapped `failed` → `dead`**; found
  by eyeballing the first scoreboard screenshot (bar said dead 190 / no
  failed bar) and fixed before commit.

## Not done / notes

- `dashboard/fixtures/` untouched (contract fixtures for
  `tests/test_contract.py`); the old fixtures-serving vite plugin was
  replaced since nothing fetches fixtures anymore.
- Old fixture-era screenshots in `dashboard/screenshots/` left as-is; the
  four new `-real` PNGs are added alongside.
- 212 packages (brief estimated ~330): engine output has grown since the
  brief was written; all code is count-driven.
