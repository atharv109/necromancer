# Dashboard polish report

## Base and scope

The initial worktree status listed only the untracked worker brief on branch `dashboard`. The initial fetch failed because Git could not open the linked worktree's `FETCH_HEAD`. The lead confirmed the refs were current and directed me to skip fetching and try the local `main` merge.

`git merge --no-edit main` exited with status 1.

```text
fatal: update_ref failed for ref 'ORIG_HEAD': cannot lock ref 'ORIG_HEAD': Unable to create 'C:/Users/athar/OneDrive/Desktop/kiroween/.git/worktrees/necromancer-dashboard/ORIG_HEAD.lock': Permission denied
```

I reported the error to the lead, then retried the merge at their direction with approval to write the linked worktree Git metadata. The merge fast-forwarded from `0d1d872` to `42e9ee5` without conflicts. The environment denied the first dependency download. The approved retry of `npm ci` succeeded. I kept the React version already locked by the merged base and pinned TanStack React Virtual to `3.13.12`.

## Data and interpretation

The import uses `origin/funnel-vultr` at `417bac4650a21cb6c1727e9413df13b617caf7a5` and local `main` at `42e9ee5` for the causes and Kiro material. The report's latest-result overlay supersedes revive rows with reruns for the funnel. The package page keeps both attempts and sources the before column from the original revive baseline. Transient retry logs contribute no results, matching the funnel report. Behavior matching stays separate from the test funnel and is available in package detail and the graveyard. A Run Events link exposes each imported run, and the diff uses the recorded rule patches and any tracked test-modernizer diff. Flask-Seeder's rerun row omits the collected count; its final test event supplies 85.

| Stage | Count |
| --- | ---: |
| Pool | 131,160 |
| Checked | 50,436 |
| With tests | 15,000 |
| Era results | 15,000 |
| Worked on 3.8 | 3,507 |
| Engine results with a run ID | 3,228 |
| Broke on 3.13 | 1,370 |
| Brought back | 96 |
| Revived | 64 |
| Revived with tests modernized | 23 |
| Restored to era | 9 |
| Already works | 1,858 |
| Alive (matches era) | 150 |

The inventory has 50,436 distinct normalized names, 930 behavior checks, and 171 behavior engine result rows. The raw test-engine inputs contain 3,326 initial rows and 312 reruns. The import found all referenced event streams and mapped every encountered rule ID to a spec. Kiro has 14 specs, 227 task checkboxes, three hook files, and five steering files. The causes table on `main` covers an earlier 576-package snapshot. The scoreboard identifies it as a separate snapshot.

The raw revive and rerun result files list r012 in 38 and 11 rows, respectively. Fourteen combined raw rows mention Versioneer. Only `dataq-di-245` also records r012, and its run failed. No revival through a bundled `versioneer.py` was established. The importer preserves standalone `modernize.diff` blobs when the selected ref actually tracks them.

## Dashboard and verification

The graveyard fetches a compact name index after route mount and renders only visible groups and rows plus a small overscan. Search is case-insensitive and places prefix hits first. Package deep links resolve directly to one of 64 JSON shards. The scoreboard defaults to its completed layout and enables transform and opacity animations for visitors who allow motion. The causes table comes from the checked-in analysis on `main`. The visual pass and Lighthouse score are the lead's verification steps.

The Cloudflare Pages redirect file puts asset and data rules before the requested SPA catchall. Pages applies the first matching proxy rule even when the original path matches a static asset. Production preview verifies the app locally. [Cloudflare Pages proxy rules](https://developers.cloudflare.com/pages/configuration/redirects/#proxying)

The first TypeScript check identified a nullable scoreboard value, which was corrected. A later sandboxed build completed TypeScript and hit a directory read denial in esbuild. The approved build succeeded and produced 3,979 files, below the 20,000-file deploy limit. The importer and Vite build enforce a 15,000-data-file ceiling.

Two import runs against the pinned data ref produced identical output, with 3,931 files each. The stage and tier counts above match the combined tables in the generated `probe/funnel-report.md` committed on that same ref. This comparison used the checked-in output of `report.py`.

Production preview at `127.0.0.1:4173` rendered `/`, `/score`, `/pkg/Flask-Seeder`, `/versioneer`, and `/kiro` with no console errors or uncaught page exceptions. The screenshot script now fails on either kind of browser error. It also verified case-insensitive Flask-Seeder prefix search, bounded graveyard rendering, and disabled scoreboard animation with reduced motion enabled. All five PNGs in `dashboard/screenshots/polish-*.png` are 1920×1080. The preview server was stopped after capture.

Flask-Seeder rendered all three columns in order. The counts below follow the displayed order of passed, failed, errors, and collected. The rule chip linked to the r011 Kiro spec.

| Column | Passed | Failed | Errors | Collected |
| --- | ---: | ---: | ---: | ---: |
| 3.8 era run | 85 | 0 | 0 | 85 |
| 3.13 before | 0 | 0 | 13 | 13 |
| 3.13 after | 85 | 0 | 0 | 85 |
