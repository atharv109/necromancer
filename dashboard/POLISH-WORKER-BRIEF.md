# Dashboard polish worker brief

You are the dashboard worker. Work ONLY in the worktree
`C:/Users/athar/OneDrive/Desktop/necromancer-dashboard` on branch `dashboard`
(repo github.com/atharv109/necromancer, PRIVATE). The app is `dashboard/`
(React 18 + Vite + TypeScript). Do not edit anything outside `dashboard/`.

## Hard constraints

- NEVER push `main`. Commit and `git push origin dashboard` only.
- Do not touch the VM, the `funnel-vultr` branch, or the kiroween main worktree
  (`C:/Users/athar/OneDrive/Desktop/kiroween`). Read the data only through
  `git show <ref>:<path>` (never checkout or merge funnel-vultr).
- No subagents. No `git stash`. Record every judgment call in
  `dashboard/POLISH-REPORT.md`.
- Run one heavy job at a time (build, then preview, then screenshots).
- The approved scope is below. If something is missing from the data, say so
  in the report and build the honest version. Do not invent data.

## Step 0: base

1. `git status` in the worktree. It must be clean except this brief (untracked, allowed).
2. `git fetch origin` then `git merge --no-edit main` (the local `main` ref is
   the source; never merge from the kiroween working tree). Resolve conflicts
   inside `dashboard/` only and say how in the report.
3. `cd dashboard && npm ci` (or `npm install` if ci fails; keep the lockfile in sync).

## Verified facts (checked by the lead; re-verify, do not trust blindly)

Data ref: `origin/funnel-vultr`. Read it with `git show origin/funnel-vultr:<path>`.
A Dec 1 re-run will refresh it, so the import must be a single re-runnable script
with the ref as an argument.

Files on the ref, under `probe/funnel/`:
- `pool-stats.json`: `{pool: 131160, ...}`. Stage "pool".
- `has-tests.jsonl` (50,436 rows at the time of writing; step 2 may still be
  growing): `{name, version, has_tests: sdist|repo|none|skipped, reason}`.
  "checked" = rows; "with tests" = sdist + repo (15,000 at the time of writing).
- `era.jsonl` (15,000 rows): the 3.8-era run. `{name, version, release_date, source,
  exit_code, install_ok, duration_s, cutoff, build, first_error, passed, failed,
  errors, collected, runner, worked}`. `worked` true = 3,507. Stage "worked on 3.8".
- `revive.jsonl` (3,326 rows): the 3.13 engine verdict. `{name, version, status,
  run_id, reason, tests_modernized, restored_to_era, git_source, install_ok,
  baseline{collected,passed,failed,errors}, after{...}}`. Status counts:
  already_works 1851, failed 1141, version_mismatch 124, blocked 123, revived 80,
  engine_abort 6, partial 1. tests_modernized true 23; restored_to_era true 155.
- `rerun.jsonl` (312 rows): re-runs `{name, group, run_id, status, tier,
  source, rules, original_tier, restored_to_era, error}`. Status: failed 253,
  blocked 30, revived 22, already_works 7.
- `behavior.jsonl` (930), `behavior-revive.jsonl` (171): optional behavior-match
  tier; show it only if the report script uses it.
- `*-transient.jsonl` files are transient-error retries. Read the report script
  to see how they are merged; do not double-count them.
- `probe/funnel/report.py` and `probe/funnel/STATUS.md` define the funnel. STATUS.md
  on the ref is STALE (it says 380 with tests); do not copy its numbers.
- `runs/<run_id>/events.jsonl` (root `runs/` on the ref). Modernize diffs are
  NOT stored (work/ dirs are gitignored). If no diff is recorded, the pane says
  "no recorded diff for this run".

On main (`git show main:<path>`):
- `probe/causes.md`: the causes table ("Why packages broke on Python 3.13").
- `.kiro/specs/<rule>/` for r001–r012, t001, c001: requirements.md, design.md, tasks.md.
- `.kiro/hooks/` (3 files) and `.kiro/steering/` (5 files).
- `DEVLOG.md` lines 5–6: the hook story (blocked test edits; the r004 check
  weakened the test-edit guardrail).

Rule id mapping: `MR-2026-012-configparser` -> `.kiro/specs/r012-configparser`
(verify the mapping for every rule id that appears in the data).

Verify targets (checked by the lead):
- Flask-Seeder: era.jsonl worked=true (exit 0, install ok, 1.2.0). revive.jsonl
  status failed (run 2026-11-28-124559-flask-seeder). rerun.jsonl status revived
  (run 2026-11-28-211207-flask-seeder). This is the three-column example.
- `versioneer.py`: NOT tracked on main or the ref. The word "versioneer" appears in
  14 revive.jsonl rows. The r012 rule (`MR-2026-012-configparser`) fires on 60
  revive rows and 11 rerun rows. The /versioneer page must be built from data:
  the packages where r012 fired AND the row mentions versioneer, with links. If
  that set is empty or does not match "brought back through bundled versioneer.py",
  the page says exactly what the data shows and the report explains the gap.
  Do not fabricate a versioneer story.

## The work

1. **Data import (single script).** Create `dashboard/scripts/import-data.mjs`
   (node, no extra deps). Usage: `node scripts/import-data.mjs --ref origin/funnel-vultr`
   (default ref `origin/funnel-vultr`). It reads only via `git show` and writes
   `dashboard/public/data/`:
   - `index.json`: stage counts for the funnel, plus each count's source file,
     field and the report.py definition it follows.
   - `search.json` or sharded name index for all packages with data (compact).
   - `packages/<shard>.json`: per-package detail (era, revive, rerun, behavior,
     run id), bucketed into at most ~64 shards.
   - `causes.json`: parsed from `main:probe/causes.md`.
   - `kiro.json`: specs (rule id, folder, GitHub URL, task counts), hooks,
     steering, totals.
   - `versioneer.json`: the r012/versioneer set described above.
   - `runs/<run_id>/events.jsonl`: only for runs the pages link to.
   - Fail the build if output has more than 15,000 files (Cloudflare Pages
     limit is 20,000 per deploy). The script must be deterministic and must
     print a summary: counts per stage, file count, bytes.
   Remove the old `runsPlugin` copy of all runs and work trees in
   `vite.config.ts`; keep `npm run dev` working against the same output.

2. **Scoreboard `/score`.** An animated funnel, top to bottom: pool -> checked ->
   with tests -> worked on 3.8 -> broke on 3.13 -> brought back (per tier:
   revived, revived with tests modernized, restored to era). Animate with
   transform and opacity only; with `prefers-reduced-motion`, show the final
   state with no animation. Then alive counts per tier (already_works). Then
   the causes table from `causes.json`. All numbers come from the import, never
   typed in.

3. **Search and graveyard.** Search box on the graveyard (`/`) across all
   packages with data: name match, case-insensitive, prefix matches first.
   Graveyard list virtualized with `@tanstack/react-virtual` (pin a version at
   least two weeks old), keep the status group headers and counts, and keep
   15,000+ entries smooth (no per-row animation). Lazy-load the index so
   `/` stays light (Lighthouse performance 90+ is a gate; the lead measures it).

4. **Package page `/pkg/:name`.** Three columns: "3.8 era run" (era.jsonl),
   "3.13 before" (revive.jsonl baseline), "3.13 after" (rerun.jsonl if present,
   else revive.jsonl after). Each column shows test counts (passed / failed /
   errors / collected) and the first error. Then the diff of what changed (from
   the events, if recorded; else "no recorded diff for this run"). The rule chip
   links to its Kiro spec on GitHub:
   `https://github.com/atharv109/necromancer/tree/main/.kiro/specs/<folder>`.
   Flask-Seeder must render all three columns.

5. **`/versioneer`.** The packages r012 brought back, as described above, with
   links to each `/pkg/<name>` and to the rule spec. If the set is empty, say so
   on the page.

6. **`/kiro`.** For each rule: spec links (requirements, design, tasks) on
   GitHub; the hooks (3 files, with the blocked-test-edit story from DEVLOG
   lines 5–6); the steering files (5); and a count of specs and tasks (count
   `- [ ]` and `- [x]` lines in each tasks.md).

7. **Routing and SPA.** Keep `/`, `/score`, `/pkg/:name`, add `/versioneer`
   and `/kiro`. Add `dashboard/public/_redirects` containing `/* /index.html 200`
   so Cloudflare Pages serves deep links.

## Visual rules (every page)

- Rendered at 1920x1080. No text under 20px. All content inside a 60px safe
  margin. Keep the existing visual language (`dashboard/DESIGN.md`,
  `src/styles.css`). The lead does the visual pass after your build.
- Respect `prefers-reduced-motion`.

## Verification (run in this order, record results in the report)

1. `npm run build` with zero TypeScript errors. Then `ls -R dist | wc -l` and
   confirm it is under 20,000 files.
2. `node scripts/import-data.mjs --ref origin/funnel-vultr` run twice gives
   identical output (diff the two).
3. `npx vite preview` (production build, not dev). Then run an extended
   `scripts/screenshot.mjs` at 1920x1080 for `/`, `/score`, `/pkg/Flask-Seeder`,
   `/versioneer`, `/kiro` into `dashboard/screenshots/`. Stop the preview server
   after the shots.
4. Confirm that `/pkg/Flask-Seeder` renders all three columns (grep the rendered
   text, or use the screenshot).
5. Record counts from the import in the report and compare them with
   `probe/funnel/report.py` run against the same ref data. Any mismatch is
   reported, not hidden.

## Commit and push

- `git add dashboard/` (node_modules and dist are gitignored; the brief and the
  report are committed too).
- Commit message: "dashboard polish: funnel scoreboard, search, virtualized graveyard, package/versioneer/kiro pages, single data import"
- `git push origin dashboard`. Never `main`.

## Report

When done or stuck, write `dashboard/POLISH-REPORT.md` (judgment calls, counts,
verification results, what is missing or blocked), then:
`hc send <LEAD_ID> "<one-paragraph summary, path to the report>"`, where
`<LEAD_ID>` is the lead terminal id given in your first message.
If you cannot finish a step after two real attempts, stop, record it, and send
the blocker.
