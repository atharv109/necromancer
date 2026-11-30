# Necropolis public world, Phase A brief

You are the worker. Work ONLY in `C:/Users/athar/OneDrive/Desktop/necromancer-dashboard` on branch
`dashboard` (repo github.com/atharv109/necromancer, PRIVATE). The app is `dashboard/` (React 18 +
Vite + TypeScript). Do not edit anything outside `dashboard/`. Phase A only. Phases B and C come later.

## Hard constraints

- NEVER push `main`. Commit and `git push origin dashboard` only.
- Do not touch the VM, the `funnel-vultr` branch, or the kiroween worktree. Read data only via
  `git show <ref>:<path>` (the import script already does this). Never checkout or merge funnel-vultr.
- No subagents. No `git stash`. Do not deploy; the lead deploys after review.
- Record every judgment call in `dashboard/NECROPOLIS-PHASE2A-REPORT.md`.
- Do not invent or round numbers. Every number comes from `public/data/` via the import. If a number
  is missing, show "not recorded".

## Step 0: base

1. `git status` must be clean (except this brief, untracked). If not, STOP and report it.
2. `git fetch origin`, `git merge --ff-only origin/dashboard` (at `32eb759e`).
3. `cd dashboard && npm ci`.
4. Pin each new dependency to a version published at least two weeks ago. Check with
   `npm view <pkg> time --json`, and record the versions and their publish dates in the report.
   Packages: `three`, `@react-three/fiber`, `@react-three/drei`, `@react-three/postprocessing`,
   `postprocessing` (if needed), `gsap`, `lenis`. Use the versions React 18 supports
   (`@react-three/fiber@8.x` for React 18).

## Concept (decided)

A 3D necropolis at night. Moonlight, volumetric fog. Every package is one headstone. Dead is dark stone,
alive is bone, brought back is a verdigris glow. The public page shows only wins and true numbers.
Failure tables, "unknown" causes and refusals are NOT on the public home page (they stay in the full
ledger on GitHub). Voice: playful-spooky in headlines and captions; numbers are exact.

Palette (CSS variables already in `src/styles.css`, use them; do not add new colours):
`--ink #0E0C0B`, `--soot #1A1714`, `--bone #E8DFC9`, `--ash #8C8273`, `--oxblood #7A1F1F` (death only),
`--verdigris #4F7A6A` (life only), `--brass #B08D57` (magic, spell glow). Fraktur display
(UnifrakturMaguntia), EB Garamond body, JetBrains Mono code.

## Scope for Phase A

### 1. Preloader (chapter 0)
- A candle lights; "Summoning..." with the REAL load percentage (from the actual asset and data
  fetch progress, not a timer).
- The gate opens into chapter 1 when the scene and data are ready. Max 2.6 seconds of theatre after
  the data arrives.

### 2. The world (R3F + drei)
- One 3D necropolis: ground, paths, fog (exponential fog plus a moon light and a soft haze layer),
  no endless loops.
- EVERY package with a recorded run is one instanced headstone (`InstancedMesh`). Count = the number
  of packages in the shards that have an era or revive row. Report the exact count. The target is
  20,000+; if the data has fewer, say so and show that count. Do not pad.
- Districts by killer (from the import's `killer` field): pkg_resources Quarter, configparser/versioneer
  Crypt, distutils Ruins, collections ABCs Yard, PEP 594 Catacombs, imp Vault, undeclared dependency
  Mausoleum, third-party change Chapel, test-expectation drift Garden, toolchain Works. Each district
  gets a Fraktur label. The "unknown" killer is drawn as a plain field with no label, and its count is
  not shown on the public page.
- Colour per instance: dead = soot/dark stone, alive = bone, brought back = verdigris emissive glow.
- Performance: LOD (simplified geometry for far instances), frustum culling, one draw call per tier.
  Do not render a headstone per DOM node.
- Post-processing (minimal set): bloom on the verdigris glow only, vignette, film grain. Disable on mobile.

### 3. Camera spline (GSAP ScrollTrigger + Lenis)
- One scroll-pinned timeline. The camera moves on a CatmullRom spline through the chapters.
- Lenis drives smooth scroll; ScrollTrigger reads its scroll position. One clock: the GSAP ticker drives
  Lenis and the R3F frame loop.
- Chapters in this phase: 1 and 5 only. The other chapters (2, 3, 4, 6, 7) are empty pinned sections
  with no content yet.

### 4. Chapter 1: ARRIVAL
- Camera descends through the fog into the necropolis.
- Giant kinetic title: "Necromancer" (Fraktur, large, animated with transform and opacity only).
- One line: "Python upgrades buried thousands of packages. We raise them." No number in this line.

### 5. Chapter 5: THE RISING
- Camera cranes up. All brought-back graves glow verdigris and rise in sequence (instance transform
  animation, staggered, a fixed cap so it stays at 60 fps).
- A large kinetic counter lands on the real total brought back (the sum of the four BROUGHT_BACK tiers
  from the funnel report). Under reduced motion, show the final value.
- Two short stories follow:
  a. The versioneer Crypt: "one stale file raised N packages", with N from the import's versioneer
     count (currently 35 per the decision in the report). The camera dives into the Crypt district.
  b. ezodf: "0 -> <tests after> tests". The number must come from the import. If the import does not
     show 730, show the import's number and say so in the report.

### 6. Fallbacks (required in Phase A)
- `prefers-reduced-motion`: a static poster for each chapter with the same copy, no camera move, no
  animation. Final values shown.
- Mobile (width under 800px or a low-memory device): fewer instances (a sample, labelled as such in
  the report), no post-processing, same copy.
- No WebGL: an illustrated poster version with the same copy.

### 7. Data
- The import script (`scripts/import-data.mjs`) must add a `killer` per broken package if not already
  there, and write a `districts.json` with the counts per killer and per tier. Keep it deterministic and
  re-runnable with `--ref`.
- The public home page shows no failure breakdown or refusal tables. The files may still exist for the
  full ledger.

## Verification (record in the report)

1. `npm run build`: zero TypeScript errors. `find dist -type f | wc -l` under 20,000.
2. `node scripts/import-data.mjs` run twice: identical output (hash the output tree both times).
3. Headless Chrome measurement at 1920x1080 with software GL: frame time (ms) during the Rising
   chapter, and the instance count drawn. Say clearly that software GL is not a real GPU number.
4. Screenshots at 1920x1080 into `dashboard/screenshots/necro-phase2a-*.png`: the preloader, chapter 1,
   chapter 5 (mid and end), and the reduced-motion poster for chapter 1. Zero console errors.
5. Confirm each number on each screenshot against the import output. List them in the report.

## Commit and push

- `git add dashboard/` (node_modules and dist are gitignored; brief and report committed).
- Commit: "necropolis phase 2a: 3D world with instanced headstones, camera spline, preloader, arrival and the rising"
- `git push origin dashboard`. Never `main`.

## Report

Write `dashboard/NECROPOLIS-PHASE2A-REPORT.md`: judgment calls, instance count and how it was computed,
the district mapping, dependency pins with publish dates, the performance numbers, verification results,
and what is missing or blocked. Then send the lead one paragraph with the report path:
`hc send t76 "<summary and report path>"`
