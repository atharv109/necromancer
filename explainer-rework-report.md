# ezodf explainer rework — report

Worktree: `C:\Users\athar\OneDrive\Desktop\necromancer-dashboard` (branch `dashboard`).
Driven by `explainer-rework-brief.md` (items 1–6) plus t76's three review rounds. Rounds 1–2
were fixed in `0136c8f9` / `063cf2e3` (reported previously). **This update covers round 3** —
seven items against `063cf2e3`, fixed in commit `1fd4e6ef`.

- **Preview:** https://art-pass.necromancer-dashboard.pages.dev (this deploy: https://5714b4ba.necromancer-dashboard.pages.dev)
- **Commit:** `1fd4e6ef` (round 3). No push, no production deploy. `.tmp-kenney/` and the
  briefs left untracked.
- Before-frames preserved under `dashboard/screenshots/rework3-before/` (the walk recreates
  `screenshots/visitor/frames/`, so the reviewer-cited originals were copied first).

## Verification (final run, after `1fd4e6ef`)

- `npm run build` green (tsc + vite, 652 modules).
- `node scripts/visitor-scroll.mjs` — 26 adaptive walk frames + 10 random, 0 errors, counter holds 221.
- `python scripts/check-scroll-frames.py` — 36 frames, none empty.
- `python scripts/measure-art-contrast.py` — 41 text runs, **0 failures**, worst 4.35:1.
- `node scripts/render-art-report.mjs` — 10 checks passed, risen 221, versioneer 47.
- Every beat probed and re-looked (`screenshots/d-test/` scratch probes + walk frames below).

## Round-3 items — before / after paths

### (1) The crack read as four orange twigs — now a fracture cut into the face
- Before: `rework3-before/v-0311.png`, `v-0335.png` (sticks floating right of the name).
- After: `screenshots/visitor/frames/v-0277.png`, `v-0334.png`; probe `screenshots/d-test/crack.png`.
- The sliver boxes are replaced by a seeded jagged seam: one zig-zag centerline down the
  face (right of the tally) with two short branches, built once as flat ribbons. A pure-black
  ribbon is the recess; a thin ash-red ribbon rides the same centerline inside it (the glowing
  edge, and it blooms). The stone now leans `0.13` rad and sinks `−0.34` with the crack, so the
  break reads at a glance; it straightens back on the same window as the ring rise.

### (2) Lantern small/far with a flat cone — now beside the stone, landing on the fracture
- Before: `rework3-before/v-0311.png`, `v-0335.png` (tiny lantern, flat wedge hitting the edge).
- After: `screenshots/visitor/frames/v-0277.png`, `v-0334.png`; probes `d-test/crack.png`, `d-test/ring.png`.
- Lantern is 0.75 world units (~1/4 stone height) at rest beside the face. Its beam is now a
  small shader cone that **follows the lantern each frame** and stretches along its axis so the
  base always lands on the crack (`scale.z = distance/1.2`), plus a warm radial patch pooled on
  the face over the fracture. The cone fades along its length and dies at grazing view angles
  (fresnel, computed from the view-space normal), so from the side it reads as thrown light
  rather than a solid triangle. One caveat found and fixed en route: the first shader version
  used `cameraPosition` and blacked the whole output through the bloom chain — rewrote with
  view-space normals only.

### (3) Ground ellipse + scattered strokes — now a rising sigil band with legible runes
- Before: `rework3-before/v-0376.png`, `v-0401.png` (flat ellipse around the plinth, twigs).
- After: `screenshots/visitor/frames/v-0334.png` (band low), `d-test/seal.png` (band risen), walk `v-0378.png`.
- The ground torus (radius 3.4) is gone. The ring is now a radius-1.05 band hugging the stone,
  with the nine seeded rune glyphs riding **on** the band, rotating with it. It starts at the
  stone's base (y 0.35) and rises on the fix envelope to the lower face (y ≈ 1.07, just under
  the carved 'tests'), while the stone straightens over the same window. Trade-off, flagged:
  the reviewer asked for "end around mid-height", but mid-height (1.5) is exactly where the
  carved tally lives, and the band would cross the number the proof beat reads — the rise ends
  just below 'tests' so the tally stays clear.

### (4) Seal on the plinth covering 'tests' — now stamped in clear space with press-in
- Before: `rework3-before/v-0401.png` (disc on the plinth under the old word position).
- After: `screenshots/d-test/seal.png`, walk `v-0378.png`, end state in `d-test/pull.png`.
- The tally was raised (number 1.62, word 1.24) and the seal stamped below it (y 0.72) — clear
  space, proud of the face plane, riding the stone group so it leans/sinks with it. It now
  arrives big and away from the stone and presses in through an overshoot curve
  (`1 + 1.5·(1−e)² − 0.42·sin(πe)`: big → squash → set) with a heat pulse as it lands, wax red
  with a raised rim ring and an embossed inner ring.

### (5) Caption zone intrusion — the ring ellipse crossed the caption
- Before: `rework3-before/v-0376.png`, `v-0401.png` (ellipse sweeping through the lower third).
- After: every beat frame — `v-0173`, `v-0241`, `v-0277`, `v-0334`, `v-0378`, `v-0424`, `v-0470`.
- With the ring at radius 1.05 hugging the stone, and the beats framed left of the stage, no 3D
  element enters the lower-third caption zone in any of the walk or probe frames.

### (6) The dark D-arch on the stone — root cause: the moonlight's own self-shadow
- Before: `rework3-before/v-0129.png`, `rework3-before/g-175.png` (D-shaped dark arch on the
  face, matching arch on the round decoy).
- After: `screenshots/visitor/frames/v-0129.png`, `v-0173.png`, `d-test/b1now.png` (clean faces).
- Diagnosed by elimination with `screenshots/d-test/`: hiding the seal (`noseal.png`) and the
  halo sprite (`nohalo`) changed nothing; killing the directional light (`noshadow.png`)
  removed it. So it was the ezodf stone receiving **its own shadow** from the moonlight
  directional light (a 340-unit shadow camera + `shadow-normalBias 0.5` distorts self-shadows
  at close-up range), not the halo sprite or the Kenney arch. Fix: the explainer stones and
  decoys keep `castShadow` (they still shade the ground around them) but no longer
  `receiveShadow`. The D is gone on both stones and is not visible at any walk frame.

### (7) The moon sat on the stone head at g-175
- Before: `rework3-before/g-175.png`, `rework3-before/v-0220..` equivalent (moon behind head).
- After: `screenshots/visitor/frames/v-0173.png`, `d-test/b2.png` (moon upper-left, clear).
- The beat-2 pose moved to the left side of the stage (`pos.x +2.2 → −2.6`), so the camera
  interpolation across the fog beat stays on one side and the fixed north-west moon can never
  transit the stone's axis mid-swing.

## Round-4 review (painted-image override) on `1fd4e6ef`

The reviewer's four points, with the mid-turn override applied to (2) and (3): the code-drawn
seal and the code-drawn rune ring are gone; both are painted images now (`wax-seal.webp`,
`rune-ring.webp`), keyed in `scripts/key-magenta.py` from the sourced PNGs in
`public/art/*-src.png`.

### (1) '730' no longer collides with 'ezodf'
- Before: `rework4-before/v-0129.png`.
- After: `d-test/look-0.1346.png` (whole 730), `d-test/look-0.1827.png` (fog beat), walk
  `frames/v-0129.png`.
- The carve was re-spaced: name 2.06 (was 2.2), number 1.5 (was 1.62), word 1.1 (was 1.24), and
  the number shrank 0.42 → 0.34. Clear gaps on every close-up frame; the crack's centerline was
  moved right at the same time (see (4)) so no element re-collides.

### (2) Seal is a painted wax stamp — glossy red, LIT, opaque
- Before: `rework4-before/v-0424.png`, `rework4-before/v-0378.png` (black button, red ring;
  translucent ghost mid-stamp).
- After: `d-test/look-0.3975.png`, walk `frames/v-0379.png`.
- `wax-seal.webp` (green screen keyed, despilled, white highlights kept) on an opaque
  `alphaTest` cutout plane below the tally (y 0.82, 0.5 units), scale-down stamp 1.4 → 1.0 with
  the camera thud kept. `emissiveMap` carries the baked reds/highlights so it reads lit.
- Keying evidence: `key-evidence/sealrim-{dark,light}.png` (clean edges both ways).

### (3) Runes are painted glyphs, fewer and larger
- Before: `rework4-before/v-0334.png`, `rework4-before/v-0424.png` (scratches / barbed-wire ring).
- After: `d-test/look-0.3457.png` (rising past the tally), `d-test/look-0.3700.png` (crossing),
  `d-test/look-0.3975.png` (gone by the count's landing).
- `rune-ring.webp` (magenta keyed with SOFT alpha so the glow halo survives, un-premultiplied,
  premultiplied bake for rendering) on one flat plane around the stone base — additive
  premultiplied blending, tilted 0.12 so it reads above ground level, `RING_SIZE` 2.6, rising
  base → mid-height in t 0.56–0.72, spinning 0.25 rad/s, fading t 0.72–0.80. The round-3
  nine-glyph code ring is deleted.
- Keying evidence: `key-evidence/runehalo-{dark,light}.png`.
- Also fixed en route: the ring's `visible` was never flipped on (it rendered nothing in the
  first painted-images build even with opacity 1).

### (4) Crack: wider seam, visible recess, brighter edge, clear of the letters
- Before: `rework4-before/v-0277.png` (thin line through the 'f').
- After: `d-test/look-0.2864.png`, walk `frames/v-0288.png`.
- The seam is now a 4–5-step jagged zig-zag (widths to 0.11, was a single thin band), two short
  branches, black recess and the glow edge lifted to 0.95 opacity. Its centerline runs down
  x ≈ 0.78–0.87 in clear stone right of the re-spaced name (left edge ≥ 0.09 clear of 'ezodf'),
  and it never touches the letters; the beam-pool target moved with it.

## Painted layers (per `painted-layers-brief.md`) — one deploy, art-pass

### (1) Magenta keying (done first, before any scene change)
`scripts/key-magenta.py` keys all four screens with a magenta-ness score, despills, bakes an
alpha ramp, and premultiplies the two cylindrical layers: `silhouettes.webp` (149,582 B),
`foreground.webp` (137,494 B, straight alpha — DOM overlay), `rune-ring.webp` (199,998 B),
`wax-seal.webp` (250,848 B). Evidence crops on dark AND light backgrounds for fence, branch,
crypt, ivytips, grass, runehalo, sealrim — all clean. Lesson that shaped it: **mipmapping
averages straight-alpha texels, so magenta leaks at distance** (the band rendered pink over the
fog line before the premultiplied bake + `CustomBlending One / OneMinusSrcAlpha`).

### (2) Sky plate — replaces procedural sky, stars, moon
- `public/art/sky.webp` 79,896 B (≪ 1.5 MB), 2172×1074: the 3:1 plate plus 350 rows of
  synthesized headroom from `scripts/extend-sky.py` — the raw plate's top rim sits at ~35°
  elevation and the gate hero's frame top reaches ~40°, which read as a dark curved band.
- The wall is a mirrored pair of 180° cylinders (junctions meet on the plate's identical edge
  columns, so the not-seamless plate never shows an edge); both junctions show the edge column,
  which is flat blue-grey mist. The wall grows upward-only (`SKY_CENTER`), so the painted
  horizon keeps its world height and the moon keeps its elevation; extension columns converge to
  the night-sky median within 48 rows so the moon's halo (which touches the plate top) fades
  instead of running upward as aurora streaks.
- The old moon sprite is deleted. The painted moon keeps the sprite's bearing (−167.5°), which
  the moonlight still matches.
- Known trade-off: the mirrored pair puts a second moon 51° from the first, only visible to the
  rising shot's yaw; the final pose's look was yawed (−160.6° → −174°) so neither frame holds
  both. A faint halo-tail mirror remains at the cylinder junctions in the hero/final corners
  (see remaining issues).

### (3) Silhouette band — horizon ring with depth-fog-style base blending
`BAND_R` 340, 34 mirrored tiles, `fog: false` with a baked base ramp in the asset (the feet melt
into the fogged ground — after the premultiplication, with no pink). The band blends with the
exp2 fog line it sits beyond, the same mechanism as before but painted.

### (4) Foreground frame — screen-space overlay with scroll parallax
`Necropolis.tsx` `ForegroundFrame` (DOM, z 1, pointer-events none): fades in past the gate hero,
fades out across the whole explainer band (`EX.start ±`, / 0.006), `translateY` drifts ~18 px
over the walk. District/ezodf labels (z 3) stay above it.

### (5) Colour grade + N8AO
Palette graded toward the plate's violet/verdigris (`night #121320`, moonlight `#B2B0DC`,
hemi `#2A3452/#161320`, ambient `#1C1A30`). `N8AO` (n8ao via `@react-three/postprocessing`,
halfRes, aoRadius 3, intensity 0.75) as the first composer pass.

### (6) Rules kept
`npm run build` green; full pipeline re-run (below); frames LOOKed at (gate hero, avenue,
explainer beats b1/b2/crack/ring/seal, pull-back, rising, crypt, final); commit on `dashboard`;
single deploy to art-pass; no push, no production; fog exp2 density untouched.

## Verification (final state of this pass)
- Baseline FPS (pre-painted, headed d3d11 probe): **15 / 16 / 15**. After painted layers + N8AO
  (initial half-res defaults) and again at the final settings: **12 / 12 / 11**. The N8AO pass
  plus four more textures costs ~3–4 fps on this probe; the grade and sky swap alone were free.
- Walk: 34 frames (24 walk + 10 random), **0 empty** — one regression first appeared and was
  fixed by the AO trim: the crypt close-up transition frame sat at mean 0.057 against the
  checker's 0.06 floor after the darker grade; the softer AO lifted it above the floor without a
  visible look change elsewhere.
- Text contrast: 39 runs over 34 frames, **0 failures**, worst 3.3:1 (floor 3.0).
- Art report: `NECROPOLIS-PHASE2A-ART-REPORT.md` regenerated, **10 checks passed**
  (risen 221, versioneer 47).
- Typecheck/build clean; screenshots re-verified by eye at every listed frame.

## Earlier rounds (unchanged)



Brief items 1–4 (`0136c8f9`): close-up camera, carved tally from the featured row, fog with
ghost import names, ALIVE→DARK glow. Items 5–6 + review (a)–(f) (`063cf2e3`): physical events,
caption layout, halo rework, ghost lanes, black-bar removal, pull-back landing, moon-clear
beats 4–6, count/caption margin.

## Honest remaining issues

1. **Faint halo-tail mirror at the sky junctions** — the plate's moon halo runs off the
   top-left corner, and the mirrored pair's junction columns sit inside it, so a faint
   duplicated glow shows at the extreme corners of the gate hero and the final pose (only
   visible above ~35° elevation). De-haloing the corner risks dimming the moon itself (its
   centre is only ~300 px from the plate corner); say the word if it should be pushed further.
2. **The second moon still exists at −116°** (the mirrored pair's sibling, needed by the
   rising shot); the final pose now yawed to −174° so no frame holds both, at the cost of the
   real moon sitting ~6° right of frame centre in the final wide.
3. **FPS 15/16/15 → 12/12/11** (N8AO + four textures on this probe). Removing N8AO or running
   it at quarter-res would buy the fps back if wanted.
4. Post-explainer chapter choreography unchanged from `b9120b1d` (Mausoleum → Quarter flight).
5. `.tmp-kenney/` remains untracked; the lantern `.glb` is committed.
6. Scratch probes live in `dashboard/screenshots/d-test*` (git-ignored; can be deleted).
   Round-4 "before" evidence copies at `dashboard/screenshots/rework4-before/`.
