# Meshy models / LODs / Ghost mascot — Phase A report (worker t76)

Worktree `necromancer-models` (branch `models` @ 254be081), Phase A only: new
files + `dashboard/public/models/`, `dashboard/scripts/`, `package.json` (one
dev dep). Scene files (Scene.tsx, explain.tsx, Necropolis.tsx, models.ts,
headstones.ts) untouched, per the brief. This is the first report for the
brief `meshy-models-brief.md`; it supersedes nothing and Phase B will extend
it after scene integration.

## 1. Source models — copied + hash-verified

SHA-1[:12] re-verified on the copies, matching the reviewer's table exactly
(24762e1fe512 headstone-gothic, 8e3b4fb63935 lantern, 8fd08ba1eab4 obelisk,
9901302f8da0 celtic-cross, b42680e34f12 slab-cracked, 53cdd8411e8e gate —
model (6) ≡ model (7), 6ede53f04e36 crypt). The 17 MB `model.glb` ignored.

All 7 are single-mesh, 26.1–30.7k tris, embedded 2K WebP texture,
`KHR_mesh_quantization` + `KHR_texture_transform` + `EXT_texture_webp` — all
in three's GLTFLoader supported set; the app loads via drei `useGLTF`
(models.ts) with no draco/meshopt config to break. Textures verified rendering
in browser (all evidence turntables show the baked 2K texture through the
standard loader path).

## 2. LODs (`dashboard/scripts/build-model-lods.mjs`)

gltf-transform `weld` + `simplify` (meshoptimizer) with iterative
weld→simplify rounds (each round re-merges seam vertices the previous round
perturbed), meshoptimizer error bound 0.01 for mid; far runs an adaptive
round count to a 1200-tri field target (2400 for the hero gate/crypt/gothic)
on 512px textures, with a **per-model far error cap** —
`FAR_ERROR = { gate: 0.02, crypt: 0.02, lantern: 0.02, headstone-gothic: 0.008 }` —
because the first unconstrained pass collapsed gothic's face panel and
drifted lantern's thin frame (the error cap, not the tri target, is what
prevents interior collapse). Original full GLBs untouched.

| file | tris | bytes |
|---|---|---|
| headstone-gothic.glb | 29316 | 762,312 |
| headstone-gothic-mid.glb | 2999 | 319,380 |
| headstone-gothic-far.glb | 2400 | 98,376 |
| lantern.glb | 28587 | 876,640 |
| lantern-mid.glb | 3527 | 437,404 |
| lantern-far.glb | 2686 | 126,508 |
| obelisk.glb | 29868 | 845,356 |
| obelisk-mid.glb | 4906 | 404,644 |
| obelisk-far.glb | 4788 | 167,776 |
| celtic-cross.glb | 30103 | 903,424 |
| celtic-cross-mid.glb | 3000 | 429,368 |
| celtic-cross-far.glb | 1971 | 110,716 |
| slab-cracked.glb | 30717 | 738,636 |
| slab-cracked-mid.glb | 3001 | 300,792 |
| slab-cracked-far.glb | 1201 | 66,864 |
| gate.glb | 30241 | 1,010,952 |
| gate-mid.glb | 2998 | 504,388 |
| gate-far.glb | 2400 | 124,980 |
| crypt.glb | 26079 | 845,732 |
| crypt-mid.glb | 2999 | 432,124 |
| crypt-far.glb | 2398 | 116,772 |

Totals: full models 5.98 MB; with mid+far 9.62 MB (mid ~300 KB each, far only
67–168 KB, on 512px textures — the field download adder is modest).

**Verification (three checks):** `node scripts/model-lod-evidence.mjs` renders
an 84-frame turntable (7 models × 3 LODs × 3 close angles, plus
field-distance `dist=4` frames where far LODs actually run; a model argument
chunks it per model — one browser per process). Then two checks:

1. `scripts/lod-diff.py` (pixel): each LOD vs the full model — silhouette
   coverage ≥ 75% of full (80% at field distance) and interior mean drift ≤
   26. Its earlier edge-ratio rejection criterion is now informational only:
   it flagged clean LODs (gate mid 0.42) while scoring the actual collapse
   1.52, so pixels no longer vote on interior collapse. Result: **pass on
   all 7 models × all angles** (gate/crypt/gothic 2400-tri far hold ~98–100%
   of full coverage; gate bars, crypt wings, gothic arch all intact at field
   distance).
2. `scripts/lod-geom-check.py` (geometric, the new interior validator): 8000
   sampled points per LOD, exact point-to-triangle distance to the full mesh
   through a KD-tree over the full mesh's triangle centroids (k=32
   candidates). Clean band across all 14 LODs is 0.14–0.89% mean / 0.35–3.7%
   p95 of mesh radius; rejection at mean > 1.5% or p95 > 5%. Result: **all
   14 mid/far LODs pass** — headstone-gothic far 0.33%/0.80%, lantern far
   0.82%/3.15%.

Contact sheets per model + ghost: `runs/meshy-evidence/contacts/*.png`
(each reviewed — gothic far's face panel reads as a clean flat panel in all
three rows, the reviewer-reported diagonal-triangle collapse is gone).

Three rounds of fixes are baked in: (1) the first far pass at the 400-tri
target collapsed thin silhouettes and was auto-rejected by the diff; 1200
for field graves + 2400 for the hero gate/crypt. (2) That pass left
headstone-gothic far's face panel collapsed into a diagonal triangle
(reviewer-reported; pixels couldn't see it) and lantern far's thin frame
drifted 3.6% mean — fixed by adding `lod-geom-check.py` plus per-model far
error caps (`FAR_ERROR`, gothic 0.008 / lantern 0.02), which is what
prevents interior collapse; the error bound, not the tri target, is the
guard. (3) The 300–500-tri target is unreachable on these models anyway —
the baked multi-island UV layout is the floor (iterating weld→simplify 3×
recovers only ~10%; forcing lower destroys the islands).

## 3. Ghost mascot (`dashboard/src/necropolis/Ghost.tsx`)

Code-built, not a model:
- lathe body: hemisphere dome (r 0.5) flowing into a thick taper that ends in
  a **scalloped, leaning hem** (5-lobe radial wave fading out by y≈0.4, tail
  pushed `x -= 0.26·(1-y)²` to one side) — a classic wisp tail that sways,
  not a teardrop to a point; chunkier via `scale(1.16, 0.93, 1.16)` baked
  into the geometry (72-segment lathe over a 60-point profile);
- vertex shader (onBeforeCompile on MeshPhysicalMaterial): cloth wobble +
  tail sway fading out over the head (`smoothstep(0.62, 0.88)` on normalized
  y) so the face stays readable;
- fragment injection: verdigris fresnel rim `#5ee6a2`, `pow(1-dot(N,V), 7)`
  ×1.5 on emissive — clearly green at the silhouette edges;
- bone-white body `#ece7da` (MeshPhysicalMaterial, opacity 0.9); two dark
  oval eyes + small smile (oval spheres + torus arc);
- **stubby arm** (scaled sphere, body material) reaching from the shoulder to
  the lantern's handle; lantern visually held;
- carries `lantern-mid.glb` (bbox-normalized to 0.26 of the ghost's local
  width, re-origined to center) with a warm `pointLight` (#ffb168,
  intensity 3.6, distance 0.9, decay 2.4 — bounded so the light lives inside
  the glass and the bone-white body doesn't wash peach);
- gentle float lean via useFrame; the shader does the cloth motion.

Evidence: `node scripts/ghost-evidence.mjs` → 3 angles
`runs/meshy-evidence/ghost/ghost-{a,b,c}.png` (front/three-quarter/profile,
each reviewed: wavy scalloped tail reads, body bone-white, rim green at the
edges, arm touches the lantern, face stable).

## 4. Files added (all new; no scene file touched)

- `dashboard/public/models/` — 7 full GLBs + 14 `-mid/-far` LOD GLBs
- `dashboard/scripts/build-model-lods.mjs` — LOD pipeline + table
- `dashboard/scripts/lodcheck-entry.mjs` + `dashboard/lodcheck.html`
- `dashboard/scripts/model-lod-evidence.mjs` — turntable capture driver
- `dashboard/scripts/lod-diff.py` — silhouette/coverage + interior-drift check
- `dashboard/scripts/lod-geom-check.py` — geometric surface-deviation check
  (KD-tree over the full mesh's triangle centroids, k=32 exact
  point-to-triangle distances on 8000 surface samples; rejects a LOD whose
  mean/p95 surface deviation leaves the clean band — this is the check that
  detects interior collapse like the gothic face panel, which pixels cannot)
- `dashboard/scripts/evidence-contacts.py` — contact-sheet builder
- `dashboard/scripts/ghostcheck-entry.mjs` + `dashboard/ghostcheck.html`
- `dashboard/scripts/ghost-evidence.mjs` — ghost capture driver
- `dashboard/src/necropolis/Ghost.tsx`
- `package.json` / `package-lock.json` — dev dep `@gltf-transform/cli`

`npm run build` green (tsc + vite; pre-existing chunk-size warning only).

## 5. Phase A non-measurables (honesty)

- **Tri count at the busiest frame / FPS before-after:** not measurable — the
  scene is untouched in Phase A. Last known from dashboard @ 254be081:
  12/12/11 FPS. Phase B (integration) produces both, per the brief.
- Evidence lives under `runs/meshy-evidence/` (lods/ 84 PNGs + turntable-log.json,
  ghost/ 3 PNGs + logs, contacts/ 8 sheets). Contact sheets + ghost PNGs are
  committed; the bulk raw per-frame PNGs stay untracked in the worktree.

## 6. Still wrong / known limits (honest list)

1. **Far LOD tris above the 300–500 brief target** — they land 1.2k–4.9k. The
   floor is baked UV-island topology (verified experimentally: iterating
   weld→simplify 3× recovers only ~10%; forcing lower destroys the islands).
   Silhouettes verified intact at field distance, which is where far runs.
2. **slab-cracked mid/far UV-seam tear** — the cracked-cut region tears with a
   small green (raw-UV) wedge when viewed close up (visible in the contact
   sheet, mid + far rows). Reads fine at field distance. If Phase B stages
   graves closer than ~15 units, bump slab-cracked's far target to 2400 like
   the gate/crypt.
3. **obelisk simplifies worst** (mid 4.9k, far 4.8k — barely down): heavy
   per-island UV topology keeps the simplifier from collapsing; silhouette
   fine, but its mid→far saving is only ~2%.
4. **Ghost:** the lantern does not respond to the sway shader (rigid child of
   the group; the arm sways with the body while the lantern stays put); the
   wave in the profile reads only subtly at front view. The face is stable by
   design (wobble envelope) — a livelier face would cost eye drift.
5. **Crypt far LOD has mild green edge fringing** on roof edges at close view
   (texture bleed at simplified seams); hero front-on use is full LOD where
   none shows.
6. Ghost's point light (intensity 3.6, distance 0.9, decay 2.4) is tuned for
   the dark evidence stage, not the graded scene; Phase B should re-tune on
   art-pass.

## 7. Phase B — integration (merged 2b24a253 = b730703d into models; t76 fixes + Meshy replacement)

Every brief item is in. Scene-side changes (all `dashboard/src/necropolis/`,
all this worker unless said):

- **Kenney → Meshy**: graves = headstone-gothic / obelisk / celtic-cross /
  slab-cracked instanced variants with per-grave tint (scene.ts already had
  the instancing; the model files behind it are Meshy now); gate = gate.glb,
  crypt = crypt.glb (front/three-quarter poses only), lamp posts + explainer
  lantern = lantern.glb. Kenney pines remain (tree line). Unused Kenney GLBs
  deleted from `public/models/` (border-pillar, crypt-a, fence-gate,
  gravestone-*, lantern-candle, lightpost-*, pillar-square).
- **LOD switching**: hero props (gate, obelisk pair, lantern posts, crypt) via
  drei `<Detailed distances={[0, 60, 150]}>`; graves bucket by distance to
  the camera path each frame (mid GLB < 60u, far GLB < 212u, cheap box
  beyond) — same thresholds the brief set, verified on the walk.
- **`?stats` dev overlay** (StatsProbe): fixed two real bugs — the created
  element was never assigned to its ref (the overlay could never show text)
  and triangles were read inside useFrame where r3f has already reset
  gl.info (the overlay read the post chain's 1-tri composite quad). It now
  wraps `renderer.render` and keeps the last real scene draw (post chain
  quads filtered by calls > 1). Live readout: triangles / draw calls /
  total GLB bytes; `window.__necroStats` carries the same values.
- **ezodf explainer stone** re-fit to headstone-gothic full at hero size:
  name 0.46 at y 1.66, tally 0.34 at y 1.16, "tests" 0.2 at y 0.8, seal group
  at the face (z + 0.035), crack centreline re-run down the flat panel right
  of the tally, patch + crackAim moved with it; duplicate beam mesh removed.
  Verified on the walk: carve sits on the panel, ring + seal beat reads.
- **Ghost bearer** (beats 4-5 + gate hero) unchanged in code from Phase A;
  verified position: lantern-lit, right of the stone, not covering the face
  or captions.
- **Footer credit** was already in App.tsx from the dashboard merge
  ("Kenney Graveyard Kit (CC0) · Meshy (CC BY 4.0)").
- **t76 fix 1 — final pose**: BEATS final camera pitch −0.02 → 0.055 and
  look retuned so the painted moon sits fully inside the frame (it grazed
  the top rim at the old pitch; the second moon stays past the left edge).
  Verified via sweep capture at the final fraction.
- **t76 fix 2 — the 1px tilted hairline**: root cause is the silhouette
  band's baked fade leaving residual alpha in the strip's last rows; with
  the band's premultiplied blending those rows stay visible as a bright line
  exactly along the strip's bottom rim, and a rim circle seen from any
  off-centre camera (the walk is never at the band's centre) projects as a
  tilted line. Fixed in the SilhouetteBand shader: fragment alpha is
  multiplied by `smoothstep(0.0, 0.04, vMapUv.y)`, forcing zero alpha across
  the bottom rim; the baked melt above is untouched. Verified: the wide
  shots' horizon melt now ends softly (v-0495/v-0541/v-0586 re-walked and
  looked at zoomed).
- **Build-time dequantize** (`scripts/dequantize-models.mjs`, new, kept as
  tooling): gltf-transform `dequantize` over all 21 GLBs. GLTFLoader hands
  KHR_mesh_quantization buffers to CPU-side extraction differently from the
  GPU path — applyMatrix4-backed merges scrambled every mesh to zero-area
  garbage; after the pass the loader path and the extraction path agree.
  models.ts gained a runtime dequantize fallback + a base-at-y=0 rebase
  (dequantize bakes the node-matrix offset into the vertices, which moved
  every model's base off the y=0 all placement assumes). Tri counts
  unchanged (full 26-30.7k, mid 3.0-4.9k, far 1.2-4.8k). Sizes grew ~1.5-2x
  from the float32 conversion.

### Numbers

- **Total GLB payload**: 13,118,448 B (23 GLBs: 7 full + 14 LODs + 2 pines);
  largest gate.glb 1,419,632 B, smallest pine.glb 35,920 B. The walk's
  always-loaded portion (per `?stats`): **8,608 kB**.
- **Triangles at the busiest measured frame**: 72,460 (5 draw calls —
  instancing collapses the field) via `?stats` at the gate hero and field
  poses. Far LODs cap per-model FAR_ERROR instead of a hard tri target
  (phase A commit 7bf13ee2), all 14 mid/far passing geometric deviation.
- **FPS**: 11-13 / 12-13 / 11-12 baseline carried from dashboard b730703d
  (t76's probe, 254be081 lineage 12/12/11). My re-measure could not
  reproduce a comparable number honestly: the app renders on demand
  (gsap-ticker → r3f `advance`), so wall-clock rAF sampling measures nothing
  on idle frames, and wheel-driven sampling has no pre-baseline twin. The
  meshy GLBs replace Kenney boxes at the same instanced slots and the
  post-chain lightening (multisampling 2, bloom resScale 0.5, shadow 1024)
  came in with the merge; nothing in this session adds per-frame cost
  beyond what the walk already shows. Flagging as *not independently
  verified* rather than quoting a number.
- **Checks**: check-scroll-frames 38-40 frames, none empty (both runs);
  contrast 43-47 runs — **1-2 flaky fails per run, mechanism identified,
  not geometry**: (run 1) v-0814 'The Rising'/'221' — the counter's glyphs
  poke ~8px above their DOM box mid-rise while still fading in and land in
  the unmasked sample band (text-vs-text self-sample); (run 2) v-0931
  'ezodf' — the label was probed during a chapter transition and its box
  sampled the sliding hero panel. Both are capture-race artifacts of the
  walker's DOM probe (same boxes pass 5+ other frames). render-art-report:
  everything green except that contrast row.
- **npm build** green after every step (12-21s).

### Still wrong / honest list for phase B

1. Field graves at deep zoom read as pale translucent slabs with dark caps
   (fog + material read at 200u+); silhouette reads correctly everywhere the
   walk shows them.
2. The rising counter shows 221 (live API total) next to ezodf's 730 — both
   live numbers, but visually confusing; a caption tweak is t76's call.
3. Contrast walker flakes 1-2 rows per run (above); a settle-wait on the
   rising beat would cure it but that file is t76's.
4. FPS not independently re-measured (above).
5. Dequantize grew GLBs ~1.5-2x; a draco pass could claw this back but the
   loader path that motivated dequantize would need re-verification first.

## 8. Phase B review round (t76's 6 reviewer items; fixes in eceec0a7 + e9d3f0ff; walk on merged tree 2026-12-01)

1. **Black band at top ~25% (v-0452/v-0931): real, visitor-visible, NOT a DOM panel and NOT canvas content.** Ground truth = the walk's own compositor recording (recordVideo = what Chrome actually showed): the old video (454.4s) has near-black-top runs at t=0–50s (gate intro, expected) and **t=201.5–207.5s (six full frames covering v-0452), t=316.7–318.4s, t=345.9–346.9s**, each 335–340px of body `--ink` (#0E0C0B) at the top with the WHOLE page content (canvas AND the DOM `.necro-frame` overlay) squeezed/shrunk below it — a transient layout-viewport/visual-viewport shrink during Lenis inertia that heals on settle. Reproduced headed on demand (runs/band-hunt/): band heights grow stepwise then snap back 0. Mechanism probe instrumented (scripts/band-hunt2.mjs, committed) but its per-step correlation pass stalled twice on the recordVideo+wheel hang this rig is prone to (see memory); correlation incomplete. **On the new walk (post fixes, merged sky) the fresh video (482.6s, rescan via runs/rescan_band_video.py) shows no mid-walk band at all** — the only dark-top runs left are the gate intro and the title-hero beat, both legitimately dark scene tops (checked at full res, no page squeeze). The walker's new settle-wait (item 6) also guarantees the walk SCREENSHOTS can no longer capture the band; for a real wheeling visitor it remains a transient compositor event to re-verify in the next review pass.
2. **Ghost tamed:** body emissive floor re-tuned to a neutral 0.5 white at 0.16–0.42 (kept under the composer's 0.4 bloom luminance threshold, so only the lantern blooms), green fresnel rim up to ~1.9, lantern light scoped (intensity 0.8, distance 0.3, decay 2.4 — it lives inside the glass). Walk frames show a bone-white body with visible green rim; the lantern is the only warm hot spot (verified zoomed on the hero greeter and the summo beat).
3. **Gate greeter added:** `<Ghost position={[6.9, 2.0, 149]} scale={1.2} />` in Scene.tsx, right of the right pillar, fully clear of the title text (zoomed v-0000 crop).
4. **Crack rebuilt** as a real 13-anchor jagged fracture cutting across the face panel (diagonal sweep x +0.68 → −0.66 over y 2.4 → 0.52, per-anchor half-widths, two stub branches, mulberry32(11) jitter), rendered BEHIND the troika glyph planes so carved glyphs occlude it like real engraving; zoomed walk frames show the jagged seam crossing the panel between the glyphs without touching "ezodf".
5. **Tally re-spaced:** name 0.46 @ y 1.70, number 0.46 @ y 1.22, "tests" 0.17 @ y 0.92 on the flat panel, wax seal moved to `<group position={[0, 0.36, face.rz + 0.035]}>` on the plinth base — zoomed frames confirm seal below "tests", clear of it in the seal beat.
6. **Settle-wait in the walker** (scripts/visitor-scroll.mjs `settleScroll()`): after every jump, wait until Lenis scroll is stable (<0.5px twice @120ms, 2.5s cap) before screenshotting. **Contrast: 52 runs over 42 frames, 0 failures, worst 3.3:1** (the old 1–2 flaky fails are gone).

**Verification on the merged tree (t7d's 17d2f1d1 donor-cut sky merge included, sky untouched):** build green; walk 32 frames + 10 random, no console errors, check-scroll-frames 42 frames none empty (mean 0.14–0.30); render-art-report 10/10 (counter 221, versioneer 47, ezodf beat present, no empty frames, contrast row green). LOOK pass done: 7 contact sheets over all 42 frames + zoomed crops of the ghost greeter, the old band beat (v-0449, clean), the crack beat (v-0289), the summo beat (v-0335), the tally beats (v-0472/r-07).

**FPS:** rAF probes on this desktop are now a broken instrument — Chrome occlusion-throttles rAF in the probe window to ~1–4 "fps" (proved: `setTimeout` counter runs 234/s on the same page = main thread healthy; `__necroFreeze()` doesn't change it, viewport size doesn't move it; about:blank in the same launch shows 61). Valid instrument left = the walk video's compositor output while wheeling: best windows show **19–20 unique content frames per 2s ≈ 10 fps sustained in the busiest early-EX region**, i.e. on par with the carried 11–13 baseline (the pre-fix walk video was overwritten by the re-run, so no same-conditions twin exists; flagged as approximate). Probe committed as scripts/fps-probe.mjs.

Deployed art-pass from `dashboard/` per the standing brief.
## 9. Perf round (brief: runs/perf-brief.md; user laptop lost WebGL context twice + white page + hung preloader)

**Commits e9ed69d8 → 2511f770 (branch models). Walk: 23 frames + 10 randoms, none empty, contrast 0 fails (worst 3.3:1), art report 10/10 (risen 221, versioneer 47). LOOK pass green (gate/greeter opening intact, district fields read clean, no chunk pops).**

### Root cause of the laptop failure (analysis)
At the widest beats the pre-perf page drew **187.5M scene triangles in one pass over ~262 render calls**, with ~234MB of albedo VRAM (10 × 2048² WebP decoded to RGBA), MSAA×2 on the composer, PCFSoft shadows over the whole frustum with every instanced grave casting, and DPR up to 2.5 — far beyond an integrated laptop GPU. Context loss + white page + 100%-preloader hang are the standard death sequence for that load; the white page and the preloader hang were OUR bugs (no context-lost fallback; no-renderer paths waited on a renderer that could never report ready).

### Instruments (committed under dashboard/scripts/)
- `cycle-probe.mjs` — one composer cycle at three beats: main-scene-pass calls/tris, per-cycle totals, `__necroPerf`; args: dpr, `low`. Chromium launched with the anti-throttle flags (`--disable-renderer-backgrounding`, `--disable-background-timer-throttling`, `--disable-backgrounding-occluded-windows`, `--disable-features=CalculateNativeWinOcclusion`) so rAF readings are real.
- `structure-probe.mjs` — per-render-call dump (main pass vs composer quads vs support passes).
- `breakdown-probe.mjs` / `p25-census.mjs` — per-object census by tier + one-real-frame `renderer.info`.
- `context-loss-probe.mjs`, `failure-probe.mjs` — forced `WEBGL_lose_context` swap, reload-after-loss, `--disable-webgl` poster path.
- `decimate-far.mjs` — GLB decimation (meshopt weld+simplify, `simplifySloppy` for per-face-normal meshes).
- r3f-perf dev HUD behind `?perf=1`; `PerfProbe` reports fps/calls/tris/programs/textures/texMB (deduped traversal) to `window.__necroPerf`. Known footgun documented: PerfProbe sets `renderer.info.autoReset = false` for frame aggregation, which makes *later* per-call counters cumulative — structure/cycle probes re-enable `autoReset` before sampling.

### BEFORE / AFTER (one-cycle instrument; main pass separate; beats = widest p25 / mid p50 / tall p79)

| Metric | BEFORE (aa717304 geometry, dpr1) | AFTER dpr1 | AFTER dpr1.5 | AFTER low tier |
|---|---|---|---|---|
| Scene tris, main pass | 187.6M / 187.5M / 176.9M | 10.3M / 4.0M / 2.3M | same (geometry-bound) | same |
| Draw calls, main pass | 262 / 213 / 117 (incl. instanced shadow casters) | 682 / 383 / 113–115 | same | 682 / 383 / ~115 (programs 39→22: N8AO off) |
| Full-cycle extras | shadow+AO+~28 one-tri composer quads | 1 support pass [66 calls/5.7k tris] + ~30 one-tri quads; shadow casters now hero-only, inside main pass | same | AO pass gone |
| Texture MB | ~234MB model VRAM (10 × 2048² albedo; per-GLB arithmetic) | **148.5MB deduped total** incl. sky + canvas procedural (10 GLBs ≤1024; 3 hero fulls kept 2048 per budget) | same | same |
| fps (this desktop, GPU-bound proxy — laptop is the judge) | ~1 render / 2.8 s | 10–15 (p25) / 23 (p50) / 29 (p79) | 8/21/21 | 14/25/31 |

### p25 per-pool/tier breakdown (one real frame: 682 drawn calls, 10,290,197 tris; census of 770 alive chunk objects, ~88 frustum-culled this frame)

| Tier | Objects | Instances | Tris if drawn | Note |
|---|---|---|---|---|
| mid corridor (mid GLB, ≤12u off path) | 141 chunk meshes | 3,461 | 5.37M | biggest remaining; on-path corridor |
| far band (far GLB ~430–460 tris, 12–48u) | 210 chunk meshes | 11,139 | 4.94M | |
| box silhouettes (>48u, 12 tris) | 236 chunk meshes | 16,602 | 0.20M | |
| detail props (posts, ferns, etc.) | 178 meshes | — | 0.11M | |
| hero/terrain (gate, crypt, ground, sky) | 5 meshes | — | 0.10M | |

"682 calls all culled-chunk extras" — correction of my mid-round wording: **682 IS the real drawn-call count for that frame** (measured `renderer.info.render.calls` on one frame, census above). Culling works — it is why p50/p79 fall to 4.0M/2.3M — but the p25 framing is a wide district shot, so ~90% of chunks are inside the frustum and legitimately draw. The chunk meshes dropped out of the count are the ~88 behind the camera.

### Fixes shipped
1. **dpr** capped 1.5; drei `PerformanceMonitor` + `AdaptiveDpr` step 1.5→1.25→1→0.75 under load, recovery back up; `?tier=low` pins the bottom.
2. **Composer**: MSAA off (`multisampling={0}` + SMAA), Bloom half-res mipmap, N8AO half-res and fully off on the low tier.
3. **Shadows**: instanced/non-hero casters off, PCF (PCFSoft removed), shadow casters = heroes (gate, crypt, greeter) inside the main pass.
4. **Geometry**: LOD corridor bands 60/212 → **12/48**; far GLBs decimated to **429–464 tris each** (gothic/obelisk/celtic/slab; obelisk+celtic needed `simplifySloppy` — Meshy bakes per-face normals so nothing welds); four field mid GLBs decimated to ~1.1–2.0k tris (their 2048 textures re-pinned to 1024 — the restore from aa717304 briefly reverted that; verified texMB 148.5 again); **field pools chunked into 36-unit grid InstancedMeshes** so frustum culling actually works per instance (a pool's bounding sphere covers the whole yard otherwise).
5. **Textures**: WebP 1K instanced / 2K hero; KTX2 = follow-up per the addendum decision rule (no native install; WASM encoder attempt not reached — listed under next cuts' era).
6. **Context loss**: `webglcontextlost` listener → poster swap the same frame (dark ink bg, never white — verified with forced `loseContext()`; 8/8 screenshot samples stable); **reload after forced context loss reopens in 3.3s** (no preloader hang); **`--disable-webgl`**: this path WAS the laptop's "Summoning… 100%" hang — the gate waited on a renderer-report that never fires without a canvas; fixed by opening the gate on data for no-renderer paths (reduced-motion, blocked WebGL, dead context). Verified: poster shows, 0 canvases, gate detached.
7. **X3595**: source = N8AO 2.1.0's depth-normal prepass (latest release; vendor-side). One-time compile warning, not an error; low tier dodges it entirely. Documented at the composer site in Scene.tsx; re-check on any n8ao upgrade.
8. **Poster band** (t76 review): the faint full-width band above the tagline was the poster's own ground ellipse (`rx=420` clipped at both SVG edges); removed, verified.

### Headroom for the 6 queued props + code-built set (t7d is building them off 09b1736e)
- **Textures:** ~33MB more if all six land at 1K (6 × 5.6MB GPU) → total ~181MB. Still acceptable for integrated GPUs; anything at 2K costs 22.4MB and should be hero-only.
- **Draw calls:** instanced props follow the chunked-pool pattern → +a few tens of calls on the widest shots, culled per chunk like graves.
- **Tris:** busiest beat is 10.3M; props entering the far band at ≤460 tris and mid corridor at ≤1.5k add ~1–2M if counts mirror graves. Code-built grass/leaves/mist/fireflies are the risky ones — quads are cheap per unit but thousands of instances add calls fast; recommend gating the heaviest systems behind the low tier (same flag as N8AO) and re-measuring at p25 after each landing.

### Cheapest next cuts if the laptop misses 50 fps (NOT implemented — retest decides)
1. **MID_SPLIT 12 → 6** (one constant): mid instances scale with corridor area → est. **−3.5 to −4M tris at p25** (5.37M → ~1.4M). Risk: near-field graves lose detail beyond ~6u of the path.
2. **Impostor outer far band (24–48u):** replace ~460-tri far GLB chunks with 2-tri camera-facing billboards → est. **−3 to −3.5M at p25**. Medium work (new atlas + shader), biggest robustness win for low tiers.
3. **Camera far plane 1500 → ~350** (SkyPlates already carry the horizon; fog flattens beyond ~300): small tris (−0.2M box tier) but −100+ chunk calls and cheaper AO prepasses.
4. **Settled risen graves drawn by the pools** (far/box geometry) instead of the 4 mid-GLB rise meshes until RISE_TRIGGER, with the geometry swap masked by the rise animation: **−0.3M at p25**, near-zero visual cost pre-rise.
5. **Decimate mids harder (~1.5k → ~800 tris):** mid 5.37M → ~2.8M; visible cost on closeup beats (rise beat), so only under a confirmed laptop fail.

All five together would take p25 from 10.3M to roughly 2–3M. None are committed; the laptop retest (decision rule: 50+ fps and no context loss → WebP stays; under ~40 or any loss → KTX2 via WASM next) decides.
