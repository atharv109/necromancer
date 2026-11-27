# Dashboard worker: wire the real run data into the Necromancer graveyard

You are the dashboard worker, running in the dashboard worktree
(C:/Users/athar/OneDrive/Desktop/necromancer-dashboard, branch `dashboard`)
of github.com/atharv109/necromancer. React 18 + Vite + TypeScript; the app
lives in dashboard/ (src/, fixtures/, scripts/, screenshots/). I already
merged main into your branch (merge commit 4ca82eb), so real engine output
now sits at the worktree root: runs/packages.json (array, ~330 entries:
name/version/category/status/latest_run_id) and runs/<run_id>/events.jsonl
(one JSON object per line; verdict events carry optional tests_modernized +
modernize_transforms; see CONTRACT.md at repo root).

## Hard constraints
- Work ONLY on the `dashboard` branch. NEVER push main; at the end commit
  and `git push origin dashboard`, adding only dashboard/ files.
- Do not edit engine/, .kiro/, probe/, tests/, contract/, runs/ (runs/ is
  the engine's output; read-only for you).
- Do not touch the files under dashboard/fixtures/ that tests/test_contract.py
  validates (they are contract fixtures, not app data).
- If GateGuard denies a write, briefly state the facts it asks for and retry.
- No subagents. Record judgment calls in dashboard/DASH-WORKER-REPORT.md.
- Windows Git Bash quoting gotchas: prefer simple commands; long file writes
  go through the Write/Edit tools, not shell heredocs.

## The five changes
1. Point the app at real data: src/data.ts currently has
   `export const DATA_DIR = './fixtures'`. Switch it to read the real
   runs/ dir at the worktree root — runs/packages.json and
   runs/<run_id>/events.jsonl. Note the engine stores packages.json INSIDE
   runs/ (runs/packages.json), so DATA_DIR = '../runs' relative to
   dashboard/ makes both fetches work
   (`${DATA_DIR}/packages.json`, `${DATA_DIR}/runs/<id>/events.jsonl`).
   Vite dev/built pages can't fetch outside the served root by default:
   check whether `../runs` is served (vite dev server `server.fs.allow`,
   and for the static build consider copying the data via a small script or
   configuring `publicDir`/`base`). Pick the simplest option that keeps
   `npm run dev` and `npm run build`+preview working against real data and
   write the reason in DASH-WORKER-REPORT.md.
   Badges: while a run's events are shown live (sequential playback), show
   "Real run"; when a run is replayed after finishing, show
   "Replay of real run, <date>, <speed>x" (date from the run_started ts,
   speed = the chosen replay multiplier). Missing events.jsonl for a run id
   must degrade gracefully, not crash.
2. Graveyard handles ~330 tombstones grouped by status, each group header
   showing its count: revived, revived (tests modernized), partial, failed,
   blocked, and already_works — already_works renders as ALIVE, not a
   tombstone — plus no_tests (collapsed by default; the packages.json
   category field has `no_tests`). Package status comes from
   packages.json (status + category) joined with that package's latest
   verdict event when a run exists; `revived` + verdict
   `tests_modernized === true` lands in the "revived (tests modernized)"
   group. ~330 nodes is fine for React here, but keep tombstones small and
   skip per-node animation so the page stays fast. Keep existing visual
   style.
3. Detail view (src/pages/PackagePage.tsx): when the verdict has
   tests_modernized === true, add a FIFTH pane showing (a) the test diff,
   (b) the transforms used (verdict modernize_transforms, human names),
   framed with the verifier's verdict text "byte-identical re-application:
   pass". The engine never persisted the modernize diff: reconstruct it
   from the run dir if present — runs/<run_id>/work/pristine_src (untouched
   sdist tests) vs runs/<run_id>/work/src (post-transform) — test files
   only (paths containing "test" or under a tests/ dir), unified diff, cap
   ~400 lines. If either tree is missing (work/ dirs are gitignored), the
   pane shows "no recorded diff for this run" instead of failing. Real
   example to verify against: the metaphone run
   (2026-11-26-metaphone, transforms ["alias_rename"], 1 -> 19 passed) —
   check runs/2026-11-26-metaphone/work/ on disk; if its work dir survived,
   /pkg/metaphone must show a real diff.
4. Scoreboard at /score (new route): headline "<N> abandoned PyPI packages
   tested on Python 3.13" (N = packages.json length), one bar per outcome
   group with counts (same grouping as #2, including ALIVE counts for
   already_works), and a table of revived packages showing tests before ->
   after (verdict before.passed -> after.passed) with each row linking to
   /pkg/<name>. Sort the table by the biggest after-passed count.
5. Same recording rules as before (see scripts/screenshot.mjs): rendered at
   1920x1080, no text under 20px, all content inside a 60px safe margin.
   This applies to /, /score and detail views.

## Verification (in order)
- `cd dashboard && npm run build` — zero TypeScript errors.
- Serve the app (dev or vite preview) and screenshot with
  `npm run shots` — extend scripts/screenshot.mjs so it captures /,
  /score and /pkg/metaphone (and /pkg/phonetics if that page works) at
  1920x1080 into dashboard/screenshots/ (graveyard-real.png,
  scoreboard-real.png, detail-real.png). Eyeball each png: graveyard has
  grouped counts over ~330 entries; scoreboard headline says
  "<N> abandoned PyPI packages tested on Python 3.13"; detail shows the
  fifth modernize pane.
- Re-run `npm run build` after final edits; fix every type error.

## Commit and push
- `git add dashboard/` (node_modules and dist are already ignored)
- Commit: "dashboard on real run data: DATA_DIR -> ../runs, real-run/replay
  badges, grouped graveyard, modernize diff pane, /score scoreboard"
- `git push origin dashboard`. Never touch main.
