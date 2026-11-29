# Dashboard redesign worker brief

You are the redesign worker. Work ONLY in `C:/Users/athar/OneDrive/Desktop/necromancer-dashboard`
on branch `dashboard` (repo github.com/atharv109/necromancer, PRIVATE). The app is `dashboard/`
(React 18 + Vite + TypeScript). Do not edit anything outside `dashboard/`.

## Hard constraints

- NEVER push `main`. Commit and `git push origin dashboard` only.
- Do not touch the VM, the `funnel-vultr` branch, or the kiroween worktree
  (`C:/Users/athar/OneDrive/Desktop/kiroween`). Read data only through `git show <ref>:<path>`.
  Never checkout or merge funnel-vultr.
- No subagents. No `git stash` (bare or otherwise). Set work aside with a WIP commit only if
  you must.
- Record every judgment call in `dashboard/REDESIGN-REPORT.md`.
- One heavy job at a time (build, then preview, then screenshots).
- Do not invent data. If something is missing from the data, say so in the report and build
  the honest version.
- Do not stop to ask the user anything. Ask the lead only through `hc send` (see Report).

## Step 0: base

1. `git status` must be clean except this brief (`dashboard/REDESIGN-WORKER-BRIEF.md`, untracked).
   If it is not clean, STOP and send the lead the `git status` output. Do not discard anything.
2. `git fetch origin`, then `git merge --no-edit main` (the local `main` ref is the source).
3. `cd dashboard && npm ci` (or `npm install` if ci fails; keep the lockfile in sync).
4. Use `/modern-web-guidance` for web-platform questions: run
   `npx modern-web-guidance@latest search "<topic>"`, then
   `npx modern-web-guidance@latest retrieve <id>`. Note each lookup in the report.

## Skills to apply

- `/awwwards` for the visual redesign of every page. Concept card first, one signature moment,
  one clock, reduced-motion path, 390px phone layout, AA contrast. Write the concept into
  `dashboard/DESIGN.md`. Keep the palette and type tokens in `src/styles.css` as the single source.
- `/anatomy` for the "How it works" section on `/`: an isometric resurrection machine built as
  React components (`kit/react/draw.tsx`, `kit/react/live.tsx`). Dark theme first, plus a light
  variant. Four stations, each a real physical part of the machine:
  1. find in the PyPI pool (pool 131,160 from the import)
  2. check it worked on Python 3.8 in its era (worked 3,507)
  3. fix it with a rule (example: r012 configparser)
  4. prove it with its own tests on 3.13 (revived and restored counts)
  A live readout is driven from the import numbers, never typed in. Hero-size: 80 to 150 parts.
  Run `node build.mjs --audit` to zero, the line check to zero, and 4x close-ups in both themes.
  Put the audit output in the report.

## Data (one import, re-runnable)

The data ref is `origin/funnel-vultr`. A Dec 1 re-run will refresh it, so the import is one script:
`dashboard/scripts/import-data.mjs --ref <ref>` (default `origin/funnel-vultr`). It reads only via
`git show`, and writes `dashboard/public/data/`: `index.json` (stage counts, each with its source
file, field and the report.py definition), a search index, `packages/<shard>.json` (at most ~64
shards), `causes.json`, `kiro.json`, `versioneer.json`, and `runs/<run_id>/events.jsonl` only for
runs a page links to. Fail if the output exceeds 15,000 files. Print a summary (counts per stage,
file count, bytes). Deterministic: two runs give identical output.

Funnel definitions follow `probe/funnel/report.py` on the ref, and its tier rule (`engine/tiers.py`):
`BROUGHT_BACK = revived, revived (tests modernized), revived (behavior-matched), restored to era`.
A rerun row supersedes the same package's revive row (report.py `latest_results`).

Verified facts (lead checked; re-verify):
- `pool-stats.json`: pool 131,160. `has-tests.jsonl`: sdist/repo/none/skipped; with tests = sdist + repo.
- `era.jsonl`: 15,000 rows; `worked` true = 3,507.
- `revive.jsonl`: 3,326 rows (already_works 1,851, failed 1,141, version_mismatch 124, blocked 123,
  revived 80, engine_abort 6, partial 1).
- `rerun.jsonl`: 312 rows (failed 253, blocked 30, revived 22, already_works 7). Rerun rows carry
  `after` test counts.
- `*-transient.jsonl`: transient retries. Read report.py to see how they merge. Do not double count.
- `STATUS.md` on the ref is STALE. Do not copy its numbers.
- Modernize diffs are not stored. If no diff is recorded, show "no recorded diff for this run".

### Pre-funnel runs (must be merged)

ezodf and phonetics have runs on the ref that are NOT rows in `revive.jsonl` or `rerun.jsonl`:
- ezodf: `2026-11-26-122614-ezodf`, `2026-11-27-031117-ezodf`, `2026-11-27-055104-ezodf`
- phonetics: `2026-11-26-003601-phonetics`, `2026-11-26-194115-phonetics`,
  `2026-11-26-194828-phonetics`, `2026-11-26-195016-phonetics`, `2026-11-27-060350-phonetics`

Merge them with the same tier rule: take each run's last `verdict` event (its `tier`, else the tier
rule). If a package has several runs, use the latest by run_id and say so in the report.
`/pkg/ezodf` and `/pkg/phonetics` must work. The lead expects ezodf 0 -> 730 tests; if the data does
not show 730, show what it shows and say so.

### Flask-Seeder (the example to get right)

- era (3.8): `era.jsonl` worked = true (exit 0, install ok, 1.2.0).
- revive: `2026-11-28-124559-flask-seeder`, status failed, reason "no matching rule for remaining
  error: ModuleNotFoundError: No module named 'pkg_resources'".
- rerun: `2026-11-28-211207-flask-seeder`, status revived.
- Tests on 3.13: 0 before, 85 after. Expected three columns: 3.8 era, 3.13 before, 3.13 after.

### versioneer (the true count, computed by the lead)

The lead counted every `rule_applied` event on the ref where rule `MR-2026-012-configparser` changed a
file named `versioneer.py`: 50 events, 41 distinct packages. After the rerun supersession, 23 are
brought back (tier `revived`) and 18 are not. Do NOT adjust this number to fit a page.

The `/versioneer` page shows the 23, each linking to `/pkg/<name>` and to the rule spec, with the
test count before -> after (before is 0 for all 23 on 3.13):

Boiler-Plate 1, aggnf 1, atdict 13, chronqc 1, dataq-instruments 1, gmtmodernize 4,
idptools-pipit 1, jinjalint 20, jupyterhub-share-link 1, keyedlist 3,
kisters.water.hydraulic-network.models 6, ndjsonTosvg 3, pdutil 4, pySCM 1, pyhomogeneity 6,
pymodeler 5, pysagereader 1, qt-epics 1, rixs 7, stringtopy 5, unitree 1, weilan 1, yail 11.

The import must recompute this set from the data and match 23. If it does not match, report the
difference and do not patch the number. Show each package's rule chips, because other rules may
also have applied to these packages. The 18 not brought back go in the report, not on the page.

## The work

### 1. Landing `/`
- Hero: headline number from the import, "N Python packages brought back from the dead". Use the
  import's number. Do not type a number in.
- "How it works": the `/anatomy` machine (above).
- Six featured revival cards, each with before -> after test counts from the import: ezodf,
  Flask-Seeder, phonetics, and one versioneer card (jinjalint 0 -> 20 is verified above). Pick the
  other three from the data and say why.
- Graveyard: full width, real tombstone shapes per tier: revived (green glow), revived with tests
  modernized (green with a quill), restored to era (amber), failed (cracked grey), blocked (padlock).
  No inner scroll box; the page scrolls. Virtualize with `@tanstack/react-virtual`, pinned to a
  version at least two weeks old (check the publish date with `npm view` and record it).
- Search box across all packages with data: case-insensitive, prefix matches first. Lazy-load the
  index so `/` stays light.

### 2. `/score` (visual funnel)
- Narrowing or Sankey funnel: pool -> checked -> with tests -> worked on 3.8 -> broke on 3.13 ->
  brought back (per tier). "Brought back" is highlighted; alive tiers are shown. No thin slivers:
  merge or label any segment too small to read.
- Animate with transform and opacity only. Under `prefers-reduced-motion`, show the final state.
- Causes table: see decision 7 below.
- Every number comes from the import.

### 3. `/pkg/:name`
- Opens with a plain-English story line: "Died on Python 3.13: <error in plain words>. Necromancer
  applied <rule title> (link to spec). Tests: 0 -> 85." The error wording comes from the data. If no
  rule applied, say that.
- Then three columns: "3.8 era run", "3.13 before", "3.13 after". Each shows test counts
  (passed / failed / errors / collected) and the first error.
- Then the diff (from events if recorded, else "no recorded diff for this run").
- Run IDs go behind a "Run details" toggle.
- Rule chips show the rule's human title (from the events' `title`), not "MR-2026-011". Each chip
  links to `https://github.com/atharv109/necromancer/tree/main/.kiro/specs/<folder>`.
- Mapping: `MR-2026-NNN-slug` -> `.kiro/specs/rNNN-slug`. Verify the folder for every rule id in the
  data, and record any rule without a spec.

### 4. `/versioneer`
- The 23 (above), each linking to `/pkg/<name>` and its rule spec. If the import returns a different
  set, the page says what the data shows.

### 5. `/kiro`
- For each rule: links to the spec's requirements, design and tasks on GitHub.
- r001 to r005: label "spec written after implementation; tasks are audit findings", and show the
  findings count instead of 0/N.
- r008: "superseded by t001-test-modernizer".
- Hooks (3 files) with the blocked-test-edit story from `DEVLOG.md` lines 5 and 6 (read from `main`).
- Steering files (5).
- Count of specs and tasks (`- [ ]` and `- [x]` lines in each tasks.md).

### 6. Routing
- Routes: `/`, `/score`, `/pkg/:name`, `/versioneer`, `/kiro`. `public/_redirects` keeps
  `/* /index.html 200` and the `/assets/*` and `/data/*` pass-through.

### 7. Causes table (lead's decision)
Hide the causes table until the Dec 1 re-run, with the note "Causes will be recomputed after the
final re-run." Reason: `causes.md` on main was built from 576 broken packages (commit 42e9ee5),
and the funnel now has more. A stale table is worse than none. Do not recompute it in this pass.
If the import can recompute it cheaply from all broken packages, say so in the report, but keep it
hidden.

## Visual rules (every page)

- Rendered at 1920x1080. No text under 20px. All content inside a 60px safe margin.
- Respect `prefers-reduced-motion`.
- Use the visual language defined in `dashboard/DESIGN.md` (written in this pass).

## Verification (run in this order, record results in the report)

1. `npm run build` with zero TypeScript errors. Then `ls -R dist | wc -l`, under 20,000 files.
2. `node scripts/import-data.mjs --ref origin/funnel-vultr` run twice; diff the two outputs.
3. `npx vite preview --host 127.0.0.1 --port 4173 --strictPort` (production, not dev). Run
   `scripts/screenshot.mjs` at 1920x1080 for `/`, `/score`, `/pkg/ezodf`, `/pkg/Flask-Seeder`,
   `/versioneer`, `/kiro` into `dashboard/screenshots/`. Fail on console errors. Stop the preview
   server after the shots.
4. Confirm `/pkg/Flask-Seeder` renders all three columns (grep the rendered text, or the screenshot).
5. Confirm `/versioneer` shows 23 (grep the rendered text).
6. Lighthouse performance 90 or higher on `/` (`npx lighthouse@12`); record the score.
7. Compare the import counts with `probe/funnel/report.py` run against the same ref data. Report
   any mismatch; do not hide it.

## Commit and push

- `git add dashboard/` (node_modules and dist are gitignored; the brief and report are committed too).
- Commit: "dashboard redesign: visual funnel, anatomy machine, story package pages, versioneer and kiro pages, pre-funnel runs merged"
- `git push origin dashboard`. Never `main`.

## Report

Write `dashboard/REDESIGN-REPORT.md`: judgment calls, counts, verification results, the screenshot
list, and what is missing or blocked. Then:

`hc send <LEAD_ID> "<one-paragraph summary, path to the report>"`

`<LEAD_ID>` is the lead terminal id given in your first message. If you cannot finish a step after
two real attempts, stop, record it, and send the blocker.
