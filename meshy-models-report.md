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
perturbed), error 0.01 for mid / unconstrained for far; far also
`resize` 512px. Original full GLBs untouched.

| file | tris | bytes |
|---|---|---|
| headstone-gothic.glb | 29316 | 762,312 |
| headstone-gothic-mid.glb | 2999 | 319,380 |
| headstone-gothic-far.glb | 1456 | 78,392 |
| lantern.glb | 28587 | 876,640 |
| lantern-mid.glb | 3527 | 437,404 |
| lantern-far.glb | 2471 | 120,340 |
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

Totals: full models 5.71 MB; with mid+far 9.15 MB (mid ~300 KB each, far only
65–168 KB, on 512px textures — the field download adder is modest).

**Verification:** `node scripts/model-lod-evidence.mjs` renders an 84-frame
turntable (7 models × 3 LODs × 3 close angles, plus field-distance `dist=4`
frames where far LODs actually run), then
`uv run --with pillow --with numpy python -I scripts/lod-diff.py` compares
each LOD's silhouette coverage vs the full model (pixel-level, PNG). Result:
**pass on all 7 models × 3 close angles + all field-distance checks** (the
2400-tri gate/crypt far hold ~95% of full coverage; gothic arch, gate bars,
crypt wings all intact at field distance). Contact sheets per model + ghost:
`runs/meshy-evidence/contacts/*.png` (each reviewed).

Two rounds of fixes are baked in: the first far pass at the 400-tri target
collapsed thin silhouettes and was auto-rejected by the diff; 1200 for field
graves + 2400 for the hero gate/crypt passes everywhere. The 300–500-tri
target is unreachable on these models without destroying the baked
multi-island UV layout (Meshy bakes per-island; seam-aware simplification
must keep island borders), so ~1.2k/2.4k is the practical floor.

## 3. Ghost mascot (`dashboard/src/necropolis/Ghost.tsx`)

Code-built, not a model:
- lathe body: hemisphere dome (r 0.5) flowing into a tapering tail with a soft
  radial wave (60-point profile, 72 segments);
- vertex shader (onBeforeCompile on MeshPhysicalMaterial): cloth wobble +
  tail sway fading out over the head (`smoothstep(0.62, 0.88)` on normalized
  y) so the face stays readable;
- fragment injection: verdigris fresnel rim `#7fd6a4` on emissive;
- bone-white body `#ece7da`, opacity 0.94; two dark oval eyes + small smile
  (oval spheres + torus arc);
- carries `lantern-mid.glb` (bbox-normalized to 0.26 of the ghost's local
  width, re-origined to center) with a warm `pointLight` (#ffb168) inside;
- gentle float lean via useFrame; the shader does the cloth motion.

Evidence: `node scripts/ghost-evidence.mjs` → 3 angles
`runs/meshy-evidence/ghost/ghost-{a,b,c}.png` (front/three-quarter/profile,
each reviewed: face reads, lantern glows warm, rim visible, tail tapers).

## 4. Files added (all new; no scene file touched)

- `dashboard/public/models/` — 7 full GLBs + 14 `-mid/-far` LOD GLBs
- `dashboard/scripts/build-model-lods.mjs` — LOD pipeline + table
- `dashboard/scripts/lodcheck-entry.mjs` + `dashboard/lodcheck.html`
- `dashboard/scripts/model-lod-evidence.mjs` — turntable capture driver
- `dashboard/scripts/lod-diff.py` — silhouette/coverage rejection check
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
4. **Ghost:** the lantern is "held" by proximity (no arms — a wisp body with
   arms would be more character work); the lantern does not respond to the
   sway shader (rigid child of the group); the wave in the profile reads only
   subtly at front view. The face is stable by design (wobble envelope) — a
   livelier face would cost eye drift.
5. **Crypt far LOD has mild green edge fringing** on roof edges at close view
   (texture bleed at simplified seams); hero front-on use is full LOD where
   none shows.
6. Ghost's point light intensity (2.4) is tuned for the dark evidence stage,
   not the graded scene; Phase B should re-tune on art-pass.
