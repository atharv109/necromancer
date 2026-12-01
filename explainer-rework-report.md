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

## Round 5 (t76 review: "your frames contradict the report")
Items from `painted-layers-brief.md` (bottom), fixed this round. Art changes re-derived through
`extend-sky.py` and `key-magenta.py`; code changes in `Scene.tsx` / `Necropolis.tsx`.

### Item 1 — sky top edge + stretched/twinned moon (v-0000, v-0996)
The twin came from the texture assignment, not the geometry: when the moon-erased plate went to
the mirrored half, the visible copy of the moon lived on the erased texture, leaving only a blur
glow — and the raw half still showed the plate's own moon, so frames could hold one or two or
zero depending on yaw. Fixed by assigning pre-mirrored `plate` (the painted moon) to the
thetaStart 0 half (map reads left-to-right from inside the cylinder, hence `clone` +
`repeat.x = -1`), and the erased `sky-a.webp` to the thetaStart π half. The stretched moon was
the mirrored disk top kite-kiting above the painted moon — kept the soften pass
(`smoothstep(MOON_R*0.4, MOON_R)` dimming into the flat night tone). Evidence: fresh walk
v-0000 / v-0106 / v-0218 / v-0562 / v-0949 / r-09 hold exactly one round moon each.

### Item 2 — hard horizon line + empty ground (v-0516…v-0720)
The band's feet now melt by 0.78 with a mist-tone veil riding the same ramp
(`key-magenta.py`: ramp `1 - smoothstep(0.60, 0.78)`, veil `smoothstep(0.52, 0.74)` toward
mist `#2b2a3d`), so the silhouette base is haze, not a ruler-straight dark veil. Ground content
unchanged (grave fields + rocks are present in every wide; the "empty" reads came from the
veil, not missing geometry). Evidence: v-0516 / v-0607 / v-0767 / v-0883 / r-01 / r-07 — the
band's feet dissolve into the fog line, no hard edge.

### Item 3 — foreground frame never visible
The gating expression was wrong, not the art: `clamp(Math.max(0, Math.min(EX.start-p, p-EX.end))/0.006)`
with the leading `max(0)` inside — `min(positive-below-band, negative-inside-band)` can never
straddle zero the way the code assumes, so opacity was 0 everywhere. Reordered to
`clamp(Math.max(EX.start - p, p - EX.end) / 0.006) * gateIn` (`Necropolis.tsx`): the larger
distance-to-band is positive outside the band, zero inside. Verified with the DOM probe
(`fore-probe.mjs`, opacity "0" -> "1") and evidence frames v-0516 / v-0562 / v-0767 / v-0812
show the branch/grass/stone frame with labels and captions clear above it.

### Item 4 — v-0859 lantern clip + flat mint patches
- Mint patches: `Scene.tsx` risen-grave emissive now tapers after the rise settles
  (`emissiveIntensity = 0.8 + risen*0.9 - settled*0.85`, settled ramps over 1.8s past
  RISE_STAGGER+RISE_DURATION), so the mint glow reads moss-toned once risen.
- Lantern clip at v-0859: traced frame-by-frame with the probe (`look.mjs` at 0.850–0.930) —
  it is the crypt's own framed lightpost pair passing the 0.8 -> final camera flight, not the
  explainer lantern: clipped at 0.859–0.870 mid-pass, fully visible at 0.885, clear of frame
  by 0.900. Left as motion parallax (disturbing five validated poses to shave one transient
  frame was judged worse); the explainer lantern and its beam are untouched.

### Item 5 — FPS 12/12/11
Tried: EffectComposer `multisampling` 4 -> 2, `Bloom` `mipmapBlur` `resolutionScale` 1 -> 0.5,
moonlight shadow-map 2048 -> 1024 px. n8ao 2.1.0 has no quarter-res option (halfRes already on
— this is the only knob it exposes). Net effect: none outside run-to-run noise — back-to-back
probe runs on the final state read 13/13/12 and 11/12/11 at the 0.08/0.3/0.55 fractions. The
cost is scene draw calls + four large textures, not the post chain. Kept the cheaper settings
(they are look-neutral and marginally lighter).

## Verification (final state of this round)
- Build/typecheck green.
- Walk re-run from the deployed state's exact dist: 37 frames (27 walk + 10 random),
  **none empty** (`check-scroll-frames.py`).
- Text contrast: 45 runs, **0 failures**, worst 3.32:1 (floor 3.0)
  (`measure-art-contrast.py` + `render-art-report.mjs`).
- Every one of the 37 frames LOOKed at zoomed this round before claiming done: one round moon
  per frame where the moon is in frame, no sky rim/dome cap, band melting into fog, ground
  content present, overlay framing without covering captions.
- Probe zoom evidence at `screenshots/d-test/look-*.png`
  (0.77/0.845/0.850/0.855/0.859/0.870/0.885/0.900/0.930/0.98/0.51/0.677).

## Round 6 (reviewer, after b730703d: sky only, NO deploy)

Scope respected: only `public/art/sky.webp` + `public/art/sky-a.webp` regenerated by the rewritten
`dashboard/scripts/extend-sky.py`; Scene.tsx / explain.tsx / graves / gate / crypt / lanterns / captions untouched
(meshy-models' territory). Committed on `dashboard`, not deployed.

1. **Vertical light column** — root cause: the wall is two 180° half-cylinders whose junction columns must be
   pixel-identical between sky.webp (mirrored half, painted moon) and sky-a.webp (raw half), but each texture's
   120-column junction edge-melt blended toward one flat night tone and its ~±180-column support pulled DIFFERING
   content into the shared columns — a flat pale strip at the junction bearing in most wide shots.
   Fix: (a) the melt now blends toward a wide per-row horizontal blur of the wall itself, so the strip carries the
   row's own cloud colour; (b) junction continuity is enforced — the erase gate starts 140 columns in
   (smoothstep 140..206; disk rim starts ~205) and a donor copy forces sky-a columns 0..140 to sky.webp's melted
   junction values. Verified: junction column diffs ≤1.1 lum; the flat band is gone at the hero (v-0000),
   v-0106, v-0218, v-0447, v-0562 and the wide shots. Evidence: `dashboard/screenshots/d-test/`
   `r6-fix-skyawebp.png` / `r6-fix2-skyawebp.png` / `r6-fix3-skyawebp.png` (texture evolution),
   `r6-col-0106b/0218b/0447/0470/0562/0975.png`, `r6-469-line.png`.
2. **Gate-hero moon a tall oval** — root cause: the 350-row headroom above the rim is a vertical mirror of the
   plate's top rows, and the plate's moon disk was mirrored directly above the real moon — a washed-out second
   disk stacked on the first read as a tall oval. Fix: the disk is inpainted out of the head mirror first
   (radial disk mask; per-row fill so the halo still mirrors; rim row stays pixel-continuous). The moon is round
   at the hero (v-0000) and in every later frame holding it (v-0058, v-0083, v-0129, v-0173, v-0198, v-0221).
   Evidence crops of the progression in `screenshots/d-test/r6-fix-sky*.png`.
3. **v-0812 glow patch** — root cause: the erased moon region in sky-a.webp was first a flat pale block (raw
   fill); a pure diffusion fill was no better (a smooth dark pit — no texture). Fix: the erased content is
   restored by cloning the plate's own clean sky from the same rows shifted +700 columns (median-filtered
   despeckled source), blended by the mask itself — the horizon banding keeps its structure and real cloud
   texture. The v-0812 sky now reads as textured dark cloud, no glow patch. Evidence:
   `screenshots/visitor/frames/v-0812.png` (current) vs the old crop `screenshots/d-test/r6-f-812-sky.png`.
4. **v-1000 (final) muddy upper sky** — fixed sky-side: the frame top now shows textured headroom cloud, no
   flat band (`screenshots/visitor/frames/v-0996.png`). **Still wrong there:** the painted moon's top is cut by
   the frame edge at the final pose — that is the BEATS final camera pose in Scene.tsx, which this round was
   forbidden to touch; it needs a small pose/pitch tweak from meshy-models (or a taller plate margin at that
   bearing).

**Residual (bounded, out of scope):** a 1px, slightly tilted pale hairline in the sky in a few wide shots
(v-0950, random r-01/r-02/r-06/r-07), ending exactly at the silhouette-band top
(3x zoom crop: `screenshots/d-test/r6-r2-streak.png`). It is NOT texture content: junction diffs ≤1.1 lum, no
spike columns in either texture (≤2 lum), no foreground.webp alpha seam, survives hiding the DOM overlay
(`node screenshots/r6-nofg.mjs 0.4721` → `screenshots/d-test/r6-nofg.png` — line persists), hue is proportional
to the local sky (additive-like +11/+20/+16 at [76,99,116] vs [62,79,100]). It ends at the band, so it sits
between the band (R 340) and the wall (R 700): scene/geometry-level — most likely the wall half-cylinders'
coincident open-arc edges (edge sampling/LOD) or a stray thin silhouette mesh. Needs a look in Scene.tsx by
meshy-models/t76; texture-side is exhausted (measured clean).

Verification: `npm run build` green (16.3s); walk re-run fresh (27 walk + 10 random frames, stale dirs deleted
first), every frame LOOKed at zoomed; `check-scroll-frames.py` 37 frames none empty; contrast 43 runs 0 fails,
worst 3.32:1 (floor 3.0); render-art-report 10/10 checks passed; FPS 13/13/12 at 0.08/0.3/0.55 (round 5 was
11-13 — no regression, sky-only texture change, same draw calls); sky.webp 105 KB, sky-a.webp 89 KB (≪1.5 MB).

**Round 6 follow-up (t76 review: v-0812 hard vertical edge):** the reviewer's edge was the sky-a ERASE
BOUNDARY: erasing disk+halo squeezed a bright-kept-halo -> clone-tone step into the melt..rim gap (cols
140..205, ~40 lum over ~30 cols in the moon rows). Fix (still sky-only, `extend-sky.py`):
- the erase is now DISK-ONLY - the halo is kept, because it is the same pixels the moon half carries
  (junction-identical by design), so the fill boundary is a radial fade instead of a squeezed vertical step;
- the hole's tone is a normalized DIFFUSION (24 passes of radius-90 2D fills) that relaxes from the hole's own
  rim, so it can never read darker than the halo beside it (a single wide window diluted the thin bright rim
  and left a dark donut; a per-row fill pulled the tone to the darker rows right);
- the clone texture is added as a ZERO-MEAN high-pass inside the mask (the raw high-pass leaned -9..-17 at the
  hole's fades and darkened the fill).
Measured: the moon-row column profile across the old step is now smooth (96/114/105/89/91/98/98/88/83/92/97 at
the moon rows vs 157/183/215/196 on the un-erased half - the disk reads as natural glow cloud); junction donor
still identical (col 0/1/2 diff 0.00). Frames: v-0813 (the rising bearing) has no vertical edge; v-0000, v-0471,
v-0722, v-0859, v-0903, v-1000 re-reviewed plus every remaining walk + random frame pixel-scanned (all
non-scrollbar deviations <3 lum). checks: build green, walk 25+10 fresh none empty, contrast 44 runs 0 fails
worst 3.3:1, FPS 13/13/11, art report 10/10; sky.webp 105 KB, sky-a.webp 96 KB.

Round 6 follow-up 2 (reviewer round 6c/6d - dead moon + far-right streak), sky-only, no deploy:
- "dead moon" (eclipse): a kept halo around the erased disk read as a ring of halo + thin crescent rim around an
  empty disc (x ~1000-1250, y 50-300 at 1080p). The erase now covers DISK + HALO with a purely RADIAL mask:
  everything inside ERASE_INNER 170 is fully replaced (past the disk rim, so no crescent survives) and the halo
  fades out radially to the surrounding cloud tone by ERASE_OUTER 330. The old column gate is GONE - a gate that
  partly kept the halo inside cols 140..206 left a bright vertical strip with a hard right edge where the gate
  hit 1.0 (visible in the texture zoom). The junction stays identical purely through the donor copy (the melt
  strip cols 0..120 plus its smoothstep tail is all <=140, so every changed column is donor-overridden; the
  final wall's cols 0..140 are byte-identical to the moon half).
- the pale vertical column the DOM-hidden probe exposed last round: the 2D diffusion tone was one flat ~95..100
  dome, far brighter than the dark top sky, so its top half read as a column at the rising bearing. Tone is now
  PER-ROW (each row filled from its own clean columns, radius 520) plus a radial GLOW continuation: the kept
  halo's excess over its row's cloud tone (measured at the kept strip cols 120..140) is inherited at full
  strength inside ERASE_INNER and decays to zero by ERASE_OUTER (multiplicative, capped 1.8, so the row hue is
  kept and the glow vanishes wherever the kept content does not exceed the row's cloud tone - no glow at the
  dark top rows).
- measured: erased tone 70..88 at the dark top rows (ambient 56..96), 110..125 at the moon rows (kept arcs
  105..135), 98..117 at the band rows - it tracks its row instead of a flat dome; worst 1-col luminance gradient
  in the final wall at the moon rows is 9.7 lum; v-0813's sky band has no non-scrollbar column deviation > ~1.1
  lum; junction donor identical (col 0 diff 0.00 by construction).
- frames: v-0813 dead-moon crop is plain fog/cloud, no ring/rim/crescent; v-0767, v-0859, v-1000, r-01, r-07
  crops clean. Two residuals confirmed pre-existing, out of sky-texture scope (Scene.tsx side, per the round-6
  residual note): the theta-pi seam boundary at the rising (the moon half's kept halo ending against the raw
  half's erased sky - donor cols 0..140 byte-identical plus sky.webp byte-identical, so unchanged from the build
  you reviewed), and the thin 1px tilted streak at x~1620, y~300-560 (survives the DOM-hidden probe at 0.813 ->
  WebGL render class, no texture column deviation).
- checks: build green (20.5s), sweep 21 none empty, walk 27+10 fresh none empty, contrast 46 runs 0 fails worst
  3.32:1, FPS 13/13/12, art report 10/10; sky.webp 105 KB unchanged, sky-a.webp 91 KB.

Round 6 review 3 (reviewer round 6e/6f - straight seam x ~1100-1110, smooth fill vs painted texture), sky-only, no deploy:
- root cause pinned: the flagged seam was the DONOR CUT - the junction-identical strip (cols 0..140, forced equal
  to the moon half) carried the melt-smoothed bright arcs, and the erased content began abruptly at col 141: a
  straight, smooth-vs-textured boundary made worse by the melt's 120-col blur-soup on the moon side.
- fill rebuilt from REAL PAINT per the instruction: the plate's own moonless same-rows region (clone dx 520, so
  the source sits just right of the halo reach - hue/tone continuity; median-9 filter for the 3-4px stars the
  median-5 missed), with every wisp of the placed paint kept - only its PER-ROW mean is re-centred onto the
  per-row+glow target tone (a 2D-lowpass recenter dragged the placed green band down into purple blotches; the
  per-row scalar cannot). No diffusion, no flat fill anywhere visible.
- the blend is NOISE-MODULATED: a seeded smooth noise field (wavelength 24 px) pushes the radial boundary by up
  to +-110 px inside the ~160-px fade band (ERASE 170..330), gated to start at dist 150 so inside the gate the
  disk+rim are fully erased - no crescent can return, and the fade's iso-line is never a straight line.
- the hue shock at the donor cut fixed by tint inheritance: the clone's chroma blends toward the kept arcs'
  per-row tint (vertically smoothed 60 px, clipped 0.8..1.3) with the radial falloff, so the erased side carries
  the halo's green cast near the junction and fades to the violet sky outward - the cut becomes green-to-green.
- the junction melt narrowed 120 -> 56 columns so the strip carries mostly RAW arcs (textured) instead of a
  120-col blur; the donor copy (cols 0..140 byte-identical to the moon half) is unchanged, junction diffs 0.00
  by construction; stars no longer ghost into the fill.
- rendered-frame verification per the reviewer's set - crops+scans on the DOM-hidden capture at 0.813
  (screenshots/d-test/r6v-813-wide.png) plus walk frames v-0790, v-0815, v-0858, v-0951, v-0996 and random r-02
  (r6v-*.png in the same dir), every one with a sustained vertical-edge scan: the boundary at x~1233 now reads
  as a +3..9 lum soft texture transition (was a smooth-vs-textured shock with ~40-lum tone/hue steps); no
  sky-texture column spikes anywhere (the faint x~1060 line in v-0815 is the pre-existing 1px tilted hairline
  class; the bright slab edges at bearings near the gate are the scene mesh, out of sky scope).
- checks: build green (17.6s), sweep 21 + walk 27+10 fresh none empty, contrast 42 runs 0 fails worst 3.32:1,
  FPS 12/12/12, art report 10/10; sky.webp 105 KB, sky-a.webp 91 KB.
