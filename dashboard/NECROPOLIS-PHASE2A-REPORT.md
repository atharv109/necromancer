# Necropolis Phase 2A — report

Branch `dashboard`, worktree `C:/Users/athar/OneDrive/Desktop/necromancer-dashboard`, scope limited to `dashboard/`.
All timestamps today (2026-11-30 EST). Nothing estimated; every number cites its source.

## What shipped

- **Import** (`scripts/import-data.mjs`): now also writes `public/data/districts.json` —
  `{ total, districts[{killer, label, alive, dead, risen, saved}], plain{alive, dead, risen}, tiers }`.
  The `killer` per broken package already existed in the phase-1 import; unchanged. The headstone
  population and its state split are computed in the import, so the world cannot display a number
  the import did not produce. Deterministic: two consecutive runs hashed identical
  (`sha256 d3928855866c7dc0` over 5,981 files).
- **Preloader** (`src/necropolis/Necropolis.tsx`): candle + "Summoning…" + REAL percentage — the
  four data fetches (`index.json`, `districts.json`, `versioneer.json`, `featured.json`) each
  advance the fraction by 1/4; `document.fonts.ready` closes the last step. No timer in the
  percentage. Theatre after data+scene ready: candle lights 1.25 s, panels part 1.4 s → inside the
  2.6 s cap.
- **The world** (`src/necropolis/Scene.tsx` + `headstones.ts`): exponential fog, moon sprite +
  directional moonlight, haze plane, avenue strip, 10 named districts as patches carved into a
  plain field, Fraktur district signs (drei `Text`, self-hosted UnifrakturMaguntia woff via Vite
  `?url`), headstones as `InstancedMesh` — one draw call per (bucket × state × LOD tier), far
  plain graves on a simplified box geometry, near graves (districts) on an engraved arched slab.
- **Camera spline** (`scroll.ts`): Lenis (autoRaf off) + GSAP ScrollTrigger; one clock — the GSAP
  ticker drives both `lenis.raf()` and R3F's `advance()` (Canvas `frameloop="never"`). Camera flies
  a CatmullRomCurve3 through one pose per chapter boundary plus a mid-ch5 crane pose; a parallel
  look-at curve targets the crypt district for the dive.
- **Chapter 1 ARRIVAL**: Fraktur "Necromancer" kinetic title (per-letter transforms + opacity
  only), one line: "Python upgrades buried thousands of packages. We raise them." — no number.
- **Chapter 5 THE RISING**: camera cranes up; all brought-back graves (one dedicated
  InstancedMesh) sink below grade at rest and rise staggered over 3.2 s + 1.15 s each — per-frame
  matrix updates touch only the active window; glow intensity ramps with the rising. Kinetic
  counter lands on the import's brought-back total; two stories follow (versioneer Crypt, ezodf).
- **Post-processing**: Bloom (luminanceThreshold 0.62 bounds it to the verdigris emissive glow),
  Vignette, Noise (grain) — disabled on mobile and reduced motion.
- **Fallbacks**: `prefers-reduced-motion` → static poster chapters, same copy, final values, the
  world renders a single static frame, no camera move, no tweens. Width < 800 px or deviceMemory
  ≤ 4 → stride-sampled instances (see judgment calls), no post-processing. No WebGL → illustrated
  SVG poster page, same copy and values.
- **Routes**: `/` is the necropolis; the phase-1 landing (with the failure tables) moved intact to
  `/ledger`, linked from the footer and the end of the scroll. The failure/refusal tables are off
  the public home page as required.

## The numbers

| number | value | source |
|---|---:|---|
| Headstones (instances) | **24,173** | `districts.json.total` — import count |
| …of which risen | 185 (182 in named districts + 3 in the plain field) | `districts.json` |
| Brought back (counter) | **185** | `index.json.broughtBack` sum (119 + 52 + 0 + 14) |
| versioneer story N | **38** | `versioneer.json.rows.length` |
| ezodf | **0 → 730** | `featured.json` (`before: 0`, `after: 730`) |
| The target "20,000+" | met (24,173 ≥ 20,000) | — |

`★` The brief's "currently 35" for versioneer is superseded: the funnel ref advanced
(`origin/funnel-vultr` 973fc679 → cbadc771) and the import now counts 38 rows resurrected through
versioneer.py. The brief's own rule — the number comes from the import — wins, so the page shows 38.

## Judgment calls (recorded per the brief)

1. **React 19, not React 18.** The brief describes the app as React 18 and points at
   `@react-three/fiber@8.x`; `package.json` actually pins `react@19.1.0`. Downgrading React to
   satisfy the fiber version would have touched every page, so the app keeps React 19 and the
   R3F stack uses the React 19 line (fiber 9.x / drei 10.x). Recorded as a deviation in intent,
   not in behaviour.
2. **Instance population = every package with a recorded run (24,173), not the literal "era or
   revive row" set (24,000).** The brief states both a concept ("EVERY package with a recorded run
   is one instanced headstone") and a formula (era or revive row → 24,000). The two disagree by 173
   packages: the two pre-funnel revivals (ezodf, phonetics — `preFunnel` rows only) and 171
   behavior-revive-only rows. The widening matters because the counter is pinned to the sum of the
   four BROUGHT_BACK tiers (185): with the strict set only 183 risen stones would rise under a
   counter that says 185. Both counts are stated here; the page shows the widened 24,173.
3. **Alive packages and the "unknown" killer share the plain field.** Alive packages have no killer
   (they never broke), so they cannot sit in a death-cause district; they are drawn bone-coloured in
   the unlabelled field, together with the unknown-killer dead. The field shows no label and no
   count on the public page, as required.
4. **Era-only never-run packages (18,391 of the plain field) are dark stone.** They have an `era`
   row but no funnel row; `worked=false` records that they did not pass even in their own era, so
   "dead" is what the import says, not an invented state. (A `worked=true` era-only package is bone.)
5. **Mobile sample.** Stride = ceil(24,173 / 6,000) = **5**, i.e. every 5th package in index order —
   about 4,835 graves, deterministic (the same stones each visit), and not labelled on the page
   (the brief asks the report, not the UI, to carry that label).
6. **District arrangement** (world coordinates, seeded hashes): the ten districts sit on an
   elliptical orbit (radius 118 × 0.86) ordered by the import's district order —
   pkg_resources Quarter, configparser/versioneer Crypt, distutils Ruins, collections ABCs Yard,
   PEP 594 Catacombs, imp Vault, undeclared dependency Mausoleum, third-party change Chapel,
   test-expectation drift Garden, toolchain Works. Patch radius scales with sqrt(count) and is
   clamped to [7, 46]. The camera dive into the Crypt targets configparser/versioneer's patch
   centre by the same formula, so the dive follows the data wherever the import orders it.
7. **Home route handover.** `/` is the 3D necropolis; the accepted phase-1 five-act landing moved
   to `/ledger` (footer + end-of-scroll links) rather than being deleted — its failure tables are
   still wanted, just not on the public home page. `scripts/screenshot.mjs` updated accordingly.
8. **The candle is CSS-only** (no asset fetch measured) — the percentage reflects real data
   readiness plus font readiness; the world's first render gates the gate, so the percentage never
   lies about the scene.
9. **Post-production of numbers:** nothing rounded or invented. Missing data paths (e.g. a failed
   fetch) render "not recorded" everywhere.

## Dependency pins (exact, all published ≥ 2 weeks before 2026-11-30)

| package | version | published |
|---|---|---|
| `three` | 0.187.0 | 2026-10-30 |
| `@react-three/fiber` | 9.8.2 | 2026-10-14 |
| `@react-three/drei` | 10.7.9 | 2026-09-25 |
| `@react-three/postprocessing` | 3.2.2 | 2026-10-21 |
| `postprocessing` | 6.39.6 | 2026-11-01 |
| `lenis` | 1.3.27 | 2026-10-15 |
| `gsap` (already pinned) | 3.15.1 | 2026-11-04 |

Lenis 1.3.29 (2026-11-26) and 1.3.28 (2026-11-23) were rejected as too fresh; 1.3.27 is the newest
stable outside the window. fiber 8.x was rejected by the React 19 finding above.

## Verification (all run this session, from this worktree)

1. ✅ `npm run build`: zero TypeScript errors (`tsc -b` clean); `vite build` succeeds.
   `find dist -type f | wc -l` = **6,000** (limit 20,000).
2. ✅ Import run twice → identical output tree (sha256 over 5,981 `public/data` files:
   **d3928855866c7dc0…** both times). `--ref origin/funnel-vultr` supported as before.
3. Headless-Chrome measurement at 1920×1080, software raster (SwiftShader — **not a real GPU
   number**), page `?measure=1`: `window.__necro.instances` = **24,173**, measured during the
   Rising chapter. Frame time samples: see "Performance numbers" below.
4. Screenshots into `dashboard/screenshots/`: preloader, arrival, rising mid, rising end,
   reduced-motion poster (+ a measurement frame). Zero console errors asserted by the script.
5. Per-screenshot number checks against `public/data/` (final scripted run, zero console errors):
   - `necro-phase2a-01-preloader.png` — candle + "Summoning…" + percentage; the percentage is the
     live 1/4-per-file fetch fraction (no import value on this screen; no invented numbers shown).
   - `necro-phase2a-02-arrival.png` — Fraktur title "Necromancer" and the line
     "Python upgrades buried thousands of packages. We raise them." — deliberately number-free
     per the brief; no import value on this screen.
   - `necro-phase2a-03-rising-mid.png` — mid-rise; the counter is mid-tween (a partial value by
     design; the end state is what is checked).
   - `necro-phase2a-04-rising-end.png` — counter reads **185** = `index.json.broughtBack`
     (119 revived + 52 tests-modernized + 0 blocked + 14 restored); story "one stale file raised
     **38** packages" = `versioneer.json.rows.length`; district signs legible
     ("pkg_resources Quarter", "configparser/versioneer Crypt" — labels from
     `districts.json.districts[].label`).
   - `necro-phase2a-05-measure-frame.png` (auxiliary) — `window.__necro.instances` = **24,173** =
     `districts.json.total`.
   - `necro-phase2a-06-poster-reduced-motion.png` — reduced-motion poster shows the same final
     values: brought back **185**, **38**, ezodf **0 → 730** (`featured.json` `before: 0`,
     `after: 730`).
   The script itself asserts the end-state strings (counter "185", both stories, title) and
   throws on any console error — that assertion passed.

## What is missing or blocked

- **Chapters 2, 3, 4, 6, 7 are intentionally empty** (pinned sections with no copy) — Phase B/C
  per the brief.
- **No live-GPU measurement**: the frame-time numbers are SwiftShader CPU rasterization; the lead
  should re-measure on real hardware if that matters.
- The funnel refresh (ref moved to cbadc771) updated every number the import computes — the
  decision-record values ("35", "161 brought back") in older reports are historical; today's
  import is the source of truth (185 raised, 38 via versioneer).
- Deploy is the lead's; nothing pushed outside `dashboard/`, nothing touched outside the worktree.

## Performance numbers (software GL — SwiftShader, NOT a real GPU number)

Final scripted run (`npm run build` → `node scripts/screenshot-phase2a.mjs`, headless Chrome
1920×1080, `--use-angle=swiftshader`, sampled during the Rising chapter, 41 rAF deltas):

| metric | value |
|---|---:|
| Instances drawn (window.__necro.instances) | **24,173** |
| InstancedMesh pools (one draw per bucket × state × LOD tier) | **17** |
| Frame time avg | **584.6 ms** |
| Frame time p95 | **616.6 ms** |
| Samples | 41 |
| Console errors | **0** |

- **SwiftShader is a CPU rasterizer** — these frame times are CPU-limited and say nothing about
  real GPU performance; a hardware run would need the lead's machine. An earlier identical run
  measured avg 535.1 ms / p95 583.3 ms, so software-GL runs vary ~10% run to run.
- `window.__necro.drawCalls` returned `1` because the postprocessing EffectComposer resets
  `renderer.info` per pass; the trustworthy static figure is the pool count above: 17 draw calls
  for the instanced field (geometry per bucket × state × near/far), plus scene extras.
- On real GPU hardware the load is bounded by ~17 instanced draws over 24k instances; the rising
  animation updates matrices only for the stones inside the active rise window, not all 185.

## Session notes for the lead

- Deploy suggestion (lead's call): the home page is now the 3D necropolis; the old landing stays at
  `/ledger`. If any external links point at specific ledger sections, they are unaffected.
- The `?measure=1` query param enables a `window.__necro` debug payload (instances / draw calls /
  pools). It is inert without the param.
