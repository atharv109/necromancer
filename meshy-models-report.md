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
